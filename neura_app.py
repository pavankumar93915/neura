"""NEURA v5 desktop app: a JARVIS-style window around the NEURA assistant brain.

Run:   python neura_app.py
Needs: python -m pip install PySide6 psutil
       (plus everything neura.py needs, and GEMINI_API_KEY set)

Pages: Assistant (animated core + chat), System Monitor, Security Center, Memory.
Every control on every page does something real.
"""
import html
import json
import math
import os
import sys
import threading
import time
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)   # NEURA keeps its log and memory next to the code

import psutil
from PySide6.QtCore import QObject, QPointF, QTimer, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import (QApplication, QCheckBox, QHBoxLayout, QLabel, QLineEdit,
                               QMainWindow, QMessageBox, QPlainTextEdit, QProgressBar,
                               QPushButton, QStackedWidget, QTextBrowser, QVBoxLayout, QWidget)
from rich.console import Console

import neura

CYAN, ORANGE, RED, GREEN = "#19e6ff", "#ff9a3c", "#ff4d5e", "#3dff9a"
STYLE = f"""
QWidget {{ background: #05080f; color: #cfefff; font-family: 'Segoe UI'; font-size: 13px; }}
QPushButton {{ background: #0b1626; border: 1px solid #12334a; border-radius: 6px; padding: 9px 14px; text-align: left; }}
QPushButton:hover {{ border-color: {CYAN}; }}
QPushButton:checked {{ background: #0d2a3f; border-color: {CYAN}; color: {CYAN}; }}
QPushButton#stop {{ background: #3a0d14; border-color: {RED}; color: #ffd0d5; font-weight: bold; text-align: center; }}
QPushButton#go {{ text-align: center; }}
QLineEdit, QTextBrowser, QPlainTextEdit {{ background: #08111d; border: 1px solid #12334a; border-radius: 6px; padding: 6px; }}
QLineEdit:focus {{ border-color: {CYAN}; }}
QProgressBar {{ border: 1px solid #12334a; border-radius: 5px; text-align: center; background: #08111d; min-height: 18px; }}
QProgressBar::chunk {{ background: {CYAN}; border-radius: 4px; }}
QLabel#title {{ color: {CYAN}; font-size: 22px; font-weight: bold; letter-spacing: 5px; }}
QLabel#dim {{ color: #6f93a8; }}
QLabel#head {{ color: {CYAN}; font-size: 15px; font-weight: bold; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid #2a6a8a; border-radius: 3px; background: #08111d; }}
QCheckBox::indicator:checked {{ background: {CYAN}; border-color: {CYAN}; }}
"""


class CoreWidget(QWidget):
    """The animated NEURA core: rotating rings, circular waveform and a pulsing centre.

    States: idle (calm cyan), thinking (fast, orange), speaking (waveform active), stopped (red).
    """

    SPEED = {"idle": 0.6, "thinking": 3.2, "speaking": 1.6, "stopped": 0.0}

    def __init__(self) -> None:
        super().__init__()
        self.state = "idle"
        self.angle = 0.0
        self.t = 0.0
        self.setMinimumSize(280, 280)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)

    def set_state(self, state: str) -> None:
        self.state = state

    def _tick(self) -> None:
        self.angle = (self.angle + self.SPEED.get(self.state, 0.6)) % 360
        self.t += 0.033
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802 (Qt name)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = QPointF(self.width() / 2, self.height() / 2)
        r = min(self.width(), self.height()) / 2 - 6
        accent = QColor({"thinking": ORANGE, "stopped": RED}.get(self.state, CYAN))

        glow = QRadialGradient(c, r)
        glow.setColorAt(0.0, QColor(accent.red(), accent.green(), accent.blue(), 80))
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(glow))
        p.drawEllipse(c, r, r)

        p.setBrush(Qt.BrushStyle.NoBrush)
        for frac, dash, spin, width in ((0.96, [2.0, 7.0], 1.0, 1.2),
                                        (0.80, [12.0, 7.0], -1.4, 2.0),
                                        (0.64, [1.0, 3.0], 2.0, 1.0)):
            pen = QPen(accent)
            pen.setWidthF(width)
            pen.setDashPattern(dash)
            p.setPen(pen)
            p.save()
            p.translate(c)
            p.rotate(self.angle * spin)
            p.drawEllipse(QPointF(0, 0), r * frac, r * frac)
            p.restore()

        active = self.state in ("thinking", "speaking")
        pen = QPen(accent)
        pen.setWidthF(2.0)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        for k in range(72):
            a = 2 * math.pi * k / 72
            wave = abs(math.sin(self.t * 5 + k * 0.45) * math.cos(self.t * 2.3 + k * 0.17))
            amp = 0.03 + (0.12 if active else 0.025) * wave
            r1, r2 = r * 0.46, r * (0.46 + amp)
            p.drawLine(QPointF(c.x() + r1 * math.cos(a), c.y() + r1 * math.sin(a)),
                       QPointF(c.x() + r2 * math.cos(a), c.y() + r2 * math.sin(a)))

        cr = r * 0.30 * (1.0 + 0.05 * math.sin(self.t * 3))
        core = QRadialGradient(c, cr)
        core.setColorAt(0.0, QColor(255, 255, 255, 235))
        core.setColorAt(0.35, accent)
        core.setColorAt(1.0, QColor(accent.red(), accent.green(), accent.blue(), 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(core))
        p.drawEllipse(c, cr, cr)
        p.setPen(QColor("#02121c"))
        p.setFont(QFont("Segoe UI", max(8, int(r * 0.07)), QFont.Weight.Bold))
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "NEURA")


class Bridge(QObject):
    """Lets the worker thread ask the window to show a permission dialog."""
    ask = Signal(str, object)


class Worker(QObject):
    """Runs one request on a background thread so the window never freezes."""
    reply = Signal(str)
    speaking = Signal()
    done = Signal()

    def __init__(self, session: dict, text: str, speak: bool) -> None:
        super().__init__()
        self.session, self.text, self.speak = session, text, speak

    def start(self) -> None:
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        try:
            reply = neura.ask_model(self.session, self.text)
            neura.memory.log_task(self.text, reply)
        except Exception as exc:  # noqa: BLE001
            reply = f"Something went wrong: {exc}"
        self.reply.emit(reply)
        if self.speak:
            self.speaking.emit()
            try:
                neura.voice.speak(reply)
            except Exception:  # noqa: BLE001
                pass
        self.done.emit()


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("NEURA AI")
        self.resize(1180, 740)
        self.estop = False
        self.worker: Worker | None = None
        self._net = psutil.net_io_counters()
        self._net_t = time.time()

        self.bridge = Bridge()
        self.bridge.ask.connect(self._show_permission)
        neura.console = Console(quiet=True)          # terminal output is not needed here
        neura.ask_permission = self._ask_permission  # permission prompts become dialogs

        self.session, self.session_error = None, ""
        try:
            _client, self.session = neura.create_session()
        except Exception as exc:  # noqa: BLE001
            self.session_error = str(exc)

        root = QWidget()
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)

        side = QVBoxLayout()
        title = QLabel("NEURA AI")
        title.setObjectName("title")
        side.addWidget(title)
        tag = QLabel("Your Intelligent Companion\nfor a Smarter Tomorrow")
        tag.setObjectName("dim")
        side.addWidget(tag)
        side.addSpacing(18)

        self.stack = QStackedWidget()
        self.nav: list[QPushButton] = []
        pages = [("Assistant", self._page_assistant()), ("System Monitor", self._page_monitor()),
                 ("Security Center", self._page_security()), ("Memory", self._page_memory())]
        for i, (name, page) in enumerate(pages):
            btn = QPushButton(name)
            btn.setCheckable(True)
            btn.clicked.connect(lambda _checked=False, idx=i: self._goto(idx))
            side.addWidget(btn)
            self.nav.append(btn)
            self.stack.addWidget(page)
        side.addStretch()
        self.info = QLabel()
        self.info.setObjectName("dim")
        self.info.setWordWrap(True)
        side.addWidget(self.info)
        side_box = QWidget()
        side_box.setLayout(side)
        side_box.setFixedWidth(210)
        outer.addWidget(side_box)
        outer.addWidget(self.stack, 1)

        self._goto(0)
        timer = QTimer(self)
        timer.timeout.connect(self._tick)
        timer.start(1000)
        self._tick()
        if self.session is None:
            self._add("NEURA", self.session_error)
            self._set_busy(True, "Not connected")
        else:
            self._add("NEURA", "Hello. I'm ready. Ask me to find files, open apps, or write a report.")

    # ---------------------------------------------------------------- pages
    def _page_assistant(self) -> QWidget:
        page = QWidget()
        lay = QHBoxLayout(page)
        left = QVBoxLayout()
        self.core = CoreWidget()
        left.addWidget(self.core, 1)
        self.state_label = QLabel("Ready")
        self.state_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.state_label.setObjectName("head")
        left.addWidget(self.state_label)
        self.speak_box = QCheckBox("Speak replies aloud")
        left.addWidget(self.speak_box)
        left_box = QWidget()
        left_box.setLayout(left)
        left_box.setFixedWidth(330)
        lay.addWidget(left_box)

        right = QVBoxLayout()
        self.chat = QTextBrowser()
        right.addWidget(self.chat, 1)
        row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Ask NEURA...")
        self.input.returnPressed.connect(self.send)
        self.send_btn = QPushButton("Send")
        self.send_btn.setObjectName("go")
        self.send_btn.clicked.connect(self.send)
        row.addWidget(self.input, 1)
        row.addWidget(self.send_btn)
        right.addLayout(row)
        lay.addLayout(right, 1)
        return page

    def _page_monitor(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        head = QLabel("System Monitor")
        head.setObjectName("head")
        lay.addWidget(head)
        self.bars = {}
        for key, label in (("cpu", "CPU"), ("ram", "Memory"), ("disk", "Disk")):
            lay.addWidget(QLabel(label))
            bar = QProgressBar()
            bar.setRange(0, 100)
            lay.addWidget(bar)
            self.bars[key] = bar
        self.mon_text = QLabel()
        lay.addWidget(self.mon_text)
        lay.addStretch()
        return page

    def _page_security(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        head = QLabel("Security Center")
        head.setObjectName("head")
        lay.addWidget(head)
        self.privacy_box = QCheckBox("Privacy mode: NEURA may not take screenshots (nothing is sent to Google)")
        self.privacy_box.toggled.connect(self._toggle_privacy)
        self.screen_box = QCheckBox("Allow screen, mouse and keyboard control for this session")
        self.screen_box.toggled.connect(self._toggle_screen)
        lay.addWidget(self.privacy_box)
        lay.addWidget(self.screen_box)
        row = QHBoxLayout()
        stop = QPushButton("EMERGENCY STOP")
        stop.setObjectName("stop")
        stop.clicked.connect(self._emergency_stop)
        resume = QPushButton("Resume")
        resume.setObjectName("go")
        resume.clicked.connect(self._resume)
        row.addWidget(stop)
        row.addWidget(resume)
        lay.addLayout(row)
        note = QLabel("Stop blocks all tools and new requests. Moving the mouse to any screen corner "
                      "also stops screen control instantly.")
        note.setObjectName("dim")
        note.setWordWrap(True)
        lay.addWidget(note)
        lay.addWidget(QLabel("Recent actions (newest first)"))
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        lay.addWidget(self.log_view, 1)
        return page

    def _page_memory(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        head = QLabel("Memory")
        head.setObjectName("head")
        lay.addWidget(head)
        self.mem_view = QPlainTextEdit()
        self.mem_view.setReadOnly(True)
        lay.addWidget(self.mem_view, 1)
        refresh = QPushButton("Refresh")
        refresh.setObjectName("go")
        refresh.clicked.connect(self._refresh_memory)
        lay.addWidget(refresh)
        return page

    # ---------------------------------------------------------------- behaviour
    def _goto(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self.nav):
            btn.setChecked(i == index)
        if index == 2:
            self._refresh_log()
        if index == 3:
            self._refresh_memory()

    def _add(self, who: str, text: str) -> None:
        color = CYAN if who == "You" else GREEN
        body = html.escape(text).replace("\n", "<br>")
        self.chat.append(f"<p><b style='color:{color}'>{who}</b><br>{body}</p>")

    def _set_busy(self, busy: bool, label: str) -> None:
        self.input.setEnabled(not busy)
        self.send_btn.setEnabled(not busy)
        self.state_label.setText(label)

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
        self.core.set_state("thinking")
        self._set_busy(True, "Thinking...")
        self.worker = Worker(self.session, text, self.speak_box.isChecked())
        self.worker.reply.connect(self._on_reply)
        self.worker.speaking.connect(self._on_speaking)
        self.worker.done.connect(self._on_done)
        self.worker.start()

    def _on_reply(self, reply: str) -> None:
        self._add("NEURA", reply)

    def _on_speaking(self) -> None:
        self.core.set_state("speaking")
        self.state_label.setText("Speaking...")

    def _on_done(self) -> None:
        self.worker = None
        self.core.set_state("stopped" if self.estop else "idle")
        self._set_busy(False, "Stopped" if self.estop else "Ready")
        self.input.setFocus()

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
        self.core.set_state("stopped")
        self.state_label.setText("Stopped")

    def _resume(self) -> None:
        self.estop = False
        neura.state["stopped"] = False
        neura.policy.reset_stop()
        if self.worker is None:
            self.core.set_state("idle")
            self.state_label.setText("Ready")

    # ---------------------------------------------------------------- refresh
    def _tick(self) -> None:
        self.bars["cpu"].setValue(int(psutil.cpu_percent()))
        self.bars["ram"].setValue(int(psutil.virtual_memory().percent))
        self.bars["disk"].setValue(int(psutil.disk_usage(os.path.abspath(os.sep)).percent))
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
        for box, value in ((self.privacy_box, neura.policy.privacy_mode),
                           (self.screen_box, bool(neura.state.get("gui_ok")))):
            if box.isChecked() != value:
                box.blockSignals(True)
                box.setChecked(value)
                box.blockSignals(False)
        scope = "whole laptop" if neura.ACCESS == "full" else "your user folder only"
        self.info.setText(f"Model: {neura.MODELS[self.session['i']] if self.session else 'none'}\n"
                          f"Access: {scope}\nPrivacy mode: {'ON' if neura.policy.privacy_mode else 'off'}")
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
            neura.voice.stop_speaking()
        except Exception:  # noqa: BLE001
            pass
        event.accept()


def main() -> None:
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
