"""
Knowledge Router - FastAPI router for RAG knowledge management

Purpose: REST API for knowledge collections, embeddings, and vector search
How it connects: Frontend knowledge page, pgvector database
What breaks if removed: No RAG management API
"""

from fastapi import APIRouter, HTTPException, Query, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import datetime
import uuid
import json
import numpy as np
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, insert, update, delete, func
from sqlalchemy.orm import joinedload

from core.database import get_db
from models import KnowledgeDocument

router = APIRouter(prefix="/api/v1/knowledge", tags=["knowledge"])


class CollectionResponse(BaseModel):
    """Collection response model - represents aggregated knowledge state"""
    id: str
    name: str = ""
    description: str = ""
    embedding_model: str = "text-embedding-004"
    vector_size: int = 768
    document_count: int = 0
    vector_count: int = 0
    status: str = "active"
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class DocumentCreate(BaseModel):
    """Document creation model"""
    collection_id: Optional[str] = Field(default=None, description="Optional collection identifier")
    name: str
    content: str
    metadata: Optional[Dict[str, Any]] = None


class DocumentResponse(BaseModel):
    """Document response model"""
    id: int
    name: str
    content: Optional[str] = None
    content_vector: Optional[List[float]] = None
    doc_metadata: Optional[Dict[str, Any]] = None
    is_active: bool = True
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class SearchQuery(BaseModel):
    """RAG search query model"""
    query: str
    collection_ids: Optional[List[str]] = None
    top_k: int = Field(default=5, ge=1, le=50)
    include_metadata: bool = True
    score_threshold: float = Field(default=0.7, ge=0.0, le=1.0)


class SearchResult(BaseModel):
    """RAG search result model"""
    document_id: int
    score: float
    content: str
    metadata: Optional[Dict[str, Any]] = None


async def get_neura_brain():
    """Get NEURA brain instance"""
    from neura import NEURABrain
    return NEURABrain.get_instance()


async def generate_embedding(text: str) -> Optional[List[float]]:
    """Generate embedding for text"""
    brain = await get_neura_brain()
    try:
        return await brain.embed(text)
    except Exception:
        return None


@router.get("/collections")
async def list_collections(db: AsyncSession = Depends(get_db)):
    """List all collections (aggregated from documents)"""
    # Get all active documents
    result = await db.execute(
        select(KnowledgeDocument)
        .where(KnowledgeDocument.is_active == True)
    )
    documents = result.scalars().all()

    # Aggregate stats
    doc_count = len(documents)
    vector_count = sum(1 for d in documents if d.embedding is not None)

    # Create virtual collection object
    collection_response = CollectionResponse(
        id="default",
        name="Knowledge Base",
        description="All indexed documents",
        document_count=doc_count,
        vector_count=vector_count,
        status="active"
    )

    return {"collections": [collection_response], "total": 1}


@router.get("/collections/{collection_id}")
async def get_collection(collection_id: str, db: AsyncSession = Depends(get_db)):
    """Get specific collection"""
    result = await db.execute(
        select(KnowledgeDocument)
        .where(KnowledgeDocument.is_active == True)
    )
    documents = result.scalars().all()

    doc_count = len(documents)
    vector_count = sum(1 for d in documents if d.embedding is not None)

    collection_response = CollectionResponse(
        id=collection_id,
        name=collection_id.title(),
        description=f"Collection {collection_id}",
        document_count=doc_count,
        vector_count=vector_count,
        status="active"
    )

    return {"collection": collection_response}


@router.post("/collections")
async def create_collection(collection_id: str = None, db: AsyncSession = Depends(get_db)):
    """Create a new knowledge collection (virtual - for UI purposes)"""
    collection_response = CollectionResponse(
        id=collection_id or str(uuid.uuid4()),
        name=collection_id.title() if collection_id else "New Collection",
        status="active"
    )
    return {"collection": collection_response}


@router.delete("/collections/{collection_id}")
async def delete_collection(collection_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a collection (deactivates all documents)"""
    await db.execute(update(KnowledgeDocument).where(
        KnowledgeDocument.is_active == True
    ).values(is_active=False))
    await db.commit()
    return {"message": "Collection deleted"}


@router.get("/collections/{collection_id}/documents")
async def list_documents(collection_id: str, db: AsyncSession = Depends(get_db)):
    """List documents in collection"""
    result = await db.execute(
        select(KnowledgeDocument)
        .where(KnowledgeDocument.is_active == True)
    )
    documents = result.scalars().all()

    # Build responses with parsed metadata
    docs = []
    for d in documents:
        doc_resp = DocumentResponse(
            id=d.id,
            name=d.title,
            content=d.content,
            content_vector=None,  # Not included in list view for performance
            doc_metadata=json.loads(d.doc_metadata) if d.doc_metadata else None,
            is_active=d.is_active,
            created_at=d.created_at,
            updated_at=d.updated_at
        )
        docs.append(doc_resp)

    return {
        "documents": docs,
        "count": len(docs)
    }


@router.post("/collections/{collection_id}/documents")
async def create_document(collection_id: str, document: DocumentCreate, db: AsyncSession = Depends(get_db)):
    """Create a document with embedding"""
    # Generate embedding
    embedding = None
    if document.content:
        embedding = await generate_embedding(document.content)

    doc = KnowledgeDocument(
        title=document.name,
        content=document.content,
        doc_metadata=json.dumps(document.metadata or {}),
        embedding=embedding if embedding else [0.0] * 768,
        is_active=True
    )

    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    # Build response with parsed metadata
    response = DocumentResponse(
        id=doc.id,
        name=doc.title,
        content=doc.content,
        content_vector=embedding,
        doc_metadata=json.loads(doc.doc_metadata) if doc.doc_metadata else None,
        is_active=doc.is_active,
        created_at=doc.created_at,
        updated_at=doc.updated_at
    )

    return {"document": response}


@router.delete("/collections/{collection_id}/documents/{document_id}")
async def delete_document(collection_id: str, document_id: int, db: AsyncSession = Depends(get_db)):
    """Delete a document"""
    doc = await db.get(KnowledgeDocument, document_id)
    if not doc or not doc.is_active:
        raise HTTPException(status_code=404, detail="Document not found")

    doc.is_active = False
    await db.commit()

    return {"message": "Document deleted"}


@router.post("/search")
async def search(query: SearchQuery, db: AsyncSession = Depends(get_db)):
    """Search across collections with vector similarity"""
    # Generate query embedding
    query_embedding = await generate_embedding(query.query)
    if not query_embedding:
        return {"results": [], "count": 0}

    # Get active documents
    result = await db.execute(
        select(KnowledgeDocument)
        .where(KnowledgeDocument.is_active == True)
    )
    documents = result.scalars().all()

    # Filter by collection if specified
    if query.collection_ids:
        # Since we don't have collection_id in KnowledgeDocument, just use all
        documents = [d for d in documents if d.is_active]

    # Calculate cosine similarities
    results = []
    for doc in documents:
        if doc.embedding is None:
            continue

        try:
            # Calculate cosine similarity using numpy
            query_vec = np.array(query_embedding)
            doc_vec = np.array(doc.embedding)

            if len(query_vec) != len(doc_vec):
                continue

            dot_product = np.dot(query_vec, doc_vec)
            magnitude_q = np.linalg.norm(query_vec)
            magnitude_d = np.linalg.norm(doc_vec)

            if magnitude_q == 0 or magnitude_d == 0:
                similarity = 0.0
            else:
                similarity = dot_product / (magnitude_q * magnitude_d)

            if similarity >= query.score_threshold:
                results.append({
                    "document": doc,
                    "score": float(similarity),
                    "embedding": doc.embedding
                })
        except Exception:
            continue

    # Sort by score and limit
    results.sort(key=lambda x: x["score"], reverse=True)
    results = results[:query.top_k]

    # Format output - parse doc_metadata from JSON string
    formatted_results = [
        SearchResult(
            document_id=r["document"].id,
            score=r["score"],
            content=r["document"].content or "",
            metadata=json.loads(r["document"].doc_metadata) if r["document"].doc_metadata else None
        )
        for r in results
    ]

    return {"results": formatted_results, "count": len(formatted_results)}


@router.post("/query")
async def query_knowledge(query: SearchQuery, db: AsyncSession = Depends(get_db)):
    """Query knowledge for augmented responses"""
    search_results = await search(query, db)

    # Format results for augmentation
    context = "\n\n".join([
        f"[{r.document_id}] {r.content[:500]}{'...' if len(r.content) > 500 else ''}"
        for r in search_results.results
    ])

    return {
        "context": context,
        "results": search_results.results,
        "count": search_results.count
    }