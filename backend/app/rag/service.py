import json
from collections.abc import Iterator
from typing import TYPE_CHECKING

from sqlalchemy.orm import Session

from app.rag.llm import get_llm_provider
from app.rag.models import AskRequest, AskResponse, Citation
from app.search.service import search_chunks

if TYPE_CHECKING:
    from app.search.models import SearchResult

INSUFFICIENT_EVIDENCE_MSG = (
    "I don't have enough information to answer this question based on the available documents."
)


def _build_prompt(question: str, chunks: list["SearchResult"], max_chunks: int = 5) -> str:
    """Build a grounded prompt with numbered context chunks."""
    lines = [
        "Answer the question strictly using the provided context. "
        "Cite sources as [1], [2], etc."
    ]
    lines.append("")
    lines.append("Question: " + question)
    lines.append("")
    lines.append("Context:")

    for i, chunk in enumerate(chunks[:max_chunks], 1):
        lines.append(f"[{i}] {chunk.text}")

    lines.append("")
    lines.append("Answer:")
    return "\n".join(lines)


def _build_citations(chunks: list["SearchResult"], max_chunks: int = 5) -> list[Citation]:
    """Convert search result chunks to citations."""
    citations = []
    for i, chunk in enumerate(chunks[:max_chunks], 1):
        citations.append(
            Citation(
                index=i,
                chunk_id=chunk.chunk_id,
                version_id=chunk.version_id,
                document_id=chunk.document_id,
                title=chunk.title,
                clause_path=chunk.clause_path,
                snippet=chunk.snippet,
                score=chunk.score,
            )
        )
    return citations


def ask(db: Session, request: AskRequest) -> AskResponse:
    """Standard non-streaming RAG query."""
    chunks, _ = search_chunks(
        db=db,
        tenant_id=request.tenant_id,
        query=request.question,
        limit=request.limit,
        doc_type=request.doc_type,
        version_id=request.version_id,
        mode=request.mode,
    )

    if not chunks:
        return AskResponse(
            answer=INSUFFICIENT_EVIDENCE_MSG,
            citations=[],
            insufficient_evidence=True,
        )

    prompt = _build_prompt(request.question, chunks, request.limit)
    provider = get_llm_provider()
    answer = provider.generate(prompt)
    citations = _build_citations(chunks, request.limit)

    return AskResponse(
        answer=answer,
        citations=citations,
        insufficient_evidence=False,
    )


def ask_stream(db: Session, request: AskRequest) -> Iterator[str]:
    """Streaming RAG query using Server-Sent Events format."""
    chunks, _ = search_chunks(
        db=db,
        tenant_id=request.tenant_id,
        query=request.question,
        limit=request.limit,
        doc_type=request.doc_type,
        version_id=request.version_id,
        mode=request.mode,
    )

    citations = _build_citations(chunks, request.limit)

    # First event: citations
    citations_data = [c.model_dump(mode="json") for c in citations]
    yield f"event: citations\ndata: {json.dumps(citations_data)}\n\n"

    if not chunks:
        yield f"event: token\ndata: {json.dumps(INSUFFICIENT_EVIDENCE_MSG)}\n\n"
        yield "event: done\ndata: {}\n\n"
        return

    prompt = _build_prompt(request.question, chunks, request.limit)
    provider = get_llm_provider()

    # Stream tokens
    for token in provider.stream(prompt):
        yield f"event: token\ndata: {json.dumps(token)}\n\n"

    # Final done event
    yield "event: done\ndata: {}\n\n"