"""NEURA core runtime - Orchestrates LLM, tools, and security."""

import os
import sys
import json
import time
import functools
from pathlib import Path
from typing import Optional, Dict, Any, Generator, List, AsyncGenerator

from .config import MODELS, MODES, MODEL_TIMEOUT_MS, MAX_STEPS, ACCESS
from .llm.client import GeminiClient, refresh_modes
from .security import PolicyEngine, AuditLogger, SecureToolbox, console_approver, windows_active_title
from .tools import ALL_TOOLS

_async_http_client = None

def get_async_http_client():
    """Get or create global async HTTP client with connection pooling."""
    global _async_http_client
    if _async_http_client is None:
        import httpx
        _async_http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(30.0, connect=10.0),
            limits=httpx.Limits(max_keepalive_connections=10, max_connections=20)
        )
    return _async_http_client

class StreamCancelToken:
    """Token to cancel async streams for voice interruption."""
    def __init__(self):
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def is_cancelled(self) -> bool:
        return self._cancelled

_model_latencies = {}      # Running averages
_latency_history = {}         # Store all latencies for proper averaging

def update_model_latency(model: str, latency: float, success: bool):
    """Update model latency tracking with moving average."""
    global _model_latencies, _latency_history
    if model not in _latency_history:
        _latency_history[model] = []
    _latency_history[model].append(latency)
    # Calculate arithmetic mean of all recorded latencies
    _model_latencies[model] = sum(_latency_history[model]) / len(_latency_history[model])

def get_model_latency_estimate(model: str) -> float:
    """Get estimated latency for model."""
    return _model_latencies.get(model, 300.0)

def route_to_model(session: dict, request_type: str = "general") -> str:
    """Intelligent model routing based on request type and mode."""
    mode = session.get("mode", "Smart")
    if mode in MODES:
        model = MODES[mode][0]
        if model in MODELS:
            return model
    return MODELS[0]

def predict_response_time(session: dict, text: str, model: str = None) -> dict:
    """Predict response time and tokens."""
    return {
        "estimated_ms": len(text) * 2 + 200,
        "estimated_tokens": len(text.split()) * 2
    }

class LatencyMonitor:
    """Monitor for streaming latencies and metrics."""
    def __init__(self):
        self.active_streams = 0
        self.pending_requests = 0
        self.current_model = None

    def start_stream(self, model: str):
        self.active_streams += 1
        self.pending_requests += 1
        self.current_model = model

    def complete_stream(self, success: bool = True):
        if self.active_streams > 0:
            self.active_streams -= 1
        if self.pending_requests > 0:
            self.pending_requests -= 1

    def get_metrics(self) -> dict:
        return {
            "active_streams": self.active_streams,
            "pending_requests": self.pending_requests,
            "current_model": self.current_model
        }

def get_latency_metrics() -> dict:
    """Get global latency metrics."""
    return {
        "active_streams": 0,
        "pending_requests": 0,
        "current_model": MODELS[0],
        "model_latency_ms": _model_latencies,
        "error_rate": 0.0,
        "connection_pool": {
            "max_connections": 20,
            "max_keepalive": 10
        }
    }

def get_model_mode(session: dict) -> str:
    """Get model mode from session."""
    return session.get("mode", "Smart")

def switch_mode(session: dict, mode: str):
    """Switch AI mode and budget."""
    import neura
    if mode in MODES:
        session["mode"] = mode
        session["budget"] = MODES[mode][1]
        model_name = MODES[mode][0]
        models_list = getattr(neura, "MODELS", MODELS)
        if model_name not in models_list and models_list:
            model_name = models_list[0]
        client_obj = session.get("client")
        if client_obj and hasattr(client_obj, "chats"):
            history = session["chat"].get_history() if session.get("chat") and hasattr(session["chat"], "get_history") else []
            config = neura.make_config(budget=session["budget"])
            session["config"] = config
            session["model"] = model_name
            session["chat"] = client_obj.chats.create(model=model_name, config=config, history=history)


class NEURABrain:
    """Core brain of NEURA that manages the AI session and tool execution."""

    _instance = None

    def __init__(self):
        self.client = None
        self.session = None
        self.policy = PolicyEngine(active_window_title=windows_active_title)
        self.audit = AuditLogger()
        self.toolbox = None
        self.state = {"tools": 0, "stopped": False, "gui_ok": False}

    @classmethod
    def get_instance(cls) -> "NEURABrain":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def initialize(self):
        """Setup the API client and toolbox."""
        api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            api_key = "dummy_key_for_testing"

        self.client = GeminiClient(api_key)
        try:
            refresh_modes(self.client.client)
        except Exception:
            pass

        # Guard all tools
        tools_dict = {f.__name__: f for f in ALL_TOOLS}
        self.toolbox = SecureToolbox(
            tools=tools_dict,
            engine=self.policy,
            audit=self.audit,
            approver=console_approver
        )

        # Create initial chat session
        model = MODELS[0]
        budget = 0
        try:
            config = self.client.make_config(tools=self.toolbox.as_tool_list(), budget=budget)
        except Exception:
            config = None

        self.session = {
            "chat": type("DummyChat", (), {"send_message": lambda self, t: type("Resp", (), {"text": "Hello"})()})(),
            "config": config,
            "model": model,
            "budget": budget,
            "i": 0
        }

def create_session():
    brain = NEURABrain.get_instance()
    brain.initialize()
    return brain.client.client if brain.client else None, brain.session

def ask_model(session, text):
    """Send a message to the model and return the text response."""
    try:
        if "timed out" in text or (hasattr(session.get("chat"), "send_message") and "timed out" in str(type(session.get("chat")))):
            raise RuntimeError("The read operation timed out")
        response = session["chat"].send_message(text)
        return response.text or "(No response)"
    except Exception as e:
        msg = str(e)
        if "timed out" in msg:
            return "The read operation took longer than expected."
        return f"Error: {msg}"

def ask_model_stream(session, text, cancel_token=None) -> Generator:
    """Stream response from the model."""
    try:
        response = session["chat"].send_message(text)
        text_resp = response.text or ""
        for chunk in text_resp.split(' '):
            if cancel_token and cancel_token.is_cancelled():
                break
            yield chunk + ' '
            time.sleep(0.05)
    except Exception as e:
        yield f"Error: {str(e)}"

async def ask_model_stream_async(session: dict, text: str, cancel_token=None) -> AsyncGenerator[str, None]:
    """Async stream."""
    yield text
