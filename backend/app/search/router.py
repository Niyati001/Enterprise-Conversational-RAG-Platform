import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db, set_tenant_context
from app.search.models import SearchResponse
from app.search.service import search_chunks

router = APIRouter(prefix="/search", tags=["search"])

DbSession = Annotated[Session, Depends(get_db)]
SearchMode = Literal["fts", "vector", "hybrid"]


@router.get("", response_model=SearchResponse)
def search(
    tenant_id: Annotated[uuid.UUID, Query(description="Tenant ID")],
    q: Annotated[str, Query(min_length=1, description="Search query")],
    limit: Annotated[int, Query(ge=1, le=50, description="Max results")] = 10,
    offset: Annotated[int, Query(ge=0, description="Pagination offset")] = 0,
    doc_type: Annotated[str | None, Query(description="Filter by document type")] = None,
    version_id: Annotated[uuid.UUID | None, Query(description="Filter by document version")] = None,
    mode: Annotated[SearchMode, Query(description="Search mode")] = "hybrid",
    db: DbSession = None,
) -> SearchResponse:
    # Set RLS context for tenant isolation
    set_tenant_context(db, tenant_id)

    results, total = search_chunks(
        db=db,
        tenant_id=tenant_id,
        query=q,
        limit=limit,
        offset=offset,
        doc_type=doc_type,
        version_id=version_id,
        mode=mode,
    )
    return SearchResponse(results=results, total=total, limit=limit, offset=offset)

