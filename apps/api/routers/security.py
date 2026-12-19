"""
Security Router - FastAPI router for security audit logging and policies

Purpose: REST API for security monitoring, audit logs, and policy management
How it connects: Frontend security page, audit logging system
What breaks if removed: No security monitoring API
"""

from fastapi import APIRouter, HTTPException, Query, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta
import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, insert, update, delete, func, and_

from core.database import get_db
from models import AuditLog

router = APIRouter(prefix="/api/v1/security", tags=["security"])


class AuditLogCreate(BaseModel):
    """Audit log entry model"""
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    action: str = Field(..., min_length=1)
    tool_name: Optional[str] = None
    file_path: Optional[str] = None
    category: str = Field(..., pattern="^(tool_use|file_access|web_search|system)$")
    result: str = Field(..., pattern="^(allowed|blocked|warn)")
    severity: str = Field(default="low", pattern="^(low|medium|high|critical)")
    details: Optional[Dict[str, Any]] = None


class AuditLogResponse(BaseModel):
    """Audit log response model"""
    id: int
    timestamp: Optional[datetime] = None
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    action: str
    tool_name: Optional[str] = None
    file_path: Optional[str] = None
    category: str = "tool_use"
    result: str = "allowed"
    severity: str = "low"
    details: Optional[Dict[str, Any]] = None

    model_config = {"from_attributes": True}


class PolicyCreate(BaseModel):
    """Policy creation model"""
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(default="", max_length=500)
    allowed_tools: List[str] = Field(default=[])
    blocked_tools: List[str] = Field(default=[])
    allowed_domains: List[str] = Field(default=[])
    blocked_domains: List[str] = Field(default=[])
    max_tokens: int = Field(default=4096, ge=1, le=100000)
    rate_limit: int = Field(default=100, ge=1)
    enabled: bool = Field(default=True)


class PolicyUpdate(BaseModel):
    """Policy update model"""
    name: Optional[str] = None
    description: Optional[str] = None
    allowed_tools: Optional[List[str]] = None
    blocked_tools: Optional[List[str]] = None
    allowed_domains: Optional[List[str]] = None
    blocked_domains: Optional[List[str]] = None
    max_tokens: Optional[int] = None
    rate_limit: Optional[int] = None
    enabled: Optional[bool] = None


class PolicyResponse(BaseModel):
    """Policy response model"""
    id: str
    name: str
    description: str = ""
    enabled: bool = True
    allowed_tools: List[str] = []
    blocked_tools: List[str] = []
    allowed_domains: List[str] = []
    blocked_domains: List[str] = []
    max_tokens: int = 4096
    rate_limit: int = 100
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


# In-memory policy store (policies not in database schema)
_policies: Dict[str, PolicyResponse] = {}

# Default policy
DEFAULT_POLICY = """
You are NEURA, a helpful AI assistant. Do not violate safety constraints.
Always follow security policies.
"""


@router.get("/audit")
async def get_audit_logs(
    limit: int = Query(100, ge=1, le=1000),
    category: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    days: int = Query(7, ge=1, le=365),
    db: AsyncSession = Depends(get_db)
):
    """Get audit logs with filtering"""
    # Calculate date cutoff
    cutoff = datetime.utcnow() - timedelta(days=days)

    # Build query
    query = select(AuditLog).where(AuditLog.timestamp >= cutoff)

    if category:
        query = query.where(AuditLog.action == category)

    # Execute with ordering and limit
    result = await db.execute(
        query.order_by(AuditLog.timestamp.desc()).limit(limit)
    )
    logs = result.scalars().all()

    # Get total count of filtered logs
    count_result = await db.execute(
        select(func.count()).select_from(
            select(AuditLog)
            .where(AuditLog.timestamp >= cutoff)
            .subquery()
        )
    )
    total_filtered = count_result.scalar() or 0

    return {
        "logs": [AuditLogResponse.model_validate(log) for log in logs],
        "count": len(logs),
        "total_filtered": total_filtered
    }


@router.post("/audit")
async def create_audit_log(
    log: AuditLogCreate,
    db: AsyncSession = Depends(get_db)
):
    """Create an audit log entry"""
    db_log = AuditLog(
        user_id=log.user_id,
        action=log.action,
        tool_name=log.tool_name,
        file_path=log.file_path,
        details=log.details or {}
    )

    db.add(db_log)
    await db.commit()
    await db.refresh(db_log)

    return AuditLogResponse.model_validate(db_log)


@router.get("/policies")
async def list_policies():
    """List all policies"""
    return {"policies": list(_policies.values()), "total": len(_policies)}


@router.get("/policies/{policy_id}")
async def get_policy(policy_id: str):
    """Get specific policy"""
    if policy_id not in _policies:
        raise HTTPException(status_code=404, detail="Policy not found")
    return {"policy": _policies[policy_id]}


@router.post("/policies")
async def create_policy(policy: PolicyCreate):
    """Create a new policy"""
    policy_id = str(uuid.uuid4())

    policy_response = PolicyResponse(
        id=policy_id,
        name=policy.name,
        description=policy.description,
        enabled=policy.enabled,
        allowed_tools=policy.allowed_tools,
        blocked_tools=policy.blocked_tools,
        allowed_domains=policy.allowed_domains,
        blocked_domains=policy.blocked_domains,
        max_tokens=policy.max_tokens,
        rate_limit=policy.rate_limit,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow()
    )

    _policies[policy_id] = policy_response
    return {"policy": policy_response}


@router.patch("/policies/{policy_id}")
async def update_policy(policy_id: str, update: PolicyUpdate):
    """Update a policy"""
    if policy_id not in _policies:
        raise HTTPException(status_code=404, detail="Policy not found")

    policy = _policies[policy_id]

    if update.name is not None:
        policy.name = update.name
    if update.description is not None:
        policy.description = update.description
    if update.enabled is not None:
        policy.enabled = update.enabled
    if update.allowed_tools is not None:
        policy.allowed_tools = update.allowed_tools
    if update.blocked_tools is not None:
        policy.blocked_tools = update.blocked_tools
    if update.allowed_domains is not None:
        policy.allowed_domains = update.allowed_domains
    if update.blocked_domains is not None:
        policy.blocked_domains = update.blocked_domains
    if update.max_tokens is not None:
        policy.max_tokens = update.max_tokens
    if update.rate_limit is not None:
        policy.rate_limit = update.rate_limit

    policy.updated_at = datetime.utcnow()
    return {"policy": policy}


@router.delete("/policies/{policy_id}")
async def delete_policy(policy_id: str):
    """Delete a policy"""
    if policy_id not in _policies:
        raise HTTPException(status_code=404, detail="Policy not found")

    del _policies[policy_id]
    return {"message": "Policy deleted"}


@router.get("/status")
async def security_status(db: AsyncSession = Depends(get_db)):
    """Get overall security status"""
    # Get audit log stats from database
    result = await db.execute(
        select(
            func.count(AuditLog.id).label("total"),
            func.sum(func.case((AuditLog.result == "blocked", 1), else_=0)).label("blocked"),
            func.sum(func.case((AuditLog.severity.in_(["high", "critical"]), 1), else_=0)).label("high_severity")
        )
    )
    row = result.first()

    total_logs = row.total if row else 0
    blocked_count = row.blocked if row else 0
    high_severity = row.high_severity if row else 0

    # Get last event timestamp
    last_result = await db.execute(
        select(AuditLog.timestamp).order_by(AuditLog.timestamp.desc()).limit(1)
    )
    last_event = last_result.scalar()

    return {
        "status": "healthy",
        "total_logs": total_logs,
        "blocked_actions": blocked_count or 0,
        "high_severity_events": high_severity or 0,
        "policies_active": sum(1 for p in _policies.values() if p.enabled),
        "last_event": last_event
    }


# Initialize default policy
@router.post("/init")
async def initialize_security():
    """Initialize security system with default policy"""
    if not _policies:
        default_policy_id = str(uuid.uuid4())
        _policies[default_policy_id] = PolicyResponse(
            id=default_policy_id,
            name="Default Policy",
            description="Default security policy with all tools allowed",
            enabled=True,
            allowed_tools=["*"],
            blocked_tools=[],
            allowed_domains=["*"],
            blocked_domains=[],
            max_tokens=4096,
            rate_limit=100,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )

    return {"message": "Security initialized", "policy_id": list(_policies.keys())[0] if _policies else None}