"""Impact analysis service for regulatory change impact review."""

import difflib
import logging
import re
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session, selectinload

from app.documents.models import Chunk, Clause, Document, DocumentVersion
from app.impact.enums import AuditAction, ChangeStatus, ConfidenceLevel, ImpactStatus
from app.impact.models import AuditEvent, ImpactFinding, RegulatoryChange
from app.impact.schemas import (
    ClauseDiffResponse,
    DiffLine,
    ImpactAnalyzeRequest,
    ImpactAnalyzeResponse,
    ReviewActionRequest,
    ReviewActionResponse,
)
from app.search.service import search_chunks

logger = logging.getLogger(__name__)


class ImpactService:
    """Service for analyzing regulatory changes against internal policies."""

    def __init__(self, session: Session):
        self.session = session

    # --- Regulatory Change CRUD ---

    def create_regulatory_change(
        self,
        tenant_id: UUID,
        amendment_id: str,
        version_from: str,
        version_to: str,
        effective_date: datetime,
        title: str,
        description: str | None = None,
        source_url: str | None = None,
        source_document_id: UUID | None = None,
        affected_clauses: list[dict[str, Any]] | None = None,
    ) -> RegulatoryChange:
        """Create a new regulatory change record."""
        # Check for duplicate amendment_id per tenant
        existing = self.session.execute(
            select(RegulatoryChange).where(
                and_(
                    RegulatoryChange.tenant_id == tenant_id,
                    RegulatoryChange.amendment_id == amendment_id,
                )
            )
        ).scalar_one_or_none()
        if existing:
            raise ValueError(
                f"Regulatory change with amendment_id '{amendment_id}' "
                f"already exists for this tenant"
            )

        change_id = uuid4()
        change = RegulatoryChange(
            id=change_id,
            tenant_id=tenant_id,
            amendment_id=amendment_id,
            source_url=source_url,
            source_document_id=source_document_id,
            version_from=version_from,
            version_to=version_to,
            effective_date=effective_date,
            title=title,
            description=description,
            affected_clauses=affected_clauses or [],
            status=ChangeStatus.PENDING,
        )
        self.session.add(change)
        self.session.flush()

        # Create audit event
        self._create_audit_event(
            tenant_id=tenant_id,
            regulatory_change_id=change.id,
            action=AuditAction.ANALYSIS_STARTED,
            target_type="change",
            target_id=str(change.id),
            target_ref=f"{change.amendment_id} - {change.title}",
            details=f"Regulatory change created: {change.amendment_id}",
            actor_name="System",
            version_from=change.version_from,
            version_to=change.version_to,
        )

        self.session.commit()
        self.session.refresh(change)
        return change

    def get_regulatory_change(self, tenant_id: UUID, change_id: UUID) -> RegulatoryChange | None:
        """Get a regulatory change by ID."""
        result = self.session.execute(
            select(RegulatoryChange)
            .options(selectinload(RegulatoryChange.findings))
            .where(and_(RegulatoryChange.tenant_id == tenant_id, RegulatoryChange.id == change_id))
        )
        return result.scalar_one_or_none()

    def list_regulatory_changes(
        self,
        tenant_id: UUID,
        status: ChangeStatus | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[RegulatoryChange], int]:
        """List regulatory changes with pagination."""
        query = select(RegulatoryChange).where(RegulatoryChange.tenant_id == tenant_id)
        if status:
            query = query.where(RegulatoryChange.status == status)

        # Count total
        count_query = select(func.count()).select_from(query.subquery())
        total = self.session.execute(count_query).scalar_one()

        # Paginate
        query = query.order_by(RegulatoryChange.created_at.desc())
        query = query.offset((page - 1) * page_size).limit(page_size)

        result = self.session.execute(query)
        return list(result.scalars().all()), total

    def update_regulatory_change(
        self, tenant_id: UUID, change_id: UUID, update_data: dict[str, Any]
    ) -> RegulatoryChange | None:
        """Update a regulatory change."""
        change = self.get_regulatory_change(tenant_id, change_id)
        if not change:
            return None

        for key, value in update_data.items():
            if hasattr(change, key):
                setattr(change, key, value)

        change.updated_at = datetime.now(UTC)
        self.session.commit()
        self.session.refresh(change)
        return change

    # --- Impact Analysis ---

    def analyze_impact(
        self, tenant_id: UUID, request: ImpactAnalyzeRequest
    ) -> ImpactAnalyzeResponse:
        """Analyze a regulatory change against internal policy documents."""
        start_time = datetime.now(UTC)

        # Get the regulatory change
        change = self.get_regulatory_change(tenant_id, request.regulatory_change_id)
        if not change:
            raise ValueError(f"Regulatory change {request.regulatory_change_id} not found")

        # Check if already analyzed (unless forced)
        if change.status == ChangeStatus.COMPLETED and not request.force_reanalyze:
            existing_findings = self._count_findings(tenant_id, change.id)
            return ImpactAnalyzeResponse(
                regulatory_change_id=change.id,
                status=ChangeStatus(change.status),
                findings_created=existing_findings,
                processing_time_ms=0,
                message="Already analyzed. Use force_reanalyze=true to re-run.",
            )

        # Update status to processing
        change.status = ChangeStatus.PROCESSING
        change.processing_started_at = start_time
        self.session.commit()

        try:
            # Process each affected clause
            findings_created = 0
            affected_clauses = change.affected_clauses or []

            for clause_data in affected_clauses:
                # Only analyze modified/added clauses (skip removed)
                if clause_data.get("change_type") == "removed":
                    continue

                clause_findings = self._analyze_clause(
                    tenant_id=tenant_id,
                    change=change,
                    clause_data=clause_data,
                    search_mode=request.search_mode,
                    top_k=request.top_k,
                    confidence_threshold=request.confidence_threshold,
                )
                findings_created += len(clause_findings)

            # Update change status
            change.status = ChangeStatus.COMPLETED
            change.processing_completed_at = datetime.now(UTC)

            # Create completion audit event
            self._create_audit_event(
                tenant_id=tenant_id,
                regulatory_change_id=change.id,
                action=AuditAction.ANALYSIS_COMPLETED,
                target_type="change",
                target_id=str(change.id),
                target_ref=f"{change.amendment_id} - {change.title}",
                details=f"Impact analysis completed. {findings_created} findings created.",
                actor_name="System",
                version_from=change.version_from,
                version_to=change.version_to,
                metadata={"findings_created": findings_created, "search_mode": request.search_mode},
            )

            self.session.commit()

            processing_time = int((datetime.now(UTC) - start_time).total_seconds() * 1000)
            return ImpactAnalyzeResponse(
                regulatory_change_id=change.id,
                status=change.status,
                findings_created=findings_created,
                processing_time_ms=processing_time,
                message=f"Analysis complete. {findings_created} impact findings created.",
            )

        except Exception as e:
            logger.exception("Impact analysis failed")
            change.status = ChangeStatus.FAILED
            change.error_message = str(e)
            change.processing_completed_at = datetime.now(UTC)

            self._create_audit_event(
                tenant_id=tenant_id,
                regulatory_change_id=change.id,
                action=AuditAction.ANALYSIS_FAILED,
                target_type="change",
                target_id=str(change.id),
                target_ref=f"{change.amendment_id} - {change.title}",
                details=f"Impact analysis failed: {str(e)}",
                actor_name="System",
                version_from=change.version_from,
                version_to=change.version_to,
                metadata={"error": str(e)},
            )

            self.session.commit()
            raise

    def _analyze_clause(
        self,
        tenant_id: UUID,
        change: RegulatoryChange,
        clause_data: dict[str, Any],
        search_mode: str,
        top_k: int,
        confidence_threshold: float,
    ) -> list[ImpactFinding]:
        """Analyze a single regulatory clause against internal policies."""
        regulatory_clause_ref = clause_data.get("clause_ref", "")
        regulatory_clause_title = clause_data.get("clause_title", "")
        regulatory_change_type = clause_data.get("change_type", "modified")
        regulatory_old_text = clause_data.get("old_text", "")
        regulatory_new_text = clause_data.get("new_text", "")

        # Search for matching policy clauses using hybrid search
        # Extract key terms from the regulatory text for better search
        search_query = self._extract_search_terms(regulatory_new_text or regulatory_old_text)
        if not search_query.strip():
            return []


        search_results, _ = search_chunks(
            db=self.session,
            tenant_id=tenant_id,
            query=search_query,
            mode=search_mode,  # type: ignore[arg-type]
            limit=top_k,
        )

        findings = []
        for result in search_results:
            # Get the chunk from database
            chunk = self.session.get(Chunk, result.chunk_id)
            if not chunk:
                continue

            # Get the document through the version
            version = self.session.get(DocumentVersion, chunk.version_id)
            if not version:
                continue
            document = self.session.get(Document, version.document_id)
            if not document:
                continue

            # Find the clause this chunk belongs to
            policy_clause = self.session.get(Clause, chunk.clause_id)
            if not policy_clause or policy_clause.tenant_id != tenant_id:
                policy_clause = None

            # Calculate confidence based on search score
            # search_chunks returns a combined RRF score in result.score
            rrf_score = result.score or 0.0
            # Normalize to 0-1 range (RRF scores are typically small)
            normalized_confidence = min(rrf_score * 10, 1.0)

            if normalized_confidence < confidence_threshold:
                continue

            confidence_level = self._score_to_confidence(normalized_confidence)

            # Create impact finding with explicit UUID
            finding_id = uuid4()
            finding = ImpactFinding(
                id=finding_id,
                tenant_id=tenant_id,
                regulatory_change_id=change.id,
                regulatory_clause_ref=regulatory_clause_ref,
                regulatory_clause_title=regulatory_clause_title,
                regulatory_change_type=regulatory_change_type,
                regulatory_old_text=regulatory_old_text,
                regulatory_new_text=regulatory_new_text,
                policy_document_id=document.id,
                policy_clause_id=policy_clause.id if policy_clause else None,
                policy_title=document.title,
                policy_clause_path=policy_clause.path if policy_clause else "Unknown",
                policy_clause_text=chunk.text,
                rationale=self._generate_rationale(
                    regulatory_clause_ref, regulatory_new_text, document.title, policy_clause
                ),
                confidence=confidence_level,
                confidence_score=normalized_confidence,
                matched_chunk_ids=[str(chunk.id)],
                search_mode=search_mode,
                search_scores={
                    "rrf_score": rrf_score,
                },
                status=ImpactStatus.PENDING,
            )
            self.session.add(finding)
            findings.append(finding)

            # Create diff-generated audit event
            self._create_audit_event(
                tenant_id=tenant_id,
                regulatory_change_id=change.id,
                impact_finding_id=finding.id,
                action=AuditAction.DIFF_GENERATED,
                target_type="clause",
                target_id=regulatory_clause_ref,
                target_ref=(
                    f"{regulatory_clause_ref} → {document.title} "
                    f"({policy_clause.path if policy_clause else 'Unknown'})"
                ),
                details=(
                    f"Potential impact detected: {regulatory_clause_ref} "
                    f"may affect {document.title}"
                ),
                actor_name="System",
                version_from=change.version_from,
                version_to=change.version_to,
                metadata={
                    "confidence_score": normalized_confidence,
                    "confidence_level": confidence_level.value,
                    "search_mode": search_mode,
                    "chunk_id": str(chunk.id),
                },
            )

        self.session.flush()
        return findings

    def _score_to_confidence(self, score: float) -> ConfidenceLevel:
        """Convert normalized score to confidence level."""
        if score >= 0.8:
            return ConfidenceLevel.HIGH
        elif score >= 0.5:
            return ConfidenceLevel.MEDIUM
        else:
            return ConfidenceLevel.LOW

    def _extract_search_terms(self, text: str) -> str:
        """Extract key terms from text for search query."""
        # Stop words to exclude
        stop_words = {
            "the",
            "a",
            "an",
            "and",
            "or",
            "but",
            "in",
            "on",
            "at",
            "to",
            "for",
            "of",
            "with",
            "by",
            "from",
            "as",
            "is",
            "was",
            "were",
            "be",
            "been",
            "being",
            "have",
            "has",
            "had",
            "do",
            "does",
            "did",
            "will",
            "would",
            "could",
            "should",
            "may",
            "might",
            "must",
            "shall",
            "can",
            "cannot",
            "this",
            "that",
            "these",
            "those",
            "it",
            "its",
            "they",
            "them",
            "their",
            "we",
            "us",
            "our",
            "you",
            "your",
            "he",
            "him",
            "his",
            "she",
            "her",
            "i",
            "me",
            "my",
            "mine",
            "am",
            "are",
            "not",
            "no",
            "yes",
            "so",
            "if",
            "then",
            "than",
            "when",
            "where",
            "why",
            "how",
            "what",
            "which",
            "who",
            "whom",
            "whose",
            "there",
            "here",
            "all",
            "any",
            "each",
            "every",
            "some",
            "such",
            "only",
            "own",
            "same",
            "other",
            "another",
            "more",
            "most",
            "less",
            "least",
            "very",
            "too",
            "just",
            "now",
            "also",
            "even",
            "still",
            "already",
            "yet",
            "ever",
            "never",
            "always",
            "often",
            "sometimes",
            "rarely",
        }
        # Generic words that are unlikely to be in document indexes
        generic_words = {
            "appropriate",
            "protection",
            "requirements",
            "required",
            "require",
            "ensure",
            "ensuring",
            "maintain",
            "maintaining",
            "provide",
            "providing",
            "establish",
            "establishing",
            "implement",
            "implementing",
            "comply",
            "compliance",
            "complying",
            "adhere",
            "adhering",
            "follow",
            "following",
            "meet",
            "meeting",
            "satisfy",
            "satisfying",
            "fulfill",
            "fulfilling",
            "apply",
            "applying",
            "applicable",
            "relevant",
            "relevance",
            "related",
            "relating",
            "concern",
            "concerning",
            "regard",
            "regarding",
            "respect",
            "respecting",
            "subject",
            "subjecting",
            "include",
            "including",
            "contain",
            "containing",
            "cover",
            "covering",
            "address",
            "addressing",
            "deal",
            "dealing",
            "handle",
            "handling",
            "manage",
            "managing",
            "control",
            "controlling",
            "monitor",
            "monitoring",
            "review",
            "reviewing",
            "assess",
            "assessing",
            "evaluate",
            "evaluating",
            "verify",
            "verifying",
            "confirm",
            "confirming",
            "validate",
            "validating",
            "check",
            "checking",
            "test",
            "testing",
            "audit",
            "auditing",
            "inspect",
            "inspecting",
            "examine",
            "examining",
            "investigate",
            "investigating",
            "analyze",
            "analyzing",
            "determine",
            "determining",
            "identify",
            "identifying",
            "detect",
            "detecting",
            "discover",
            "discovering",
            "find",
            "finding",
            "locate",
            "locating",
            "obtain",
            "obtaining",
            "receive",
            "receiving",
            "collect",
            "collecting",
            "gather",
            "gathering",
            "store",
            "storing",
            "retain",
            "retaining",
            "keep",
            "keeping",
            "preserve",
            "preserving",
            "secure",
            "securing",
            "protect",
            "protecting",
            "safeguard",
            "safeguarding",
            "prevent",
            "preventing",
            "mitigate",
            "mitigating",
            "reduce",
            "reducing",
            "minimize",
            "minimizing",
            "limit",
            "limiting",
            "restrict",
            "restricting",
            "govern",
            "governing",
            "regulate",
            "regulating",
            "authorize",
            "authorizing",
            "permit",
            "permitting",
            "allow",
            "allowing",
            "enable",
            "enabling",
            "facilitate",
            "facilitating",
            "support",
            "supporting",
            "assist",
            "assisting",
            "help",
            "helping",
            "guide",
            "guiding",
            "advise",
            "advising",
            "recommend",
            "recommending",
            "suggest",
            "suggesting",
            "propose",
            "proposing",
            "requiring",
            "mandate",
            "mandating",
            "oblige",
            "obliging",
            "compel",
            "compelling",
            "force",
            "forcing",
            "guarantee",
            "guaranteeing",
            "warrant",
            "warranting",
            "certify",
            "certifying",
            "approve",
            "approving",
            "license",
            "licensing",
            "register",
            "registering",
            "notify",
            "notifying",
            "inform",
            "informing",
            "disclose",
            "disclosing",
            "report",
            "reporting",
            "document",
            "documenting",
            "record",
            "recording",
            "archive",
            "archiving",
            "backup",
            "backing",
            "recover",
            "recovering",
            "restore",
            "restoring",
            "destroy",
            "destroying",
            "delete",
            "deleting",
            "remove",
            "removing",
            "erase",
            "erasing",
            "purge",
            "purging",
        }
        words = re.findall(r"\b[a-zA-Z]{4,}\b", text.lower())  # Min 4 chars
        key_terms = [w for w in words if w not in stop_words and w not in generic_words]
        # Limit to top 8 terms to avoid overly long AND queries
        return " ".join(key_terms[:8])

    def _generate_rationale(
        self,
        regulatory_ref: str,
        regulatory_text: str,
        policy_title: str,
        policy_clause: Clause | None,
    ) -> str:
        """Generate a rationale for the impact finding."""
        clause_ref = policy_clause.path if policy_clause else "Unknown clause"
        return (
            f"Regulatory clause {regulatory_ref} contains changes that may impact "
            f"internal policy '{policy_title}' at {clause_ref}. "
            f"The amended text introduces new requirements that could affect "
            f"compliance obligations in this policy section."
        )

    # --- Diff Computation ---

    def compute_diff(self, old_text: str, new_text: str) -> list[DiffLine]:
        """Compute a line-by-line diff between old and new text using difflib."""
        old_lines = old_text.split("\n")
        new_lines = new_text.split("\n")

        diff = difflib.unified_diff(old_lines, new_lines, lineterm="")
        diff_lines: list[DiffLine] = []
        line_number = 0

        for line in diff:
            if line.startswith("---") or line.startswith("+++") or line.startswith("@@"):
                continue
            elif line.startswith("-"):
                diff_lines.append(
                    DiffLine(type="removed", content=line[1:], line_number=line_number)
                )
            elif line.startswith("+"):
                diff_lines.append(
                    DiffLine(type="added", content=line[1:], line_number=line_number)
                )
            else:
                diff_lines.append(
                    DiffLine(type="unchanged", content=line, line_number=line_number)
                )
            line_number += 1

        return diff_lines

    def get_clause_diff(
        self, tenant_id: UUID, change_id: UUID, clause_id: str
    ) -> ClauseDiffResponse | None:
        """Get diff for a specific clause in a regulatory change."""
        change = self.get_regulatory_change(tenant_id, change_id)
        if not change:
            return None

        # Find the clause in affected_clauses
        clause_data = None
        for cl in change.affected_clauses:
            if cl.get("id") == clause_id or cl.get("clause_ref") == clause_id:
                clause_data = cl
                break

        if not clause_data:
            return None

        diff_lines = self.compute_diff(
            clause_data.get("old_text", ""),
            clause_data.get("new_text", ""),
        )

        return ClauseDiffResponse(
            regulatory_change_id=change.id,
            clause_id=clause_id,
            old_text=clause_data.get("old_text", ""),
            new_text=clause_data.get("new_text", ""),
            diff_lines=diff_lines,
            version_from=change.version_from,
            version_to=change.version_to,
        )

    # --- Impact Finding CRUD ---

    def get_impact_finding(self, tenant_id: UUID, finding_id: UUID) -> ImpactFinding | None:
        """Get an impact finding by ID."""
        result = self.session.execute(
            select(ImpactFinding).where(
                and_(ImpactFinding.tenant_id == tenant_id, ImpactFinding.id == finding_id)
            )
        )
        return result.scalar_one_or_none()

    def list_impact_findings(
        self,
        tenant_id: UUID,
        regulatory_change_id: UUID | None = None,
        status: ImpactStatus | None = None,
        confidence: ConfidenceLevel | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[ImpactFinding], int]:
        """List impact findings with filters."""
        query = select(ImpactFinding).where(ImpactFinding.tenant_id == tenant_id)

        if regulatory_change_id:
            query = query.where(ImpactFinding.regulatory_change_id == regulatory_change_id)
        if status:
            query = query.where(ImpactFinding.status == status)
        if confidence:
            query = query.where(ImpactFinding.confidence == confidence)

        count_query = select(func.count()).select_from(query.subquery())
        total = self.session.execute(count_query).scalar_one()

        query = query.order_by(ImpactFinding.created_at.desc())
        query = query.offset((page - 1) * page_size).limit(page_size)

        result = self.session.execute(query)
        return list(result.scalars().all()), total

    def review_finding(
        self,
        tenant_id: UUID,
        finding_id: UUID,
        request: ReviewActionRequest,
        actor_id: UUID | None = None,
    ) -> ReviewActionResponse:
        """Confirm or dismiss an impact finding."""
        finding = self.get_impact_finding(tenant_id, finding_id)
        if not finding:
            raise ValueError(f"Impact finding {finding_id} not found")

        # Update finding status
        new_status = (
            ImpactStatus.CONFIRMED if request.action == "confirm" else ImpactStatus.DISMISSED
        )
        finding.status = new_status
        finding.reviewed_by = actor_id
        finding.reviewed_at = datetime.now(UTC)
        finding.review_notes = request.review_notes
        finding.updated_at = datetime.now(UTC)

        # Create audit event
        audit_event = self._create_audit_event(
            tenant_id=tenant_id,
            regulatory_change_id=finding.regulatory_change_id,
            impact_finding_id=finding.id,
            action=(
                AuditAction.CONFIRMED if request.action == "confirm" else AuditAction.DISMISSED
            ),
            target_type="policy",
            target_id=str(finding.id),
            target_ref=(
                f"{finding.regulatory_clause_ref} → {finding.policy_title} "
                f"({finding.policy_clause_path})"
            ),
            details=request.review_notes
            or (
                f"{request.action.capitalize()}d policy impact: "
                f"{finding.policy_title} at {finding.policy_clause_path}"
            ),
            actor_name=request.actor_name,
            version_from=(
                finding.regulatory_change.version_from if finding.regulatory_change else None
            ),
            version_to=finding.regulatory_change.version_to if finding.regulatory_change else None,
            metadata={
                "confidence_score": finding.confidence_score,
                "confidence_level": finding.confidence,
                "search_mode": finding.search_mode,
            },
        )

        self.session.commit()
        self.session.refresh(finding)

        return ReviewActionResponse(
            finding_id=finding.id,
            status=finding.status,
            message=f"Finding {request.action}ed successfully",
            audit_event_id=audit_event.id,
        )

    # --- Audit Events ---

    def _create_audit_event(
        self,
        tenant_id: UUID,
        regulatory_change_id: UUID,
        action: AuditAction,
        target_type: str,
        target_id: str,
        target_ref: str,
        details: str,
        actor_name: str,
        version_from: str | None = None,
        version_to: str | None = None,
        impact_finding_id: UUID | None = None,
        actor_id: UUID | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> AuditEvent:
        """Create an audit event."""
        # Convert UUIDs in metadata to strings for JSON serialization
        sanitized_metadata: dict[str, Any] = {}
        if metadata:
            for key, value in metadata.items():
                if isinstance(value, UUID):
                    sanitized_metadata[key] = str(value)
                elif isinstance(value, dict):
                    # Recursively sanitize nested dicts
                    sanitized_metadata[key] = {
                        k: str(v) if isinstance(v, UUID) else v
                        for k, v in value.items()
                    }
                elif isinstance(value, list):
                    # Sanitize lists
                    sanitized_metadata[key] = [
                        str(v) if isinstance(v, UUID) else v for v in value
                    ]
                else:
                    sanitized_metadata[key] = value

        event = AuditEvent(
            id=uuid4(),
            tenant_id=tenant_id,
            regulatory_change_id=regulatory_change_id,
            impact_finding_id=impact_finding_id,
            actor_id=actor_id,
            actor_name=actor_name,
            action=action,
            target_type=target_type,
            target_id=target_id,
            target_ref=target_ref,
            details=details,
            version_from=version_from,
            version_to=version_to,
            metadata_=sanitized_metadata,
        )
        self.session.add(event)
        self.session.flush()
        return event

    def list_audit_events(
        self,
        tenant_id: UUID,
        regulatory_change_id: UUID | None = None,
        impact_finding_id: UUID | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[AuditEvent], int]:
        """List audit events with filters."""
        query = select(AuditEvent).where(AuditEvent.tenant_id == tenant_id)

        if regulatory_change_id:
            query = query.where(AuditEvent.regulatory_change_id == regulatory_change_id)
        if impact_finding_id:
            query = query.where(AuditEvent.impact_finding_id == impact_finding_id)

        count_query = select(func.count()).select_from(query.subquery())
        total = self.session.execute(count_query).scalar_one()

        query = query.order_by(AuditEvent.timestamp.desc())
        query = query.offset((page - 1) * page_size).limit(page_size)

        result = self.session.execute(query)
        return list(result.scalars().all()), total

    def _count_findings(self, tenant_id: UUID, change_id: UUID) -> int:
        """Count findings for a regulatory change."""
        result = self.session.execute(
            select(func.count(ImpactFinding.id)).where(
                and_(
                    ImpactFinding.tenant_id == tenant_id,
                    ImpactFinding.regulatory_change_id == change_id,
                )
            )
        )
        return result.scalar_one() or 0


def get_impact_service(db: Session) -> ImpactService:
    """Dependency to get ImpactService instance."""
    return ImpactService(db)