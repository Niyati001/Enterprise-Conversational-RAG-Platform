"""Shared enums for impact analysis module.

This module provides centralized enum definitions to avoid duplication
between SQLAlchemy models and Pydantic schemas.
"""

from enum import StrEnum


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