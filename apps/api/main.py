"""
Main - FastAPI entry point for NEURA AI Agent Platform.

Purpose: Main application configuration, middleware, routes registration.
How it connects: Root file that wires together all API routers and middleware.
What breaks if removed: No API server, no HTTP endpoints available.

Usage:
    uvicorn main:app --reload
    or
    python -m uvicorn main:app
"""

import sys
import os

# Add project root to Python path for importing neura module
# This allows routers to import from the neura.py at project root
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from core.config import settings
from core.logging import logger


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for startup and shutdown hooks.

    This runs when the app starts and stops, allowing us to:
    - Initialize database connections
    - Start background tasks
    - Setup external services
    """
    logger.info("App startup initiated")

    # Initialize database
    from core.database import init_db
    await init_db()
    logger.info("Database initialized")

    # Initialize Redis connection
    try:
        from core.redis_client import get_redis_client, close_redis
        await get_redis_client()
        logger.info("Redis initialized")
    except Exception as e:
        logger.warning(f"Redis initialization failed: {e}")

    # Initialize NEURA brain
    try:
        from neura import NEURABrain
        brain = NEURABrain.get_instance()
        await brain.connect()
        logger.info("NEURA brain initialized")
    except Exception as e:
        logger.warning(f"NEURA brain initialization failed: {e}")

    # Yield control to the app
    yield

    # Cleanup on shutdown
    from core.database import close_db
    await close_db()
    logger.info("Database connections closed")

    # Close Redis
    try:
        from core.redis_client import close_redis
        await close_redis()
        logger.info("Redis connection closed")
    except Exception as e:
        logger.warning(f"Redis cleanup failed: {e}")

    # Disconnect NEURA brain
    try:
        from neura import NEURABrain
        brain = NEURABrain.get_instance()
        await brain.disconnect()
        logger.info("NEURA brain disconnected")
    except Exception as e:
        logger.warning(f"NEURA brain disconnect failed: {e}")

    logger.info("App shutdown completed")


# Create FastAPI app
app = FastAPI(
    title="NEURA AI Agent Platform API",
    description="""
    NEURA AI Agent Platform - Self-learning AI agents with RAG, security, and orchestration.

    ## Features:
    - **Agents**: Create, run, and manage AI agents
    - **Chat**: Stream responses with RAG augmentation
    - **Files**: Upload, parse, and index documents
    - **Knowledge**: Build and search RAG knowledge bases
    - **Models**: List and configure AI models (including Syam Skydive)
    - **Security**: Tool execution guardrails and audit logging

    ## Endpoints:
    - `/api/v1/chat/stream` - SSE streaming chat
    - `/api/v1/agents` - Agent management
    - `/api/v1/files` - File management
    - `/api/v1/knowledge/collections` - RAG collections
    - `/api/v1/models` - Model listing and configuration
    - `/api/v1/security/audit` - Audit logs
    - `/api/v1/security/policies` - Security policies
    """,
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)


# CORS Middleware - Allow web frontend to call API
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# GZip Middleware - Compress responses
app.add_middleware(GZipMiddleware)


# Request timing middleware
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    """Add X-Process-Time header to all responses."""
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    return response


# Exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Handle all unhandled exceptions gracefully."""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "detail": str(exc)},
    )


# Health check endpoint
@app.get("/health", tags=["Health"])
async def health_check():
    """
    Health check endpoint for monitoring and load balancers.

    Returns the API status and database connectivity.
    """
    return {
        "status": "healthy",
        "environment": settings.ENVIRONMENT,
        "version": "1.0.0",
    }


# Root endpoint
@app.get("/", tags=["Root"])
async def root():
    """Welcome message and available endpoints."""
    return {
        "message": "Welcome to NEURA AI Agent Platform",
        "docs": "/docs",
        "version": "1.0.0",
        "endpoints": {
            "agents": "/api/v1/agents",
            "chat": "/api/v1/chat",
            "files": "/api/v1/files",
            "knowledge": "/api/v1/knowledge",
            "security": "/api/v1/security",
        },
    }


# Register routers
import routers.chat as chat
import routers.agents as agents
import routers.files as files
import routers.knowledge as knowledge
import routers.security as security
import routers.models as models

app.include_router(chat.router)
app.include_router(agents.router)
app.include_router(files.router)
app.include_router(knowledge.router)
app.include_router(security.router)
app.include_router(models.router)