"""
Chat Router - FastAPI router for chat endpoints with SSE streaming

Purpose: RESTful chat API with streaming support
How it connects: Frontend chat page, SSE streaming, database for chat history
What breaks if removed: No chat API, no chat history persistence
"""

from fastapi import APIRouter, HTTPException, Request, BackgroundTasks, Depends
from fastapi.responses import StreamingResponse, JSONResponse
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, AsyncGenerator, List
import uuid
import json
import asyncio
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, insert, update

from core.database import get_db
from models import ChatMessage, Agent

router = APIRouter(prefix="/api/v1/chat", tags=["chat"])


class ChatRequest(BaseModel):
    """Chat request model"""
    session_id: Optional[str] = Field(default=None, description="Session identifier")
    message: str = Field(..., min_length=1, max_length=10000, description="User message")
    model: Optional[str] = Field(default="gemini-2.5-flash", description="Model to use")
    agent_id: Optional[int] = Field(default=None, description="Agent ID to use for conversation")
    tools: Optional[list[str]] = Field(default=None, description="Tools to enable")
    stream: bool = Field(default=True, description="Stream response")


class ChatResponse(BaseModel):
    """Chat response model"""
    session_id: str
    message: str
    model: str
    usage: Optional[Dict[str, int]] = None
    tool_calls: Optional[list] = None


class SessionState(BaseModel):
    """Chat session state model - for response serialization"""
    id: str
    created_at: Optional[datetime] = None
    messages: List[Dict[str, Any]] = []
    agent_id: Optional[int] = None
    model: str = "gemini-2.5-flash"


class DocumentRef(BaseModel):
    """Reference to a knowledge document for retrieval"""
    id: int
    score: float
    content: str
    doc_metadata: Optional[Dict[str, Any]] = None


class ChatMessagesResponse(BaseModel):
    """Response model for chat history"""
    session_id: str
    messages: List[Dict[str, Any]]
    count: int


# In-memory session store (used as fallback when Redis unavailable)
_sessions: Dict[str, SessionState] = {}


async def get_neura_brain():
    """Get NEURA brain instance - lazy import to avoid circular dependencies"""
    from neura import NEURABrain
    return NEURABrain.get_instance()


async def get_redis_session(session_id: str) -> Optional[Dict[str, Any]]:
    """Get session from Redis with fallback to in-memory"""
    try:
        from core.redis_client import get_session_data, create_session, extend_session
        session = await get_session_data(session_id)
        return session
    except Exception:
        return None


async def save_session(session_id: str, session_data: Dict[str, Any]) -> None:
    """Save session with Redis fallback to in-memory"""
    try:
        from core.redis_client import create_session
        await create_session(session_id, session_data, ttl=3600)
    except Exception:
        # Fallback to in-memory
        if session_id not in _sessions:
            _sessions[session_id] = SessionState(
                id=session_id,
                created_at=datetime.utcnow()
            )
        if "messages" in session_data:
            _sessions[session_id].messages = session_data["messages"]


async def load_session(session_id: str, db: AsyncSession = None) -> Dict[str, Any]:
    """Load session with Redis and database fallback to in-memory"""
    # Try Redis first
    redis_session = await get_redis_session(session_id)

    messages = []
    agent_id = None
    model = "gemini-2.5-flash"

    # Try to get messages from database if session exists
    if redis_session:
        messages = redis_session.get("messages", [])
        agent_id = redis_session.get("agent_id")
        model = redis_session.get("model", "gemini-2.5-flash")
    else:
        # Check in-memory session
        if session_id in _sessions:
            mem_session = _sessions[session_id]
            messages = mem_session.messages or []
            agent_id = mem_session.agent_id
            model = mem_session.model

    return {
        "id": session_id,
        "created_at": datetime.utcnow().isoformat() if not messages else None,
        "messages": messages,
        "agent_id": agent_id,
        "model": model,
        "session_type": "chat"
    }


async def db_get_session_messages(session_id: str, db: AsyncSession, limit: int = 100) -> List[Dict[str, Any]]:
    """Get chat messages from database for a session"""
    query = select(ChatMessage).order_by(ChatMessage.created_at.desc()).limit(limit)

    if session_id:
        query = query.where(ChatMessage.session_id == session_id)

    result = await db.execute(query)
    messages = result.scalars().all()

    return [
        {
            "id": msg.id,
            "role": msg.role,
            "content": msg.content,
            "created_at": msg.created_at.isoformat() if msg.created_at else None
        }
        for msg in reversed(messages)
    ]


async def save_chat_message(
    db: AsyncSession,
    session_id: str,
    role: str,
    content: str,
    agent_id: Optional[int] = None
) -> ChatMessage:
    """Save a chat message to database"""
    msg = ChatMessage(
        session_id=session_id,
        agent_id=agent_id,
        role=role,
        content=content
    )
    db.add(msg)
    await db.commit()
    await db.refresh(msg)
    return msg


async def get_active_agent(db: AsyncSession, agent_id: Optional[int]) -> Optional[Agent]:
    """Get active agent by ID or return default"""
    if agent_id:
        result = await db.execute(select(Agent).where(Agent.id == agent_id, Agent.is_active == True))
        return result.scalar_one_or_none()
    return None


async def generate_stream(
    session_id: str,
    message: str,
    model: str,
    tools: Optional[list] = None
) -> AsyncGenerator[Dict[str, Any], None]:
    """Generate streaming response from NEURA brain"""
    try:
        brain = await get_neura_brain()

        response_text = ""

        # Async generator for SSE
        async for token in brain.generate(
            prompt=message,
            model=model,
            tools=tools,
            stream=True
        ):
            response_text += token

            yield {
                "type": "text",
                "content": token,
                "done": False
            }

        yield {
            "type": "done",
            "content": response_text,
            "done": True
        }

    except Exception as e:
        yield {
            "type": "error",
            "content": str(e),
            "done": True
        }


@router.post("/stream")
async def chat_stream(request: Request, db: AsyncSession = Depends(get_db)):
    """
    Stream chat response via SSE

    Uses Server-Sent Events for real-time token streaming.
    Supports cancellation via AbortSignal.
    Stores messages in database.
    """
    body = await request.json()
    chat_req = ChatRequest(**body)

    session_id = chat_req.session_id or str(uuid.uuid4())

    # Save user message to database
    try:
        await save_chat_message(
            db=db,
            session_id=session_id,
            role="user",
            content=chat_req.message,
            agent_id=chat_req.agent_id
        )
    except Exception:
        pass  # Non-critical if message save fails

    async def event_generator():
        """SSE event generator"""
        response_text = ""
        try:
            brain = await get_neura_brain()

            # Get agent if specified
            agent = await get_active_agent(db, chat_req.agent_id)

            # Build prompt with agent context if available
            prompt = chat_req.message
            if agent:
                if agent.system_prompt:
                    prompt = f"{agent.system_prompt}\n\nUser: {chat_req.message}"

            # Async generator for SSE
            async for token in brain.generate(
                prompt=prompt,
                model=chat_req.model,
                tools=chat_req.tools,
                stream=True
            ):
                response_text += token
                yield f"data: {json.dumps({'type': 'text', 'content': token})}\n\n"

            # Save assistant response to database
            try:
                await save_chat_message(
                    db=db,
                    session_id=session_id,
                    role="assistant",
                    content=response_text,
                    agent_id=chat_req.agent_id
                )
            except Exception:
                pass  # Non-critical if message save fails

            yield f"data: {json.dumps({'type': 'done', 'content': response_text})}\n\n"
        except asyncio.CancelledError:
            yield 'data: {"type": "cancelled", "content": "Stream cancelled"}\n\n'
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


@router.post("/")
async def chat(request: Request, db: AsyncSession = Depends(get_db)):
    """
    Non-streaming chat endpoint

    Returns complete response in single request.
    Stores messages in database.
    """
    body = await request.json()
    chat_req = ChatRequest(**body)

    session_id = chat_req.session_id or str(uuid.uuid4())

    try:
        brain = await get_neura_brain()

        # Get agent if specified
        agent = await get_active_agent(db, chat_req.agent_id)

        # Build prompt with agent context if available
        prompt = chat_req.message
        if agent and agent.system_prompt:
            prompt = f"{agent.system_prompt}\n\nUser: {chat_req.message}"

        # Non-streaming response: generate and collect all text chunks
        response_text = ""
        async for chunk in brain.generate(
            prompt=prompt,
            model=chat_req.model,
            tools=chat_req.tools,
            stream=False
        ):
            response_text += chunk

        response = response_text

        # Save user message
        await save_chat_message(
            db=db,
            session_id=session_id,
            role="user",
            content=chat_req.message,
            agent_id=chat_req.agent_id
        )

        # Save assistant response
        await save_chat_message(
            db=db,
            session_id=session_id,
            role="assistant",
            content=response,
            agent_id=chat_req.agent_id
        )

        # Update session state in Redis
        try:
            session_state = await load_session(session_id, db)
            await save_session(session_id, session_state)
        except Exception:
            pass

        return ChatResponse(
            session_id=session_id,
            message=response,
            model=chat_req.model
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/sessions/{session_id}")
async def get_chat_session(session_id: str, db: AsyncSession = Depends(get_db)):
    """Get chat session with messages from database"""
    session = await load_session(session_id, db)

    # Get messages from database
    messages = await db_get_session_messages(session_id, db)

    return ChatMessagesResponse(
        session_id=session_id,
        messages=messages,
        count=len(messages)
    )


@router.delete("/sessions/{session_id}")
async def delete_chat_session(session_id: str, db: AsyncSession = Depends(get_db)):
    """Delete chat session"""
    # Delete in-memory session
    if session_id in _sessions:
        del _sessions[session_id]

    # Try to delete from Redis
    try:
        from core.redis_client import delete_session
        await delete_session(session_id)
    except Exception:
        pass

    # Note: In production, would soft-delete messages or move to archive
    return {"message": "Session deleted"}


@router.get("/messages")
async def get_recent_messages(db: AsyncSession = Depends(get_db), limit: int = 100):
    """Get recent messages (last N messages from all conversations)"""
    messages = await db_get_session_messages("", db, limit)
    return {"messages": messages, "count": len(messages)}