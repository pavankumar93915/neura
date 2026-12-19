"""Models - SQLAlchemy database models for NEURA AI Agent Platform.

Purpose: Define the database schema and ORM models.
How it connects: Used by database.py for migrations and queries.
What breaks if removed: Database tables not created, data not persisted.

Tables:
- agents: AI agents configuration and metadata
- chat_messages: Chat history with RAG embeddings
- files: Uploaded documents and their metadata
- knowledge: Knowledge base documents and embeddings
- audit_logs: Security audit trail
"""

from sqlalchemy import Column, Integer, String, DateTime, Text, Boolean, Float
from sqlalchemy import ForeignKey, Table, func
from sqlalchemy.orm import relationship, declarative_base
from pgvector.sqlalchemy import Vector

Base = declarative_base()


class Agent(Base):
    """AI agent configuration and state."""
    __tablename__ = "agents"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    system_prompt = Column(Text, nullable=True)
    model = Column(String(100), default="gemini-2.5-flash")
    role = Column(String(50), default="assistant")
    temperature = Column(Float, default=0.7)
    max_tokens = Column(Integer, default=4096)
    max_context_tokens = Column(Integer, default=100000)
    capabilities = Column(Text, nullable=True)  # JSON list stored as text
    rate_limit = Column(Integer, default=100)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class ChatMessage(Base):
    """Chat message with RAG embedding."""
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True)
    session_id = Column(String(100), nullable=True, index=True)  # For chat session tracking
    agent_id = Column(Integer, ForeignKey("agents.id"), nullable=True)
    role = Column(String(10), nullable=False)  # user, assistant, system
    content = Column(Text, nullable=False)
    embedding = Column(Vector(768), nullable=True)  # OpenAI text-embedding-3-large
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    agent = relationship("Agent", backref="messages")


class File(Base):
    """Uploaded file with metadata."""
    __tablename__ = "files"

    id = Column(Integer, primary_key=True)
    filename = Column(String(255), nullable=False)
    content_type = Column(String(100), nullable=True)
    size_bytes = Column(Integer, nullable=False)
    s3_key = Column(String(255), nullable=True)
    is_processed = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class KnowledgeDocument(Base):
    """Knowledge base document with embedding."""
    __tablename__ = "knowledge_documents"

    id = Column(Integer, primary_key=True)
    title = Column(String(255), nullable=False)
    content = Column(Text, nullable=True)
    embedding = Column(Vector(768), nullable=True)
    source_url = Column(String(500), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    doc_metadata = Column(Text, nullable=True)  # JSON metadata as text


class AuditLog(Base):
    """Security audit log entry."""
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
    user_id = Column(String(100), nullable=True)
    session_id = Column(String(100), nullable=True)
    action = Column(String(100), nullable=False)
    tool_name = Column(String(255), nullable=True)
    file_path = Column(String(500), nullable=True)
    category = Column(String(50), nullable=True)
    result = Column(String(20), nullable=True)  # allowed, blocked, warn
    severity = Column(String(20), nullable=True)  # low, medium, high, critical
    details = Column(Text, nullable=True)