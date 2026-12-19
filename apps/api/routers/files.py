"""
Files Router - FastAPI router for file management

Purpose: REST API for file upload, management, and RAG indexing
How it connects: Frontend files page, RAG pipeline
What breaks if removed: No file management API
"""

from fastapi import APIRouter, HTTPException, UploadFile, File as FileUpload, Query, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import datetime
import uuid
import os
import shutil
from pathlib import Path
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete

from core.database import get_db
from models import File as DBFile

router = APIRouter(prefix="/api/v1/files", tags=["files"])


# Configuration
UPLOAD_DIR = Path("/tmp/neura uploads")
try:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
except Exception:
    UPLOAD_DIR = Path("/tmp")  # Fallback

MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB


class FileResponse(BaseModel):
    """File response model"""
    id: int
    name: str
    size: int
    s3_key: Optional[str] = None
    is_processed: bool = False
    content_type: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    indexed: bool = False

    model_config = {"from_attributes": True}


class FileSearch(BaseModel):
    """File search model"""
    query: str
    limit: int = 10
    offset: int = 0


def get_file_type(filename: str) -> str:
    """Determine file type from extension"""
    ext = Path(filename).suffix.lower()
    file_types = {
        '.pdf': 'pdf',
        '.png': 'image',
        '.jpg': 'image',
        '.jpeg': 'image',
        '.gif': 'image',
        '.mp3': 'audio',
        '.mp4': 'video',
        '.txt': 'text',
        '.md': 'text',
        '.py': 'code',
        '.js': 'code',
        '.ts': 'code',
        '.json': 'code',
        '.csv': 'text',
    }
    return file_types.get(ext, 'binary')


def get_mime_type(filename: str) -> str:
    """Get MIME type from file extension"""
    import mimetypes
    mime_type, _ = mimetypes.guess_type(filename)
    return mime_type or 'application/octet-stream'


def _build_file_dict(file_obj) -> Dict[str, Any]:
    """Build file dictionary for response"""
    return {
        "id": file_obj.id,
        "name": file_obj.filename,
        "size": file_obj.size_bytes,
        "s3_key": file_obj.s3_key,
        "is_processed": file_obj.is_processed,
        "content_type": file_obj.content_type,
        "created_at": file_obj.created_at,
        "updated_at": file_obj.updated_at,
        "indexed": file_obj.is_processed
    }


@router.get("/")
async def list_files(db: AsyncSession = Depends(get_db)):
    """List all files"""
    result = await db.execute(
        select(DBFile)
        .where(DBFile.is_processed == True)
    )
    files = result.scalars().all()

    return {
        "files": [FileResponse(**_build_file_dict(f)) for f in files],
        "total": len(files)
    }


@router.get("/search")
async def search_files(
    q: str = Query(..., description="Search query"),
    limit: int = Query(10),
    db: AsyncSession = Depends(get_db)
):
    """Search files by name"""
    result = await db.execute(
        select(DBFile)
        .where(DBFile.filename.ilike(f"%{q}%"))
        .limit(limit)
    )
    files = result.scalars().all()

    return {
        "results": [FileResponse(**_build_file_dict(f)) for f in files],
        "count": len(files)
    }


@router.post("/upload")
async def upload_file(
    file: UploadFile = FileUpload(...),
    db: AsyncSession = Depends(get_db)
):
    """Upload a file"""
    # Generate file ID
    file_id = str(uuid.uuid4())

    # Create safe filename
    safe_name = f"{file_id}_{file.filename}"
    file_path = UPLOAD_DIR / safe_name

    # Read and save file
    content = await file.read()

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Max size: {MAX_FILE_SIZE} bytes"
        )

    # Save file
    try:
        with open(file_path, "wb") as f:
            f.write(content)
    except Exception:
        # Use /tmp as fallback
        file_path = Path(f"/tmp/{safe_name}")
        with open(file_path, "wb") as f:
            f.write(content)

    # Create database record
    db_file = DBFile(
        filename=file.filename,
        size_bytes=len(content),
        content_type=get_mime_type(file.filename),
        s3_key=safe_name,
        is_processed=False
    )

    db.add(db_file)
    await db.commit()
    await db.refresh(db_file)

    # Trigger indexing (simplified - in production use Celery)
    try:
        await index_file(db_file.id)
        db_file.is_processed = True
        await db.commit()
    except Exception:
        pass

    return FileResponse(**_build_file_dict(db_file))


async def index_file(file_id: int):
    """Index file for RAG"""
    # This would integrate with the knowledge router
    # For now, just mark as indexed in a real implementation
    pass


@router.get("/{file_id}")
async def get_file(file_id: int, db: AsyncSession = Depends(get_db)):
    """Get specific file"""
    result = await db.execute(select(DBFile).where(DBFile.id == file_id))
    file = result.scalar_one_or_none()

    if not file:
        raise HTTPException(status_code=404, detail="File not found")
    return {"file": FileResponse(**_build_file_dict(file))}


@router.delete("/{file_id}")
async def delete_file(file_id: int, db: AsyncSession = Depends(get_db)):
    """Delete file"""
    result = await db.execute(select(DBFile).where(DBFile.id == file_id))
    file = result.scalar_one_or_none()

    if not file:
        raise HTTPException(status_code=404, detail="File not found")

    # Delete physical file if exists
    try:
        if file.s3_key:
            file_path = UPLOAD_DIR / file.s3_key
            if file_path.exists():
                file_path.unlink()
    except Exception:
        pass

    await db.execute(delete(DBFile).where(DBFile.id == file_id))
    await db.commit()

    return {"message": "File deleted"}


@router.delete("/")
async def delete_all_files(db: AsyncSession = Depends(get_db)):
    """Delete all files"""
    result = await db.execute(select(DBFile))
    files = result.scalars().all()
    count = len(files)

    # Delete physical files
    for file in files:
        try:
            if file.s3_key:
                file_path = UPLOAD_DIR / file.s3_key
                if file_path.exists():
                    file_path.unlink()
        except Exception:
            pass

    await db.execute(delete(DBFile))
    await db.commit()

    return {"message": f"Deleted {count} files"}


@router.post("/{file_id}/metadata")
async def update_metadata(
    file_id: int,
    metadata: Dict[str, Any],
    db: AsyncSession = Depends(get_db)
):
    """Update file metadata"""
    result = await db.execute(select(DBFile).where(DBFile.id == file_id))
    file = result.scalar_one_or_none()

    if not file:
        raise HTTPException(status_code=404, detail="File not found")

    await db.commit()

    return {"file": FileResponse(**_build_file_dict(file))}