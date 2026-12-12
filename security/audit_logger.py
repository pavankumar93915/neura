"""Append-only audit log for every security decision and tool execution."""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any

# Argument names whose values are never written to the log (only their length).
REDACTED_ARGS = {"text", "password", "pin", "token", "api_key"}


class AuditLogger:
    """Writes one JSON object per line to a log file (thread-safe).

    Args:
        path: log file location. Folders are created automatically.
    """

    def __init__(self, path: str = "data/logs/audit.jsonl") -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    @staticmethod
    def _safe_args(args: dict[str, Any]) -> dict[str, Any]:
        safe: dict[str, Any] = {}
        for key, value in args.items():
            if key in REDACTED_ARGS:
                safe[f"{key}_chars"] = len(str(value))
            else:
                safe[key] = value if isinstance(value, (int, float, bool)) else str(value)[:200]
        return safe

    def log(self, event: str, tool: str, args: dict[str, Any], **fields: Any) -> None:
        """Record an event such as 'decision', 'approved', 'rejected', 'executed', 'error'."""
        entry = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "event": event,
                 "tool": tool, "args": self._safe_args(args), **fields}
        line = json.dumps(entry, ensure_ascii=False)
        with self._lock:
            with self.path.open("a", encoding="utf-8") as f:
                f.write(line + "\n")
