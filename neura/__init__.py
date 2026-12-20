"""NEURA - Personal AI Terminal Assistant.

A terminal-based AI assistant with 32+ system tools, security engine, and streaming capabilities.
"""

__version__ = "5.0.0"
__author__ = "NEURA Team"

import os
import webbrowser
from pathlib import Path
from google.genai import types

HOME = Path.home()
ACCESS_ROOTS = [HOME]
BLOCKED_DIRS = []
INDEX_DB = "neura_index.db"
INTERFACE = "terminal"
CLIENT = None
_model_latencies = {}

from .config import MODELS, MODES, MODEL_TIMEOUT_MS, MAX_STEPS, ACCESS
from .llm.client import best_models, refresh_modes
from .llm.prompts import build_system

def make_config(budget: int = 0, tools: list = None):
    """Build the Gemini generation config."""
    kwargs = dict(
        system_instruction=build_system(),
        tools=tools or [],
        automatic_function_calling=types.AutomaticFunctionCallingConfig(maximum_remote_calls=MAX_STEPS),
        http_options=types.HttpOptions(timeout=MODEL_TIMEOUT_MS),
    )
    if budget is not None:
        kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=int(budget))
    return types.GenerateContentConfig(**kwargs)

from .runtime import (
    NEURABrain, create_session, ask_model, ask_model_stream,
    ask_model_stream_async, StreamCancelToken, get_async_http_client,
    route_to_model, update_model_latency, get_model_latency_estimate,
    predict_response_time, LatencyMonitor, get_latency_metrics,
    get_model_mode, switch_mode
)
from .tools.system_tools import check_command, open_website, search_web, take_screenshot, open_app, run_command, system_status, remember_preference, SAFE_COMMANDS
from .tools.web_tools import ask_web, calculate, index_folder, search_my_documents
from .tools.file_tools import read_file, list_drives, list_dir, search_files, file_info, write_file, make_dir, move_file, copy_file, delete_file, open_path
from .tools.screen_tools import list_windows, focus_window, look_at_screen, click_on, type_text, press_keys, scroll, wait
from .tools.report_tools import collect_sources, save_report
from .security.policy_engine import needs_confirmation

__all__ = [
    "NEURABrain", "create_session", "ask_model", "ask_model_stream",
    "MODELS", "MODES", "MODEL_TIMEOUT_MS", "MAX_STEPS", "ACCESS",
    "HOME", "ACCESS_ROOTS", "BLOCKED_DIRS", "INDEX_DB", "INTERFACE", "CLIENT",
    "check_command", "open_website", "search_web", "take_screenshot",
    "ask_web", "calculate", "index_folder", "search_my_documents",
    "read_file", "make_config", "refresh_modes", "best_models",
    "switch_mode", "needs_confirmation", "StreamCancelToken", "get_async_http_client",
    "route_to_model", "update_model_latency", "get_model_latency_estimate",
    "predict_response_time", "LatencyMonitor", "get_latency_metrics", "get_model_mode"
]
