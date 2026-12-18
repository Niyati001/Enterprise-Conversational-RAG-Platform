"""Pydantic schemas for impact analysis API."""

from datetime import datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

# --- Enums ---

class ChangeStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class ImpactStatus(StrEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    DISMISSED = "dismissed"
    PARTIALLY_DISMISSED = "partially-dismissed"


class ConfidenceLevel(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class AuditAction(StrEnum):
    CONFIRMED = "confirmed"
    DISMISSED = "dismissed"
    DIFF_GENERATED = "diff-generated"
    ANALYSIS_STARTED = "analysis-started"
    ANALYSIS_COMPLETED = "analysis-completed"
    ANALYSIS_FAILED = "analysis-failed"


# --- Request/Response Schemas ---

class RegulatoryChangeBase(BaseModel):
    amendment_id: str = Field(..., max_length=255)
    source_url: str | None = Field(None, max_length=1024)
    source_document_id: UUID | None = None
    version_from: str = Field(..., max_length=100)
    version_to: str = Field(..., max_length=100)
    effective_date: datetime
    title: str = Field(..., max_length=500)
    description: str | None = None


class RegulatoryChangeCreate(RegulatoryChangeBase):
    affected_clauses: list[dict] = Field(default_factory=list)


class RegulatoryChangeUpdate(BaseModel):
    status: ChangeStatus | None = None
    affected_clauses: list[dict] | None = None
    error_message: str | None = None
    processing_started_at: datetime | None = None
    processing_completed_at: datetime | None = None


class RegulatoryChangeResponse(RegulatoryChangeBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    status: ChangeStatus
    affected_clauses: list[dict]
    error_message: str | None
    processing_started_at: datetime | None
    processing_completed_at: datetime | None
    created_at: datetime
    updated_at: datetime

    # Computed fields
    affected_clause_count: int = 0


class RegulatoryChangeListResponse(BaseModel):
    items: list[RegulatoryChangeResponse]
    total: int
    page: int
    page_size: int


# --- Impact Finding Schemas ---

class ImpactFindingBase(BaseModel):
    regulatory_clause_ref: str = Field(..., max_length=100)
    regulatory_clause_title: str = Field(..., max_length=500)
    regulatory_change_type: str = Field(..., max_length=50)
    regulatory_old_text: str
    regulatory_new_text: str
    policy_document_id: UUID
    policy_clause_id: UUID | None = None
    policy_title: str = Field(..., max_length=500)
    policy_clause_path: str = Field(..., max_length=500)
    policy_clause_text: str
    rationale: str
    confidence: ConfidenceLevel
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    matched_chunk_ids: list[UUID] = Field(default_factory=list)
    search_mode: str = Field(..., max_length=50)
    search_scores: dict = Field(default_factory=dict)


class ImpactFindingCreate(ImpactFindingBase):
    status: ImpactStatus = ImpactStatus.PENDING


class ImpactFindingUpdate(BaseModel):
    status: ImpactStatus | None = None
    review_notes: str | None = None


class ImpactFindingResponse(ImpactFindingBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    regulatory_change_id: UUID
    status: ImpactStatus
    reviewed_by: UUID | None
    reviewed_at: datetime | None
    review_notes: str | None
    created_at: datetime
    updated_at: datetime


class ImpactFindingListResponse(BaseModel):
    items: list[ImpactFindingResponse]
    total: int
    page: int
    page_size: int


# --- Audit Event Schemas ---

class AuditEventBase(BaseModel):
    action: AuditAction
    target_type: str = Field(..., max_length=50)
    target_id: str = Field(..., max_length=255)
    target_ref: str = Field(..., max_length=500)
    details: str
    version_from: str | None = Field(None, max_length=100)
    version_to: str | None = Field(None, max_length=100)
    metadata: dict = Field(default_factory=dict)


class AuditEventCreate(AuditEventBase):
    pass


class AuditEventResponse(AuditEventBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    regulatory_change_id: UUID
    impact_finding_id: UUID | None
    actor_id: UUID | None
    actor_name: str
    timestamp: datetime


class AuditEventListResponse(BaseModel):
    items: list[AuditEventResponse]
    total: int
    page: int
    page_size: int


# --- Impact Analysis Request/Response ---

class ImpactAnalyzeRequest(BaseModel):
    """Request to analyze a regulatory change against internal policies."""

    regulatory_change_id: UUID
    search_mode: Literal["hybrid", "fts", "vector"] = "hybrid"
    top_k: int = Field(default=20, ge=1, le=100)
    confidence_threshold: float = Field(default=0.5, ge=0.0, le=1.0)
    force_reanalyze: bool = False


class ImpactAnalyzeResponse(BaseModel):
    regulatory_change_id: UUID
    status: ChangeStatus
    findings_created: int
    processing_time_ms: int
    message: str


# --- Review Action Schemas ---

class ReviewActionRequest(BaseModel):
    """Request to confirm or dismiss an impact finding."""

    action: Literal["confirm", "dismiss"]
    review_notes: str | None = None
    actor_name: str = "Current User"


class ReviewActionResponse(BaseModel):
    finding_id: UUID
    status: ImpactStatus
    message: str
    audit_event_id: UUID


# --- Diff Line Schema (for frontend diff rendering) ---

class DiffLine(BaseModel):
    type: Literal["added", "removed", "unchanged"]
    content: str
    line_number: int


class ClauseDiffResponse(BaseModel):
    """Response containing diff for a specific clause."""

    regulatory_change_id: UUID
    clause_id: str
    old_text: str
    new_text: str
    diff_lines: list[DiffLine]
    version_from: str
    version_to: str