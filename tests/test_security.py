"""Tests for NEURA's security engine. Run: python -m pytest tests -v"""
import json

from security import AuditLogger, PolicyEngine, Risk, SecureToolbox, Verdict


def engine(**kw):
    return PolicyEngine(active_window_title=kw.pop("title", lambda: "Notepad"), **kw)


def toolbox(tmp_path, eng=None, approver=None, reauth=None):
    calls = []

    def click_on(description: str, clicks: int = 1) -> str:
        """Click something."""
        calls.append(("click_on", description))
        return f"clicked {description}"

    def type_text(text: str) -> str:
        """Type text."""
        calls.append(("type_text", text))
        return "typed"

    def look_at_screen(question: str = "Describe") -> str:
        """Look."""
        return "a desktop"

    tools = {"click_on": click_on, "type_text": type_text, "look_at_screen": look_at_screen}
    audit = AuditLogger(str(tmp_path / "audit.jsonl"))
    return SecureToolbox(tools, eng or engine(), audit, approver, reauth), calls, audit


def test_unknown_tool_is_denied():
    assert engine().check("run_shell", {"cmd": "dir"}).verdict == Verdict.DENY


def test_run_dialog_shortcut_is_blocked():
    assert engine().check("press_keys", {"keys": "Windows+R"}).verdict == Verdict.DENY
    assert engine().check("press_keys", {"keys": "ctrl+alt+del"}).verdict == Verdict.DENY


def test_key_order_does_not_matter():
    assert engine().check("press_keys", {"keys": "r+win"}).verdict == Verdict.DENY


def test_normal_shortcut_is_allowed():
    d = engine().check("press_keys", {"keys": "ctrl+s"})
    assert d.verdict == Verdict.ALLOW and d.risk == Risk.LOW


def test_dangerous_shortcut_needs_confirmation():
    assert engine().check("press_keys", {"keys": "alt+f4"}).verdict == Verdict.CONFIRM
    assert engine().check("press_keys", {"keys": "win"}).verdict == Verdict.CONFIRM


def test_sensitive_click_is_high_risk():
    d = engine().check("click_on", {"description": "the Delete button"})
    assert d.verdict == Verdict.CONFIRM and d.risk == Risk.HIGH


def test_harmless_click_is_allowed():
    assert engine().check("click_on", {"description": "the search box"}).verdict == Verdict.ALLOW


def test_confirm_medium_option():
    d = engine(confirm_medium=True).check("click_on", {"description": "the search box"})
    assert d.verdict == Verdict.CONFIRM


def test_typing_into_terminal_needs_confirmation():
    d = engine(title=lambda: "Windows PowerShell").check("type_text", {"text": "dir"})
    assert d.verdict == Verdict.CONFIRM and d.risk == Risk.HIGH


def test_typing_into_notepad_is_allowed():
    assert engine().check("type_text", {"text": "hello"}).verdict == Verdict.ALLOW


def test_very_long_text_is_denied():
    assert engine().check("type_text", {"text": "a" * 5000}).verdict == Verdict.DENY


def test_invalid_arguments_are_denied():
    assert engine().check("scroll", {"amount": "lots"}).verdict == Verdict.DENY
    assert engine().check("wait", {"seconds": None}).verdict == Verdict.DENY


def test_emergency_stop_blocks_everything_until_reset():
    eng = engine()
    eng.emergency_stop()
    assert eng.check("wait", {"seconds": 1}).verdict == Verdict.DENY
    eng.reset_stop()
    assert eng.check("wait", {"seconds": 1}).verdict == Verdict.ALLOW


def test_rate_limit():
    now = [0.0]
    eng = engine(max_actions_per_minute=3, clock=lambda: now[0])
    results = [eng.check("wait", {"seconds": 1}).verdict for _ in range(4)]
    assert results == [Verdict.ALLOW] * 3 + [Verdict.DENY]
    now[0] = 61.0  # a minute later the window has cleared
    assert eng.check("wait", {"seconds": 1}).verdict == Verdict.ALLOW


def test_privacy_mode_blocks_screenshot_tools():
    eng = engine()
    eng.privacy_mode = True
    assert eng.check("look_at_screen", {}).verdict == Verdict.DENY
    assert eng.check("click_on", {"description": "x"}).verdict == Verdict.DENY
    assert eng.check("wait", {"seconds": 1}).verdict == Verdict.ALLOW


def test_toolbox_runs_allowed_tool(tmp_path):
    box, calls, _ = toolbox(tmp_path)
    assert box.call("click_on", description="the search box") == "clicked the search box"
    assert calls == [("click_on", "the search box")]


def test_toolbox_does_not_run_without_approval(tmp_path):
    box, calls, _ = toolbox(tmp_path, approver=lambda p: False)
    out = box.call("click_on", description="the Delete button")
    assert "did not approve" in out and calls == []


def test_toolbox_blocks_high_risk_with_no_approval_channel(tmp_path):
    box, calls, _ = toolbox(tmp_path)  # no approver configured
    box.call("click_on", description="Send email")
    assert calls == []


def test_toolbox_runs_after_approval(tmp_path):
    box, calls, _ = toolbox(tmp_path, approver=lambda p: True)
    box.call("click_on", description="the Delete button")
    assert calls == [("click_on", "the Delete button")]


def test_failed_extra_authentication_blocks_high_risk(tmp_path):
    box, calls, _ = toolbox(tmp_path, approver=lambda p: True, reauth=lambda: False)
    box.call("click_on", description="the Delete button")
    assert calls == []


def test_screen_text_is_marked_untrusted(tmp_path):
    box, _, _ = toolbox(tmp_path)
    assert "untrusted" in box.call("look_at_screen", question="what is open?")


def test_wrapped_tool_keeps_name_and_defaults(tmp_path):
    box, calls, _ = toolbox(tmp_path)
    guarded = box.wrap("click_on")
    assert guarded.__name__ == "click_on" and "Click" in guarded.__doc__
    guarded("the search box")
    assert calls == [("click_on", "the search box")]


def test_audit_log_hides_typed_text(tmp_path):
    box, _, audit = toolbox(tmp_path)
    box.call("type_text", text="my secret password 123")
    content = audit.path.read_text(encoding="utf-8")
    assert "secret" not in content
    entries = [json.loads(line) for line in content.splitlines()]
    assert any(e["args"].get("text_chars") == 22 for e in entries)


def test_pyautogui_failsafe_triggers_emergency_stop(tmp_path):
    class FailSafeException(Exception):
        pass

    def click_on(description: str, clicks: int = 1) -> str:
        raise FailSafeException("corner")

    eng = engine()
    box = SecureToolbox({"click_on": click_on}, eng, AuditLogger(str(tmp_path / "a.jsonl")))
    assert "Emergency stop" in box.call("click_on", description="x")
    assert eng.stopped
