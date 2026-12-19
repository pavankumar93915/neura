"""
Logging - Structured logging for NEURA AI Agent Platform.

Purpose: Centralized logging with JSON format for observability.
How it connects: Used by all services for debugging and monitoring.
What breaks if removed: No visibility into what's happening, harder to debug.
"""

import logging
import json
from datetime import datetime
from typing import Any
from pydantic import BaseModel


class LogEntry(BaseModel):
    """Structured log entry for consistent JSON logging."""
    timestamp: str
    level: str
    message: str
    module: str = ""
    function: str = ""
    context: dict[str, Any] = {}

    def to_json(self) -> str:
        return self.model_dump_json()


def setup_logging(level: str = "INFO") -> logging.Logger:
    """
    Setup structured JSON logging for the application.

    Args:
        level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)

    Returns:
        Configured logger instance
    """
    logger = logging.getLogger("neura")
    logger.setLevel(getattr(logging, level.upper()))

    # Clear existing handlers
    logger.handlers = []

    # JSON formatter
    class JSONFormatter(logging.Formatter):
        def format(self, record: logging.LogRecord) -> str:
            entry = LogEntry(
                timestamp=datetime.utcnow().isoformat() + "Z",
                level=record.levelname,
                message=record.getMessage(),
                module=record.module,
                function=getattr(record, "funcName", ""),
                context=getattr(record, "extra", {}),
            )
            return entry.to_json()

    # Add handler
    handler = logging.StreamHandler()
    handler.setFormatter(JSONFormatter())
    logger.addHandler(handler)

    return logger


# Module-level logger
logger = setup_logging()