import hashlib
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db, set_tenant_context
from app.core.storage import put_object
from app.documents.models import Document, DocumentVersion, OutboxEvent

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/upload")
async def upload_document(
    tenant_id: Annotated[uuid.UUID, Form(...)],
    title: Annotated[str, Form(...)],
    file: Annotated[UploadFile, File(...)],
    db: Annotated[Session, Depends(get_db)],
    doc_type: Annotated[str, Form()] = "regulation",
) -> dict[str, object]:
    # Set RLS context for tenant isolation
    set_tenant_context(db, tenant_id)

    raw = await file.read()
    content_hash = hashlib.sha256(raw).hexdigest()

    existing = db.scalar(
        select(DocumentVersion).where(
            DocumentVersion.tenant_id == tenant_id,
            DocumentVersion.content_hash == content_hash,
        )
    )
    if existing:
        return {
            "version_id": str(existing.id),
            "document_id": str(existing.document_id),
            "content_hash": content_hash,
            "deduplicated": True,
            "status": existing.status,
        }

    storage_key = f"{tenant_id}/{content_hash}/{file.filename or 'document'}"
    put_object(storage_key, raw, file.content_type or "application/octet-stream")

    doc = Document(tenant_id=tenant_id, doc_type=doc_type, title=title)
    db.add(doc)
    db.flush()

    version = DocumentVersion(
        tenant_id=tenant_id,
        document_id=doc.id,
        version_no=1,
        content_hash=content_hash,
        storage_key=storage_key,
        status="PENDING",
    )
    db.add(version)
    db.flush()

    outbox = OutboxEvent(
        aggregate="document_version",
        event_type="document.uploaded",
        payload={
            "tenant_id": str(tenant_id),
            "document_id": str(doc.id),
            "version_id": str(version.id),
            "storage_key": storage_key,
        },
    )
    db.add(outbox)
    db.commit()

    return {
        "version_id": str(version.id),
        "document_id": str(doc.id),
        "content_hash": content_hash,
        "deduplicated": False,
        "status": version.status,
    }