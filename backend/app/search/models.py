import uuid

from pydantic import BaseModel


class SearchResult(BaseModel):
    chunk_id: uuid.UUID
    version_id: uuid.UUID
    document_id: uuid.UUID
    title: str
    doc_type: str
    clause_path: str
    snippet: str
    score: float
    text: str


class SearchResponse(BaseModel):
    results: list[SearchResult]
    total: int
    limit: int
    offset: int

