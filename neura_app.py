"""NEURA v6.0 desktop app: Dynamic Island Bar + JARVIS-style HUD around the NEURA assistant brain.

Run:   python neura_app.py
Needs: python -m pip install PySide6 psutil
       (plus everything neura.py needs, and GEMINI_API_KEY set)

Pages: Assistant, System Monitor, Security Center, Memory. Every control does something real.

The Dynamic Island Bar is now the primary voice interface - a floating, always-on-top pill-shaped
bar that listens for "Hey Neura", shows real-time audio visualization, and executes all commands
through NEURA's tool system.
"""
import os
# SSL certificate fix for Windows - must be set before importing neura/genai
try:
    import certifi
    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    os.environ.setdefault("REQUESTS_CA_BUNDLE", certifi.where())
except ImportError:
    pass

import html
import json
import math
import os
import re
import sys
import threading
import time
from collections import deque
from pathlib import Path
from typing import Generator, Optional

os.chdir(Path(__file__).resolve().parent)   # NEURA keeps its log and memory next to the code

import psutil
from PySide6.QtCore import QObject, QPointF, QPropertyAnimation, QRectF, QTimer, Qt, Signal
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QFont, QLinearGradient, QPainter,
                           QPen, QPolygonF, QRadialGradient)
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel,
                               QLineEdit, QMainWindow, QMessageBox, QPlainTextEdit, QPushButton,
                               QStackedWidget, QTextBrowser, QVBoxLayout, QWidget, QGraphicsOpacityEffect)
from rich.console import Console

import neura
from dynamic_island import DynamicIslandBar
from dynamic_island_integration import create_integration, DynamicIslandIntegration

CYAN, BLUE, ORANGE, RED, GREEN = "#19e6ff", "#4d9dff", "#ff9a3c", "#ff4d5e", "#3dff9a"
TEXT, DIM = "#cfefff", "#6f93a8"
STYLE = f"""
QMainWindow, QDialog {{ background: #04080f; }}
QWidget {{ background: transparent; color: {TEXT}; font-family: 'Segoe UI'; font-size: 14px; }}
QMessageBox {{ background: #07111d; }}
QPushButton {{ background: rgba(11,22,38,220); border: 1px solid #12425f; border-radius: 8px; padding: 10px 14px; text-align: left; }}
QPushButton:hover {{ border-color: {CYAN}; background: rgba(13,42,63,230); }}
QPushButton:checked {{ background: rgba(13,60,86,235); border-color: {CYAN}; color: {CYAN}; font-weight: bold; }}
QPushButton:disabled {{ color: #4a6475; border-color: #0d2535; }}
QPushButton#stop {{ background: rgba(58,13,20,230); border-color: {RED}; color: #ffd0d5; font-weight: bold; text-align: center; }}
QPushButton#go {{ text-align: center; }}
QPushButton#chip {{ text-align: center; padding: 6px 12px; border-radius: 14px; font-size: 12px; color: {CYAN}; }}
QLineEdit, QTextBrowser, QPlainTextEdit {{ background: rgba(6,14,26,200); border: 1px solid #12425f; border-radius: 8px; padding: 8px; selection-background-color: #0d4a66; }}
QLineEdit {{ font-size: 15px; }}
QLineEdit:focus {{ border-color: {CYAN}; }}
QComboBox {{ background: rgba(6,14,26,230); border: 1px solid #12425f; border-radius: 8px; padding: 6px 10px; }}
QComboBox QAbstractItemView {{ background: #07111d; border: 1px solid #12425f; selection-background-color: #0d4a66; }}
QFrame#panel {{ background: rgba(6,16,30,170); border: 1px solid rgba(25,230,255,60); border-radius: 4px; }}
QLabel#title {{ color: {CYAN}; font-size: 24px; font-weight: bold; letter-spacing: 6px; }}
QLabel#dim {{ color: {DIM}; font-size: 12px; }}
QLabel#head {{ color: {CYAN}; font-size: 16px; font-weight: bold; }}
QLabel#panelhead {{ color: {CYAN}; font-size: 12px; font-weight: bold; letter-spacing: 3px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid #2a6a8a; border-radius: 3px; background: #08111d; }}
QCheckBox::indicator:checked {{ background: {CYAN}; border-color: {CYAN}; }}
QScrollBar:vertical {{ background: transparent; width: 8px; }}
QScrollBar::handle:vertical {{ background: #12425f; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
"""


def md_to_html(text: str) -> str:
    """Tiny markdown for chat replies: **bold**, `code` and bullet lines."""
    out = html.escape(text)
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    out = re.sub(r"`([^`]+)`", rf"<span style='color:{ORANGE}'>\1</span>", out)
    lines = []
    for line in out.split("\n"):
        stripped = line.strip()
        lines.append("&nbsp;&nbsp;• " + stripped[2:] if stripped.startswith(("* ", "- ")) else line)
    return "<br>".join(lines)


class HudBackground(QWidget):
    """Window background: dark gradient, faint grid and a slow scan line."""

    def __init__(self) -> None:
        super().__init__()
        self.scan = 0.0
        timer = QTimer(self)
        timer.timeout.connect(self._tick)
        timer.start(50)

    def _tick(self) -> None:
        self.scan = (self.scan + 3) % max(self.height() + 80, 1)
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802 (Qt name)
        # Guard against invalid dimensions that cause UpdateLayeredWindowIndirect errors
        w, h = self.width(), self.height()
        if w <= 0 or h <= 0:
            return
        p = QPainter(self)
        base = QLinearGradient(0, 0, w, h)
        base.setColorAt(0.0, QColor("#030710"))
        base.setColorAt(0.5, QColor("#061526"))
        base.setColorAt(1.0, QColor("#030710"))
        p.fillRect(self.rect(), base)
        p.setPen(QPen(QColor(25, 230, 255, 14)))
        for x in range(0, w, 44):
            p.drawLine(x, 0, x, h)
        for y in range(0, h, 44):
            p.drawLine(0, y, w, y)
        beam = QLinearGradient(0, self.scan - 80, 0, self.scan)
        beam.setColorAt(0.0, QColor(25, 230, 255, 0))
        beam.setColorAt(1.0, QColor(25, 230, 255, 26))
        p.fillRect(0, int(self.scan - 80), w, 80, beam)


class HudPanel(QFrame):
    """A glass panel with bright corner brackets and an optional heading."""

    def __init__(self, title: str = "") -> None:
        super().__init__()
        self.setObjectName("panel")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(16, 14, 16, 14)
        if title:
            head = QLabel(title.upper())
            head.setObjectName("panelhead")
            self.body.addWidget(head)

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt name)
        super().paintEvent(event)
        p = QPainter(self)
        pen = QPen(QColor(CYAN))
        pen.setWidth(2)
        p.setPen(pen)
        w, h, n = self.width() - 1, self.height() - 1, 16
        for x, y, dx, dy in ((0, 0, 1, 1), (w, 0, -1, 1), (0, h, 1, -1), (w, h, -1, -1)):
            p.drawLine(x, y, x + dx * n, y)
            p.drawLine(x, y, x, y + dy * n)


class GaugeWidget(QWidget):
    """A smooth animated circular gauge (0-100%)."""

    def __init__(self, label: str, color: str) -> None:
        super().__init__()
        self.label, self.color = label, QColor(color)
        self.value = self.shown = 0.0
        self.setMinimumSize(160, 160)
        timer = QTimer(self)
        timer.timeout.connect(self._step)
        timer.start(40)

    def set_value(self, value: float) -> None:
        self.value = float(value)

    def _step(self) -> None:
        if abs(self.value - self.shown) > 0.05:
            self.shown += (self.value - self.shown) * 0.2
            self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802 (Qt name)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = QPointF(self.width() / 2, self.height() / 2)
        rad = min(self.width(), self.height()) / 2 - 16
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 25), 11))
        p.drawEllipse(c, rad, rad)
        pen = QPen(self.color, 11)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawArc(QRectF(c.x() - rad, c.y() - rad, 2 * rad, 2 * rad), 90 * 16, int(-self.shown * 3.6 * 16))
        p.setPen(QColor(TEXT))
        p.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold))
        p.drawText(QRectF(0, c.y() - 26, self.width(), 40), Qt.AlignmentFlag.AlignCenter, f"{self.shown:.0f}%")
        p.setPen(self.color)
        p.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        p.drawText(QRectF(0, c.y() + 12, self.width(), 24), Qt.AlignmentFlag.AlignCenter, self.label)


class Sparkline(QWidget):
    """Filled line graph of the last 60 samples."""

    def __init__(self, color: str) -> None:
        super().__init__()
        self.color = QColor(color)
        self.values = deque([0.0] * 60, maxlen=60)
        self.setMinimumHeight(110)

    def push(self, value: float) -> None:
        self.values.append(float(value))
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802 (Qt name)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.setPen(QPen(QColor(255, 255, 255, 22)))
        for i in range(5):
            p.drawLine(0, int(h * i / 4), w, int(h * i / 4))
        step = w / (len(self.values) - 1)
        points = [QPointF(i * step, h - 4 - (max(0.0, min(100.0, v)) / 100) * (h - 8))
                  for i, v in enumerate(self.values)]
        fill = QPolygonF([QPointF(0, h)] + points + [QPointF(w, h)])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(self.color.red(), self.color.green(), self.color.blue(), 50))
        p.drawPolygon(fill)
        p.setPen(QPen(self.color, 2))
        for a, b in zip(points, points[1:]):
            p.drawLine(a, b)


class Bridge(QObject):
    """Lets the worker thread ask the window to show a permission dialog."""
    ask = Signal(str, object)


class Worker(QObject):
    """Runs one request on a background thread so the window never freezes."""
    reply = Signal(str)
    speaking = Signal()
    done = Signal()
    chunk = Signal(str)          # For streaming token-by-token
    thinking = Signal(str)      # For thinking process visualization
    tool_start = Signal(str)    # Tool execution started
    tool_end = Signal(str, str) # Tool execution ended (name, result)

    def __init__(self, session: dict, text: str, speak: bool) -> None:
        super().__init__()
        self.session, self.text, self.speak = session, text, speak

    def start(self) -> None:
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        try:
            reply = ""
            for chunk in neura.ask_model_stream(self.session, self.text):
                if isinstance(chunk, str):
                    reply += chunk
                    self.chunk.emit(chunk)
                elif isinstance(chunk, tuple) and chunk[0] == "thinking":
                    self.thinking.emit(chunk[1])
                elif isinstance(chunk, tuple) and chunk[0] == "tool_start":
                    self.tool_start.emit(chunk[1])
                elif isinstance(chunk, tuple) and chunk[0] == "tool_end":
                    self.tool_end.emit(chunk[1], chunk[2])

            neura.memory.log_task(self.text, reply)
        except Exception as exc:  # noqa: BLE001
            reply = f"Something went wrong: {exc}"
            self.reply.emit(reply)
        else:
            self.reply.emit(reply)

        if self.speak and reply:
            self.speaking.emit()
            try:
                neura.voice.speak(reply)
            except Exception:  # noqa: BLE001
                pass
        self.done.emit()


QUICK_ACTIONS = (("Screenshot", "Take a screenshot of my screen and save it as a picture"),
                 ("System status", "Show my system status"),
                 ("Open Notepad", "Open Notepad"),
                 ("Index my files", "Index my Documents folder so you can search inside my files"),
                 ("What can you do?", "What can you do for me? Give a short list."))


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("NEURA AI")
        self.resize(1320, 800)
        self.estop = False
        self.worker: Worker | None = None
        self._t0 = 0.0
        self._net = psutil.net_io_counters()
        self._net_t = time.time()
        self._streaming = False
        self._current_reply = ""
        self._thinking_buffer = []

        # Dynamic Island Integration
        self.island_integration: Optional[DynamicIslandIntegration] = None

        self.bridge = Bridge()
        self.bridge.ask.connect(self._show_permission)
        neura.console = Console(quiet=True)          # terminal output is not needed here
        neura.ask_permission = self._ask_permission  # permission prompts become dialogs

        self.session, self.session_error = None, ""
        neura.INTERFACE = "app"                    # tells the model what it is running inside
        try:
            _client, self.session = neura.create_session()
        except Exception as exc:  # noqa: BLE001
            self.session_error = str(exc)

        root = HudBackground()
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(18, 18, 18, 18)
        outer.setSpacing(16)

        side = QVBoxLayout()
        title = QLabel("NEURA AI")
        title.setObjectName("title")
        side.addWidget(title)
        self.online = QLabel("● ONLINE")
        self.online.setStyleSheet(f"color:{GREEN}; font-size:12px; font-weight:bold; letter-spacing:2px;")
        side.addWidget(self.online)
        tag = QLabel("Your Intelligent Companion\nfor a Smarter Tomorrow")
        tag.setObjectName("dim")
        side.addWidget(tag)
        side.addSpacing(20)

        self.stack = QStackedWidget()
        self.nav: list[QPushButton] = []
        pages = [("◉  Assistant", self._page_assistant()), ("▥  System Monitor", self._page_monitor()),
                 ("⛨  Security Center", self._page_security()), ("◈  Memory", self._page_memory())]
        for i, (name, page) in enumerate(pages):
            btn = QPushButton(name)
            btn.setCheckable(True)
            btn.clicked.connect(lambda _checked=False, idx=i: self._goto(idx))
            side.addWidget(btn)
            self.nav.append(btn)
            self.stack.addWidget(page)
        side.addStretch()
        self.clock = QLabel()
        self.clock.setStyleSheet(f"color:{CYAN}; font-size:20px; font-weight:bold;")
        side.addWidget(self.clock)
        self.info = QLabel()
        self.info.setObjectName("dim")
        self.info.setWordWrap(True)
        side.addWidget(self.info)
        side_box = QWidget()
        side_box.setLayout(side)
        side_box.setFixedWidth(230)
        outer.addWidget(side_box)
        outer.addWidget(self.stack, 1)

        self._goto(0)
        timer = QTimer(self)
        timer.timeout.connect(self._tick)
        timer.start(1000)
        busy_timer = QTimer(self)
        busy_timer.timeout.connect(self._tick_busy)
        busy_timer.start(250)
        self._tick()

        # Initialize Dynamic Island Integration after session is ready
        if self.session is not None:
            self._init_dynamic_island()
        else:
            self._add("NEURA", self.session_error)
            self._set_busy(True, "Not connected")
            self.mode_box.setEnabled(False)

    def _init_dynamic_island(self):
        """Initialize the Dynamic Island Bar integration."""
        try:
            self.island_integration = create_integration(
                neura_session=self.session,
                neura_ask_stream=neura.ask_model_stream,
                neura_memory_log=neura.memory.log_task,
                policy_engine=neura.policy,
                audit_logger=neura.audit
            )

            # Connect integration signals
            self.island_integration.log_message.connect(self._on_island_log)
            self.island_integration.state_changed.connect(self._on_island_state)
            self.island_integration.error_occurred.connect(self._on_island_error)

            # Show the dynamic island bar
            self.island_integration.show()

            self._add("NEURA", "Dynamic Island Bar is active. Say \"Hey Neura\" or click the mic button to start.")
            self._add_meta("Voice commands execute through NEURA's full tool system (25+ tools).")

        except Exception as e:
            self._add("NEURA", f"Failed to initialize Dynamic Island: {e}")

    # ---------------------------------------------------------------- pages
    def _page_assistant(self) -> QWidget:
        page = QWidget()
        lay = QHBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)

        left = HudPanel("Core Status")
        # Status display for Dynamic Island state
        self.island_status = QLabel("Initializing...")
        self.island_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.island_status.setObjectName("head")
        self.island_status.setStyleSheet(f"color:{CYAN}; font-size:18px; padding:20px;")
        left.body.addWidget(self.island_status, 1)

        # State indicator
        self.state_label = QLabel("Ready")
        self.state_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.state_label.setObjectName("head")
        left.body.addWidget(self.state_label)

        # Thinking visualization panel
        self.thinking_panel = HudPanel("Thinking Process")
        self.thinking_text = QPlainTextEdit()
        self.thinking_text.setReadOnly(True)
        self.thinking_text.setMaximumHeight(150)
        self.thinking_text.setPlaceholderText("NEURA's reasoning will appear here...")
        self.thinking_panel.body.addWidget(self.thinking_text)
        left.body.addWidget(self.thinking_panel)

        row = QHBoxLayout()
        row.addWidget(QLabel("Brain"))
        self.mode_box = QComboBox()
        self.mode_box.addItems(list(neura.MODES))
        self.mode_box.setCurrentText(self._current_mode())
        self.mode_box.currentTextChanged.connect(self._change_mode)
        self.mode_box.setToolTip("Fast: quickest answers.\nSmart: balanced (recommended).\n"
                                 "Reason: thinks a little first, better for multi-step tasks.\n"
                                 "Max: strongest model your key can use (slowest, only shown if available).")
        row.addWidget(self.mode_box, 1)
        left.body.addLayout(row)
        self.speak_box = QCheckBox("Speak replies aloud")
        left.body.addWidget(self.speak_box)
        self.light_box = QCheckBox("Light animation (uses less CPU)")
        left.body.addWidget(self.light_box)
        left.setFixedWidth(480)
        lay.addWidget(left)

        right = HudPanel("Conversation")
        self.chat = QTextBrowser()
        right.body.addWidget(self.chat, 1)
        chips = QHBoxLayout()
        for label, prompt in QUICK_ACTIONS:
            chip = QPushButton(label)
            chip.setObjectName("chip")
            chip.clicked.connect(lambda _c=False, text=prompt: self._quick(text))
            chips.addWidget(chip)
        chips.addStretch()
        right.body.addLayout(chips)
        entry = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Ask NEURA anything...  (English, Telugu or Tanglish)")
        self.input.returnPressed.connect(self.send)
        self.send_btn = QPushButton("Send")
        self.send_btn.setObjectName("go")
        self.send_btn.clicked.connect(self.send)
        entry.addWidget(self.input, 1)
        entry.addWidget(self.send_btn)
        right.body.addLayout(entry)
        lay.addWidget(right, 1)
        return page

    def _page_monitor(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)
        load = HudPanel("System load")
        row = QHBoxLayout()
        self.gauges = {"cpu": GaugeWidget("CPU", CYAN), "ram": GaugeWidget("MEMORY", BLUE),
                       "disk": GaugeWidget("DISK", GREEN)}
        for gauge in self.gauges.values():
            row.addWidget(gauge)
        load.body.addLayout(row)
        lay.addWidget(load)
        hist = HudPanel("CPU history (last 60 seconds)")
        self.spark = Sparkline(CYAN)
        hist.body.addWidget(self.spark)
        lay.addWidget(hist)
        details = HudPanel("Details")
        self.mon_text = QLabel()
        details.body.addWidget(self.mon_text)
        lay.addWidget(details)
        lay.addStretch()
        return page

    def _chip(self, text: str, color: str) -> QLabel:
        label = QLabel(text)
        label.setStyleSheet(f"color:{color}; border:1px solid {color}; border-radius:10px; "
                            "padding:3px 10px; font-size:12px; font-weight:bold;")
        return label

    def _page_security(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)
        controls = HudPanel("Security controls")
        self.chips = QHBoxLayout()
        self.chip_privacy = self._chip("", GREEN)
        self.chip_screen = self._chip("", GREEN)
        self.chip_stop = self._chip("", GREEN)
        for chip in (self.chip_privacy, self.chip_screen, self.chip_stop):
            self.chips.addWidget(chip)
        self.chips.addStretch()
        controls.body.addLayout(self.chips)
        self.privacy_box = QCheckBox("Privacy mode: NEURA may not take screenshots (nothing is sent to Google)")
        self.privacy_box.toggled.connect(self._toggle_privacy)
        self.screen_box = QCheckBox("Allow screen, mouse and keyboard control for this session")
        self.screen_box.toggled.connect(self._toggle_screen)
        controls.body.addWidget(self.privacy_box)
        controls.body.addWidget(self.screen_box)
        row = QHBoxLayout()
        stop = QPushButton("EMERGENCY STOP")
        stop.setObjectName("stop")
        stop.clicked.connect(self._emergency_stop)
        resume = QPushButton("Resume")
        resume.setObjectName("go")
        resume.clicked.connect(self._resume)
        row.addWidget(stop)
        row.addWidget(resume)
        controls.body.addLayout(row)
        note = QLabel("Stop blocks all tools and new requests. Moving the mouse to any screen corner "
                      "also stops screen control instantly.")
        note.setObjectName("dim")
        note.setWordWrap(True)
        controls.body.addWidget(note)
        lay.addWidget(controls)
        log = HudPanel("Recent actions (newest first)")
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        log.body.addWidget(self.log_view, 1)
        lay.addWidget(log, 1)
        return page

    def _page_memory(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        panel = HudPanel("Memory")
        self.mem_view = QPlainTextEdit()
        self.mem_view.setReadOnly(True)
        panel.body.addWidget(self.mem_view, 1)
        refresh = QPushButton("Refresh")
        refresh.setObjectName("go")
        refresh.clicked.connect(self._refresh_memory)
        panel.body.addWidget(refresh)
        lay.addWidget(panel)
        return page

    # ---------------------------------------------------------------- behaviour
    def _fade_in(self) -> None:
        effect = QGraphicsOpacityEffect(self.stack)
        self.stack.setGraphicsEffect(effect)
        anim = QPropertyAnimation(effect, b"opacity", self)
        anim.setDuration(220)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.finished.connect(lambda: self.stack.setGraphicsEffect(None))
        anim.start()
        self._anim = anim

    def _goto(self, index: int) -> None:
        changed = index != self.stack.currentIndex()
        self.stack.setCurrentIndex(index)
        if changed:
            self._fade_in()
        for i, btn in enumerate(self.nav):
            btn.setChecked(i == index)
        if index == 2:
            self._refresh_log()
        if index == 3:
            self._refresh_memory()

    def _add(self, who: str, text: str) -> None:
        if who == "You":
            self.chat.append(f"<p style='margin:12px 0 2px 0'><span style='color:{CYAN};font-weight:bold'>"
                             f"YOU ›</span> {html.escape(text)}</p>")
        else:
            self.chat.append(f"<p style='margin:2px 0 4px 0'><span style='color:{GREEN};font-weight:bold'>"
                             f"NEURA ›</span> {md_to_html(text)}</p>")

    def _add_meta(self, text: str) -> None:
        self.chat.append(f"<p style='color:{DIM};font-size:11px;margin:0 0 6px 0'>{html.escape(text)}</p>")

    def _set_busy(self, busy: bool, label: str) -> None:
        self.input.setEnabled(not busy)
        self.send_btn.setEnabled(not busy)
        if self.session is not None:
            self.mode_box.setEnabled(not busy)
        self.state_label.setText(label)

    def _current_mode(self) -> str:
        if self.session is None:
            return "Smart"
        for name, (model, budget) in neura.MODES.items():
            if model == neura.MODELS[self.session["i"]] and budget == self.session.get("budget"):
                return name
        return "Smart"

    def _change_mode(self, mode: str) -> None:
        if self.session is None or self.worker is not None:
            return
        try:
            neura.switch_mode(self.session, mode)
            self._add_meta(f"Brain mode: {mode} ({neura.MODELS[self.session['i']]})")
        except Exception as exc:  # noqa: BLE001
            self._add("NEURA", f"Could not switch mode: {exc}")

    def _quick(self, text: str) -> None:
        self.input.setText(text)
        self.send()

    def send(self) -> None:
        text = self.input.text().strip()
        if not text or self.worker is not None or self.session is None:
            return
        if self.estop:
            self._add("NEURA", "Emergency stop is active. Press Resume in the Security Center first.")
            return
        self.input.clear()
        self._add("You", text)
        neura.state["stopped"] = False
        neura.policy.reset_stop()
        neura.state["tools"] = 0
        neura.state["current"] = ""
        neura.state["retries"] = 0
        self._t0 = time.time()
        self._set_busy(True, "Thinking...")
        self._streaming = True
        self._current_reply = ""
        self._thinking_buffer = []

        # Create a placeholder for the streaming response
        self._streaming_placeholder = True
        self.chat.append(f"<p style='margin:2px 0 4px 0'><span style='color:{GREEN};font-weight:bold'>"
                         f"NEURA ›</span> <span id='streaming_reply'></span></p>")
        self.chat.moveCursor(self.chat.textCursor().MoveOperation.End)

        self.worker = Worker(self.session, text, self.speak_box.isChecked())
        self.worker.reply.connect(self._on_reply)
        self.worker.speaking.connect(self._on_speaking)
        self.worker.done.connect(self._on_done)
        self.worker.chunk.connect(self._on_chunk)
        self.worker.thinking.connect(self._on_thinking)
        self.worker.tool_start.connect(self._on_tool_start)
        self.worker.tool_end.connect(self._on_tool_end)
        self.worker.start()

    def _on_chunk(self, chunk: str) -> None:
        """Handle streaming token chunks."""
        self._current_reply += chunk
        # Update the last message in chat
        self._update_streaming_reply(self._current_reply)

    def _on_thinking(self, thought: str) -> None:
        """Handle thinking process visualization."""
        self._thinking_buffer.append(thought)
        if len(self._thinking_buffer) > 10:
            self._thinking_buffer.pop(0)
        # Show thinking in state label
        self.state_label.setText(f"Thinking: {thought[:60]}...")
        # Update thinking panel
        self.thinking_text.setPlainText("\n".join(self._thinking_buffer))

    def _on_tool_start(self, tool_name: str) -> None:
        """Tool execution started."""
        self.state_label.setText(f"Using tool: {tool_name}")

    def _on_tool_end(self, tool_name: str, result: str) -> None:
        """Tool execution completed."""
        self.state_label.setText(f"Tool {tool_name} completed")

    def _update_streaming_reply(self, text: str) -> None:
        """Update the streaming reply in the chat."""
        # Replace the last message
        cursor = self.chat.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.movePosition(cursor.MoveOperation.StartOfBlock, cursor.MoveMode.KeepAnchor)
        cursor.removeSelectedText()
        cursor.insertHtml(f"<span style='color:{GREEN};font-weight:bold'>NEURA ›</span> {md_to_html(text)}")
        self.chat.setTextCursor(cursor)
        self.chat.ensureCursorVisible()

    def _on_reply(self, reply: str) -> None:
        self._streaming = False
        self._current_reply = reply
        # Final update with full formatted reply
        cursor = self.chat.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.movePosition(cursor.MoveOperation.StartOfBlock, cursor.MoveMode.KeepAnchor)
        cursor.removeSelectedText()
        cursor.insertHtml(f"<span style='color:{GREEN};font-weight:bold'>NEURA ›</span> {md_to_html(reply)}")
        self.chat.setTextCursor(cursor)

        retries = neura.state.get("retries", 0)
        busy = f" · Google was busy {retries}x" if retries else ""
        self._add_meta(f"{time.time() - self._t0:.1f}s · {neura.state.get('tools', 0)} tool step(s) · "
                       f"{neura.MODELS[self.session['i']]}{busy}")

    def _on_speaking(self) -> None:
        self.state_label.setText("Speaking...")

    def _on_done(self) -> None:
        self.worker = None
        self._set_busy(False, "Stopped" if self.estop else "Ready")
        self.input.setFocus()

    # Dynamic Island Integration Callbacks
    def _on_island_log(self, who: str, message: str) -> None:
        """Handle log messages from Dynamic Island."""
        self._add(who, message)

    def _on_island_state(self, state: str) -> None:
        """Handle state changes from Dynamic Island."""
        state_labels = {
            "idle": "Ready (Listening for \"Hey Neura\")",
            "listening": "Listening...",
            "thinking": "Thinking...",
            "speaking": "Speaking...",
            "stopped": "Stopped",
            "error": "Error",
        }
        label = state_labels.get(state, state.capitalize())
        self.state_label.setText(label)
        self.island_status.setText(f"Dynamic Island: {label}")

    def _on_island_error(self, error: str) -> None:
        """Handle errors from Dynamic Island."""
        self._add("System", f"Error: {error}")

    # permission prompts from neura.py arrive on the worker thread
    def _ask_permission(self, text: str) -> bool:
        holder = {"event": threading.Event(), "answer": False}
        self.bridge.ask.emit(text, holder)
        holder["event"].wait()
        return holder["answer"]

    def _show_permission(self, text: str, holder: dict) -> None:
        choice = QMessageBox.question(self, "NEURA needs your permission", text[:1500],
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        holder["answer"] = choice == QMessageBox.StandardButton.Yes
        holder["event"].set()

    def _toggle_privacy(self, on: bool) -> None:
        neura.policy.privacy_mode = on

    def _toggle_screen(self, on: bool) -> None:
        neura.state["gui_ok"] = on

    def _emergency_stop(self) -> None:
        self.estop = True
        neura.state["stopped"] = True
        neura.policy.emergency_stop()
        self.state_label.setText("Stopped")
        if self.island_integration:
            self.island_integration.set_state("stopped")

    def _resume(self) -> None:
        self.estop = False
        neura.state["stopped"] = False
        neura.policy.reset_stop()
        if self.worker is None:
            self.state_label.setText("Ready")
            if self.island_integration:
                self.island_integration.set_state("idle")

    # ---------------------------------------------------------------- refresh
    def _tick_busy(self) -> None:
        if self.worker is None or self.state_label.text().startswith("Speaking"):
            return
        seconds = time.time() - self._t0
        tool = neura.state.get("current", "")
        if tool and getattr(self, "_last_tool", "") != tool:
            self._last_tool = tool
            self.state_label.setText(f"Using tool: {tool}")
        self.state_label.setText(f"Working: {tool} · {seconds:.0f}s" if tool else f"Thinking... {seconds:.0f}s")

    def _tick(self) -> None:
        cpu = psutil.cpu_percent()
        ram = psutil.virtual_memory().percent
        disk = psutil.disk_usage(os.path.abspath(os.sep)).percent
        for key, value in (("cpu", cpu), ("ram", ram), ("disk", disk)):
            self.gauges[key].set_value(value)
        self.spark.push(cpu)
        now, net = time.time(), psutil.net_io_counters()
        dt = max(now - self._net_t, 0.001)
        down = (net.bytes_recv - self._net.bytes_recv) / dt / 1024
        up = (net.bytes_sent - self._net.bytes_sent) / dt / 1024
        self._net, self._net_t = net, now
        battery = psutil.sensors_battery()
        battery_text = (f"{battery.percent:.0f}%" + (" (charging)" if battery.power_plugged else "")
                        if battery else "no battery")
        self.mon_text.setText(f"Battery: {battery_text}\nNetwork: {down:.0f} KB/s down, {up:.0f} KB/s up\n"
                              f"Running processes: {len(psutil.pids())}\n"
                              f"Tool steps in the last request: {neura.state.get('tools', 0)}")
        self.clock.setText(time.strftime("%H:%M:%S"))
        for box, value in ((self.privacy_box, neura.policy.privacy_mode),
                           (self.screen_box, bool(neura.state.get("gui_ok")))):
            if box.isChecked() != value:
                box.blockSignals(True)
                box.setChecked(value)
                box.blockSignals(False)
        for chip, text, bad in ((self.chip_privacy, f"PRIVACY {'ON' if neura.policy.privacy_mode else 'OFF'}",
                                 False),
                                (self.chip_screen, f"SCREEN CONTROL {'ON' if neura.state.get('gui_ok') else 'OFF'}",
                                 bool(neura.state.get("gui_ok"))),
                                (self.chip_stop, "STOP ACTIVE" if self.estop else "NO STOP", self.estop)):
            color = RED if (bad and chip is self.chip_stop) else (ORANGE if bad else GREEN)
            chip.setText(text)
            chip.setStyleSheet(f"color:{color}; border:1px solid {color}; border-radius:10px; "
                               "padding:3px 10px; font-size:12px; font-weight:bold;")
        scope = "whole laptop" if neura.ACCESS == "full" else "your user folder only"
        model = neura.MODELS[self.session["i"]] if self.session else "none"
        self.info.setText(f"Model: {model}\nAccess: {scope}")
        if self.stack.currentIndex() == 2:
            self._refresh_log()

    def _refresh_log(self) -> None:
        try:
            lines = neura.LOG_FILE.read_text(encoding="utf-8", errors="replace").splitlines()[-40:]
        except FileNotFoundError:
            self.log_view.setPlainText("No actions yet.")
            return
        out = []
        for line in reversed(lines):
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            stamp = time.strftime("%H:%M:%S", time.localtime(entry.get("t", 0)))
            out.append(f"{stamp}  {entry.get('tool', '?'):<18} {str(entry.get('result', ''))[:90]}")
        self.log_view.setPlainText("\n".join(out) or "No actions yet.")

    def _refresh_memory(self) -> None:
        prefs = neura.memory.get_prefs()
        tasks = neura.memory.recent_tasks(20)
        text = "Saved preferences\n" + ("\n".join(f"  {k}: {v}" for k, v in prefs.items())
                                        or "  (none)")
        text += "\n\nRecent tasks\n" + ("\n".join(f"  {r}  ->  {o}" for r, o in tasks) or "  (none)")
        self.mem_view.setPlainText(text)

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt name)
        try:
            if self.island_integration:
                self.island_integration.close()
        except Exception:  # noqa: BLE001
            pass
        try:
            neura.voice.stop_speaking()
        except Exception:  # noqa: BLE001
            pass
        event.accept()


def main() -> None:
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    window = MainWindow()
    # Enable translucent background for custom painted HUD
    window.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    window.show()
    if sys.platform == "win32":      # dark title bar on Windows 10/11
        try:
            import ctypes
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                int(window.winId()), 20, ctypes.byref(ctypes.c_int(1)), 4)
        except Exception:  # noqa: BLE001
            pass
    sys.exit(app.exec())


if __name__ == "__main__":
    main()