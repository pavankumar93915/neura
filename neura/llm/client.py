"""NEURA LLM client - Google Gemini API integration."""

import os
import re
import time
import json
import httpx
from typing import Optional, List, Dict, Any, Generator
from google import genai
from google.genai import types

from .prompts import build_system

# Lazy import to avoid circular dependencies and allow patching
def _get_models():
    from .. import MODELS, MODES
    return MODELS, MODES

class GeminiClient:
    """Robust client for Google Gemini API with connection pooling and SSL fallback."""

    def __init__(self, api_key: str):
        self.api_key = api_key
        # Configure client with custom httpx client for robust connection pooling
        http_client = httpx.Client(
            verify=os.environ.get("NEURA_BYPASS_SSL") != "1",
            limits=httpx.Limits(max_keepalive_connections=10, max_connections=20)
        )
        self.client = genai.Client(api_key=api_key, http_options=types.HttpOptions(httpx_client=http_client))

    def make_config(self, tools: list, budget: Optional[int] = 0):
        """Build the Gemini generation config."""
        kwargs = dict(
            system_instruction=build_system(),
            tools=tools,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(maximum_remote_calls=MAX_STEPS),
            http_options=types.HttpOptions(timeout=MODEL_TIMEOUT_MS),
        )
        if budget is not None:
            kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=int(budget))
        return types.GenerateContentConfig(**kwargs)

    def new_chat(self, config: types.GenerateContentConfig, model: str, history: Optional[list] = None):
        """Start a new chat session."""
        return self.client.chats.create(model=model, config=config, history=history)

def refresh_modes(client: genai.Client) -> List[str]:
    """Ask Google which models this key can use and fit the brain modes to them."""
    MODELS, MODES = _get_models()
    names = [m.name.replace("models/", "") for m in client.models.list()
             if "generateContent" in (getattr(m, "supported_actions", None) or [])]
    best = best_models(names)
    if best.get("lite"):
        MODES["Fast"] = (best["lite"], 0)
    if best.get("flash"):
        MODES["Smart"] = (best["flash"], 0)
        MODES["Reason"] = (best["flash"], 1024)
    if best.get("pro"):
        MODES["Max"] = (best["pro"], None)

    for key in ("Fast", "Smart"):
        if MODES[key][0] not in MODELS:
            MODELS.append(MODES[key][0])
    return names

def best_models(names: List[str]) -> Dict[str, str]:
    """From the model names a key can use, pick the best lite, flash and pro model."""
    def newest(pattern):
        hits = [(float(m.group(1)), n) for n in names for m in [re.fullmatch(pattern, n)] if m]
        return max(hits)[1] if hits else None

    found = {}
    for kind, alias, pattern in (("lite", "gemini-flash-lite-latest", r"gemini-(\d+(?:\.\d+)?)-flash-lite"),
                                 ("flash", "gemini-flash-latest", r"gemini-(\d+(?:\.\d+)?)-flash"),
                                 ("pro", "gemini-pro-latest", r"gemini-(\d+(?:\.\d+)?)-pro")):
        found[kind] = alias if alias in names else newest(pattern)
    return found
