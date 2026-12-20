"""
Models Router - Model management and Syam Skydive integration for NEURA.

Purpose: Exposes endpoints to query and configure AI models.
How it connects: Used by frontend to list available models and select providers.
What breaks if removed: Model selection interface won't work.
"""

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import os

from core.config import settings
from core.logging import logger

router = APIRouter(prefix="/api/v1/models", tags=["Models"])


class ModelInfo(BaseModel):
    id: str
    name: str
    provider: str
    description: str
    context_length: Optional[int] = None
    vision: Optional[bool] = False


class ModelListResponse(BaseModel):
    available_providers: List[str]
    current_model: str
    current_provider: str
    models: Dict[str, List[ModelInfo]]
    skydive_enabled: bool


class ConfigureSkydiveRequest(BaseModel):
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    model_name: Optional[str] = None
    enable: bool = True


class SetModelRequest(BaseModel):
    model_name: str
    provider: str = "gemini"


@router.get("", response_model=ModelListResponse)
async def list_models():
    """
    List all available AI models grouped by provider.
    """
    try:
        import sys
        # Add project root to path (apps/api/../..)
        PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        if PROJECT_ROOT not in sys.path:
            sys.path.insert(0, PROJECT_ROOT)
        from neura import NEURABrain
        brain = NEURABrain.get_instance()
        current_model = brain._model if hasattr(brain, '_model') else os.environ.get("NEURA_MODEL", "gemini-2.5-flash")
        current_provider = brain.get_provider()
    except Exception as e:
        logger.warning(f"Could not get current model from brain: {e}")
        current_model = os.environ.get("NEURA_MODEL", "gemini-2.5-flash")
        current_provider = "gemini"

    models_data = {
        "gemini": [
            ModelInfo(id="gemini-2.5-flash", name="Gemini 2.5 Flash", provider="gemini", description="Balanced performance and cost"),
            ModelInfo(id="gemini-1.5-pro", name="Gemini 1.5 Pro", provider="gemini", description="High reasoning capability", vision=True),
            ModelInfo(id="gemini-2.0-flash-exp", name="Gemini 2.0 Flash Experimental", provider="gemini", description="Experimental features"),
            ModelInfo(id="gemini-flash-latest", name="Gemini Flash Latest", provider="gemini", description="Fastest Gemini option"),
            ModelInfo(id="gemini-flash-lite-latest", name="Gemini Flash Lite", provider="gemini", description="Lowest cost option"),
        ],
        "syam_skydive": [
            ModelInfo(id="syam-skydive-llama-3.1-8b", name="Syam Skydive Llama 3.1 8B", provider="syam_skydive", description="OpenAI-compatible alternative model", context_length=16000),
            ModelInfo(id="syam-skydive-mistral-7b", name="Syam Skydive Mistral 7B", provider="syam_skydive", description="Fast inference model", context_length=8000),
        ]
    }

    return ModelListResponse(
        available_providers=["gemini", "syam_skydive"],
        current_model=current_model,
        current_provider=current_provider,
        models=models_data,
        skydive_enabled=settings.ENABLE_SYAM_SKYDIVE or bool(os.environ.get("SYAM_SKYDIVE_API_KEY"))
    )


@router.post("/skydive/configure")
async def configure_skydive(request: ConfigureSkydiveRequest):
    """
    Configure Syam Skydive model settings.
    """
    if request.api_key:
        os.environ["SYAM_SKYDIVE_API_KEY"] = request.api_key
    if request.base_url:
        os.environ["SYAM_SKYDIVE_BASE_URL"] = request.base_url
    if request.model_name:
        os.environ["SYAM_SKYDIVE_MODEL_NAME"] = request.model_name

    os.environ["ENABLE_SYAM_SKYDRIVE"] = "true" if request.enable else "false"

    logger.info(f"Syam Skydive model configured: enabled={request.enable}, model={request.model_name or settings.SYAM_SKYDIVE_MODEL_NAME}")

    return {
        "status": "success",
        "message": "Syam Skydive configuration updated",
        "enabled": request.enable
    }


@router.post("/select")
async def select_model(request: SetModelRequest):
    """
    Set the active AI model and provider.
    """
    try:
        import sys
        PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        if PROJECT_ROOT not in sys.path:
            sys.path.insert(0, PROJECT_ROOT)
        from neura import NEURABrain
        brain = NEURABrain.get_instance()
        brain.set_model(request.model_name)
        brain.set_provider(request.provider)

        logger.info(f"Active model set to {request.model_name} (provider: {request.provider})")

        return {
            "status": "success",
            "model": request.model_name,
            "provider": request.provider
        }
    except Exception as e:
        logger.error(f"Failed to set model: {e}")
        raise HTTPException(status_code=500, detail=str(e))
