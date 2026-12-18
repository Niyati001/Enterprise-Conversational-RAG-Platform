from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.documents.models import Chunk, DocumentVersion
from app.search.embeddings import embed_texts


def process_document_version(version_id: str) -> None:
    db: Session = SessionLocal()
    try:
        version = db.get(DocumentVersion, version_id)
        if not version or version.status != "PENDING":
            return

        chunks = db.scalars(
            select(Chunk).where(Chunk.version_id == version.id)
        ).all()

        if not chunks:
            version.status = "READY"
            db.commit()
            return

        texts = [c.text for c in chunks]
        embeddings = embed_texts(texts)

        for chunk, embedding in zip(chunks, embeddings, strict=False):
            chunk.embedding = embedding

        version.status = "READY"
        db.commit()
    finally:
        db.close()