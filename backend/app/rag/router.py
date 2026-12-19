import json
from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.db import get_db, set_tenant_context
from app.rag.models import AskRequest, AskResponse
from app.rag.service import ask, ask_stream

router = APIRouter(prefix="/ask", tags=["rag"])

DbSession = Annotated[Session, Depends(get_db)]


@router.post("", response_model=AskResponse)
def ask_endpoint(
    request: AskRequest,
    db: DbSession,
) -> AskResponse:
    # Set RLS context for tenant isolation
    set_tenant_context(db, request.tenant_id)

    try:
        return ask(db, request)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.post("/stream")
def ask_stream_endpoint(
    request: AskRequest,
    db: DbSession,
) -> StreamingResponse:
    # Set RLS context for tenant isolation
    set_tenant_context(db, request.tenant_id)

    if not request.stream:
        raise HTTPException(status_code=400, detail="stream must be true for this endpoint")

    def event_generator() -> Iterator[str]:
        try:
            yield from ask_stream(db, request)
        except Exception as e:
            yield f"event: error\ndata: {json.dumps({'detail': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )