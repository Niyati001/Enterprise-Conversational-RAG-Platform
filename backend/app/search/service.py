import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.documents.models import Chunk, Clause, Document, DocumentVersion
from app.search.models import SearchResult


def search_chunks(
    db: Session,
    tenant_id: uuid.UUID,
    query: str,
    limit: int = 10,
    offset: int = 0,
    doc_type: str | None = None,
    version_id: uuid.UUID | None = None,
) -> tuple[list[SearchResult], int]:
    tsquery = func.websearch_to_tsquery("english", query)

    base_query = (
        select(
            Chunk.id.label("chunk_id"),
            Chunk.version_id,
            Document.id.label("document_id"),
            Document.title,
            Document.doc_type,
            Clause.path.label("clause_path"),
            func.ts_headline(
                "english",
                Chunk.text,
                tsquery,
                "StartSel=<mark>, StopSel=</mark>, MaxWords=35, MinWords=15",
            ).label("snippet"),
            func.ts_rank(Chunk.search_vector, tsquery).label("score"),
            Chunk.text,
        )
        .join(Clause, Chunk.clause_id == Clause.id)
        .join(DocumentVersion, Chunk.version_id == DocumentVersion.id)
        .join(Document, DocumentVersion.document_id == Document.id)
        .where(
            Chunk.tenant_id == tenant_id,
            DocumentVersion.status == "READY",
            Chunk.search_vector.op("@@")(tsquery),
        )
        .order_by(func.ts_rank(Chunk.search_vector, tsquery).desc(), Chunk.id)
    )

    if doc_type:
        base_query = base_query.where(Document.doc_type == doc_type)
    if version_id:
        base_query = base_query.where(Chunk.version_id == version_id)

    count_query = select(func.count()).select_from(base_query.subquery())
    total = db.scalar(count_query) or 0

    results = db.execute(base_query.limit(limit).offset(offset)).all()

    return [
        SearchResult(
            chunk_id=row.chunk_id,
            version_id=row.version_id,
            document_id=row.document_id,
            title=row.title,
            doc_type=row.doc_type,
            clause_path=row.clause_path,
            snippet=row.snippet,
            score=float(row.score),
            text=row.text,
        )
        for row in results
    ], total

