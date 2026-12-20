"""
Config - Central configuration management for NEURA AI Agent Platform.

Purpose: Loads settings from environment variables with defaults.
How it connects: Used by database, auth, API routes, and all services.
What breaks if removed: All configuration would be scattered with hardcoded values.
"""

from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Database
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/neura",
        description="PostgreSQL connection URL with pgvector extension"
    )

    # Redis
    REDIS_URL: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection URL for caching and task queue"
    )

    # Gemini API
    GOOGLE_API_KEY: str = Field(
        default="",
        description="Google Gemini API key for AI responses"
    )

    # Auth
    SECRET_KEY: str = Field(
        default="dev-secret-key-change-in-production",
        description="Secret key for JWT tokens"
    )

    # Environment
    ENVIRONMENT: str = Field(
        default="development",
        description="Deployment environment (development, staging, production)"
    )

    # CORS origins
    BACKEND_CORS_ORIGINS: list[str] = Field(
        default=["http://localhost:3000", "http://localhost:8000"],
        description="Allowed CORS origins"
    )

    # API limits
    MAX_TOKENS: int = Field(default=4096, description="Maximum tokens per response")
    TEMPERATURE: float = Field(default=0.7, description="LLM temperature setting")

    # Security
    TASK_TIMEOUT_SECONDS: int = Field(default=60, description="Timeout for tool execution")
    MAX_TOOL_CALLS: int = Field(default=10, description="Maximum tool calls per agent run")

    # Model Configuration - Syam Skydive integration
    SYAM_SKYDIVE_API_KEY: str = Field(
        default="",
        description="API key for Syam Skydive model"
    )
    SYAM_SKYDIVE_BASE_URL: str = Field(
        default="https://api.syamskydive.com/v1",
        description="Base URL for Syam Skydive API"
    )
    SYAM_SKYDIVE_MODEL_NAME: str = Field(
        default="syam-skydive-llama-3.1-8b",
        description="Default model name for Syam Skydive"
    )
    # Enable/disable Syam Skydive integration
    ENABLE_SYAM_SKYDIVE: bool = Field(
        default=False,
        description="Enable Syam Skydive model as an alternative provider"
    )

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


# Global settings instance
settings = Settings()