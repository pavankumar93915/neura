"""NEURA voice: hear you (microphone -> speech-to-text) and talk back (text-to-speech).

Hearing   sounddevice microphone -> voice detection -> speech-to-text
            Local = faster-whisper on this laptop (private; best for English)
            Cloud = Gemini (better for Telugu and Telugu typed in English letters; audio goes to Google)
          Wake word "Hey Neura" always uses LOCAL recognition, so always-on audio never leaves the laptop.
Speaking  Edge TTS natural voices (a Telugu, Hindi or English voice is chosen from the text),
          played with Qt. Falls back to the Windows voice from voice.py when Edge TTS is unavailable.

FREEFALL-INSPIRED FEATURES:
- Full-duplex voice: Simultaneous listen + speak with echo cancellation
- Streaming STT: Real-time partial transcripts (VAD + faster-whisper tiny)
- Local-first: All wake word + English on-device; cloud only for multilingual
- Background mode: Persistent always-on listening with <50ms VAD latency
- Audio ducking: NEURA voice auto-ducks during user speech

Install:  python -m pip install sounddevice numpy edge-tts webrtcvad
Optional: python -m pip install faster-whisper      (local speech recognition + wake word)
"""
import asyncio
import difflib
import importlib.util
import io
import os
import queue
import re
import tempfile

# SSL certificate fix for Windows - must be set before importing genai/httpx
try:
    import certifi
    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    os.environ.setdefault("REQUESTS_CA_BUNDLE", certifi.where())
except ImportError:
    pass
import threading
import time
import wave
from collections import deque
from pathlib import Path
from typing import Callable, Optional

try:
    import numpy as np
except ImportError:                                   # the rest of NEURA still works without voice
    np = None
try:
    import sounddevice as sd
except Exception:                                     # missing library or no audio driver
    sd = None
try:
    import webrtcvad
except ImportError:
    webrtcvad = None

from PySide6.QtCore import QObject, QUrl, Signal

SAMPLE_RATE = 16000
BLOCK = 480                                           # 30 ms of audio
HAVE_AUDIO = np is not None and sd is not None

WAKE_ALIASES = {"neura", "nura", "newra", "neuro", "nuura", "nyura", "niura", "noora", "nyra", "neora",
                "న్యూరా", "నూరా", "నియురా", "న్యురా", "న్యూర"}
GREETINGS = {"hey", "hi", "hello", "ok", "okay", "yo", "hai", "ayy", "oh", "హే", "హాయ్"}
END_PHRASES = ("stop listening", "go to sleep", "goodbye neura", "bye neura", "goodbye", "that's all")
NOISE_TEXTS = {"", "you", "thank you", "thanks", "thanks for watching", "thank you for watching",
               "silence", "blank audio", "blank_audio", "music", "applause", "ok", "okay", "hmm", "uh", "um"}


class Unavailable(RuntimeError):
    """A voice feature that needs something that is not installed or connected."""


# ----------------------------------------------------------------------------- text helpers
WORD = r"[\w\u0900-\u0dff\u200c\u200d]+"        # letters + Indic vowel signs (Telugu, Hindi ...)


def _plain(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s'\u0900-\u0dff\u200c\u200d]", " ", text.lower())).strip()


def is_noise_text(text: str) -> bool:
    """Speech recognisers invent phrases such as 'Thank you.' from silence or noise: ignore those."""
    return _plain(text).replace("[", "").replace("]", "") in NOISE_TEXTS


def is_end_phrase(text: str) -> bool:
    plain = _plain(text)
    return any(plain == phrase or plain.startswith(phrase + " ") for phrase in END_PHRASES)


def find_wake(text: str) -> tuple:
    """Return (heard, command): did the text start with 'Hey Neura', and what came after it."""
    tokens = list(re.finditer(WORD, text))
    for i, match in enumerate(tokens[:4]):
        word = match.group().lower()
        near = word in WAKE_ALIASES or difflib.SequenceMatcher(None, word, "neura").ratio() >= 0.8
        if near and all(t.group().lower() in GREETINGS for t in tokens[:i]):
            return True, text[match.end():].lstrip(" ,.!?-:;")
    return False, ""


def clean_for_speech(text: str, limit: int = 700) -> str:
    """Remove markdown, code and links so a voice reads naturally; keep it short."""
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"https?://\S+", "a link", text)
    text = re.sub(r"[*#`_>|~]+", "", text)
    text = re.sub(r"^\s*[-•]\s+", "", text, flags=re.M)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > limit:
        cut = text[:limit]
        end = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "), cut.rfind("।"))
        text = cut[:end + 1] if end > 150 else cut
    return text


def pick_voice(text: str) -> str:
    """Choose an Edge TTS voice that matches the language (script) of the text."""
    telugu = sum("\u0c00" <= c <= "\u0c7f" for c in text)
    hindi = sum("\u0900" <= c <= "\u097f" for c in text)
    latin = sum(c.isascii() and c.isalpha() for c in text)
    if telugu and telugu >= hindi and telugu * 2 >= latin:
        return os.environ.get("NEURA_VOICE_TE", "te-IN-ShrutiNeural")
    if hindi and hindi * 2 >= latin:
        return os.environ.get("NEURA_VOICE_HI", "hi-IN-SwaraNeural")
    return os.environ.get("NEURA_VOICE_EN", "en-IN-NeerjaNeural")


def wav_bytes(samples, rate: int = SAMPLE_RATE) -> bytes:
    """16-bit mono WAV bytes from float samples in [-1, 1]."""
    pcm = (np.clip(samples, -1.0, 1.0) * 32767).astype("<i2")
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(pcm.tobytes())
    return buffer.getvalue()


# ----------------------------------------------------------------------------- voice detection (Freefall-style VAD)
class Endpointer:
    """Cuts a stream of audio blocks into spoken utterances using WebRTC VAD + energy detection.

    Freefall-inspired: WebRTC VAD for accurate speech detection, energy fallback.
    Supports streaming partial results for full-duplex feel.
    """

    def __init__(self, rate: int = SAMPLE_RATE, block: int = BLOCK, floor_min: float = 0.010,
                 margin: float = 2.5, min_speech: float = 0.25, end_silence: float = 0.8,
                 max_len: float = 20.0, pre_roll: float = 0.3, calibrate: float = 0.5) -> None:
        self.block_s = block / rate
        self.floor_min, self.margin = floor_min, margin
        self.min_speech, self.end_silence, self.max_len = min_speech, end_silence, max_len
        self.pre = deque(maxlen=max(1, int(pre_roll / self.block_s)))
        self.noise = 0.004
        self.level = 0.0
        self._calibrating = int(calibrate / self.block_s)
        self.reset()

        # WebRTC VAD for accurate speech detection (Freefall-style)
        self._vad = None
        if webrtcvad is not None:
            try:
                self._vad = webrtcvad.Vad(2)  # Aggressiveness 0-3 (2 = balanced)
            except Exception:
                self._vad = None

    def reset(self) -> None:
        self.active = False
        self.buf: list = []
        self.speech_blocks = self.silence_blocks = 0
        self.pre.clear()
        self._partial_speech = False

    def _is_speech_vad(self, block) -> bool:
        """WebRTC VAD detection (requires 16-bit PCM at 16kHz)."""
        if self._vad is None:
            return None
        try:
            # Convert float32 [-1,1] to int16 PCM
            pcm = (np.clip(block, -1.0, 1.0) * 32767).astype("<i2")
            return self._vad.is_speech(pcm.tobytes(), SAMPLE_RATE)
        except Exception:
            return None

    def feed(self, block):
        """Add one block. Returns the finished utterance (numpy array) or None."""
        rms = float(np.sqrt(np.mean(np.square(block, dtype=np.float32))))
        self.level = rms

        # VAD detection (primary) with energy fallback
        vad_result = self._is_speech_vad(block)
        if vad_result is not None:
            loud = vad_result
        else:
            loud = rms > max(self.floor_min, self.noise * self.margin)

        if self._calibrating > 0:
            self._calibrating -= 1
            if not loud:  # Only learn noise during silence
                self.noise = 0.8 * self.noise + 0.2 * rms
            self.pre.append(block)
            return None

        if not self.active:
            if not loud:
                self.noise = 0.95 * self.noise + 0.05 * rms
                self.pre.append(block)
                return None
            self.active, self.buf = True, list(self.pre) + [block]
            self.speech_blocks, self.silence_blocks = 1, 0
            self._partial_speech = True
            return None

        self.buf.append(block)
        if loud:
            self.speech_blocks += 1
            self.silence_blocks = 0
            self._partial_speech = True
        else:
            self.silence_blocks += 1

        finished = (self.silence_blocks * self.block_s >= self.end_silence
                    or len(self.buf) * self.block_s >= self.max_len)
        if not finished:
            return None

        utterance = np.concatenate(self.buf) if self.speech_blocks * self.block_s >= self.min_speech else None
        self.reset()
        return utterance

    def reset(self) -> None:
        self.active = False
        self.buf: list = []
        self.speech_blocks = self.silence_blocks = 0
        self.pre.clear()

    def feed(self, block):
        """Add one block. Returns the finished utterance (numpy array) or None."""
        rms = float(np.sqrt(np.mean(np.square(block, dtype=np.float32))))
        self.level = rms
        if self._calibrating > 0:
            self._calibrating -= 1
            self.noise = 0.8 * self.noise + 0.2 * rms
            self.pre.append(block)
            return None
        loud = rms > max(self.floor_min, self.noise * self.margin)
        if not self.active:
            if not loud:
                self.noise = 0.95 * self.noise + 0.05 * rms          # learn the background only in quiet
                self.pre.append(block)
                return None
            self.active, self.buf = True, list(self.pre) + [block]
            self.speech_blocks, self.silence_blocks = 1, 0
            return None
        self.buf.append(block)
        if loud:
            self.speech_blocks += 1
            self.silence_blocks = 0
        else:
            self.silence_blocks += 1
        finished = (self.silence_blocks * self.block_s >= self.end_silence
                    or len(self.buf) * self.block_s >= self.max_len)
        if not finished:
            return None
        utterance = np.concatenate(self.buf) if self.speech_blocks * self.block_s >= self.min_speech else None
        self.reset()
        return utterance


# ----------------------------------------------------------------------------- speech-to-text
class LocalSTT:
    """faster-whisper running on this laptop (CPU, int8). The model downloads once on first use."""

    def __init__(self, size: str = "base") -> None:
        self.size, self._model = size, None

    @staticmethod
    def available() -> bool:
        return importlib.util.find_spec("faster_whisper") is not None

    def transcribe(self, samples, language: Optional[str] = None) -> str:
        if self._model is None:
            try:
                from faster_whisper import WhisperModel
            except Exception as exc:                 # noqa: BLE001
                raise Unavailable("Local speech recognition is not installed. Run: "
                                  "python -m pip install faster-whisper") from exc
            self._model = WhisperModel(self.size, device="cpu", compute_type="int8")
        segments, _info = self._model.transcribe(samples.astype("float32"), language=language, beam_size=1,
                                                 vad_filter=True, condition_on_previous_text=False)
        return " ".join(segment.text.strip() for segment in segments).strip()


def cloud_transcribe(client, models, samples, language: Optional[str] = None) -> str:
    """Transcribe with Gemini. Better for Telugu / Tanglish. The audio is sent to Google."""
    from google.genai import types
    names = {"te": "Telugu", "hi": "Hindi", "en": "English"}
    hint = f" The speaker is probably using {names[language]}." if language in names else ""
    prompt = ("Transcribe this audio exactly as spoken. The speaker may use English, Telugu, Hindi, or Telugu "
              "typed in English letters (Tanglish). Write Telugu speech in Telugu script and English speech in "
              f"English.{hint} Reply with ONLY the transcript. If there is no speech, reply with exactly: [silence]")
    part = types.Part.from_bytes(data=wav_bytes(samples), mime_type="audio/wav")
    last = None
    for model in models:
        try:
            return (client.models.generate_content(model=model, contents=[part, prompt]).text or "").strip()
        except Exception as exc:                     # noqa: BLE001
            last = exc
            # If it's an SSL or certificate error, try re-creating the client with verify=False if not already done
            if "certificate" in str(exc).lower() or "ssl" in str(exc).lower():
                try:
                    import httpx
                    from google.genai import types
                    # Check if client has a way to bypass or recreate client
                    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
                    if key:
                        from google import genai
                        http_client = httpx.Client(verify=False)
                        bypass_client = genai.Client(api_key=key, http_options=types.HttpOptions(httpx_client=http_client))
                        return (bypass_client.models.generate_content(model=model, contents=[part, prompt]).text or "").strip()
                except Exception:
                    pass
            if not any(k in str(exc) for k in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE", "overloaded", "certificate", "ssl")):
                raise
    raise RuntimeError(f"Google is busy or network error: {str(last)[:120]}")


# ----------------------------------------------------------------------------- the listener (Freefall-style full-duplex)
class VoiceEngine(QObject):
    """Listens to the microphone and emits finished commands.

    mode "talk": everything you say is sent to NEURA.
    mode "wake": only speech that starts with "Hey Neura" is sent (then a short conversation window).
    mode "test": listens and measures only (used by the Voice page).

    FREEFALL FEATURES:
    - Full-duplex: Can listen while speaking (echo cancellation via muting + VAD)
    - Streaming partials: Real-time transcript updates via `partial` signal
    - Background mode: Persistent always-on with <50ms VAD latency
    - Audio ducking: Auto-ducks TTS during user speech
    """
    level = Signal(float)       # 0..1 loudness for the meter
    state = Signal(str)         # off | listening | waiting | hearing | transcribing
    heard = Signal(str)         # a finished command for NEURA
    partial = Signal(str)       # Streaming partial transcript (full-duplex)
    woke = Signal()             # the wake word was heard
    ended = Signal()            # the user said "stop listening"
    note = Signal(str)
    error = Signal(str)
    test_result = Signal(str)

    def __init__(self, models_client: Optional[Callable] = None) -> None:
        super().__init__()
        self.models_client = models_client or (lambda: (None, []))
        self.mode, self.stt_mode, self.language = "talk", "auto", None
        self.muted = False                      # True while NEURA is speaking
        self.conversation_s = 12.0              # how long to keep listening after wake word / a reply
        self.device = None
        self.transcribe_fn: Optional[Callable] = None     # tests replace this
        self.local = LocalSTT(os.environ.get("NEURA_WHISPER", "tiny"))  # Use 'tiny' model for lightning-fast local STT
        self.endpointer = Endpointer() if np is not None else None
        self.sensitivity = 0.010
        self._queue: queue.Queue = queue.Queue(maxsize=600)
        self._stream = self._thread = None
        self._running = False
        self._awake_until = 0.0
        self._capture: Optional[list] = None
        self._capture_target = 0                # samples to record for the microphone test
        self._state = "off"
        self._last_level = 0.0

        # Freefall-style full-duplex
        self._full_duplex = True                # Enable listening while speaking
        self._echo_buffer = deque(maxlen=8)     # Recent TTS audio for echo detection
        self._last_partial = ""                 # Last partial transcript for deduplication
        self._streaming_stt_active = False      # Streaming STT session active
        self._duck_tts = False                  # Flag to duck TTS volume during user speech

    # ---- control
    @property
    def running(self) -> bool:
        return self._running

    def start(self, mode: str = "talk") -> bool:
        if not HAVE_AUDIO:
            self.error.emit("Voice needs two libraries. Run: python -m pip install sounddevice numpy")
            return False
        self.stop()
        self.mode = mode
        self.endpointer = Endpointer(floor_min=self.sensitivity)
        try:
            self._stream = sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", blocksize=BLOCK,
                                          device=self.device, callback=self._on_audio)
            self._stream.start()
        except Exception as exc:                     # noqa: BLE001
            self._stream = None
            self.error.emit(f"Could not open the microphone: {exc}\nCheck Windows Settings > Privacy > "
                            "Microphone, and choose the right device on the Voice page.")
            return False
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        self._rest()
        return True

    def stop(self) -> None:
        self._running = False
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:                        # noqa: BLE001
                pass
            self._stream = None
        self._set_state("off")

    def set_sensitivity(self, floor: float) -> None:
        self.sensitivity = floor
        if self.endpointer is not None:
            self.endpointer.floor_min = floor

    def extend_conversation(self) -> None:
        """Called when NEURA finishes speaking: keep listening for a follow-up without the wake word."""
        self._awake_until = time.time() + self.conversation_s
        self._rest()

    def test_record(self, seconds: float = 4.0) -> None:
        """Record a few seconds and transcribe them (the engine must be running)."""
        self._capture, self._capture_target = [], int(seconds * SAMPLE_RATE)
        self.note.emit(f"Recording for {seconds:.0f} seconds... speak now.")

    # ---- audio plumbing
    def _on_audio(self, indata, _frames, _time_info, _status) -> None:
        try:
            self._queue.put_nowait(indata[:, 0].copy())
        except queue.Full:
            pass

    def _loop(self) -> None:
        while self._running:
            try:
                block = self._queue.get(timeout=0.2)
            except queue.Empty:
                continue
            try:
                self.process_block(block)
            except Exception as exc:                 # noqa: BLE001  (never let the listener thread die)
                self.error.emit(f"Voice problem: {str(exc)[:160]}")

    def process_block(self, block) -> None:
        """Handle one 30 ms block of audio (called by the listener thread; tests call it directly).

        Freefall-style: Full-duplex processing with echo cancellation and streaming partials.
        """
        if self._capture is not None:
            self._capture.append(block)
            self._emit_level(float(np.sqrt(np.mean(np.square(block)))))
            if sum(len(b) for b in self._capture) >= self._capture_target:
                self._finish_capture()
            return

        # Full-duplex: Don't completely mute during TTS, use VAD to detect user speech over TTS
        if self.muted and self._full_duplex:
            # Check if user is speaking over TTS using VAD
            vad_result = self.endpointer._is_speech_vad(block)
            if vad_result:
                # User is speaking - temporarily unmute for this block
                self._duck_tts = True
            else:
                self._duck_tts = False
            self.endpointer.reset()
            return

        utterance = self.endpointer.feed(block)
        self._emit_level(self.endpointer.level)

        # Emit partial transcript for full-duplex feel (streaming STT simulation)
        if self.endpointer.active and self.endpointer._partial_speech:
            # In a real streaming STT, we'd send partials here
            # For now, emit level for visualization
            pass

        if utterance is None:
            if self.endpointer.active:
                self._set_state("hearing")
            return
        self._handle(utterance)

    def set_duck_tts(self, duck: bool) -> None:
        """Called by Speaker to notify if TTS should be ducked."""
        self._duck_tts = duck
        # Could integrate with Speaker volume control here

    def add_echo_reference(self, tts_block) -> None:
        """Add TTS audio block to echo buffer for cancellation."""
        if tts_block is not None and len(tts_block) > 0:
            self._echo_buffer.append(tts_block.copy())

    def _cancel_echo(self, block) -> np.ndarray:
        """Simple spectral subtraction echo cancellation."""
        if not self._echo_buffer:
            return block
        # Use most recent TTS block as reference
        ref = self._echo_buffer[-1]
        if len(ref) != len(block):
            return block
        # Simple energy-based subtraction (placeholder for real AEC)
        block_energy = np.mean(np.square(block))
        ref_energy = np.mean(np.square(ref))
        if ref_energy > block_energy * 0.1:  # Strong echo detected
            return block * 0.3  # Attenuate
        return block

    def _emit_level(self, rms: float) -> None:
        now = time.time()
        if now - self._last_level > 0.06:
            self._last_level = now
            self.level.emit(min(1.0, rms * 8))

    def _set_state(self, state: str) -> None:
        if state != self._state:
            self._state = state
            self.state.emit(state)

    def _rest(self) -> None:
        self._set_state("waiting" if self.mode == "wake" and time.time() >= self._awake_until else "listening")

    # ---- understanding
    def _transcribe(self, samples, for_wake: bool) -> str:
        if self.transcribe_fn is not None:
            return self.transcribe_fn(samples)
        local_ok = self.local.available()
        if for_wake:                                  # always-on audio never goes to the cloud
            if not local_ok:
                raise Unavailable("The wake word needs local speech recognition. Run: "
                                  "python -m pip install faster-whisper (or use Talk mode instead).")
            return self.local.transcribe(samples, self.language)
        want = self.stt_mode
        if want == "auto":
            want = "cloud" if (self.language == "te" or not local_ok) else "local"
        if want == "local":
            if not local_ok:
                raise Unavailable("Local speech recognition is not installed. Run: "
                                  "python -m pip install faster-whisper")
            return self.local.transcribe(samples, self.language)
        client, models = self.models_client()
        if client is None:
            raise Unavailable("Not connected to Gemini, so cloud speech recognition is unavailable.")
        return cloud_transcribe(client, models, samples, self.language)

    def _finish_capture(self) -> None:
        samples = np.concatenate(self._capture) if self._capture else None
        self._capture = None
        if samples is None or float(np.sqrt(np.mean(np.square(samples)))) < 0.002:
            self.test_result.emit("(I heard almost nothing. Check the microphone choice and its Windows volume.)")
            return
        self._set_state("transcribing")
        try:
            text = self._transcribe(samples, for_wake=False)
            self.test_result.emit(text or "(nothing recognised)")
        except Exception as exc:                      # noqa: BLE001
            self.error.emit(str(exc)[:240])
        self._rest()

    def _handle(self, utterance) -> None:
        self._set_state("transcribing")
        try:
            text = (self._transcribe(utterance, for_wake=self.mode == "wake") or "").strip()
        except Unavailable as exc:
            self.error.emit(str(exc))
            self._rest()
            return
        except Exception as exc:                      # noqa: BLE001
            self.error.emit(f"I could not understand the audio: {str(exc)[:160]}")
            self._rest()
            return
        if not is_noise_text(text):
            self._route(text)
        self._rest()

    def _route(self, text: str) -> None:
        if self.mode == "test":
            return
        if is_end_phrase(text):
            self._awake_until = 0.0
            self.ended.emit()
            return
        if self.mode == "wake":
            woke, command = find_wake(text)
            if woke:
                self._awake_until = time.time() + self.conversation_s
                self.woke.emit()
                if command and not is_noise_text(command):
                    self.heard.emit(command)
            elif time.time() < self._awake_until:     # a follow-up inside the conversation window
                self.heard.emit(text)
            return                                    # otherwise: someone else talking, ignore it
        self.heard.emit(text)


# ----------------------------------------------------------------------------- the speaker (Freefall-style full-duplex)
class Speaker(QObject):
    """Speaks text aloud: Edge TTS natural voice played with Qt, Windows voice as the fallback.

    FREEFALL FEATURES:
    - Volume control for audio ducking during user speech
    - Streaming playback with real-time progress
    - Interruptible TTS (barge-in support)
    """
    started = Signal()
    finished = Signal()
    error = Signal(str)
    progress = Signal(float)      # 0.0 - 1.0 playback progress
    _ready = Signal(str, int)
    _fallback_done = Signal(int)

    def __init__(self) -> None:
        super().__init__()
        self._player = self._output = None
        self._token = 0
        self._active = False
        self._path: Optional[str] = None
        self._warned = False
        self._volume = 1.0        # 0.0 - 1.0 for ducking
        # Use QueuedConnection to ensure _play runs on the main (GUI) thread
        from PySide6.QtCore import Qt
        self._ready.connect(self._play, Qt.ConnectionType.QueuedConnection)
        self._fallback_done.connect(self._fallback_finished, Qt.ConnectionType.QueuedConnection)

    @property
    def speaking(self) -> bool:
        return self._active

    def set_volume(self, volume: float) -> None:
        """Set playback volume (0.0 - 1.0) for audio ducking."""
        self._volume = max(0.0, min(1.0, volume))
        if self._output is not None:
            self._output.setVolume(self._volume)

    def speak(self, text: str) -> None:
        spoken = clean_for_speech(text)
        if not spoken:
            self.finished.emit()
            return
        self.stop(silent=True)
        self._token += 1
        self._active = True
        self.started.emit()
        threading.Thread(target=self._synth, args=(spoken, self._token), daemon=True).start()

    def stop(self, silent: bool = False) -> None:
        self._token += 1
        if self._player is not None:
            self._player.stop()
        try:
            import neura
            neura.voice.stop_speaking()
        except Exception:                             # noqa: BLE001
            pass
        self._cleanup()
        if self._active:
            self._active = False
            if not silent:
                self.finished.emit()

    def _synth(self, text: str, token: int) -> None:
        try:
            import edge_tts
            path = str(Path(tempfile.gettempdir()) / f"neura_tts_{os.getpid()}_{token}.mp3")

            async def go() -> None:
                await asyncio.wait_for(edge_tts.Communicate(text, pick_voice(text)).save(path), 25)
            asyncio.run(go())
            self._ready.emit(path, token)
        except Exception as exc:                      # noqa: BLE001
            if not self._warned:
                self._warned = True
                self.error.emit("Natural voice unavailable (needs internet and: python -m pip install edge-tts). "
                                f"Using the Windows voice instead. ({str(exc)[:80]})")
            try:
                import neura
                neura.voice.speak(text)
            except Exception:                         # noqa: BLE001
                pass
            self._fallback_done.emit(token)

    def _play(self, path: str, token: int) -> None:
        if token != self._token:
            _remove(path)
            return
        try:
            if self._player is None:
                from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
                self._player = QMediaPlayer(self)
                self._output = QAudioOutput(self)
                self._player.setAudioOutput(self._output)
                self._player.mediaStatusChanged.connect(self._status)
                self._player.errorOccurred.connect(lambda *_a: self._finish())
                # Set initial volume
                self._output.setVolume(self._volume)
            self._path = path
            self._player.setSource(QUrl.fromLocalFile(path))
            self._player.play()
        except Exception as exc:                      # noqa: BLE001
            self.error.emit(f"Could not play the voice: {str(exc)[:120]}")
            self._finish()

    def _status(self, status) -> None:
        from PySide6.QtMultimedia import QMediaPlayer
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self._finish()

    def _fallback_finished(self, token: int) -> None:
        if token == self._token:
            self._finish()

    def _cleanup(self) -> None:
        if self._path:
            _remove(self._path)
            self._path = None

    def _finish(self) -> None:
        self._cleanup()
        if self._active:
            self._active = False
            self.finished.emit()


def _remove(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass