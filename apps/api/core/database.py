"""
Database - Async PostgreSQL with pgvector for RAG.

Purpose: SQLAlchemy async engine, session management, and vector operations.
How it connects: Used by agents, knowledge base, files, and all data persistence.
What breaks if removed: No persistent storage, no RAG, no chat history.
"""

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool
from .config import settings


# Async engine with connection pooling
engine: AsyncEngine = create_async_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    echo=False,  # Set to True for SQL debugging
)

# Session factory for database operations
async_session = sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def init_db() -> None:
    """
    Initialize database tables.

    Call this during app startup to create tables if they don't exist.
    """
    async with engine.begin() as conn:
        # Import models to ensure they're registered
        from models import Base
        await conn.run_sync(Base.metadata.create_all)


async def close_db() -> None:
    """
    Close database connections gracefully.

    Call this during app shutdown.
    """
    await engine.dispose()


# Dependency for FastAPI routes
async def get_db() -> AsyncSession:
    """
    FastAPI dependency that provides a database session.

    Usage:
        @app.get("/items")
        async def read_items(db: AsyncSession = Depends(get_db)):
            ...
    """
    async with async_session() as session:
        try:
            yield session
        finally:
            await session.close()


# Connection health check
async def check_db_connection() -> bool:
    """Check if database connection is healthy."""
    try:
        async with async_session() as session:
            await session.execute("SELECT 1")
            return True
    except Exception:
        return False