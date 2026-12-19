"""Tests for NEURA's tools in neura.py. Run: python -m pytest tests -v"""
import types

import pytest

import neura

W = types.SimpleNamespace


def test_only_safe_read_only_commands_pass():
    assert neura.check_command("ipconfig /all") is None
    for bad in ("del C:\\x", "dir & del x", "dir | more", "powershell -c x", "", "echo %PATH%", "dir\nformat c:"):
        assert neura.check_command(bad), bad


def test_open_website_accepts_normal_addresses(monkeypatch):
    opened = []
    monkeypatch.setattr(neura.webbrowser, "open", lambda url: opened.append(url) or True)
    assert neura.open_website("youtube.com").startswith("opened")
    assert neura.open_website("http://localhost:3000").startswith("opened")
    assert opened == ["https://youtube.com", "http://localhost:3000"]


@pytest.mark.parametrize("url", ["javascript:alert(1)", "file:///etc/passwd", "ftp://x.com",
                                 "https://a b.com", "https://", "data:text/html,hi"])
def test_open_website_refuses_everything_else(monkeypatch, url):
    monkeypatch.setattr(neura.webbrowser, "open", lambda u: pytest.fail(f"opened {u}"))
    assert neura.open_website(url).startswith("NOT OPENED")


def test_search_web_encodes_the_query(monkeypatch):
    opened = []
    monkeypatch.setattr(neura.webbrowser, "open", lambda url: opened.append(url) or True)
    neura.search_web("cats & dogs")
    assert opened == ["https://www.google.com/search?q=cats+%26+dogs"]


def _response():
    chunk = W(web=W(title="Example News", domain="example.com", uri="https://example.com/a"))
    other = W(web=W(title=None, domain="other.org", uri="https://other.org/b"))
    return W(text="The match ended 2-1.",
             candidates=[W(grounding_metadata=W(grounding_chunks=[chunk, other, chunk]))])


def test_ask_web_returns_answer_with_unique_sources_marked_untrusted(monkeypatch):
    class Models:
        def generate_content(self, model, contents, config):
            assert config.tools[0].google_search is not None
            return _response()
    monkeypatch.setattr(neura, "CLIENT", W(models=Models()))
    out = neura.ask_web("who won the match?")
    assert "untrusted='true'" in out and "The match ended 2-1." in out
    assert out.count("https://example.com/a") == 1 and "other.org" in out


def test_ask_web_tries_the_next_model_when_google_is_busy(monkeypatch):
    seen = []

    class Models:
        def generate_content(self, model, contents, config):
            seen.append(model)
            if len(seen) == 1:
                raise RuntimeError("503 UNAVAILABLE overloaded")
            return _response()
    monkeypatch.setattr(neura, "CLIENT", W(models=Models()))
    assert "The match ended 2-1." in neura.ask_web("anything")
    assert len(seen) == 2


def test_ask_web_reports_errors_instead_of_crashing(monkeypatch):
    class Models:
        def generate_content(self, **kwargs):
            raise RuntimeError("401 API key not valid")
    monkeypatch.setattr(neura, "CLIENT", W(models=Models()))
    assert neura.ask_web("x").startswith("Web lookup failed")
    monkeypatch.setattr(neura, "CLIENT", None)
    assert "not connected" in neura.ask_web("x")


def test_model_only_claims_abilities_it_has(monkeypatch):
    monkeypatch.setattr(neura, "INTERFACE", "app")
    prompt = neura.build_system()
    assert "no microphone input in this window" in prompt and "never say you can hear" in prompt
    monkeypatch.setattr(neura, "INTERFACE", "terminal")
    assert "/voice" in neura.build_system()
    assert "ask_web" in neura.build_system()


def test_take_screenshot_saves_a_png_inside_the_pictures_folder(monkeypatch, tmp_path):
    class Image:
        def save(self, path):
            open(path, "wb").write(b"png")
    monkeypatch.setattr(neura, "HOME", tmp_path)
    monkeypatch.setattr(neura, "ACCESS_ROOTS", [tmp_path])
    # Windows keeps pytest's temp folder inside AppData, which NEURA blocks on purpose
    monkeypatch.setattr(neura, "BLOCKED_DIRS", [])
    # take_screenshot now uses PIL ImageGrab instead of pyautogui
    import PIL.ImageGrab
    monkeypatch.setattr(PIL.ImageGrab, "grab", lambda: Image())
    result = neura.take_screenshot()
    saved = list((tmp_path / "Pictures" / "NEURA_screenshots").glob("screenshot_*.png"))
    assert result.startswith("saved") and len(saved) == 1


def test_slow_google_gives_a_clear_message():
    class Chat:
        def send_message(self, text):
            raise RuntimeError("The read operation timed out")

        def get_history(self):
            return []
    session = {"chat": Chat(), "budget": None, "i": 0, "client": None, "config": None}
    assert "took longer than" in neura.ask_model(session, "hi")


# ------------------------------------------------------------------ brain upgrade tests
@pytest.mark.parametrize("expression,expected", [("1847 * 293", "541171"), ("2**10", "1024"),
                                                  ("sqrt(144) + 2**3", "20"), ("10 / 4", "2.5"),
                                                  ("-(3 + 4) * 2", "-14"), ("round(pi, 2)", "3.14")])
def test_calculator_is_exact(expression, expected):
    assert neura.calculate(expression) == expected


@pytest.mark.parametrize("expression", ["__import__('os').system('dir')", "open('x')", "a + 1",
                                        "9**9**9", "2**100000", "x" * 300, "1 +"])
def test_calculator_refuses_anything_but_maths(expression):
    assert neura.calculate(expression).startswith(("Could not", "That expression"))


def test_calculator_handles_division_by_zero():
    assert "divide by zero" in neura.calculate("1/0")


def test_best_models_prefers_aliases_then_newest_versions():
    aliases = ["gemini-flash-latest", "gemini-flash-lite-latest", "gemini-pro-latest", "gemini-embedding-001"]
    assert neura.best_models(aliases) == {"lite": "gemini-flash-lite-latest", "flash": "gemini-flash-latest",
                                          "pro": "gemini-pro-latest"}
    versioned = ["gemini-2.0-flash", "gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.5-pro", "gemini-1.5-pro"]
    assert neura.best_models(versioned) == {"lite": "gemini-2.5-flash-lite", "flash": "gemini-2.5-flash",
                                            "pro": "gemini-2.5-pro"}
    assert neura.best_models(["gemini-flash-latest"])["pro"] is None


def test_max_mode_appears_only_when_a_pro_model_exists(monkeypatch):
    monkeypatch.setattr(neura, "MODES", {"Fast": ("a", 0), "Smart": ("b", 0), "Reason": ("b", 1024)})
    monkeypatch.setattr(neura, "MODELS", ["b"])
    models = [W(name="models/gemini-flash-latest", supported_actions=["generateContent"]),
              W(name="models/gemini-flash-lite-latest", supported_actions=["generateContent"]),
              W(name="models/gemini-pro-latest", supported_actions=["generateContent"]),
              W(name="models/embedding-001", supported_actions=["embedContent"])]
    neura.refresh_modes(W(models=W(list=lambda: models)))
    assert neura.MODES["Max"] == ("gemini-pro-latest", None) and "gemini-pro-latest" not in neura.MODELS
    monkeypatch.setattr(neura, "MODES", {"Fast": ("a", 0), "Smart": ("b", 0), "Reason": ("b", 1024)})
    neura.refresh_modes(W(models=W(list=lambda: models[:2])))
    assert "Max" not in neura.MODES


def test_thinking_budgets_reach_the_google_settings():
    assert neura.make_config(0).thinking_config.thinking_budget == 0
    assert neura.make_config(1024).thinking_config.thinking_budget == 1024
    assert neura.make_config(None).thinking_config is None


def test_switching_mode_keeps_history_and_sets_the_budget(monkeypatch):
    chats = []

    class Client:
        class chats:                                      # noqa: N801
            @staticmethod
            def create(model, config, history):
                chats.append((model, history))
                return W(get_history=lambda: ["old"])
    monkeypatch.setattr(neura, "MODELS", ["gemini-flash-latest"])
    session = {"client": Client, "chat": W(get_history=lambda: ["old"]), "i": 0, "budget": 0, "config": None}
    neura.switch_mode(session, "Reason")
    assert session["budget"] == 1024 and chats[-1] == ("gemini-flash-latest", ["old"])


def test_remembering_and_indexing_need_the_users_approval():
    assert neura.needs_confirmation("remember_preference", {"key": "tone", "value": "short"})
    assert neura.needs_confirmation("index_folder", {"folder": "C:/x"})
    assert not neura.needs_confirmation("calculate", {"expression": "1+1"})


@pytest.fixture
def docs(tmp_path, monkeypatch):
    monkeypatch.setattr(neura, "HOME", tmp_path)
    monkeypatch.setattr(neura, "ACCESS_ROOTS", [tmp_path])
    monkeypatch.setattr(neura, "BLOCKED_DIRS", [])        # Windows keeps temp folders inside AppData
    monkeypatch.setattr(neura, "INDEX_DB", str(tmp_path / "index.db"))
    (tmp_path / "notes").mkdir()
    (tmp_path / "notes" / "security.txt").write_text(
        "Network security project.\n\nThe firewall review is due on Friday. Use strong passwords.", encoding="utf-8")
    (tmp_path / "notes" / "shopping.md").write_text("Milk, eggs and bread for the weekend.", encoding="utf-8")
    (tmp_path / "notes" / "telugu.txt").write_text("నా ప్రాజెక్ట్ రిపోర్ట్ శుక్రవారం ఇవ్వాలి", encoding="utf-8")
    (tmp_path / "notes" / "photo.png").write_bytes(b"not a document")
    return tmp_path / "notes"


def test_searching_before_indexing_says_so(docs):
    assert "index is empty" in neura.search_my_documents("firewall")


def test_index_then_search_finds_the_right_document(docs):
    assert neura.index_folder(str(docs)).startswith("Indexed 3 document(s)")
    found = neura.search_my_documents("when is the firewall review due?")
    assert "security.txt" in found and "shopping.md" not in found and "untrusted='true'" in found
    assert "telugu.txt" in neura.search_my_documents("ప్రాజెక్ట్")
    assert "No matching passages" in neura.search_my_documents("elephants")


def test_reindexing_skips_unchanged_files_and_picks_up_new_ones(docs):
    neura.index_folder(str(docs))
    assert "3 unchanged" in neura.index_folder(str(docs))
    (docs / "new.txt").write_text("quarterly budget meeting", encoding="utf-8")
    assert neura.index_folder(str(docs)).startswith("Indexed 1 document(s), 3 unchanged")
    assert "new.txt" in neura.search_my_documents("budget")


def test_search_survives_quotes_and_operators_in_the_query(docs):
    neura.index_folder(str(docs))
    assert "security.txt" in neura.search_my_documents('firewall" OR NOT (review')


def test_read_file_pages_through_long_documents(docs):
    long_file = docs / "long.txt"
    long_file.write_text("A" * 4000 + "B" * 100, encoding="utf-8")
    first = neura.read_file(str(long_file))
    assert "start=4000" in first and "B" not in first.split("(characters")[0]
    assert "B" * 100 in neura.read_file(str(long_file), start=4000)


def test_the_prompt_teaches_the_reasoning_routine():
    prompt = neura.build_system()
    for phrase in ("Understand", "Plan", "Act", "Check", "calculate", "ask_web", "search_my_documents"):
        assert phrase in prompt


# ------------------------------------------------------------------ non-English text on Windows
@pytest.fixture
def telugu(tmp_path, monkeypatch):
    monkeypatch.setattr(neura, "HOME", tmp_path)
    monkeypatch.setattr(neura, "ACCESS_ROOTS", [tmp_path])
    monkeypatch.setattr(neura, "BLOCKED_DIRS", [])
    monkeypatch.setattr(neura, "INDEX_DB", str(tmp_path / "i.db"))
    (tmp_path / "t.txt").write_text("నా ప్రాజెక్ట్ రిపోర్ట్ శుక్రవారం ఇవ్వాలి", encoding="utf-8")
    return tmp_path


def test_telugu_text_files_are_searchable(telugu):
    neura.index_folder(str(telugu))
    assert "t.txt" in neura.search_my_documents("ప్రాజెక్ట్")


def test_telugu_text_files_are_read_correctly(telugu):
    assert "ప్రాజెక్ట్" in neura.read_file(str(telugu / "t.txt"))



def test_streaming_cancellation():
    """Test that streaming can be cancelled via StreamCancelToken."""
    # StreamCancelToken is a simple sync class, doesn't need async
    cancel_token = neura.StreamCancelToken()
    assert not cancel_token.is_cancelled()
    cancel_token.cancel()
    assert cancel_token.is_cancelled()


def test_connection_pooling():
    """Verify connection pooling settings."""
    client = neura.get_async_http_client()
    # Access limits from the underlying httpcore pool
    pool = client._transport._pool
    assert pool._max_keepalive_connections == 10
    assert pool._max_connections == 20

    # Test that we get the same client instance (pooling)
    client2 = neura.get_async_http_client()
    assert client is client2


def test_model_routing_logic():
    """Verify intelligent model routing."""
    session = {"budget": 0, "mode": "Smart"}
    # Default routing returns a valid model from MODELS
    model = neura.route_to_model(session, "general")
    assert model in neura.MODELS

    # Fast mode routing
    session["mode"] = "Fast"
    fast_model = neura.route_to_model(session, "fast")
    assert fast_model in neura.MODELS


def test_latency_tracking():
    """Verify model latency tracking."""
    # Reset latency for testing
    neura._model_latencies = {}
    neura.update_model_latency("gemini-flash-latest", 500.0, True)
    latency = neura.get_model_latency_estimate("gemini-flash-latest")
    assert latency == 500.0
    
    # Test moving average
    for _ in range(5):
        neura.update_model_latency("gemini-flash-latest", 300.0, True)

    # Should be (500 + 5*300) / 6 = 2000 / 6 = 333.33
    latency = neura.get_model_latency_estimate("gemini-flash-latest")
    assert 330 < latency < 340


def test_predict_response_time():
    """Verify response time prediction."""
    session = {"i": 0}
    prediction = neura.predict_response_time(session, "hello")
    assert "estimated_ms" in prediction
    assert "estimated_tokens" in prediction
    assert prediction["estimated_ms"] > 0


def test_latency_monitor_basic():
    """Test LatencyMonitor basic functionality."""
    monitor = neura.LatencyMonitor()

    # Initial state
    metrics = monitor.get_metrics()
    assert metrics["active_streams"] == 0
    assert metrics["pending_requests"] == 0

    # Start a stream
    monitor.start_stream("gemini-flash-latest")
    metrics = monitor.get_metrics()
    assert metrics["active_streams"] == 1
    assert metrics["pending_requests"] == 1
    assert metrics["current_model"] == "gemini-flash-latest"


def test_latency_monitor_completion():
    """Test LatencyMonitor completion tracking."""
    monitor = neura.LatencyMonitor()
    monitor.start_stream("gemini-flash-latest")

    # Complete stream
    monitor.complete_stream(success=True)
    metrics = monitor.get_metrics()
    assert metrics["active_streams"] == 0
    assert metrics["pending_requests"] == 0


def test_get_latency_metrics():
    """Test the global get_latency_metrics function."""
    metrics = neura.get_latency_metrics()
    assert "active_streams" in metrics
    assert "pending_requests" in metrics
    assert "current_model" in metrics
    assert "model_latency_ms" in metrics
    assert "error_rate" in metrics
    assert "connection_pool" in metrics
    assert metrics["connection_pool"]["max_connections"] == 20
    assert metrics["connection_pool"]["max_keepalive"] == 10


def test_get_model_mode():
    """Test getting model mode from session."""
    session = {"mode": "Fast"}
    assert neura.get_model_mode(session) == "Fast"

    session = {"mode": "Reason"}
    assert neura.get_model_mode(session) == "Reason"

    # Default mode
    session = {}
    assert neura.get_model_mode(session) == "Smart"
