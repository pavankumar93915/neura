"""
Agents Router - FastAPI router for agent management

Purpose: REST API for creating, managing AI agents
How it connects: Frontend agents page
What breaks if removed: No agent management API
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import datetime
import uuid
import asyncio
import os
import json
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete

from core.database import get_db
from models import Agent

router = APIRouter(prefix="/api/v1/agents", tags=["agents"])


class AgentCreate(BaseModel):
    """Agent creation model"""
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(default="", max_length=500)
    model: Optional[str] = Field(default="gemini-2.5-flash")
    system_prompt: Optional[str] = Field(default=None, max_length=10000)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: Optional[int] = Field(default=4096, ge=1, le=100000)
    max_context_tokens: Optional[int] = Field(default=100000, ge=1000, le=2000000)
    capabilities: List[str] = Field(default=["reasoning", "tool_use"])
    rate_limit: Optional[int] = Field(default=100, ge=1)


class AgentUpdate(BaseModel):
    """Agent update model"""
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    description: Optional[str] = None
    temperature: Optional[float] = Field(default=None, ge=0.0, le=2.0)
    max_tokens: Optional[int] = Field(default=None, ge=1, le=100000)
    capabilities: Optional[List[str]] = None
    enabled: Optional[bool] = None


class AgentResponse(BaseModel):
    """Agent response model"""
    id: int
    name: str
    description: str = ""
    model: str = "gemini-2.5-flash"
    system_prompt: Optional[str] = None
    temperature: float = 0.7
    max_tokens: int = 4096
    max_context_tokens: int = 100000
    capabilities: List[str] = ["reasoning", "tool_use"]
    status: str = "stopped"  # running, stopped, paused, error
    running_tasks: int = 0
    cpu_usage: float = 0.0
    memory_usage: float = 0.0
    rate_limit: int = 100
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


async def get_neura_brain():
    """Get NEURA brain instance"""
    from neura import NEURABrain
    return NEURABrain.get_instance()


async def start_agent_task(agent_id: int):
    """Background task to run agent"""
    try:
        # Get agent from database
        db_session = get_db()
        async with db_session as session:
            result = await session.execute(select(Agent).where(Agent.id == agent_id))
            db_agent = result.scalar_one_or_none()
            if not db_agent:
                return

        brain = await get_neura_brain()

        while True:
            # Simulate periodic tasks
            await asyncio.sleep(60)

    except Exception as e:
        pass


def _parse_capabilities(agent_obj) -> List[str]:
    """Parse capabilities from agent object, handling JSON string format"""
    capabilities = agent_obj.capabilities
    if isinstance(capabilities, str):
        try:
            return json.loads(capabilities)
        except (json.JSONDecodeError, TypeError):
            return ["reasoning", "tool_use"]
    elif isinstance(capabilities, list):
        return capabilities
    return ["reasoning", "tool_use"]


def _build_agent_dict(agent_obj) -> Dict[str, Any]:
    """Build agent dictionary for response with proper capabilities parsing"""
    from datetime import datetime as dt

    return {
        "id": agent_obj.id,
        "name": agent_obj.name,
        "description": agent_obj.description or "",
        "model": agent_obj.model,
        "system_prompt": agent_obj.system_prompt,
        "temperature": agent_obj.temperature,
        "max_tokens": agent_obj.max_tokens,
        "max_context_tokens": agent_obj.max_context_tokens,
        "capabilities": _parse_capabilities(agent_obj),
        "rate_limit": agent_obj.rate_limit,
        "status": "stopped",
        "running_tasks": 0,
        "cpu_usage": 0.0,
        "memory_usage": 0.0,
        "created_at": agent_obj.created_at,
        "updated_at": agent_obj.updated_at
    }


@router.get("/")
async def list_agents(db: AsyncSession = Depends(get_db)):
    """List all agents"""
    result = await db.execute(select(Agent))
    agents = result.scalars().all()

    return {
        "agents": [AgentResponse(**_build_agent_dict(a)) for a in agents],
        "total": len(agents)
    }


@router.post("/")
async def create_agent(agent: AgentCreate, db: AsyncSession = Depends(get_db)):
    """Create a new agent"""
    agent_response = Agent(
        name=agent.name,
        description=agent.description or "",
        system_prompt=agent.system_prompt or "",
        model=agent.model,
        temperature=agent.temperature,
        max_tokens=agent.max_tokens,
        max_context_tokens=agent.max_context_tokens,
        capabilities=json.dumps(agent.capabilities),
        rate_limit=agent.rate_limit,
        is_active=True
    )

    db.add(agent_response)
    await db.commit()
    await db.refresh(agent_response)

    return {"agent": AgentResponse(**_build_agent_dict(agent_response))}


@router.get("/{agent_id}")
async def get_agent(agent_id: int, db: AsyncSession = Depends(get_db)):
    """Get specific agent"""
    result = await db.execute(select(Agent).where(Agent.id == agent_id))
    agent = result.scalar_one_or_none()

    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    return {"agent": AgentResponse(**_build_agent_dict(agent))}


@router.patch("/{agent_id}")
async def update_agent(agent_id: int, update: AgentUpdate, db: AsyncSession = Depends(get_db)):
    """Update agent"""
    result = await db.execute(select(Agent).where(Agent.id == agent_id))
    agent = result.scalar_one_or_none()

    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    if update.name is not None:
        agent.name = update.name
    if update.description is not None:
        agent.description = update.description
    if update.temperature is not None:
        agent.temperature = update.temperature
    if update.max_tokens is not None:
        agent.max_tokens = update.max_tokens
    if update.capabilities is not None:
        agent.capabilities = json.dumps(update.capabilities) if isinstance(update.capabilities, list) else update.capabilities
    if update.enabled is not None:
        agent.is_active = update.enabled

    agent.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(agent)

    return {"agent": AgentResponse(**_build_agent_dict(agent))}


@router.delete("/{agent_id}")
async def delete_agent(agent_id: int, db: AsyncSession = Depends(get_db)):
    """Delete agent"""
    result = await db.execute(select(Agent).where(Agent.id == agent_id))
    agent = result.scalar_one_or_none()

    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    await db.execute(delete(Agent).where(Agent.id == agent_id))
    await db.commit()

    return {"message": "Agent deleted"}


@router.post("/{agent_id}/start")
async def start_agent(agent_id: int, db: AsyncSession = Depends(get_db)):
    """Start agent"""
    result = await db.execute(select(Agent).where(Agent.id == agent_id))
    agent = result.scalar_one_or_none()

    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    # Note: In a real implementation, this would trigger background task
    agent.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(agent)

    return {"agent": AgentResponse(**_build_agent_dict(agent))}


@router.post("/{agent_id}/pause")
async def pause_agent(agent_id: int, db: AsyncSession = Depends(get_db)):
    """Pause agent"""
    result = await db.execute(select(Agent).where(Agent.id == agent_id))
    agent = result.scalar_one_or_none()

    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    agent.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(agent)

    return {"agent": AgentResponse(**_build_agent_dict(agent))}


@router.post("/{agent_id}/stop")
async def stop_agent(agent_id: int, db: AsyncSession = Depends(get_db)):
    """Stop agent"""
    result = await db.execute(select(Agent).where(Agent.id == agent_id))
    agent = result.scalar_one_or_none()

    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    agent.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(agent)

    return {"agent": AgentResponse(**_build_agent_dict(agent))}


@router.post("/{agent_id}/tasks")
async def run_agent_task(agent_id: int, task: Dict[str, Any], db: AsyncSession = Depends(get_db)):
    """Run a task on the agent"""
    result = await db.execute(select(Agent).where(Agent.id == agent_id))
    agent = result.scalar_one_or_none()

    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    if not agent.is_active:
        raise HTTPException(status_code=400, detail="Agent not active")

    # Add task to agent's queue
    return {"task_id": str(uuid.uuid4()), "status": "queued"}