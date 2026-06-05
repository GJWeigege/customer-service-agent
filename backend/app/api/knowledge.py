from pathlib import Path
from uuid import UUID
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.deps import get_db, require_permissions
from app.db.models import KnowledgeChunk, KnowledgeDocument, User
from app.llm.dashscope_client import DashScopeClient
from app.schemas.knowledge import KnowledgeDocumentItem, KnowledgeDocumentListResponse, KnowledgeUploadResponse
from app.services.ingest_service import IngestService


router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@router.post("/upload", response_model=KnowledgeUploadResponse)
async def upload_knowledge(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permissions("knowledge:write")),
) -> KnowledgeUploadResponse:
    settings = get_settings()
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)

    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".txt", ".md", ".pdf"}:
        raise HTTPException(status_code=400, detail="仅支持 txt/md/pdf 文件。")

    target = upload_dir / f"{uuid4().hex}{suffix}"
    payload = await file.read()
    target.write_bytes(payload)

    try:
        service = IngestService(llm_client=DashScopeClient())
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    try:
        doc, chunk_count = await service.ingest_file(db=db, file_path=target, title=file.filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    await db.commit()
    return KnowledgeUploadResponse(document_id=doc.id, chunks=chunk_count, title=doc.title)


@router.get("/documents", response_model=KnowledgeDocumentListResponse)
async def list_documents(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permissions("knowledge:read")),
) -> KnowledgeDocumentListResponse:
    stmt = (
        select(
            KnowledgeDocument.id,
            KnowledgeDocument.title,
            KnowledgeDocument.source_path,
            KnowledgeDocument.status,
            KnowledgeDocument.created_at,
            KnowledgeDocument.updated_at,
            func.count(KnowledgeChunk.id).label("chunk_count"),
        )
        .outerjoin(KnowledgeChunk, KnowledgeChunk.document_id == KnowledgeDocument.id)
        .group_by(KnowledgeDocument.id)
        .order_by(KnowledgeDocument.updated_at.desc())
    )
    rows = (await db.execute(stmt)).all()
    return KnowledgeDocumentListResponse(
        documents=[
            KnowledgeDocumentItem(
                id=row.id,
                title=row.title,
                source_path=row.source_path,
                status=row.status,
                created_at=row.created_at,
                updated_at=row.updated_at,
                chunk_count=row.chunk_count,
            )
            for row in rows
        ]
    )


@router.post("/documents/{document_id}/reindex", response_model=KnowledgeUploadResponse)
async def reindex_document(
    document_id: UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permissions("knowledge:reindex")),
) -> KnowledgeUploadResponse:
    service = IngestService(llm_client=DashScopeClient())
    try:
        doc, count = await service.reindex_document(db=db, document_id=document_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    await db.commit()
    return KnowledgeUploadResponse(document_id=doc.id, chunks=count, title=doc.title)
