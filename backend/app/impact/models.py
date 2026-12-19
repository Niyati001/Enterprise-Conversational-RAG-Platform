"""Impact analysis models for regulatory change impact review."""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Optional
from uuid import uuid4

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base

if TYPE_CHECKING:
    from app.documents.models import Clause, Document


class ChangeStatus(StrEnum):
    """Status of a regulatory change."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class ImpactStatus(StrEnum):
    """Status of an impact finding."""

    PENDING = "pending"
    CONFIRMED = "confirmed"
    DISMISSED = "dismissed"
    PARTIALLY_DISMISSED = "partially-dismissed"


class ConfidenceLevel(StrEnum):
    """Confidence level for impact findings."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class AuditAction(StrEnum):
    """Type of audit action."""

    CONFIRMED = "confirmed"
    DISMISSED = "dismissed"
    DIFF_GENERATED = "diff-generated"
    ANALYSIS_STARTED = "analysis-started"
    ANALYSIS_COMPLETED = "analysis-completed"
    ANALYSIS_FAILED = "analysis-failed"


class RegulatoryChange(Base):
    """Regulatory change detected from external sources."""

    __tablename__ = "regulatory_changes"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)

    # Source identification
    amendment_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    source_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("documents.id"), nullable=True, index=True
    )

    # Version info
    version_from: Mapped[str] = mapped_column(String(100), nullable=False)
    version_to: Mapped[str] = mapped_column(String(100), nullable=False)
    effective_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    # Metadata
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=ChangeStatus.PENDING.value
    )

    # Extracted clause changes (JSON array of AffectedClause)
    affected_clauses: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)

    # Processing metadata
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    processing_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    processing_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Relationships
    findings: Mapped[list["ImpactFinding"]] = relationship(
        "ImpactFinding", back_populates="regulatory_change", cascade="all, delete-orphan"
    )
    audit_events: Mapped[list["AuditEvent"]] = relationship(
        "AuditEvent", back_populates="regulatory_change", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_regulatory_changes_tenant_status", "tenant_id", "status"),
        Index("ix_regulatory_changes_tenant_effective", "tenant_id", "effective_date"),
        Index("ix_regulatory_changes_amendment", "tenant_id", "amendment_id", unique=True),
    )


class ImpactFinding(Base):
    """Impact finding linking a regulatory clause change to an internal policy clause."""

    __tablename__ = "impact_findings"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    regulatory_change_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("regulatory_changes.id"), nullable=False, index=True
    )

    # Regulatory clause reference
    regulatory_clause_ref: Mapped[str] = mapped_column(String(100), nullable=False)
    regulatory_clause_title: Mapped[str] = mapped_column(String(500), nullable=False)
    regulatory_change_type: Mapped[str] = mapped_column(String(50), nullable=False)
    regulatory_old_text: Mapped[str] = mapped_column(Text, nullable=False)
    regulatory_new_text: Mapped[str] = mapped_column(Text, nullable=False)

    # Impacted internal policy clause
    policy_document_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("documents.id"), nullable=False, index=True
    )
    policy_clause_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("clauses.id"), nullable=True, index=True
    )
    policy_title: Mapped[str] = mapped_column(String(500), nullable=False)
    policy_clause_path: Mapped[str] = mapped_column(String(500), nullable=False)
    policy_clause_text: Mapped[str] = mapped_column(Text, nullable=False)

    # Impact assessment
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence_score: Mapped[float] = mapped_column(nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=ImpactStatus.PENDING.value
    )

    # Search context (chunks that were used for matching)
    matched_chunk_ids: Mapped[list[uuid.UUID]] = mapped_column(JSON, default=list, nullable=False)
    search_mode: Mapped[str] = mapped_column(String(50), nullable=False)
    search_scores: Mapped[dict[str, float]] = mapped_column(JSON, default=dict, nullable=False)

    # Review metadata
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Relationships
    regulatory_change: Mapped["RegulatoryChange"] = relationship(
        "RegulatoryChange", back_populates="findings"
    )
    policy_document: Mapped["Document"] = relationship(
        "Document", foreign_keys=[policy_document_id]
    )
    policy_clause: Mapped[Optional["Clause"]] = relationship(
        "Clause", foreign_keys=[policy_clause_id]
    )
    audit_events: Mapped[list["AuditEvent"]] = relationship(
        "AuditEvent", back_populates="impact_finding", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_impact_findings_tenant_status", "tenant_id", "status"),
        Index("ix_impact_findings_tenant_change", "tenant_id", "regulatory_change_id"),
        Index("ix_impact_findings_policy_clause", "tenant_id", "policy_clause_id"),
        Index("ix_impact_findings_confidence", "tenant_id", "confidence"),
    )


class AuditEvent(Base):
    """Audit trail for all impact review actions."""

    __tablename__ = "audit_events"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    regulatory_change_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("regulatory_changes.id"), nullable=False, index=True
    )
    impact_finding_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("impact_findings.id"), nullable=True, index=True
    )

    # Actor
    actor_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    actor_name: Mapped[str] = mapped_column(String(255), nullable=False)

    # Action
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    target_type: Mapped[str] = mapped_column(String(50), nullable=False)
    target_id: Mapped[str] = mapped_column(String(255), nullable=False)
    target_ref: Mapped[str] = mapped_column(String(500), nullable=False)

    # Details
    details: Mapped[str] = mapped_column(Text, nullable=False)
    version_from: Mapped[str | None] = mapped_column(String(100), nullable=True)
    version_to: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Context (DB column name is "metadata_")
    metadata_: Mapped[dict[str, object]] = mapped_column(
        JSON, default=dict, nullable=False
    )

    # Timestamp
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    # Relationships
    regulatory_change: Mapped["RegulatoryChange"] = relationship(
        "RegulatoryChange", back_populates="audit_events"
    )
    impact_finding: Mapped[Optional["ImpactFinding"]] = relationship(
        "ImpactFinding", back_populates="audit_events"
    )

    @property
    def meta(self) -> dict[str, object]:
        """Alias for metadata_ to support Pydantic from_attributes."""
        return self.metadata_

    @meta.setter
    def meta(self, value: dict[str, object]) -> None:
        self.metadata_ = value

    __table_args__ = (
        Index("ix_audit_events_tenant_timestamp", "tenant_id", "timestamp"),
        Index("ix_audit_events_change_timestamp", "regulatory_change_id", "timestamp"),
        Index("ix_audit_events_finding_timestamp", "impact_finding_id", "timestamp"),
    )