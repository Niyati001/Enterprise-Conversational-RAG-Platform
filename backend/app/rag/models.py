import uuid

from pydantic import BaseModel, Field

from app.search.router import SearchMode


class AskRequest(BaseModel):
    tenant_id: uuid.UUID
    question: str = Field(min_length=1)
    limit: int = Field(default=5, ge=1, le=20)
    mode: SearchMode = "hybrid"
    doc_type: str | None = None
    version_id: uuid.UUID | None = None
    stream: bool = False


class Citation(BaseModel):
    index: int
    chunk_id: uuid.UUID
    version_id: uuid.UUID
    document_id: uuid.UUID
    title: str
    clause_path: str
    snippet: str
    score: float


class AskResponse(BaseModel):
    answer: str
    citations: list[Citation]
    insufficient_evidence: bool