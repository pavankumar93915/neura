"""NEURA file tools."""

import os
import shutil
from pathlib import Path
from typing import List, Dict, Any, Optional

HOME = Path.home()

def safe_path(p: str) -> Path:
    """Validate and return a Path object."""
    path = Path(p).resolve()
    # Basic safety check: ensure it's not a restricted system path
    restricted = ["C:\\Windows", "C:\\Program Files", "C:\\Program Files (x86)"]
    for r in restricted:
        if str(path).startswith(r):
            raise PermissionError(f"Access to {path} is restricted.")
    return path

def list_drives() -> str:
    """List available disk drives."""
    import psutil
    drives = [d.device for d in psutil.disk_partitions()]
    return ", ".join(drives)

def list_dir(path: str = ".") -> str:
    """List contents of a directory."""
    try:
        p = safe_path(path)
        items = os.listdir(p)
        return "\n".join(items) if items else "Directory is empty."
    except Exception as e:
        return f"Error: {e}"

def search_files(pattern: str, folder: str = ".") -> str:
    """Search for files matching a pattern."""
    p = safe_path(folder)
    matches = list(p.rglob(pattern))
    return "\n".join(str(m) for m in matches[:20]) if matches else "No matches found."

def file_info(path: str) -> str:
    """Get metadata about a file."""
    p = safe_path(path)
    stat = p.stat()
    return f"Size: {stat.st_size} bytes, Modified: {stat.st_mtime}"

def read_file(path: str, start: int = 0, end: int = None) -> str:
    """Read contents of a text file with optional pagination."""
    p = safe_path(path)
    content = p.read_text(encoding="utf-8", errors="replace")
    start = max(0, int(start))
    total_len = len(content)
    if end is not None:
        part = content[start:end]
    else:
        part = content[start:start + 4000]

    note = ""
    if start + 4000 < total_len and end is None:
        note = f"\n(characters {start}-{start + len(part)} of {total_len}; call read_file again with start={start + 4000} to continue)"
    return f"{part}{note}"

def write_file(path: str, content: str) -> str:
    """Write content to a file."""
    p = safe_path(path)
    p.write_text(content, encoding="utf-8")
    return f"Written to {path}"

def make_dir(path: str) -> str:
    """Create a new directory."""
    p = safe_path(path)
    p.mkdir(parents=True, exist_ok=True)
    return f"Created directory {path}"

def move_file(source: str, destination: str) -> str:
    """Move or rename a file."""
    src, dst = safe_path(source), safe_path(destination)
    shutil.move(str(src), str(dst))
    return f"Moved {source} to {destination}"

def copy_file(source: str, destination: str) -> str:
    """Copy a file."""
    src, dst = safe_path(source), safe_path(destination)
    shutil.copy2(str(src), str(dst))
    return f"Copied {source} to {destination}"

def delete_file(path: str) -> str:
    """Delete a file."""
    p = safe_path(path)
    if p.is_dir():
        shutil.rmtree(p)
    else:
        p.unlink()
    return f"Deleted {path}"

def open_path(path: str) -> str:
    """Open a file or folder using system default."""
    p = safe_path(path)
    os.startfile(str(p))
    return f"Opened {path}"
