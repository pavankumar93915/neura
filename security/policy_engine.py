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
}

# Tools that send a screenshot to a cloud model (blocked in privacy mode).
VISION_TOOLS = {"look_at_screen", "click_on"}

MAX_TYPED_CHARS = 2000

_ALIASES = {"windows": "win", "control": "ctrl", "return": "enter",
            "escape": "esc", "del": "delete"}


def _key_set(keys: str) -> frozenset:
    """Turn 'Ctrl+Alt+Del' into a normalised set so key order does not matter."""
    return frozenset(_ALIASES.get(k.strip().lower(), k.strip().lower())
                     for k in str(keys).split("+") if k.strip())


# Shortcuts that open system tools: never allowed.
BLOCKED_KEYS = {_key_set(k) for k in
                ("win+r", "win+x", "ctrl+shift+esc", "ctrl+alt+delete")}
# Shortcuts that can destroy work or open the gateway to launching anything.
HIGH_RISK_KEYS = {_key_set(k) for k in
                  ("alt+f4", "delete", "shift+delete", "ctrl+shift+delete", "win")}

SENSITIVE_CLICK = re.compile(
    r"\b(delete|remove|erase|format|uninstall|install|send|submit|pay|purchase|"
    r"buy|checkout|transfer|confirm|allow|grant|sign out|log out)\b", re.I)

TERMINAL_TITLE = re.compile(
    r"powershell|command prompt|cmd\.exe|terminal|^run$|task manager|"
    r"registry editor|bash|wsl", re.I)


def _as_int(value: Any) -> Optional[int]:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def windows_active_title() -> str:
    """Title of the focused window (empty string if it cannot be read)."""
    try:
        import pygetwindow as gw
        return gw.getActiveWindowTitle() or ""
    except Exception:
        return ""


class PolicyEngine:
    """Rule-based gatekeeper for tool calls.

    Args:
        max_actions_per_minute: operation limit; extra calls are denied.
        confirm_medium: if True, MEDIUM-risk actions also ask for approval.
        active_window_title: function returning the focused window title.
        clock: time source (replaceable in tests).
    """

    def __init__(self, max_actions_per_minute: int = 40, confirm_medium: bool = False,
                 active_window_title: Optional[Callable[[], str]] = None,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.max_actions_per_minute = max_actions_per_minute
        self.confirm_medium = confirm_medium
        self.privacy_mode = False
        self._title = active_window_title
        self._clock = clock
        self._stopped = False
        self._recent: deque[float] = deque()

    # ---- emergency stop -------------------------------------------------
    def emergency_stop(self) -> None:
        self._stopped = True

    def reset_stop(self) -> None:
        self._stopped = False

    @property
    def stopped(self) -> bool:
        return self._stopped

    # ---- main entry point ----------------------------------------------
    def check(self, tool: str, args: dict[str, Any]) -> Decision:
        if self._stopped:
            return Decision(Verdict.DENY, Risk.HIGH, "Emergency stop is active.")
        if tool not in TOOL_RISK:
            return Decision(Verdict.DENY, Risk.HIGH, f"Tool '{tool}' is not on the allowlist.")
        if self.privacy_mode and tool in VISION_TOOLS:
            return Decision(Verdict.DENY, Risk.LOW,
                            "Privacy mode is on: screenshots are not sent to the AI.")
        if not self._within_rate_limit():
            return Decision(Verdict.DENY, Risk.MEDIUM, "Too many actions per minute.")

        rule = getattr(self, f"_rule_{tool}", None)
        decision = rule(args) if rule else None
        if decision is None:
            decision = Decision(Verdict.ALLOW, TOOL_RISK[tool], "Allowed by policy.")
        if (decision.verdict == Verdict.ALLOW and decision.risk == Risk.MEDIUM
                and self.confirm_medium):
            decision = Decision(Verdict.CONFIRM, Risk.MEDIUM,
                                "Medium-risk action needs confirmation.")
        return decision

    # ---- helpers --------------------------------------------------------
    def _within_rate_limit(self) -> bool:
        now = self._clock()
        while self._recent and now - self._recent[0] > 60:
            self._recent.popleft()
        if len(self._recent) >= self.max_actions_per_minute:
            return False
        self._recent.append(now)
        return True

    def _active_title(self) -> str:
        if self._title is None:
            return ""
        try:
            return self._title() or ""
        except Exception:
            return ""

    # ---- per-tool rules (return None to use the default decision) -------
    def _rule_press_keys(self, args: dict[str, Any]) -> Optional[Decision]:
        keys = _key_set(args.get("keys", ""))
        if keys in BLOCKED_KEYS:
            return Decision(Verdict.DENY, Risk.HIGH,
                            "This shortcut opens system tools and is blocked.")
        if keys in HIGH_RISK_KEYS:
            return Decision(Verdict.CONFIRM, Risk.HIGH,
                            "This shortcut can close or delete things or open the Start menu.")
        return None

    def _rule_type_text(self, args: dict[str, Any]) -> Optional[Decision]:
        text = str(args.get("text", ""))
        if len(text) > MAX_TYPED_CHARS:
            return Decision(Verdict.DENY, Risk.MEDIUM,
                            f"Text longer than {MAX_TYPED_CHARS} characters is blocked.")
        title = self._active_title()
        if TERMINAL_TITLE.search(title):
            return Decision(Verdict.CONFIRM, Risk.HIGH,
                            f"Typing into a terminal or system window ('{title}').")
        return None

    def _rule_click_on(self, args: dict[str, Any]) -> Optional[Decision]:
        if _as_int(args.get("clicks", 1)) is None:
            return Decision(Verdict.DENY, Risk.MEDIUM, "Invalid click count.")
        description = str(args.get("description", ""))
        if SENSITIVE_CLICK.search(description):
            return Decision(Verdict.CONFIRM, Risk.HIGH,
                            f"Clicking '{description}' may change or delete something.")
        return None

    def _rule_scroll(self, args: dict[str, Any]) -> Optional[Decision]:
        if _as_int(args.get("amount")) is None:
            return Decision(Verdict.DENY, Risk.LOW, "Invalid scroll amount.")
        return None

    def _rule_wait(self, args: dict[str, Any]) -> Optional[Decision]:
        if _as_int(args.get("seconds")) is None:
            return Decision(Verdict.DENY, Risk.LOW, "Invalid wait time.")
        return None
