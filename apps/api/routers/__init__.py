"""
Routers - FastAPI API routers for NEURA AI Agent Platform.

All API endpoints are defined in separate router modules:
- chat: Chat streaming and session management
- agents: AI agent CRUD operations
- files: File upload and processing
- knowledge: RAG knowledge base operations
- security: Audit logging and policy management

Usage:
    from routers import chat, agents, files, knowledge, security
    app.include_router(chat.router)
"""

from . import chat, agents, files, knowledge, security

__all__ = ["chat", "agents", "files", "knowledge", "security"]