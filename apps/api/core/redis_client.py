"""
Redis Client - Session management and caching for NEURA AI Agent Platform.

Purpose: Async Redis client for session storage, caching, and background task queue.
How it connects: Used by chat router for session management, can be used for caching.
What breaks if removed: Session persistence, caching benefits, background task queue.
"""

import json
from typing import Optional, Dict, Any, Generator
import redis.asyncio as redis
from .config import settings


# Global Redis client instance
_redis_client: Optional[redis.Redis] = None


async def get_redis_client() -> redis.Redis:
    """Get or create global Redis client instance."""
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.from_url(
            settings.REDIS_URL,
            decode_responses=True,  # Return strings instead of bytes
            socket_timeout=30,
            socket_connect_timeout=10,
            health_check_interval=30
        )
    return _redis_client


async def close_redis() -> None:
    """Close Redis connection gracefully."""
    global _redis_client
    if _redis_client:
        await _redis_client.close()
        _redis_client = None


# Session management functions
async def create_session(session_id: str, session_data: Dict[str, Any], ttl: int = 3600) -> None:
    """Store session data in Redis with TTL."""
    client = await get_redis_client()
    await client.setex(
        f"session:{session_id}",
        ttl,
        json.dumps(session_data, default=str)
    )


async def get_session_data(session_id: str) -> Optional[Dict[str, Any]]:
    """Retrieve session data from Redis."""
    client = await get_redis_client()
    data = await client.get(f"session:{session_id}")
    if data:
        try:
            return json.loads(data)
        except json.JSONDecodeError:
            return None
    return None


async def update_session_data(session_id: str, session_data: Dict[str, Any], ttl: int = 3600) -> None:
    """Update session data in Redis."""
    client = await get_redis_client()
    await client.setex(
        f"session:{session_id}",
        ttl,
        json.dumps(session_data, default=str)
    )


async def delete_session(session_id: str) -> bool:
    """Delete session from Redis."""
    client = await get_redis_client()
    return await client.delete(f"session:{session_id}") > 0


async def extend_session(session_id: str, ttl: int = 3600) -> bool:
    """Extend session TTL."""
    client = await get_redis_client()
    exists = await client.exists(f"session:{session_id}")
    if exists:
        await client.expire(f"session:{session_id}", ttl)
        return True
    return False


# Session dependency for FastAPI
def redis_session_dependency(session_id: str) -> Generator[Dict[str, Any], None, None]:
    """
    FastAPI dependency to get session data from Redis.

    This is a synchronous wrapper for async session retrieval.
    Use async_get_session for async context.
    """
    import asyncio
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # If we're in an async context, we need to handle this differently
            session = asyncio.run_coroutine_threadsafe(
                get_session_data(session_id),
                loop
            ).result()
        else:
            session = asyncio.run(get_session_data(session_id))
        if session is None:
            session = {"id": session_id, "created_at": None, "messages": []}
        yield session
    except Exception:
        yield {"id": session_id, "created_at": None, "messages": []}


async def async_get_session(session_id: str) -> Dict[str, Any]:
    """Async function to get session data from Redis."""
    session = await get_session_data(session_id)
    if session is None:
        return {"id": session_id, "created_at": None, "messages": []}
    return session


# Cache functions
async def get_cache(key: str) -> Optional[str]:
    """Get value from Redis cache."""
    client = await get_redis_client()
    return await client.get(key)


async def set_cache(key: str, value: str, ttl: int = 300) -> None:
    """Set value in Redis cache with TTL."""
    client = await get_redis_client()
    await client.setex(key, ttl, value)


async def delete_cache(key: str) -> None:
    """Delete value from Redis cache."""
    client = await get_redis_client()
    await client.delete(key)


# Session stats
async def get_active_sessions_count() -> int:
    """Get count of active sessions."""
    client = await get_redis_client()
    keys = await client.keys("session:*")
    return len(keys)