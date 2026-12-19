"""
Dynamic Island Integration Layer for NEURA

This module connects:
- DynamicIslandBar (UI)
- VoiceEngine (wake word + continuous listening + STT)
- NEURA brain (ask_model_stream + tools)
- Speaker (TTS)

Provides a complete voice-first interface that replaces the NeuralCore animation.
"""
import time
import threading
import asyncio
from typing import Optional, Callable, Dict, Any

from PySide6.QtCore import QObject, Signal, QTimer, Slot, QThread, QEventLoop

from dynamic_island import DynamicIslandBar
from neura_voice import VoiceEngine, Speaker
import neura


class DynamicIslandIntegration(QObject):
    """
    Main integration class that wires together the Dynamic Island Bar,
    Voice Engine, NEURA brain, and Speaker for a seamless voice interface.
    """

    # Signals for UI updates
    log_message = Signal(str, str)  # (who, message)
    state_changed = Signal(str)     # idle, listening, thinking, speaking, stopped, error
    error_occurred = Signal(str)
    latency_metrics = Signal(dict)  # Performance metrics for dashboard

    def __init__(self, neura_session: dict, neura_ask_stream: Callable,
                 neura_memory_log: Callable, policy_engine=None, audit_logger=None):
        super().__init__()

        self.session = neura_session
        self.ask_stream = neura_ask_stream
        self.memory_log = neura_memory_log
        self.policy_engine = policy_engine
        self.audit_logger = audit_logger

        # Core components
        self.bar: Optional[DynamicIslandBar] = None
        self.voice_engine: Optional[VoiceEngine] = None
        self.speaker: Optional[Speaker] = None

        # State
        self._current_state = "idle"
        self._is_processing = False
        self._conversation_active = False
        self._pending_text = ""
        self._stream_buffer = ""
        self._model_mode = "Smart"

        # Thread safety
        self._lock = threading.Lock()

        # Metrics timer for periodic updates
        self._metrics_timer = QTimer()
        self._metrics_timer.timeout.connect(self._update_latency_metrics)
        self._metrics_timer.start(1000)  # Update every second

        # Setup components
        self._setup_bar()
        self._setup_voice()
        self._setup_speaker()
        self._connect_signals()

    def _setup_bar(self):
        """Create and configure the Dynamic Island Bar."""
        self.bar = DynamicIslandBar()

        # Connect bar signals with QueuedConnection for thread safety
        from PySide6.QtCore import Qt
        self.bar.voice_activated.connect(self._on_voice_activated, Qt.ConnectionType.QueuedConnection)
        self.bar.text_submitted.connect(self._on_text_submitted, Qt.ConnectionType.QueuedConnection)
        self.bar.quick_action.connect(self._on_quick_action, Qt.ConnectionType.QueuedConnection)
        self.bar.settings_requested.connect(self._on_settings_requested, Qt.ConnectionType.QueuedConnection)
        self.bar.close_requested.connect(self._on_close_requested, Qt.ConnectionType.QueuedConnection)

        # Start in idle state
        self.bar.set_state("idle")
        self.bar.set_wake_word_active(True)

    def _setup_voice(self):
        """Create and configure the Voice Engine."""
        def models_client():
            import neura
            return neura.CLIENT, neura.MODELS

        self.voice_engine = VoiceEngine(models_client=models_client)

        # Configure for wake word mode (always-on listening)
        self.voice_engine.mode = "wake"
        self.voice_engine.conversation_s = 15.0  # Longer conversation window
        self.voice_engine.set_sensitivity(0.012)  # Sensitive but not too sensitive

        # Connect voice engine signals with QueuedConnection for thread safety
        from PySide6.QtCore import Qt
        self.voice_engine.level.connect(self._on_audio_level, Qt.ConnectionType.QueuedConnection)
        self.voice_engine.state.connect(self._on_voice_state, Qt.ConnectionType.QueuedConnection)
        self.voice_engine.heard.connect(self._on_voice_heard, Qt.ConnectionType.QueuedConnection)
        self.voice_engine.woke.connect(self._on_wake_word, Qt.ConnectionType.QueuedConnection)
        self.voice_engine.ended.connect(self._on_conversation_ended, Qt.ConnectionType.QueuedConnection)
        self.voice_engine.error.connect(self._on_voice_error, Qt.ConnectionType.QueuedConnection)
        self.voice_engine.note.connect(self._on_voice_note, Qt.ConnectionType.QueuedConnection)

    def _setup_speaker(self):
        """Create and configure the Speaker."""
        self.speaker = Speaker()
        from PySide6.QtCore import Qt
        # Use QueuedConnection for cross-thread signal handling
        self.speaker.started.connect(self._on_speaker_started, Qt.ConnectionType.QueuedConnection)
        self.speaker.finished.connect(self._on_speaker_finished, Qt.ConnectionType.QueuedConnection)
        self.speaker.error.connect(self._on_speaker_error, Qt.ConnectionType.QueuedConnection)

    def _connect_signals(self):
        """Connect all cross-component signals."""
        # Bar signals already connected in _setup_bar
        pass

    # ------------------------------------------------------------ Public API
    def show(self):
        """Show the dynamic island bar."""
        if self.bar:
            self.bar.show()
            # Start voice engine after showing
            self._start_voice_engine()

    def hide(self):
        """Hide the dynamic island bar."""
        if self.bar:
            self.bar.hide()

    def close(self):
        """Clean shutdown."""
        self._metrics_timer.stop()
        self._stop_voice_engine()
        if self.speaker:
            self.speaker.stop(silent=True)
        if self.bar:
            self.bar.close()

        # Close the async HTTP client
        async def _close_client():
            client = neura.get_async_http_client()
            if client:
                await client.aclose()

        # Use asyncio to close the client
        try:
            loop = asyncio.get_running_loop()
            asyncio.create_task(_close_client())
        except RuntimeError:
            # No running loop, schedule cleanup
            pass

    def _start_voice_engine(self):
        """Start the voice engine in wake word mode."""
        if self.voice_engine and not self.voice_engine.running:
            success = self.voice_engine.start(mode="wake")
            if not success:
                self.error_occurred.emit("Failed to start voice recognition")
            else:
                self.bar.set_wake_word_active(True)

    def _stop_voice_engine(self):
        """Stop the voice engine."""
        if self.voice_engine and self.voice_engine.running:
            self.voice_engine.stop()
            self.bar.set_wake_word_active(False)

    def set_state(self, state: str):
        """Set the overall state and update UI."""
        with self._lock:
            if state == self._current_state:
                return
            self._current_state = state

        # Update bar state
        if self.bar:
            self.bar.set_state(state)

        # Emit for any other listeners
        self.state_changed.emit(state)

    def _update_latency_metrics(self):
        """Update latency metrics for dashboard display."""
        try:
            metrics = neura.get_latency_metrics()
            metrics["model_mode"] = self._model_mode
            self.latency_metrics.emit(metrics)

            # Update audio visualization based on activity
            if metrics["active_streams"] > 0:
                if self.bar:
                    self.bar.update_audio_level(min(0.8, metrics["active_streams"] * 0.4))
        except Exception:
            pass  # Don't let metrics errors break the main flow

    # ------------------------------------------------------------ Voice Engine Callbacks
    @Slot(float)
    def _on_audio_level(self, level: float):
        """Handle audio level updates from microphone."""
        if self.bar:
            self.bar.update_audio_level(level)
            self.bar.set_mic_level(level)

    @Slot(str)
    def _on_voice_state(self, state: str):
        """Handle voice engine state changes."""
        # Map voice engine states to our states
        state_map = {
            "off": "idle",
            "waiting": "idle",
            "listening": "listening",
            "hearing": "listening",
            "transcribing": "thinking",
        }
        mapped = state_map.get(state, state)
        self.set_state(mapped)

    @Slot()
    def _on_wake_word(self):
        """Handle wake word detection."""
        self.set_state("listening")
        self._conversation_active = True
        # Visual feedback
        if self.bar:
            self.bar._pulse_radius = 0
            self.bar._pulse_alpha = 255

    @Slot(str)
    def _on_voice_heard(self, text: str):
        """Handle recognized voice command."""
        if not text or not text.strip():
            return

        self.log_message.emit("You (voice)", text)
        self._process_command(text.strip())

    @Slot()
    def _on_conversation_ended(self):
        """Handle end of conversation window."""
        self._conversation_active = False
        if not self._is_processing and self.speaker and not self.speaker.speaking:
            self.set_state("idle")

    @Slot(str)
    def _on_voice_error(self, error: str):
        """Handle voice engine errors."""
        self.error_occurred.emit(f"Voice error: {error}")
        self.set_state("error")
        # Auto-recover to idle after a moment
        QTimer.singleShot(3000, lambda: self.set_state("idle") if self._current_state == "error" else None)

    @Slot(str)
    def _on_voice_note(self, note: str):
        """Handle voice engine notes."""
        self.log_message.emit("System", note)

    # ------------------------------------------------------------ Bar Callbacks
    @Slot()
    def _on_voice_activated(self):
        """Handle mic button click - start listening immediately."""
        if self.voice_engine:
            # Extend conversation window to capture command without wake word
            self.voice_engine.extend_conversation()
            self._conversation_active = True
            self.set_state("listening")

    @Slot(str)
    def _on_text_submitted(self, text: str):
        """Handle text input from bar."""
        self.log_message.emit("You", text)
        self._process_command(text)

    @Slot(str)
    def _on_quick_action(self, action_id: str):
        """Handle quick action from menu."""
        action_map = {
            "voice": "Listen for a voice command",
            "screenshot": "Take a screenshot of my screen and save it as a picture",
            "status": "Show my system status",
            "index": "Index my Documents folder so you can search inside my files",
            "web": "Search the web for the latest information",
            "report": "Create a cited report about a topic",
            "settings": "",
        }

        prompt = action_map.get(action_id, "")
        if prompt:
            self.log_message.emit("You (quick)", prompt)
            self._process_command(prompt)
        elif action_id == "settings":
            self._on_settings_requested()

    @Slot()
    def _on_settings_requested(self):
        """Handle settings request."""
        self.log_message.emit("System", "Settings requested - opening main app")
        # Could emit a signal to show main window settings page

    @Slot()
    def _on_close_requested(self):
        """Handle close request."""
        self.close()

    # ------------------------------------------------------------ Speaker Callbacks
    @Slot()
    def _on_speaker_started(self):
        """Handle TTS start - notify voice engine for audio ducking."""
        self.set_state("speaking")
        self._conversation_active = True  # Keep conversation window open
        # Notify voice engine that TTS is playing (for echo cancellation/ducking)
        if self.voice_engine:
            self.voice_engine.set_duck_tts(True)

    @Slot()
    def _on_speaker_finished(self):
        """Handle TTS finish."""
        # Extend conversation window for follow-up
        if self.voice_engine:
            self.voice_engine.extend_conversation()
            self.voice_engine.set_duck_tts(False)
        if not self._is_processing:
            self.set_state("idle")

    @Slot(str)
    def _on_speaker_error(self, error: str):
        """Handle TTS error."""
        self.error_occurred.emit(f"Speech error: {error}")

    # ------------------------------------------------------------ Command Processing
    def _process_command(self, text: str, mode_override: str = None):
        """Process a command through NEURA brain."""
        if self._is_processing:
            return

        self._is_processing = True

        # Update model mode if specified
        if mode_override and mode_override in ["Fast", "Smart", "Reason", "Max"]:
            self._model_mode = mode_override
            with self._lock:
                self.session["mode"] = mode_override

        self.set_state("thinking")

        # Run in background thread
        thread = threading.Thread(target=self._run_neura, args=(text,), daemon=True)
        thread.start()

    def _run_neura(self, text: str):
        """Run NEURA brain processing in background thread."""
        try:
            full_reply = ""

            for chunk in self.ask_stream(self.session, text):
                if isinstance(chunk, str):
                    full_reply += chunk
                    # Stream to UI for real-time display
                    self._stream_buffer += chunk
                    # Throttle UI updates
                    if len(self._stream_buffer) > 50 or chunk.endswith(('.', '!', '?', '।')):
                        self._flush_stream_buffer()
                elif isinstance(chunk, tuple):
                    if chunk[0] == "thinking":
                        # Could show thinking process
                        pass
                    elif chunk[0] == "tool_start":
                        self.log_message.emit("Tool", f"Starting: {chunk[1]}")
                    elif chunk[0] == "tool_end":
                        self.log_message.emit("Tool", f"Completed: {chunk[1]}")

            # Flush any remaining buffer
            self._flush_stream_buffer()

            # Log the complete interaction
            self.memory_log(text, full_reply)

            # Speak the reply if we have a speaker
            if full_reply.strip() and self.speaker:
                self.speaker.speak(full_reply)
            elif not self._is_processing:
                # If not speaking, go back to idle
                self.set_state("idle")

        except Exception as e:
            self.error_occurred.emit(f"Processing error: {e}")
            self.set_state("error")
            QTimer.singleShot(3000, lambda: self.set_state("idle") if self._current_state == "error" else None)
        finally:
            self._is_processing = False

    def _flush_stream_buffer(self):
        """Flush the streaming buffer to UI."""
        if self._stream_buffer:
            # Emit the accumulated text for display
            self.log_message.emit("NEURA (stream)", self._stream_buffer)
            self._stream_buffer = ""

    # ------------------------------------------------------------ Quick Commands
    def execute_quick_command(self, command: str):
        """Execute a quick command directly."""
        self.log_message.emit("You (quick)", command)
        self._process_command(command)


def create_integration(neura_session: dict, neura_ask_stream: Callable,
                       neura_memory_log: Callable, policy_engine=None, audit_logger=None) -> DynamicIslandIntegration:
    """Factory function to create the integration."""
    return DynamicIslandIntegration(
        neura_session=neura_session,
        neura_ask_stream=neura_ask_stream,
        neura_memory_log=neura_memory_log,
        policy_engine=policy_engine,
        audit_logger=audit_logger
    )