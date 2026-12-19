"""
NEURA Dynamic Island Bar - A sophisticated always-on-top voice interface.
Replaces the NeuralCore animation with a sleek, responsive bar that:
- Listens for voice commands (wake word + continuous listening)
- Shows real-time audio visualization
- Displays NEURA's state (idle, listening, thinking, speaking, stopped)
- Provides quick access to all NEURA capabilities
- Animates smoothly with particle effects and state transitions
"""
import math
import random
import time
from collections import deque
from dataclasses import dataclass
from typing import List, Tuple, Optional, Callable

from PySide6.QtCore import (QEasingCurve, QPoint, QPointF, QPropertyAnimation,
                            QRect, QRectF, QSize, Qt, QTimer, Signal, QObject)
from PySide6.QtGui import (QBrush, QColor, QFont, QLinearGradient, QPainter,
                           QPen, QPolygonF, QRadialGradient, QPainterPath)
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QPushButton,
                               QVBoxLayout, QWidget, QGraphicsOpacityEffect,
                               QGraphicsDropShadowEffect)

# Color palette - sophisticated cyan/blue theme with premium gradients
CYAN = "#19e6ff"
CYAN_DIM = "#0aa8cc"
CYAN_BRIGHT = "#40f0ff"
BLUE = "#4d9dff"
BLUE_DEEP = "#1a5fff"
ORANGE = "#ff9a3c"
ORANGE_GLOW = "#ffb366"
RED = "#ff4d5e"
RED_GLOW = "#ff7d88"
GREEN = "#3dff9a"
GREEN_BRIGHT = "#6dffb5"
WHITE = "#ffffff"
DIM = "#6f93a8"
BG_DARK = "#04080f"
BG_PANEL = "rgba(6, 16, 30, 230)"
BG_PANEL_LIGHT = "rgba(10, 24, 44, 240)"
BORDER = "rgba(25, 230, 255, 120)"
BORDER_BRIGHT = "rgba(25, 230, 255, 200)"

# Premium gradient stops for skydiving visual effects
SKYDIVE_GRADIENTS = {
    "freefall": ["#19e6ff", "#4d9dff", "#1a5fff", "#0a1f44"],
    "parachute": ["#ffffff", "#e8f0ff", "#a8c8f0", "#4d9dff"],
    "particle": ["#ff9a3c", "#ffb366", "#ffcc99", "#ff9a3c"],
    "ring": ["#3dff9a", "#6dffb5", "#a8ffd8", "#3dff9a"],
}

# State colors
STATE_COLORS = {
    "idle": QColor(CYAN),
    "listening": QColor(GREEN),
    "thinking": QColor(ORANGE),
    "speaking": QColor(BLUE),
    "stopped": QColor(RED),
    "error": QColor(RED),
}

STATE_LABELS = {
    "idle": "NEURA",
    "listening": "LISTENING",
    "thinking": "THINKING",
    "speaking": "SPEAKING",
    "stopped": "STOPPED",
    "error": "ERROR",
}


@dataclass
class Particle:
    """A floating particle for ambient animation."""
    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float
    size: float
    color: QColor
    trail: List[Tuple[float, float]]
    # Skydiving physics properties
    mass: float = 1.0
    drag_coefficient: float = 0.5
    terminal_velocity: float = 150.0
    rotation: float = 0.0
    rotation_speed: float = 0.0
    shape: str = "circle"  # circle, square, diamond, star


@dataclass
class SkydiverParticle:
    """A skydiving particle with full physics simulation."""
    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float
    size: float
    color: QColor
    trail: List[Tuple[float, float]]
    # Physics
    mass: float = 1.0
    drag_coefficient: float = 1.2  # High drag for skydiver
    cross_section: float = 0.7  # Body cross section
    terminal_velocity: float = 80.0
    # Visual
    rotation: float = 0.0
    rotation_speed: float = 0.0
    parachute_deployed: bool = False
    parachute_timer: float = 0.0
    # Body parts for drawing
    body_type: str = "skydiver"  # skydiver, particle, ring


@dataclass
class AudioBar:
    """A single frequency bar for audio visualization."""
    value: float = 0.0
    peak: float = 0.0
    peak_time: float = 0.0
    hue_offset: float = 0.0


class DynamicIslandBar(QWidget):
    """
    The Dynamic Island Bar - a sophisticated always-on-top interface.

    Features:
    - Minimal bar that expands on interaction
    - Real-time audio visualization (waveform + frequency bars)
    - Particle system for ambient life
    - Smooth state transitions with color interpolation
    - Wake word detection indicator
    - Quick action chips
    - Always-on-top with click-through option
    """

    # Signals
    voice_activated = Signal()          # User clicked mic or said wake word
    text_submitted = Signal(str)        # User typed a command
    quick_action = Signal(str)          # Quick action triggered
    settings_requested = Signal()       # Settings clicked
    close_requested = Signal()          # Close requested

    def __init__(self, parent=None):
        super().__init__(parent)

        # Window flags - frameless, always on top, tool window (no taskbar entry)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool |
            Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

        # Geometry - start as thin pill bar at top center
        screen = QApplication.primaryScreen().geometry()
        self._bar_height = 42
        self._bar_width = 280
        self._expanded_height = 240
        self._expanded_width = 520
        self._target_x = (screen.width() - self._bar_width) // 2
        self._target_y = 12
        self.setGeometry(self._target_x, self._target_y, self._bar_width, self._bar_height)

        # State
        self._state = "idle"
        self._target_state = "idle"
        self._state_progress = 1.0
        self._state_start_time = 0.0
        self._transition_duration = 0.4

        # Animation
        self._expanded = False
        self._expansion_progress = 0.0
        self._expanding = False
        self._hover = False
        self._mouse_inside = False

        # Audio visualization
        self._audio_bars = [AudioBar() for _ in range(64)]
        self._audio_energy = 0.0
        self._waveform_history = deque([0.0] * 120, maxlen=120)
        self._last_audio_update = 0.0

        # Particles
        self._particles: List[Particle] = []
        self._max_particles = 30
        self._spawn_timer = 0.0

        # Colors (interpolated)
        self._current_color = QColor(CYAN)
        self._target_color = QColor(CYAN)

        # Pulse/breathing animation
        self._breath_phase = 0.0
        self._pulse_radius = 0.0
        self._pulse_alpha = 0.0

        # Wake word indicator
        self._wake_word_active = True
        self._wake_pulse = 0.0

        # Microphone level (for visualization when listening)
        self._mic_level = 0.0
        self._mic_history = deque([0.0] * 60, maxlen=60)

        # Text input
        self._show_input = False
        self._input_text = ""
        self._input_cursor_visible = True
        self._cursor_timer = 0.0

        # Thinking animation
        self._thinking_dots = 0
        self._thinking_timer = 0.0

        # Setup UI
        self._setup_ui()
        self._setup_animations()
        self._setup_timers()

        # Initial particle spawn
        self._spawn_initial_particles()

        # Drag support
        self._drag_pos = None
        self._dragging = False

    def _spawn_initial_particles(self):
        """Spawn initial skydiver particles."""
        for _ in range(15):
            self._spawn_skydiver()

    def _setup_ui(self):
        """Create the internal widget layout."""
        # Main container with rounded corners
        self._container = QWidget(self)
        self._container.setObjectName("container")
        self._container.setStyleSheet(f"""
            QWidget#container {{
                background: {BG_PANEL};
                border: 1px solid {BORDER};
                border-radius: 24px;
            }}
        """)

        # Shadow effect
        shadow = QGraphicsDropShadowEffect(self._container)
        shadow.setBlurRadius(40)
        shadow.setColor(QColor(0, 0, 0, 180))
        shadow.setOffset(0, 4)
        self._container.setGraphicsEffect(shadow)

        # Layout
        self._main_layout = QHBoxLayout(self._container)
        self._main_layout.setContentsMargins(20, 12, 20, 12)
        self._main_layout.setSpacing(16)

        # Left side - State indicator + label
        self._left_layout = QHBoxLayout()
        self._left_layout.setSpacing(12)

        # State dot (animated)
        self._state_dot = QLabel()
        self._state_dot.setFixedSize(12, 12)
        self._state_dot.setStyleSheet(f"""
            background: {CYAN};
            border-radius: 6px;
        """)
        self._state_dot.setGraphicsEffect(self._create_glow_effect(CYAN))
        self._left_layout.addWidget(self._state_dot)

        # State label
        self._state_label = QLabel("NEURA")
        self._state_label.setStyleSheet(f"""
            color: {CYAN};
            font-family: 'Segoe UI', 'SF Pro Display', sans-serif;
            font-size: 14px;
            font-weight: 600;
            letter-spacing: 1.5px;
        """)
        self._left_layout.addWidget(self._state_label)

        # Metrics label (latency, mode)
        self._metrics_label = QLabel("")
        self._metrics_label.setStyleSheet(f"""
            color: {DIM};
            font-family: 'Segoe UI', 'SF Pro Display', sans-serif;
            font-size: 10px;
            font-weight: 400;
            padding-left: 8px;
        """)
        self._left_layout.addWidget(self._metrics_label)

        self._main_layout.addLayout(self._left_layout)

        # Center - Audio visualization (hidden when collapsed)
        self._viz_widget = AudioVisualizer(self)
        self._viz_widget.setFixedHeight(32)
        self._viz_widget.setVisible(False)
        self._main_layout.addWidget(self._viz_widget, 1)

        # Right side - Controls
        self._right_layout = QHBoxLayout()
        self._right_layout.setSpacing(8)

        # Mic button
        self._mic_btn = QPushButton()
        self._mic_btn.setFixedSize(40, 40)
        self._mic_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._mic_btn.setStyleSheet(f"""
            QPushButton {{
                background: rgba(25, 230, 255, 30);
                border: 1px solid {BORDER};
                border-radius: 20px;
            }}
            QPushButton:hover {{
                background: rgba(25, 230, 255, 60);
                border-color: {CYAN};
            }}
            QPushButton:pressed {{
                background: rgba(25, 230, 255, 90);
            }}
        """)
        self._mic_btn.clicked.connect(self._on_mic_clicked)
        self._mic_btn.setToolTip("Voice command (or say 'Hey NEURA')")
        self._right_layout.addWidget(self._mic_btn)

        # Quick actions button
        self._quick_btn = QPushButton("⋮")
        self._quick_btn.setFixedSize(40, 40)
        self._quick_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._quick_btn.setStyleSheet(f"""
            QPushButton {{
                background: rgba(25, 230, 255, 30);
                border: 1px solid {BORDER};
                border-radius: 20px;
                color: {CYAN};
                font-size: 18px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background: rgba(25, 230, 255, 60);
                border-color: {CYAN};
            }}
        """)
        self._quick_btn.clicked.connect(self._show_quick_actions)
        self._quick_btn.setToolTip("Quick actions")
        self._right_layout.addWidget(self._quick_btn)

        # Settings button
        self._settings_btn = QPushButton("⚙")
        self._settings_btn.setFixedSize(40, 40)
        self._settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._settings_btn.setStyleSheet(f"""
            QPushButton {{
                background: rgba(25, 230, 255, 30);
                border: 1px solid {BORDER};
                border-radius: 20px;
                color: {CYAN};
                font-size: 16px;
            }}
            QPushButton:hover {{
                background: rgba(25, 230, 255, 60);
                border-color: {CYAN};
            }}
        """)
        self._settings_btn.clicked.connect(self.settings_requested.emit)
        self._settings_btn.setToolTip("Settings")
        self._right_layout.addWidget(self._settings_btn)

        # Close button (only when expanded)
        self._close_btn = QPushButton("✕")
        self._close_btn.setFixedSize(40, 40)
        self._close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._close_btn.setStyleSheet(f"""
            QPushButton {{
                background: rgba(255, 77, 94, 30);
                border: 1px solid rgba(255, 77, 94, 100);
                border-radius: 20px;
                color: {RED};
                font-size: 14px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background: rgba(255, 77, 94, 60);
                border-color: {RED};
            }}
        """)
        self._close_btn.clicked.connect(self.close_requested.emit)
        self._close_btn.setVisible(False)
        self._right_layout.addWidget(self._close_btn)

        self._main_layout.addLayout(self._right_layout)

        # Input field (hidden by default)
        self._input_field = QLabel()
        self._input_field.setStyleSheet(f"""
            color: {WHITE};
            font-family: 'Segoe UI', sans-serif;
            font-size: 14px;
            padding: 8px 12px;
            background: rgba(0, 0, 0, 100);
            border-radius: 8px;
        """)
        self._input_field.setVisible(False)
        self._input_field.setWordWrap(True)
        self._main_layout.addWidget(self._input_field)

        # Container layout
        container_layout = QVBoxLayout(self)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.addWidget(self._container)

        # Quick actions menu (popup)
        self._quick_menu = None

        # Enable mouse tracking
        self.setMouseTracking(True)
        self._container.setMouseTracking(True)

    def _create_glow_effect(self, color: str) -> QGraphicsDropShadowEffect:
        """Create a glow effect for the state dot."""
        effect = QGraphicsDropShadowEffect()
        effect.setBlurRadius(20)
        effect.setColor(QColor(color))
        effect.setOffset(0, 0)
        return effect

    def _setup_animations(self):
        """Setup property animations for smooth transitions."""
        # Expansion animation
        self._expand_anim = QPropertyAnimation(self, b"expansion_progress")
        self._expand_anim.setDuration(350)
        self._expand_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        # State transition animation
        self._state_anim = QPropertyAnimation(self, b"state_progress")
        self._state_anim.setDuration(400)
        self._state_anim.setEasingCurve(QEasingCurve.Type.InOutCubic)

    def _setup_timers(self):
        """Setup update timers."""
        # Main animation timer - 60 FPS
        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._animation_tick)
        self._anim_timer.start(16)

        # Cursor blink timer
        self._cursor_timer_obj = QTimer(self)
        self._cursor_timer_obj.timeout.connect(self._blink_cursor)
        self._cursor_timer_obj.start(530)

    def _create_glow_effect(self, color_str: str) -> QGraphicsDropShadowEffect:
        """Create a glowing effect for widgets."""
        glow = QGraphicsDropShadowEffect()
        glow.setBlurRadius(15)
        glow.setColor(QColor(color_str))
        glow.setOffset(0, 0)
        return glow

    def _animation_tick(self):
        """Main animation loop - called at ~60 FPS."""
        dt = 1/60
        now = time.time()

        # Update breathing phase
        self._breath_phase += dt * 1.5

        # Update state transition
        if self._state_progress < 1.0:
            elapsed = now - self._state_start_time
            self._state_progress = min(1.0, elapsed / self._transition_duration)
            eased = self._ease_in_out_cubic(self._state_progress)

            # Interpolate color
            self._interpolate_color(eased)
        else:
            # Smooth interpolation toward target
            self._smooth_color_interpolation()

        # Update expansion
        if self._expanding:
            self._expansion_progress = min(1.0, self._expansion_progress + dt * 3.0)
            if self._expansion_progress >= 1.0:
                self._expanding = False
                self._expanded = True
                self._on_expanded()
        elif not self._expanding and self._expanded and not self._mouse_inside:
            # Auto-collapse after delay
            if not hasattr(self, '_collapse_timer'):
                self._collapse_timer = 0.0
            self._collapse_timer += dt
            if self._collapse_timer > 3.0:
                self._collapse_timer = 0.0
                self.collapse()
        else:
            self._collapse_timer = 0.0

        # Update audio bars
        self._update_audio_bars(dt)

        # Update waveform
        self._update_waveform()

        # Update particles
        self._update_particles(dt)

        # Spawn new particles (skydivers)
        self._spawn_timer += dt
        spawn_rate = self._get_spawn_rate()
        if self._spawn_timer > spawn_rate and len(self._particles) < self._max_particles:
            self._spawn_timer = 0.0
            if random.random() < 0.7:
                self._spawn_skydiver()

        # Update pulse
        self._update_pulse(dt)

        # Update wake word pulse
        if self._wake_word_active:
            self._wake_pulse += dt * 2.5

        # Update thinking animation
        if self._state == "thinking":
            self._thinking_timer += dt
            if self._thinking_timer > 0.5:
                self._thinking_timer = 0.0
                self._thinking_dots = (self._thinking_dots + 1) % 4

        # Update mic level history
        if self._state == "listening":
            self._mic_history.append(self._mic_level)
        else:
            self._mic_history.append(0.0)

        # Repaint
        self.update()
        self._viz_widget.update()

    def _ease_in_out_cubic(self, t: float) -> float:
        """Cubic ease in-out."""
        return 4 * t * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 3) / 2

    def _interpolate_color(self, progress: float):
        """Interpolate between previous and target state colors."""
        prev_color = STATE_COLORS.get(self._state, QColor(CYAN))
        target_color = STATE_COLORS.get(self._target_state, QColor(CYAN))

        r = int(prev_color.red() + (target_color.red() - prev_color.red()) * progress)
        g = int(prev_color.green() + (target_color.green() - prev_color.green()) * progress)
        b = int(prev_color.blue() + (target_color.blue() - prev_color.blue()) * progress)

        self._current_color = QColor(r, g, b)
        self._update_state_dot_color()

    def _smooth_color_interpolation(self):
        """Smoothly interpolate current color toward target."""
        target = STATE_COLORS.get(self._state, QColor(CYAN))
        r = self._current_color.red() + (target.red() - self._current_color.red()) * 0.08
        g = self._current_color.green() + (target.green() - self._current_color.green()) * 0.08
        b = self._current_color.blue() + (target.blue() - self._current_color.blue()) * 0.08
        self._current_color = QColor(int(r), int(g), int(b))
        self._update_state_dot_color()

    def _update_state_dot_color(self):
        """Update the state indicator dot color and glow."""
        self._state_dot.setStyleSheet(f"""
            background: {self._current_color.name()};
            border-radius: 6px;
        """)
        self._state_dot.setGraphicsEffect(self._create_glow_effect(self._current_color.name()))

        # Update label color
        self._state_label.setStyleSheet(f"""
            color: {self._current_color.name()};
            font-family: 'Segoe UI', 'SF Pro Display', sans-serif;
            font-size: 14px;
            font-weight: 600;
            letter-spacing: 1.5px;
        """)

    def _update_audio_bars(self, dt: float):
        """Update audio frequency bars with smooth animation."""
        for i, bar in enumerate(self._audio_bars):
            # Decay
            bar.value *= 0.88
            bar.peak *= 0.985

            # Add some ambient movement when idle
            if self._state == "idle" and random.random() < 0.02:
                bar.value = random.uniform(0.05, 0.15)

            # Peak decay
            now = time.time()
            if now - bar.peak_time > 0.8:
                bar.peak = max(bar.peak, bar.value)

    def _update_waveform(self):
        """Update waveform history with current audio energy."""
        # Add current energy with some smoothing
        target = self._audio_energy
        if self._waveform_history:
            last = self._waveform_history[-1]
            smoothed = last * 0.7 + target * 0.3
        else:
            smoothed = target
        self._waveform_history.append(smoothed)

    def _update_particles(self, dt: float):
        """Update particle positions with skydiving physics."""
        alive = []
        w = self._container.width()
        h = self._container.height()

        # Gravity constant (pixels per second squared)
        GRAVITY = 300.0
        AIR_DENSITY = 1.225

        for p in self._particles:
            # Check if this is a skydiver particle
            if hasattr(p, 'parachute_deployed'):
                self._update_skydiver_physics(p, dt, GRAVITY, AIR_DENSITY, w, h)
            else:
                self._update_standard_physics(p, dt, w, h)

            p.life += dt

            # Add to trail
            p.trail.append((p.x, p.y))
            if len(p.trail) > 12:
                p.trail.pop(0)

            # Size decay based on life
            life_ratio = p.life / p.max_life
            p.size = max(0.3, p.size * (1 - life_ratio * 0.02))

            if p.life < p.max_life and p.size > 0.3 and p.y < h + 50:
                alive.append(p)

        self._particles = alive

        # Spawn new skydivers based on state
        self._spawn_timer += dt
        spawn_rate = self._get_spawn_rate()
        if self._spawn_timer > spawn_rate and len(self._particles) < self._max_particles:
            self._spawn_timer = 0.0
            if random.random() < 0.7:  # 70% chance to spawn
                self._spawn_skydiver()

    def _update_standard_physics(self, p: Particle, dt: float, w: int, h: int):
        """Update standard ambient particle physics."""
        p.x += p.vx * dt * 60
        p.y += p.vy * dt * 60

        # Gentle drift
        p.vx += random.uniform(-0.01, 0.01) * dt
        p.vy += random.uniform(-0.01, 0.01) * dt

        # Slow rotation
        p.rotation += p.rotation_speed * dt

        # Wrap around horizontally
        if p.x < -20:
            p.x = w + 20
        elif p.x > w + 20:
            p.x = -20

        # Wrap around vertically (float up)
        if p.y < -20:
            p.y = h + 20

    def _update_skydiver_physics(self, p: SkydiverParticle, dt: float, gravity: float, air_density: float, w: int, h: int):
        """Update skydiver particle with realistic physics."""
        # Calculate drag force
        # F_drag = 0.5 * rho * v^2 * Cd * A
        speed = math.sqrt(p.vx * p.vx + p.vy * p.vy)

        if not p.parachute_deployed:
            # Freefall phase
            drag_force = 0.5 * air_density * speed * speed * p.drag_coefficient * p.cross_section
            drag_acceleration = drag_force / p.mass

            # Apply drag opposite to velocity
            if speed > 0.001:
                p.vx -= (p.vx / speed) * drag_acceleration * dt
                p.vy -= (p.vy / speed) * drag_acceleration * dt

            # Apply gravity
            p.vy += gravity * dt

            # Limit to terminal velocity
            if speed > p.terminal_velocity:
                scale = p.terminal_velocity / speed
                p.vx *= scale
                p.vy *= scale

            # Random body rotation during freefall
            p.rotation += p.rotation_speed * dt

            # Check for parachute deployment (after falling some distance or time)
            if p.life > 1.5 or p.y > h * 0.6:
                self._deploy_parachute(p)
        else:
            # Parachute deployed - much higher drag
            p.parachute_timer += dt
            parachute_drag = 0.5 * air_density * speed * speed * 3.0 * p.cross_section * 2.5
            parachute_accel = parachute_drag / p.mass

            if speed > 0.001:
                p.vx -= (p.vx / speed) * parachute_accel * dt
                p.vy -= (p.vy / speed) * parachute_accel * dt

            # Reduced gravity effect with parachute
            p.vy += gravity * 0.15 * dt

            # Gentle swaying with parachute
            p.vx += math.sin(p.parachute_timer * 2.5) * 15 * dt
            p.rotation += p.rotation_speed * dt * 0.3

            # Slow descent speed
            if p.vy > 30:
                p.vy = 30

        # Update position
        p.x += p.vx * dt
        p.y += p.vy * dt

        # Wrap horizontally
        if p.x < -30:
            p.x = w + 30
        elif p.x > w + 30:
            p.x = -30

    def _deploy_parachute(self, p: SkydiverParticle):
        """Deploy parachute for skydiver."""
        p.parachute_deployed = True
        p.parachute_timer = 0.0
        p.terminal_velocity = 15.0  # Much slower descent
        p.rotation_speed *= 0.1  # Stabilize rotation

        # Color change to indicate parachute
        p.color = QColor(
            min(255, p.color.red() + 50),
            min(255, p.color.green() + 50),
            min(255, p.color.blue() + 50)
        )

    def _get_spawn_rate(self) -> float:
        """Get spawn rate based on current state."""
        rates = {
            "idle": 0.8,
            "listening": 0.3,
            "thinking": 0.4,
            "speaking": 0.35,
            "stopped": 1.0,
            "error": 0.5,
        }
        return rates.get(self._state, 0.8)

    def _spawn_particle(self):
        """Spawn a standard ambient particle (kept for compatibility)."""
        w = self._container.width()
        h = self._container.height()

        x = w / 2 + random.uniform(-w * 0.3, w * 0.3)
        y = h / 2 + random.uniform(-h * 0.3, h * 0.3)

        angle = random.uniform(0, 2 * math.pi)
        speed = random.uniform(0.02, 0.06)
        vx = math.cos(angle) * speed
        vy = math.sin(angle) * speed

        base_color = self._current_color
        color = QColor(base_color)

        p = Particle(
            x=x, y=y,
            vx=vx, vy=vy,
            life=0.0,
            max_life=random.uniform(3.0, 6.0),
            size=random.uniform(1.5, 3.5),
            color=color,
            trail=[],
            mass=1.0,
            drag_coefficient=0.5,
            terminal_velocity=150.0,
            rotation=0.0,
            rotation_speed=random.uniform(-1.0, 1.0),
            shape=random.choice(["circle", "square", "diamond"])
        )
        self._particles.append(p)

    def _spawn_skydiver(self):
        """Spawn a new skydiver particle from the top."""
        w = self._container.width()
        h = self._container.height()

        # Spawn from top of screen (skydiving down)
        x = random.uniform(20, w - 20)
        y = -20  # Start above the bar

        # Initial velocity - dropping down with slight horizontal drift
        vx = random.uniform(-30, 30)
        vy = random.uniform(10, 50)  # Initial downward velocity

        # Skydiver properties
        body_type = random.choices(
            ["skydiver", "particle", "ring"],
            weights=[0.5, 0.3, 0.2]
        )[0]

        if body_type == "skydiver":
            mass = random.uniform(60, 90)  # kg
            drag_coeff = random.uniform(1.0, 1.4)
            cross_section = random.uniform(0.5, 0.8)
            terminal_v = random.uniform(50, 80)
            size = random.uniform(8, 14)
            rotation_speed = random.uniform(-3, 3)
        elif body_type == "ring":
            mass = random.uniform(0.5, 2.0)
            drag_coeff = random.uniform(0.8, 1.2)
            cross_section = random.uniform(0.3, 0.5)
            terminal_v = random.uniform(30, 50)
            size = random.uniform(6, 12)
            rotation_speed = random.uniform(-5, 5)
        else:  # particle
            mass = random.uniform(0.1, 0.5)
            drag_coeff = random.uniform(0.4, 0.8)
            cross_section = random.uniform(0.1, 0.3)
            terminal_v = random.uniform(80, 120)
            size = random.uniform(2, 6)
            rotation_speed = random.uniform(-8, 8)

        # Color based on state with variation
        base_color = self._current_color
        hue_shift = random.uniform(-30, 30)
        color = QColor(base_color)

        # Apply hue shift
        hsv = color.toHsv()
        h = (hsv.hue() + int(hue_shift)) % 360
        color.setHsv(h, hsv.saturation(), hsv.value(), hsv.alpha())

        # Add brightness variation
        brightness = random.uniform(0.7, 1.3)
        color.setRed(min(255, int(color.red() * brightness)))
        color.setGreen(min(255, int(color.green() * brightness)))
        color.setBlue(min(255, int(color.blue() * brightness)))

        p = SkydiverParticle(
            x=x, y=y,
            vx=vx, vy=vy,
            life=0.0,
            max_life=random.uniform(4.0, 8.0),
            size=size,
            color=color,
            trail=[],
            mass=mass,
            drag_coefficient=drag_coeff,
            cross_section=cross_section,
            terminal_velocity=terminal_v,
            rotation=random.uniform(0, 2 * math.pi),
            rotation_speed=rotation_speed,
            parachute_deployed=False,
            parachute_timer=0.0,
            body_type=body_type
        )
        self._particles.append(p)

    def _update_pulse(self, dt: float):
        """Update the center pulse animation."""
        if self._state in ("listening", "thinking", "speaking"):
            self._pulse_radius += dt * 40
            if self._pulse_radius > 80:
                self._pulse_radius = 0
                self._pulse_alpha = 180
        else:
            self._pulse_radius += dt * 15
            if self._pulse_radius > 120:
                self._pulse_radius = 0
                self._pulse_alpha = 60

        self._pulse_alpha *= 0.95

    def _on_expanded(self):
        """Called when expansion completes."""
        self._viz_widget.setVisible(True)
        self._close_btn.setVisible(True)
        self._quick_btn.setVisible(True)
        self._settings_btn.setVisible(True)

    # ------------------------------------------------------------------ Public API
    def set_state(self, state: str):
        """Set the current state with smooth transition."""
        if state not in STATE_COLORS:
            state = "idle"

        if state != self._state:
            self._target_state = state
            self._state = state
            self._state_progress = 0.0
            self._state_start_time = time.time()
            self._target_color = STATE_COLORS[state]

            # Update label
            label = STATE_LABELS.get(state, "NEURA")
            if state == "thinking":
                label = "THINKING"
            self._state_label.setText(label)

            # Trigger expansion for active states
            if state in ("listening", "thinking", "speaking") and not self._expanded:
                self.expand()

            # Pulse on state change
            self._pulse_radius = 0
            self._pulse_alpha = 200

            # More particles on active states
            if state in ("listening", "thinking", "speaking"):
                self._max_particles = 50
                for _ in range(10):
                    self._spawn_particle()
            else:
                self._max_particles = 30

    def update_audio_level(self, level: float):
        """Update audio visualization level (0.0 to 1.0)."""
        self._audio_energy = max(0.0, min(1.0, level))

    def update_latency_metrics(self, metrics: dict):
        """Update latency metrics for dashboard display.

        Args:
            metrics: Dict containing:
                - active_streams: int
                - pending_requests: int
                - current_model: str
                - model_latency_ms: float
                - error_rate: float
                - model_mode: str
        """
        if not self._metrics_label:
            return

        # Format the metrics display
        mode = metrics.get("model_mode", "Smart")
        latency = metrics.get("model_latency_ms", 0)

        # Create a compact metric display
        parts = []
        if mode:
            parts.append(f"Mode: {mode}")
        if latency:
            parts.append(f"~{int(latency)}ms")

        if parts:
            self._metrics_label.setText(" | ".join(parts))

        # Distribute energy across bars
        now = time.perf_counter()
        if now - self._last_audio_update > 0.033:
            self._last_audio_update = now
            for i, bar in enumerate(self._audio_bars):
                freq_factor = 0.5 + 0.5 * math.sin(i * 0.25 + self._breath_phase * 3)
                target = self._audio_energy * freq_factor * random.uniform(0.4, 1.0)
                bar.value = max(bar.value, target * 0.7)
                if bar.value > bar.peak:
                    bar.peak = bar.value
                    bar.peak_time = now

    def set_mic_level(self, level: float):
        """Set microphone input level for visualization."""
        self._mic_level = max(0.0, min(1.0, level))

    def set_wake_word_active(self, active: bool):
        """Enable/disable wake word indicator."""
        self._wake_word_active = active

    def expand(self):
        """Expand the bar to show full interface."""
        if not self._expanded and not self._expanding:
            self._expanding = True
            self._expansion_progress = 0.0
            self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowTransparentForInput)
            self.show()

    def collapse(self):
        """Collapse the bar to minimal state."""
        if self._expanded:
            self._expanded = False
            self._expanding = False
            self._expansion_progress = 0.0
            self._viz_widget.setVisible(False)
            self._close_btn.setVisible(False)
            self._input_field.setVisible(False)
            self._show_input = False
            self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowTransparentForInput)
            self.show()

    def show_input(self, placeholder: str = "Type a command..."):
        """Show text input field."""
        self._show_input = True
        self._input_text = ""
        self._input_field.setText(placeholder)
        self._input_field.setVisible(True)
        self.expand()
        self._input_field.setFocus()

    def hide_input(self):
        """Hide text input field."""
        self._show_input = False
        self._input_field.setVisible(False)

    def append_input(self, text: str):
        """Append text to input field."""
        self._input_text += text
        self._input_field.setText(self._input_text + ("|" if self._input_cursor_visible else ""))

    def backspace_input(self):
        """Remove last character from input."""
        if self._input_text:
            self._input_text = self._input_text[:-1]
            self._input_field.setText(self._input_text + ("|" if self._input_cursor_visible else ""))

    def submit_input(self):
        """Submit current input."""
        if self._input_text.strip():
            self.text_submitted.emit(self._input_text.strip())
        self.hide_input()

    # ------------------------------------------------------------------ Event Handlers
    def _on_mic_clicked(self):
        """Handle mic button click."""
        self.voice_activated.emit()
        self.set_state("listening")
        self.expand()

    def _show_quick_actions(self):
        """Show quick actions menu."""
        from PySide6.QtWidgets import QMenu

        if self._quick_menu is None:
            self._quick_menu = QMenu(self)
            self._quick_menu.setStyleSheet(f"""
                QMenu {{
                    background: {BG_PANEL};
                    border: 1px solid {BORDER};
                    border-radius: 12px;
                    padding: 8px;
                }}
                QMenu::item {{
                    padding: 10px 20px;
                    border-radius: 8px;
                    color: {WHITE};
                    font-size: 13px;
                }}
                QMenu::item:selected {{
                    background: rgba(25, 230, 255, 40);
                }}
            """)

            actions = [
                ("🎤  Voice Command", "voice"),
                ("📸  Screenshot", "screenshot"),
                ("📊  System Status", "status"),
                ("📁  Index Documents", "index"),
                ("🌐  Web Search", "web"),
                ("📝  Create Report", "report"),
                ("⚙️  Settings", "settings"),
            ]

            for label, action_id in actions:
                act = self._quick_menu.addAction(label)
                act.setData(action_id)

            self._quick_menu.triggered.connect(self._on_quick_action)

        # Position below the button
        pos = self._quick_btn.mapToGlobal(QPoint(0, self._quick_btn.height()))
        self._quick_menu.exec(pos)

    def _on_quick_action(self, action):
        """Handle quick action selection."""
        action_id = action.data()
        self.quick_action.emit(action_id)

        # Visual feedback
        self._pulse_radius = 0
        self._pulse_alpha = 200

    def _blink_cursor(self):
        """Blink input cursor."""
        self._input_cursor_visible = not self._input_cursor_visible
        if self._show_input:
            cursor = "|" if self._input_cursor_visible else ""
            self._input_field.setText(self._input_text + cursor)

    # ------------------------------------------------------------------ Mouse Events
    def enterEvent(self, event):
        self._mouse_inside = True
        self._hover = True
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._mouse_inside = False
        self._hover = False
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            # Allow dragging from empty areas
            pos = event.position().toPoint()
            if not self._mic_btn.underMouse() and not self._quick_btn.underMouse() \
               and not self._settings_btn.underMouse() and not self._close_btn.underMouse():
                self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                self._dragging = True
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging and self._drag_pos:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._dragging = False
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    # ------------------------------------------------------------------ Painting
    def paintEvent(self, event):
        """Custom painting for background effects."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()
        cx = w / 2
        cy = h / 2

        # Draw particles
        self._draw_particles(painter)

        # Draw center pulse
        self._draw_pulse(painter, cx, cy)

        # Draw wake word indicator
        if self._wake_word_active and self._state == "idle":
            self._draw_wake_indicator(painter, cx, cy)

        painter.end()

        # Let container paint itself
        super().paintEvent(event)

    def _draw_particles(self, painter: QPainter):
        """Draw ambient particles with skydiver support."""
        for p in self._particles:
            life_ratio = p.life / p.max_life
            alpha = int(255 * (1 - life_ratio) * 0.8)
            if alpha < 5:
                continue

            color = QColor(p.color)
            color.setAlpha(alpha)

            painter.setPen(Qt.PenStyle.NoPen)

            # Draw trail
            if len(p.trail) > 1:
                trail_color = QColor(p.color)
                for i, (tx, ty) in enumerate(p.trail):
                    trail_alpha = int(alpha * (i / len(p.trail)) * 0.4)
                    trail_color.setAlpha(trail_alpha)
                    painter.setBrush(trail_color)
                    size = p.size * (i / len(p.trail)) * 0.5
                    painter.drawEllipse(QPointF(tx, ty), size, size)

            # Draw body based on type
            painter.setBrush(color)
            if hasattr(p, 'body_type'):
                self._draw_skydiver_body(painter, p, color)
            else:
                painter.drawEllipse(QPointF(p.x, p.y), p.size, p.size)

    def _draw_skydiver_body(self, painter: QPainter, p: SkydiverParticle, color: QColor):
        """Draw different skydiver body types."""
        painter.save()
        painter.translate(p.x, p.y)
        painter.rotate(math.degrees(p.rotation))

        if p.body_type == "skydiver":
            # Simple human-like shape
            painter.drawEllipse(QPointF(0, 0), p.size, p.size * 1.5)
            # Parachute
            if p.parachute_deployed:
                painter.setBrush(QColor(255, 255, 255, 200))
                painter.drawArc(QRectF(-p.size * 2, -p.size * 3, p.size * 4, p.size * 2), 0, 180 * 16)
        elif p.body_type == "ring":
            painter.setPen(QPen(color, 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPointF(0, 0), p.size, p.size)
        else: # particle
            painter.drawRect(QRectF(-p.size/2, -p.size/2, p.size, p.size))

        painter.restore()


    def _draw_pulse(self, painter: QPainter, cx: float, cy: float):
        """Draw center pulse ring."""
        if self._pulse_alpha < 5:
            return

        color = QColor(self._current_color)
        color.setAlpha(int(self._pulse_alpha))

        painter.setPen(QPen(color, 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), self._pulse_radius, self._pulse_radius)

        # Inner pulse
        if self._pulse_radius > 20:
            inner_color = QColor(self._current_color)
            inner_color.setAlpha(int(self._pulse_alpha * 0.3))
            painter.setPen(QPen(inner_color, 1))
            painter.drawEllipse(QPointF(cx, cy), self._pulse_radius * 0.6, self._pulse_radius * 0.6)

    def _draw_wake_indicator(self, painter: QPainter, cx: float, cy: float):
        """Draw wake word active indicator (small pulsing dots)."""
        pulse = (math.sin(self._wake_pulse) + 1) / 2
        alpha = int(80 + 100 * pulse)

        color = QColor(GREEN)
        color.setAlpha(alpha)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)

        # Three small dots orbiting
        for i in range(3):
            angle = self._wake_pulse * 1.5 + i * 2.094
            r = 35 + 5 * math.sin(self._wake_pulse * 2 + i)
            x = cx + math.cos(angle) * r
            y = cy + math.sin(angle) * r
            painter.drawEllipse(QPointF(x, y), 3, 3)

    # ------------------------------------------------------------------ Properties for Animation
    def get_expansion_progress(self):
        return self._expansion_progress

    def set_expansion_progress(self, value):
        self._expansion_progress = value
        self._update_geometry()

    def get_state_progress(self):
        return self._state_progress

    def set_state_progress(self, value):
        self._state_progress = value

    # Use Q_PROPERTY decorator for Qt animations to work properly
    expansion_progress = Q_PROPERTY(float, fget=get_expansion_progress, fset=set_expansion_progress, notify=Signal())
    state_progress = Q_PROPERTY(float, fget=get_state_progress, fset=set_state_progress, notify=Signal())

    def _update_geometry(self):
        """Update widget geometry based on expansion progress."""
        w = int(self._bar_width + (self._expanded_width - self._bar_width) * self._expansion_progress)
        h = int(self._bar_height + (self._expanded_height - self._bar_height) * self._expansion_progress)

        screen = QApplication.primaryScreen().geometry()
        x = (screen.width() - w) // 2
        y = 20

        self.setGeometry(x, y, w, h)
        self._container.setFixedSize(w, h)


class AudioVisualizer(QWidget):
    """Audio visualization widget - waveform and frequency bars."""

    def __init__(self, parent_bar: DynamicIslandBar):
        super().__init__(parent_bar)
        self._parent_bar = parent_bar
        self.setMinimumHeight(40)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()
        cx = w / 2
        cy = h / 2

        # Get parent's audio data
        bars = self._parent_bar._audio_bars
        waveform = self._parent_bar._waveform_history
        color = self._parent_bar._current_color
        state = self._parent_bar._state

        # Draw frequency bars (center-out)
        self._draw_frequency_bars(painter, w, h, cx, cy, bars, color, state)

        # Draw waveform (bottom)
        self._draw_waveform(painter, w, h, cy, waveform, color, state)

        # Draw mic level when listening
        if state == "listening":
            self._draw_mic_level(painter, w, h, cy, color)

    def _draw_frequency_bars(self, painter, w, h, cx, cy, bars, color, state):
        """Draw frequency bars radiating from center."""
        num_bars = len(bars)
        bar_width = max(2, w / num_bars * 0.8)
        max_height = h * 0.6

        for i, bar in enumerate(bars):
            # Position
            x = cx - (num_bars / 2) * bar_width + i * bar_width + bar_width / 2

            # Height based on value
            height = bar.value * max_height
            peak_height = bar.peak * max_height

            # Color with hue variation
            hue_shift = (i / num_bars) * 30 - 15
            bar_color = QColor(color)

            # State-specific coloring
            if state == "listening":
                bar_color = QColor(GREEN)
            elif state == "thinking":
                bar_color = QColor(ORANGE)
            elif state == "speaking":
                bar_color = QColor(BLUE)

            # Value bar
            alpha = int(180 + 75 * bar.value)
            bar_color.setAlpha(alpha)

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(bar_color)

            # Rounded rect for bar
            rect = QRectF(
                x - bar_width / 2,
                cy - height,
                bar_width * 0.8,
                height
            )
            painter.drawRoundedRect(rect, 2, 2)

            # Peak indicator
            if bar.peak > 0.05:
                peak_color = QColor(WHITE)
                peak_color.setAlpha(int(200 * bar.peak))
                painter.setPen(QPen(peak_color, 2))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawLine(
                    QPointF(x - bar_width / 2, cy - peak_height),
                    QPointF(x + bar_width / 2, cy - peak_height)
                )

            # Mirror below center (subtle)
            if state in ("listening", "speaking"):
                mirror_alpha = int(60 * bar.value)
                mirror_color = QColor(bar_color)
                mirror_color.setAlpha(mirror_alpha)
                painter.setBrush(mirror_color)
                painter.setPen(Qt.PenStyle.NoPen)
                mirror_rect = QRectF(
                    x - bar_width / 2,
                    cy,
                    bar_width * 0.8,
                    height * 0.5
                )
                painter.drawRoundedRect(mirror_rect, 2, 2)

    def _draw_waveform(self, painter, w, h, cy, waveform, color, state):
        """Draw waveform at bottom."""
        if not waveform:
            return

        # Waveform path
        path = QPainterPath()
        num_points = len(waveform)
        wave_y = cy + h * 0.25

        for i, val in enumerate(waveform):
            x = (i / num_points) * w
            y = wave_y - val * (h * 0.2)
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)

        # Gradient stroke
        gradient = QLinearGradient(0, wave_y, w, wave_y)
        gradient.setColorAt(0, QColor(color.red(), color.green(), color.blue(), 60))
        gradient.setColorAt(0.5, QColor(color.red(), color.green(), color.blue(), 180))
        gradient.setColorAt(1, QColor(color.red(), color.green(), color.blue(), 60))

        pen = QPen(QBrush(gradient), 2.5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

        # Glow underneath
        glow_path = QPainterPath(path)
        glow_pen = QPen(QColor(color.red(), color.green(), color.blue(), 40), 8)
        glow_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(glow_pen)
        painter.drawPath(glow_path)

    def _draw_mic_level(self, painter, w, h, cy, color):
        """Draw microphone input level indicator."""
        history = self._parent_bar._mic_history
        if not history:
            return

        # Small mic icon with level ring
        mic_x = 30
        mic_y = cy

        # Level ring
        level = history[-1] if history else 0
        ring_radius = 12 + level * 10

        ring_color = QColor(GREEN)
        ring_color.setAlpha(int(150 + 100 * level))
        painter.setPen(QPen(ring_color, 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(mic_x, mic_y), ring_radius, ring_radius)

        # Inner dot
        dot_color = QColor(GREEN)
        dot_color.setAlpha(255)
        painter.setBrush(dot_color)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(mic_x, mic_y), 4, 4)


# Convenience function for creating and showing the bar
def create_dynamic_island() -> DynamicIslandBar:
    """Create and show the dynamic island bar."""
    bar = DynamicIslandBar()
    bar.show()
    return bar


if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    app.setStyleSheet("""
        QWidget { background: transparent; }
        QMenu { background: rgba(6, 16, 30, 240); border: 1px solid rgba(25, 230, 255, 100); }
    """)

    bar = create_dynamic_island()

    # Demo: cycle through states
    states = ["idle", "listening", "thinking", "speaking", "idle"]
    index = [0]

    def cycle_state():
        bar.set_state(states[index[0]])
        index[0] = (index[0] + 1) % len(states)

        # Simulate audio
        if states[index] in ("listening", "speaking"):
            for i in range(64):
                bar._audio_bars[i].value = random.uniform(0.3, 0.9)

    timer = QTimer()
    timer.timeout.connect(cycle_state)
    timer.start(3000)

    # Simulate audio
    audio_timer = QTimer()
    def sim_audio():
        if bar._state in ("listening", "speaking"):
            bar.update_audio_level(random.uniform(0.3, 0.9))
        elif bar._state == "thinking":
            bar.update_audio_level(random.uniform(0.05, 0.2))
        else:
            bar.update_audio_level(random.uniform(0.0, 0.05))
    audio_timer.timeout.connect(sim_audio)
    audio_timer.start(50)

    sys.exit(app.exec())