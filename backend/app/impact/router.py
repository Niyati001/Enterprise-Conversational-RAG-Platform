"""Impact analysis API router."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.db import get_db, set_tenant_context
from app.impact.schemas import (
    AuditEventListResponse,
    AuditEventResponse,
    ClauseDiffResponse,
    ImpactAnalyzeRequest,
    ImpactAnalyzeResponse,
    ImpactFindingListResponse,
    ImpactFindingResponse,
    ImpactFindingUpdate,
    RegulatoryChangeCreate,
    RegulatoryChangeListResponse,
    RegulatoryChangeResponse,
    RegulatoryChangeUpdate,
    ReviewActionRequest,
    ReviewActionResponse,
)
from app.impact.service import ImpactService

router = APIRouter(prefix="/impact", tags=["impact"])

DbSession = Annotated[Session, Depends(get_db)]


def get_impact_service(db: DbSession) -> ImpactService:
    """Dependency to get ImpactService instance."""
    return ImpactService(db)


ImpactServiceDep = Annotated[ImpactService, Depends(get_impact_service)]


# --- Regulatory Change Endpoints ---


@router.post(
    "/changes",
    response_model=RegulatoryChangeResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new regulatory change",
)
def create_regulatory_change(
    change_data: RegulatoryChangeCreate,
    tenant_id: Annotated[UUID, Query(description="Tenant ID")],
    user_id: Annotated[UUID | None, Query(description="User ID")] = None,
    service: ImpactServiceDep = None,  # type: ignore[assignment]
    db: DbSession = None,
) -> RegulatoryChangeResponse:
    """Create a new regulatory change record with affected clauses."""
    set_tenant_context(db, tenant_id)
    try:
        change = service.create_regulatory_change(
            tenant_id=tenant_id,
            amendment_id=change_data.amendment_id,
            version_from=change_data.version_from,
            version_to=change_data.version_to,
            effective_date=change_data.effective_date,
            title=change_data.title,
            description=change_data.description,
            source_url=change_data.source_url,
            source_document_id=change_data.source_document_id,
            affected_clauses=change_data.affected_clauses,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e)) from e

    # Add computed field
    response = RegulatoryChangeResponse.model_validate(change)
    response.affected_clause_count = len(change.affected_clauses or [])
    return response


@router.get(
    "/changes",
    response_model=RegulatoryChangeListResponse,
    summary="List regulatory changes",
)
def list_regulatory_changes(
    tenant_id: Annotated[UUID, Query(description="Tenant ID")],
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    service: ImpactServiceDep = None,  # type: ignore[assignment]
    db: DbSession = None,
) -> RegulatoryChangeListResponse:
    """List regulatory changes with optional status filter and pagination."""
    set_tenant_context(db, tenant_id)
    from app.impact.models import ChangeStatus

    status_enum = ChangeStatus(status_filter) if status_filter else None
    changes, total = service.list_regulatory_changes(
        tenant_id=tenant_id,
        status=status_enum,
        page=page,
        page_size=page_size,
    )

    items = []
    for change in changes:
        response = RegulatoryChangeResponse.model_validate(change)
        response.affected_clause_count = len(change.affected_clauses or [])
        items.append(response)

    return RegulatoryChangeListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get(
    "/changes/{change_id}",
    response_model=RegulatoryChangeResponse,
    summary="Get a regulatory change by ID",
)
def get_regulatory_change(
    change_id: UUID,
    tenant_id: Annotated[UUID, Query(description="Tenant ID")],
    service: ImpactServiceDep = None,  # type: ignore[assignment]
    db: DbSession = None,
) -> RegulatoryChangeResponse:
    """Get a regulatory change with its affected clauses."""
    set_tenant_context(db, tenant_id)
    change = service.get_regulatory_change(tenant_id, change_id)
    if not change:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Regulatory change not found"
        )

    response = RegulatoryChangeResponse.model_validate(change)
    response.affected_clause_count = len(change.affected_clauses or [])
    return response


@router.patch(
    "/changes/{change_id}",
    response_model=RegulatoryChangeResponse,
    summary="Update a regulatory change",
)
def update_regulatory_change(
    change_id: UUID,
    update_data: RegulatoryChangeUpdate,
    tenant_id: Annotated[UUID, Query(description="Tenant ID")],
    service: ImpactServiceDep = None,  # type: ignore[assignment]
    db: DbSession = None,
) -> RegulatoryChangeResponse:
    """Update a regulatory change (status, affected clauses, error message)."""
    set_tenant_context(db, tenant_id)
    change = service.update_regulatory_change(
        tenant_id=tenant_id,
        change_id=change_id,
        update_data=update_data.model_dump(exclude_unset=True),
    )
    if not change:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Regulatory change not found"
        )

    response = RegulatoryChangeResponse.model_validate(change)
    response.affected_clause_count = len(change.affected_clauses or [])
    return response


# --- Impact Analysis Endpoint ---


@router.post(
    "/analyze",
    response_model=ImpactAnalyzeResponse,
    summary="Analyze regulatory change impact against internal policies",
)
def analyze_impact(
    request: ImpactAnalyzeRequest,
    tenant_id: Annotated[UUID, Query(description="Tenant ID")],
    service: ImpactServiceDep = None,  # type: ignore[assignment]
    db: DbSession = None,
) -> ImpactAnalyzeResponse:
    """Run impact analysis for a regulatory change against tenant's policy documents."""
    set_tenant_context(db, tenant_id)
    try:
        return service.analyze_impact(tenant_id, request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Analysis failed: {str(e)}"
        ) from e


# --- Impact Finding Endpoints ---


@router.get(
    "/findings",
    response_model=ImpactFindingListResponse,
    summary="List impact findings",
)
def list_impact_findings(
    tenant_id: Annotated[UUID, Query(description="Tenant ID")],
    regulatory_change_id: Annotated[UUID | None, Query()] = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    confidence_filter: Annotated[str | None, Query(alias="confidence")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    service: ImpactServiceDep = None,  # type: ignore[assignment]
    db: DbSession = None,
) -> ImpactFindingListResponse:
    """List impact findings with optional filters."""
    set_tenant_context(db, tenant_id)
    from app.impact.models import ConfidenceLevel, ImpactStatus

    status_enum = ImpactStatus(status_filter) if status_filter else None
    confidence_enum = ConfidenceLevel(confidence_filter) if confidence_filter else None

    findings, total = service.list_impact_findings(
        tenant_id=tenant_id,
        regulatory_change_id=regulatory_change_id,
        status=status_enum,
        confidence=confidence_enum,
        page=page,
        page_size=page_size,
    )

    return ImpactFindingListResponse(
        items=[ImpactFindingResponse.model_validate(f) for f in findings],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/findings/{finding_id}",
    response_model=ImpactFindingResponse,
    summary="Get an impact finding by ID",
)
def get_impact_finding(
    finding_id: UUID,
    tenant_id: Annotated[UUID, Query(description="Tenant ID")],
    service: ImpactServiceDep = None,  # type: ignore[assignment]
    db: DbSession = None,
) -> ImpactFindingResponse:
    """Get an impact finding by ID."""
    set_tenant_context(db, tenant_id)
    finding = service.get_impact_finding(tenant_id, finding_id)
    if not finding:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Impact finding not found"
        )
    return ImpactFindingResponse.model_validate(finding)


@router.post(
    "/findings/{finding_id}/review",
    response_model=ReviewActionResponse,
    summary="Confirm or dismiss an impact finding",
)
def review_finding(
    finding_id: UUID,
    request: ReviewActionRequest,
    tenant_id: Annotated[UUID, Query(description="Tenant ID")],
    user_id: Annotated[UUID | None, Query(description="User ID")] = None,
    service: ImpactServiceDep = None,  # type: ignore[assignment]
    db: DbSession = None,
) -> ReviewActionResponse:
    """Confirm or dismiss an impact finding with audit trail."""
    set_tenant_context(db, tenant_id)
    try:
        return service.review_finding(tenant_id, finding_id, request, actor_id=user_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e


@router.patch(
    "/findings/{finding_id}",
    response_model=ImpactFindingResponse,
    summary="Update an impact finding (status, review notes)",
)
def update_finding(
    finding_id: UUID,
    update_data: ImpactFindingUpdate,
    tenant_id: Annotated[UUID, Query(description="Tenant ID")],
    service: ImpactServiceDep = None,  # type: ignore[assignment]
    db: DbSession = None,
) -> ImpactFindingResponse:
    """Update an impact finding's status or review notes."""
    set_tenant_context(db, tenant_id)
    finding = service.get_impact_finding(tenant_id, finding_id)
    if not finding:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Impact finding not found"
        )

    update_dict = update_data.model_dump(exclude_unset=True)
    for key, value in update_dict.items():
        setattr(finding, key, value)

    finding.updated_at = finding.updated_at  # trigger update
    service.session.commit()
    service.session.refresh(finding)

    return ImpactFindingResponse.model_validate(finding)


# --- Clause Diff Endpoint ---


@router.get(
    "/changes/{change_id}/clauses/{clause_id}/diff",
    response_model=ClauseDiffResponse,
    summary="Get diff for a specific clause",
)
def get_clause_diff(
    change_id: UUID,
    clause_id: str,
    tenant_id: Annotated[UUID, Query(description="Tenant ID")],
    service: ImpactServiceDep = None,  # type: ignore[assignment]
    db: DbSession = None,
) -> ClauseDiffResponse:
    """Get side-by-side or unified diff for a regulatory clause."""
    set_tenant_context(db, tenant_id)
    diff = service.get_clause_diff(tenant_id, change_id, clause_id)
    if not diff:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Clause not found in regulatory change",
        )
    return diff


# --- Audit Event Endpoints ---


@router.get(
    "/audit",
    response_model=AuditEventListResponse,
    summary="List audit events",
)
def list_audit_events(
    tenant_id: Annotated[UUID, Query(description="Tenant ID")],
    regulatory_change_id: Annotated[UUID | None, Query()] = None,
    impact_finding_id: Annotated[UUID | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
    service: ImpactServiceDep = None,  # type: ignore[assignment]
    db: DbSession = None,
) -> AuditEventListResponse:
    """List audit events with optional filters."""
    set_tenant_context(db, tenant_id)
    events, total = service.list_audit_events(
        tenant_id=tenant_id,
        regulatory_change_id=regulatory_change_id,
        impact_finding_id=impact_finding_id,
        page=page,
        page_size=page_size,
    )

    return AuditEventListResponse(
        items=[AuditEventResponse.model_validate(e) for e in events],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/audit/{event_id}",
    response_model=AuditEventResponse,
    summary="Get an audit event by ID",
)
def get_audit_event(
    event_id: UUID,
    tenant_id: Annotated[UUID, Query(description="Tenant ID")],
    service: ImpactServiceDep = None,  # type: ignore[assignment]
    db: DbSession = None,
) -> AuditEventResponse:
    """Get an audit event by ID."""
    set_tenant_context(db, tenant_id)
    from sqlalchemy import and_

    from app.impact.models import AuditEvent

    event = service.session.query(AuditEvent).where(
        and_(
            AuditEvent.tenant_id == tenant_id,
            AuditEvent.id == event_id,
        )
    ).first()
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audit event not found")
    return AuditEventResponse.model_validate(event)