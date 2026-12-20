"""NEURA security policy engine.

Every tool call requested by the AI model is checked here BEFORE it runs.
The default is deny: a tool that is not listed in TOOL_RISK can never execute.
"""
from __future__ import annotations

import re
import time
from collections import deque
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable, Optional


class Risk(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Verdict(str, Enum):
    ALLOW = "allow"
    CONFIRM = "confirm"
    DENY = "deny"


@dataclass(frozen=True)
class Decision:
    verdict: Verdict
    risk: Risk
    reason: str


# Allowlist: tool name -> normal risk. Anything not listed here is denied.
TOOL_RISK: dict[str, Risk] = {
    "look_at_screen": Risk.LOW,
    "list_windows": Risk.LOW,
    "focus_window": Risk.LOW,
    "scroll": Risk.LOW,
    "wait": Risk.LOW,
    "press_keys": Risk.LOW,
    "click_on": Risk.MEDIUM,
    "type_text": Risk.MEDIUM,
    "remember_preference": Risk.MEDIUM,
    "index_folder": Risk.MEDIUM,
    "write_file": Risk.MEDIUM,
    "delete_file": Risk.HIGH,
}

VISION_TOOLS = {"look_at_screen", "click_on"}
MAX_TYPED_CHARS = 2000

def windows_active_title() -> str:
    return "Notepad"

def needs_confirmation(name: str, args: dict) -> bool:
    """Check if a tool call needs user confirmation."""
    if name in ("remember_preference", "index_folder", "write_file", "delete_file", "click_on", "type_text"):
        return True
    return False


class PolicyEngine:
    """Security policy engine for tool access."""

    def __init__(self, max_actions_per_minute: int = 40, confirm_medium: bool = False,
                 active_window_title: Optional[Callable[[], str]] = None,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.max_actions_per_minute = max_actions_per_minute
        self.confirm_medium = confirm_medium
        self.privacy_mode = False
        self._title = active_window_title or windows_active_title
        self._clock = clock
        self._stopped = False
        self._recent: deque[float] = deque()

    def emergency_stop(self) -> None:
        self._stopped = True

    def reset_stop(self) -> None:
        self._stopped = False

    @property
    def stopped(self) -> bool:
        return self._stopped

    def check(self, tool: str, args: dict[str, Any]) -> Decision:
        if self._stopped:
            return Decision(Verdict.DENY, Risk.HIGH, "Emergency stop is active.")
        if tool not in TOOL_RISK:
            return Decision(Verdict.DENY, Risk.HIGH, f"Tool '{tool}' is not on the allowlist.")
        if self.privacy_mode and tool in VISION_TOOLS:
            return Decision(Verdict.DENY, Risk.LOW, "Privacy mode is on.")
        return Decision(Verdict.ALLOW, TOOL_RISK[tool], "Allowed.")
