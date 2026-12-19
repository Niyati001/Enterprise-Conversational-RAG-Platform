import uuid
from typing import Any, Literal

from sqlalchemy import ColumnElement, func, select, text
from sqlalchemy.orm import Session
from sqlalchemy.sql.functions import Function

from app.documents.models import Chunk, Clause, Document, DocumentVersion
from app.search.embeddings import embed_text
from app.search.models import SearchResult

RRF_K = 60


def search_chunks(
    db: Session,
    tenant_id: uuid.UUID,
    query: str,
    limit: int = 10,
    offset: int = 0,
    doc_type: str | None = None,
    version_id: uuid.UUID | None = None,
    mode: Literal["fts", "vector", "hybrid"] = "hybrid",
) -> tuple[list[SearchResult], int]:
    tsquery = func.websearch_to_tsquery("english", query)

    where_clauses = [
        Chunk.tenant_id == tenant_id,
        DocumentVersion.status == "READY",
    ]
    if doc_type:
        where_clauses.append(Document.doc_type == doc_type)
    if version_id:
        where_clauses.append(Chunk.version_id == version_id)

    fts_results = _run_fts(db, tsquery, where_clauses, limit * 3)
    vec_results = (
        _run_vector(db, tenant_id, query, where_clauses, limit * 3) if mode != "fts" else []
    )

    if mode == "fts":
        merged = fts_results
        total = len(fts_results)
    elif mode == "vector":
        merged = vec_results
        total = len(vec_results)
    else:
        merged = _rrf_fuse(fts_results, vec_results, limit * 3)
        total = len(merged)

    merged = merged[offset : offset + limit]

    return [
        SearchResult(
            chunk_id=row["chunk_id"],
            version_id=row["version_id"],
            document_id=row["document_id"],
            title=row["title"],
            doc_type=row["doc_type"],
            clause_path=row["clause_path"],
            snippet=row["snippet"],
            score=row["score"],
            text=row["text"],
        )
        for row in merged
    ], total


def _run_fts(
    db: Session, tsquery: Function[Any], where_clauses: list[ColumnElement[bool]], limit: int
) -> list[dict[str, Any]]:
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
        .where(*where_clauses, Chunk.search_vector.op("@@")(tsquery))
        .order_by(func.ts_rank(Chunk.search_vector, tsquery).desc(), Chunk.id)
        .limit(limit)
    )
    rows = db.execute(base_query).mappings().all()
    return [dict(r) for r in rows]


def _run_vector(
    db: Session,
    tenant_id: uuid.UUID,
    query: str,
    where_clauses: list[ColumnElement[bool]],
    limit: int,
) -> list[dict[str, Any]]:
    qvec = embed_text(query)
    qvec_literal = "[" + ",".join(str(x) for x in qvec) + "]"
    hl_opts = "StartSel=<mark>, StopSel=</mark>, MaxWords=35, MinWords=15"

    base_query = text(
        f"""
        SELECT
            c.id AS chunk_id,
            c.version_id,
            d.id AS document_id,
            d.title,
            d.doc_type,
            cl.path AS clause_path,
            ts_headline(
                'english', c.text, websearch_to_tsquery('english', :q), '{hl_opts}'
            ) AS snippet,
            1 - (c.embedding <=> '{qvec_literal}'::vector) AS score,
            c.text
        FROM chunks c
        JOIN clauses cl ON c.clause_id = cl.id
        JOIN document_versions dv ON c.version_id = dv.id
        JOIN documents d ON dv.document_id = d.id
        WHERE c.tenant_id = :tenant_id
        AND dv.status = 'READY'
        AND c.embedding IS NOT NULL
        ORDER BY c.embedding <=> '{qvec_literal}'::vector
        LIMIT :limit
        """
    )

    rows = db.execute(
        base_query, {"tenant_id": str(tenant_id), "q": query, "limit": limit}
    ).mappings().all()
    return [dict(r) for r in rows]


def _rrf_fuse(
    fts_results: list[dict[str, Any]], vec_results: list[dict[str, Any]], limit: int
) -> list[dict[str, Any]]:
    fts_rank = {r["chunk_id"]: i + 1 for i, r in enumerate(fts_results)}
    vec_rank = {r["chunk_id"]: i + 1 for i, r in enumerate(vec_results)}

    all_ids = set(fts_rank) | set(vec_rank)

    def rrf_score(cid: uuid.UUID) -> float:
        score = 0.0
        if cid in fts_rank:
            score += 1.0 / (RRF_K + fts_rank[cid])
        if cid in vec_rank:
            score += 1.0 / (RRF_K + vec_rank[cid])
        return score

    scored = []
    for cid in all_ids:
        base = next((r for r in fts_results if r["chunk_id"] == cid), None) or next(
            (r for r in vec_results if r["chunk_id"] == cid), None
        )
        if base:
            scored.append((rrf_score(cid), base))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [r for _, r in scored[:limit]]

