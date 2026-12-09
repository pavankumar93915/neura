"""NEURA control: see the screen, use the mouse and keyboard, switch windows.

Needs (optional):  python -m pip install pyautogui pillow
Safety: move the mouse to any screen corner to stop NEURA instantly (PyAutoGUI fail-safe).
"""
import io
import json
import os
import re
import subprocess
import time

from google.genai import types

BUSY = ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE", "overloaded")
_client = None
_models = []
_dpi_done = False


def configure(client, models):
    """Give this module the Gemini client it uses to understand screenshots."""
    global _client, _models
    _client, _models = client, list(models)


def _pg():
    global _dpi_done
    try:
        import pyautogui
    except ImportError:
        raise RuntimeError("Screen control needs extra libraries. "
                           "Run: python -m pip install pyautogui pillow")
    if not _dpi_done and os.name == "nt":
        try:  # make screenshot pixels match mouse pixels on scaled displays
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass
        _dpi_done = True
    pyautogui.FAILSAFE = True   # mouse to a corner = emergency stop
    pyautogui.PAUSE = 0.3
    return pyautogui


def _ask_vision(img, prompt: str) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    part = types.Part.from_bytes(data=buf.getvalue(), mime_type="image/png")
    last = None
    for model in _models:
        try:
            return (_client.models.generate_content(model=model, contents=[part, prompt]).text or "")
        except Exception as e:
            last = e
            if any(k in str(e) for k in BUSY):
                continue
            raise
    raise RuntimeError(f"Google is busy, could not read the screen: {last}")


def parse_json(text: str) -> dict:
    """Pull the first JSON object out of a model reply (it may be wrapped in code fences)."""
    match = re.search(r"\{.*\}", text, flags=re.S)
    if not match:
        return {}
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}


def box_center(box, width: int, height: int):
    """Convert a Gemini box [ymin, xmin, ymax, xmax] (0-1000) to the centre pixel (x, y)."""
    ymin, xmin, ymax, xmax = box
    return int((xmin + xmax) / 2 / 1000 * width), int((ymin + ymax) / 2 / 1000 * height)


def look_at_screen(question: str = "Describe what is on the screen.") -> str:
    """Take a screenshot and answer a question about it (which app is open, what a dialog
    says, whether a task worked). Use this to check the result after acting.

    Args:
        question: What to find out from the screen.
    """
    img = _pg().screenshot()
    return _ask_vision(img, f"This is a screenshot of the user's screen. {question} Be concise.")


def click_on(description: str, clicks: int = 1) -> str:
    """Find a button, icon, link or text box on the screen by description and click it.
    Afterwards, call look_at_screen to confirm it worked.

    Args:
        description: What to click, for example "the Save button" or "the search box".
        clicks: 1 for a normal click, 2 for a double click.
    """
    pg = _pg()
    img = pg.screenshot()
    prompt = (f'Find this element on the screen: "{description}". Reply with ONLY JSON like '
              '{"box_2d": [ymin, xmin, ymax, xmax], "label": "what it is"} using coordinates '
              'normalised to 0-1000. If it is not visible reply {"box_2d": null}.')
    data = parse_json(_ask_vision(img, prompt))
    box = data.get("box_2d")
    if not box or len(box) != 4:
        return "Could not find that on the screen. Use look_at_screen to see what is visible."
    x, y = box_center(box, *img.size)
    pg.click(x, y, clicks=max(1, min(int(clicks), 2)))
    return f"Clicked '{data.get('label', description)}' at ({x}, {y}). Check the result with look_at_screen."


def type_text(text: str) -> str:
    """Type text into the window that is currently focused.

    Args:
        text: The text to type.
    """
    pg = _pg()
    if text.isascii():
        pg.write(text, interval=0.01)
    else:  # unicode-safe: put it on the clipboard and paste
        subprocess.run(["powershell", "-NoProfile", "-Command", "Set-Clipboard -Value $env:NEURA_TXT"],
                       env={**os.environ, "NEURA_TXT": text}, check=True, creationflags=0x08000000)
        pg.hotkey("ctrl", "v")
    return f"typed {len(text)} characters"


ALIASES = {"windows": "win", "control": "ctrl", "return": "enter", "escape": "esc", "del": "delete"}


def press_keys(keys: str) -> str:
    """Press a key or a shortcut, for example "enter", "ctrl+s", "alt+tab" or "win".

    Args:
        keys: Key names joined with +.
    """
    parts = [ALIASES.get(k.strip().lower(), k.strip().lower()) for k in keys.split("+") if k.strip()]
    if not parts:
        return "No keys given."
    _pg().hotkey(*parts)
    return f"pressed {'+'.join(parts)}"


def scroll(amount: int) -> str:
    """Scroll the window under the mouse. Positive scrolls up, negative scrolls down.

    Args:
        amount: Scroll steps, for example -500 to scroll down.
    """
    _pg().scroll(int(amount))
    return f"scrolled {amount}"


def list_windows() -> str:
    """List the titles of the windows that are open right now."""
    _pg()
    import pygetwindow as gw
    titles = [t for t in gw.getAllTitles() if t.strip()]
    return "\n".join(titles[:60]) or "(no windows found)"


def focus_window(title: str) -> str:
    """Bring an open window to the front so it can be typed into.

    Args:
        title: Part of the window title, for example "Notepad" or "Chrome".
    """
    _pg()
    import pygetwindow as gw
    matches = [w for w in gw.getAllWindows() if title.lower() in w.title.lower() and w.title.strip()]
    if not matches:
        return f"No open window matches '{title}'. Use list_windows to see what is open."
    win = matches[0]
    if getattr(win, "isMinimized", False):
        win.restore()
    win.activate()
    time.sleep(0.5)
    return f"focused '{win.title}'"


def wait(seconds: int) -> str:
    """Wait for a page or app to finish loading (maximum 10 seconds).

    Args:
        seconds: How long to wait.
    """
    time.sleep(max(0, min(int(seconds), 10)))
    return f"waited {seconds} seconds"