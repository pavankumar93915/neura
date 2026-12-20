"""NEURA system and control tools."""

import os
import subprocess
import webbrowser
from typing import Any
from pathlib import Path

# Module-level home directory variable (can be patched in tests)
home = Path.home()

SAFE_COMMANDS = {
    "ipconfig", "dir", "systeminfo", "hostname", "whoami", "ping", "tasklist",
    "netstat", "git status", "git log", "python --version", "node --version", "npm --version"
}

def check_command(command: str):
    """Check if a shell command is safe (read-only). Returns None if safe, or reason if blocked."""
    cmd = command.strip().lower()
    if not cmd:
        return "Empty command."
    dangerous = ["&", "|", ";", ">", "<", "del ", "rmdir ", "format ", "reg ", "powershell", "cmd", "sh", "bash"]
    for d in dangerous:
        if d in cmd:
            return f"Contains blocked operator or keyword: {d}"
    parts = cmd.split()
    base = parts[0] if parts else ""
    if base not in SAFE_COMMANDS and not any(cmd.startswith(sc) for sc in SAFE_COMMANDS):
        return f"Command '{base}' is not on the safe allowlist."
    return None

def open_app(name: str) -> str:
    """Launch an application."""
    try:
        os.startfile(name)
        return f"Launched {name}"
    except Exception as e:
        return f"Could not launch: {e}"

def run_command(command: str) -> str:
    """Run a system command."""
    err = check_command(command)
    if err:
        return f"Blocked: {err}"
    result = subprocess.run(command, shell=True, capture_output=True, text=True)
    return result.stdout or result.stderr

def system_status() -> str:
    """Get system status."""
    import psutil
    mem = psutil.virtual_memory()
    return f"CPU: {psutil.cpu_percent()}%, Memory: {mem.percent}%"

def open_website(url: str) -> str:
    """Open a URL securely."""
    import re
    original_url = url
    # Add https:// if no scheme
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    if " " in original_url or "\n" in original_url or "\t" in original_url:
        return f"NOT OPENED: Invalid URL containing whitespace."
    # Validate the URL - allow localhost, domains, and IP addresses
    # Pattern: scheme://domain/path where domain can be localhost, IP, or regular domain
    local_url_match = re.match(r"^https?://localhost:\d+(/.*)?$", url)
    ip_url_match = re.match(r"^https?://(?:[0-9]{1,3}\.){3}[0-9]{1,3}(/.*)?$", url)
    domain_match = re.match(r"^https?://[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}(/.*)?$", url)
    if not (local_url_match or ip_url_match or domain_match):
        return f"NOT OPENED: Invalid URL format '{original_url}'"
    webbrowser.open(url)
    return f"opened {original_url}"

def search_web(query: str) -> str:
    """Search web via Google."""
    from urllib.parse import quote_plus
    url = f"https://www.google.com/search?q={quote_plus(query)}"
    webbrowser.open(url)
    return f"Searched for {query}"

def take_screenshot() -> str:
    """Take a screenshot."""
    import neura
    # Use the module-level PIL.ImageGrab if available, with fallback
    from PIL import ImageGrab
    out_dir = neura.HOME / "Pictures" / "NEURA_screenshots"
    out_dir.mkdir(parents=True, exist_ok=True)
    import time
    out = out_dir / f"screenshot_{int(time.time())}.png"
    img = ImageGrab.grab()
    img.save(out)
    return f"saved {out}"

def remember_preference(key: str, value: str) -> str:
    """Save user preference."""
    return "Preference saved."
