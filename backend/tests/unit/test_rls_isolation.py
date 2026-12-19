"""Adversarial cross-tenant test suite for PostgreSQL Row-Level Security.

These tests prove that database-enforced tenant isolation works correctly:
1. Seed data for Tenant A and Tenant B
2. Set app.current_tenant_id to Tenant A, run raw SQL without WHERE
   tenant_id - assert ONLY Tenant A rows
3. Repeat for all tenant-scoped tables
4. With context unset/empty, assert 0 rows returned (fail-closed)
5. Verify INSERT/UPDATE with Tenant B's tenant_id while context is
   Tenant A is rejected
"""

import uuid

import pytest
from sqlalchemy import text

from app.core.db import set_tenant_context
from app.documents.models import Chunk, Clause, Document, DocumentVersion
from app.impact.models import AuditEvent, ImpactFinding, RegulatoryChange

# Use fixed UUIDs for reproducible tests
TENANT_A = uuid.UUID("11111111-1111-1111-1111-111111111111")
TENANT_B = uuid.UUID("22222222-2222-2222-2222-222222222222")


def _seed_tenant_data(db, tenant_id: uuid.UUID, suffix: str = "") -> dict:
    """Seed documents, chunks, regulatory changes, and impact findings for a tenant."""
    # Create document
    doc = Document(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        doc_type="regulation",
        title=f"Test Document {str(tenant_id)[:8]}{suffix}",
    )
    db.add(doc)
    db.flush()

    # Create document version
    version = DocumentVersion(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        document_id=doc.id,
        version_no=1,
        content_hash=f"abc123_{str(tenant_id)[:8]}{suffix}",
        storage_key=f"{tenant_id}/abc123/test.pdf",
        status="READY",
    )
    db.add(version)
    db.flush()

    # Create clause
    clause = Clause(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        version_id=version.id,
        path="1.1",
        text="This clause covers data protection requirements for personal data processing.",
        order_index=1,
    )
    db.add(clause)
    db.flush()

    # Create chunk
    chunk = Chunk(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        version_id=version.id,
        clause_id=clause.id,
        text=(
            "Personal data must be processed lawfully, fairly, and transparently. "
            "Controllers must implement appropriate technical and organizational measures."
        ),
        token_count=25,
        search_vector=text(
            "to_tsvector('english', 'personal data process lawful fair "
            "transparent controller implement technical organizational measure')"
        ),
    )
    db.add(chunk)
    db.flush()

    # Create regulatory change
    reg_change = RegulatoryChange(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        amendment_id=f"AMD-{str(tenant_id)[:8]}{suffix}",
        version_from="1.0",
        version_to="2.0",
        effective_date="2024-01-01T00:00:00+00:00",
        title=f"Test Regulatory Change {str(tenant_id)[:8]}{suffix}",
        description="Test description",
        status="completed",
        affected_clauses=[],
    )
    db.add(reg_change)
    db.flush()

    # Create impact finding
    finding = ImpactFinding(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        regulatory_change_id=reg_change.id,
        regulatory_clause_ref="1.1",
        regulatory_clause_title="Data Protection",
        regulatory_change_type="modified",
        regulatory_old_text="Old text",
        regulatory_new_text="New text",
        policy_document_id=doc.id,
        policy_clause_id=clause.id,
        policy_title="Internal Policy",
        policy_clause_path="1.1",
        policy_clause_text="Policy text",
        rationale="Test rationale",
        confidence="high",
        confidence_score=0.95,
        status="pending",
        matched_chunk_ids=[str(chunk.id)],
        search_mode="hybrid",
        search_scores={"hybrid": 0.95},
    )
    db.add(finding)
    db.flush()

    # Create audit event
    audit = AuditEvent(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        regulatory_change_id=reg_change.id,
        impact_finding_id=finding.id,
        actor_id=tenant_id,
        actor_name="Test User",
        action="analysis-completed",
        target_type="finding",
        target_id=str(finding.id),
        target_ref=finding.regulatory_clause_ref,
        details="Test audit event",
        version_from="1.0",
        version_to="2.0",
        metadata_={},
    )
    db.add(audit)
    db.flush()

    return {
        "document_id": doc.id,
        "version_id": version.id,
        "clause_id": clause.id,
        "chunk_id": chunk.id,
        "reg_change_id": reg_change.id,
        "finding_id": finding.id,
        "audit_id": audit.id,
    }


@pytest.fixture
def seeded_data(db):
    """Seed data for both tenants and return their IDs."""
    # Must set tenant context for RLS WITH CHECK to allow inserts
    set_tenant_context(db, TENANT_A)
    data_a = _seed_tenant_data(db, TENANT_A, "_A")

    set_tenant_context(db, TENANT_B)
    data_b = _seed_tenant_data(db, TENANT_B, "_B")

    db.commit()
    return {"tenant_a": data_a, "tenant_b": data_b}


class TestRLSTenantIsolation:
    """Test that RLS policies enforce tenant isolation at the database level."""

    # --- Test 1: Raw SELECT without WHERE tenant_id returns only current tenant's rows ---

    def test_chunks_isolation(self, db, seeded_data):
        """SELECT * FROM chunks with Tenant A context returns only Tenant A chunks."""
        set_tenant_context(db, TENANT_A)
        result = db.execute(text("SELECT id, tenant_id FROM chunks")).fetchall()
        assert len(result) == 1
        assert result[0].tenant_id == TENANT_A

        set_tenant_context(db, TENANT_B)
        result = db.execute(text("SELECT id, tenant_id FROM chunks")).fetchall()
        assert len(result) == 1
        assert result[0].tenant_id == TENANT_B

    def test_documents_isolation(self, db, seeded_data):
        """SELECT * FROM documents with Tenant A context returns only Tenant A documents."""
        set_tenant_context(db, TENANT_A)
        result = db.execute(text("SELECT id, tenant_id FROM documents")).fetchall()
        assert len(result) == 1
        assert result[0].tenant_id == TENANT_A

        set_tenant_context(db, TENANT_B)
        result = db.execute(text("SELECT id, tenant_id FROM documents")).fetchall()
        assert len(result) == 1
        assert result[0].tenant_id == TENANT_B

    def test_document_versions_isolation(self, db, seeded_data):
        """SELECT * FROM document_versions with Tenant A context returns only Tenant A versions."""
        set_tenant_context(db, TENANT_A)
        result = db.execute(text("SELECT id, tenant_id FROM document_versions")).fetchall()
        assert len(result) == 1
        assert result[0].tenant_id == TENANT_A

        set_tenant_context(db, TENANT_B)
        result = db.execute(text("SELECT id, tenant_id FROM document_versions")).fetchall()
        assert len(result) == 1
        assert result[0].tenant_id == TENANT_B

    def test_clauses_isolation(self, db, seeded_data):
        """SELECT * FROM clauses with Tenant A context returns only Tenant A clauses."""
        set_tenant_context(db, TENANT_A)
        result = db.execute(text("SELECT id, tenant_id FROM clauses")).fetchall()
        assert len(result) == 1
        assert result[0].tenant_id == TENANT_A

        set_tenant_context(db, TENANT_B)
        result = db.execute(text("SELECT id, tenant_id FROM clauses")).fetchall()
        assert len(result) == 1
        assert result[0].tenant_id == TENANT_B

    def test_regulatory_changes_isolation(self, db, seeded_data):
        """SELECT * FROM regulatory_changes with Tenant A context returns only Tenant A changes."""
        set_tenant_context(db, TENANT_A)
        result = db.execute(text("SELECT id, tenant_id FROM regulatory_changes")).fetchall()
        assert len(result) == 1
        assert result[0].tenant_id == TENANT_A

        set_tenant_context(db, TENANT_B)
        result = db.execute(text("SELECT id, tenant_id FROM regulatory_changes")).fetchall()
        assert len(result) == 1
        assert result[0].tenant_id == TENANT_B

    def test_impact_findings_isolation(self, db, seeded_data):
        """SELECT * FROM impact_findings with Tenant A context returns only Tenant A findings."""
        set_tenant_context(db, TENANT_A)
        result = db.execute(text("SELECT id, tenant_id FROM impact_findings")).fetchall()
        assert len(result) == 1
        assert result[0].tenant_id == TENANT_A

        set_tenant_context(db, TENANT_B)
        result = db.execute(text("SELECT id, tenant_id FROM impact_findings")).fetchall()
        assert len(result) == 1
        assert result[0].tenant_id == TENANT_B

    def test_audit_events_isolation(self, db, seeded_data):
        """SELECT * FROM audit_events with Tenant A context returns only Tenant A events."""
        set_tenant_context(db, TENANT_A)
        result = db.execute(text("SELECT id, tenant_id FROM audit_events")).fetchall()
        assert len(result) == 1
        assert result[0].tenant_id == TENANT_A

        set_tenant_context(db, TENANT_B)
        result = db.execute(text("SELECT id, tenant_id FROM audit_events")).fetchall()
        assert len(result) == 1
        assert result[0].tenant_id == TENANT_B

    # --- Test 2: Fail-closed behavior when context is unset/empty ---

    def test_fail_closed_no_context(self, db, seeded_data):
        """With no tenant context set, all tenant-scoped tables return 0 rows."""
        # Reset context to ensure fail-closed behavior
        db.execute(text("SELECT set_config('app.current_tenant_id', '', false)"))
        db.commit()

        tables = [
            "chunks",
            "documents",
            "document_versions",
            "clauses",
            "regulatory_changes",
            "impact_findings",
            "audit_events",
        ]
        for table in tables:
            result = db.execute(text(f"SELECT id FROM {table}")).fetchall()
            assert len(result) == 0, f"Table {table} should return 0 rows with no context"

    def test_fail_closed_empty_context(self, db, seeded_data):
        """With empty tenant context, all tenant-scoped tables return 0 rows."""
        # Set context to empty string
        db.execute(text("SELECT set_config('app.current_tenant_id', '', true)"))
        tables = [
            "chunks",
            "documents",
            "document_versions",
            "clauses",
            "regulatory_changes",
            "impact_findings",
            "audit_events",
        ]
        for table in tables:
            result = db.execute(text(f"SELECT id FROM {table}")).fetchall()
            assert len(result) == 0, f"Table {table} should return 0 rows with empty context"

    # --- Test 3: INSERT/UPDATE with wrong tenant_id is rejected by RLS WITH CHECK ---

    def test_insert_rejected_wrong_tenant(self, db, seeded_data):
        """INSERT with Tenant B's tenant_id while context is Tenant A should be rejected."""
        set_tenant_context(db, TENANT_A)

        # Try to insert a chunk with Tenant B's tenant_id - should fail due to WITH CHECK
        with pytest.raises(Exception) as exc_info:
            db.execute(
                text(
                    """
                    INSERT INTO chunks (id, tenant_id, version_id, clause_id, text, token_count)
                    VALUES (:id, :tenant_id, :version_id, :clause_id, 'test', 10)
                    """
                ),
                {
                    "id": uuid.uuid4(),
                    "tenant_id": TENANT_B,  # Wrong tenant!
                    "version_id": seeded_data["tenant_a"]["version_id"],
                    "clause_id": seeded_data["tenant_a"]["clause_id"],
                },
            )
            db.commit()

        # Should raise a PostgreSQL RLS policy violation error
        assert "policy" in str(exc_info.value).lower() or "violates" in str(exc_info.value).lower()

    def test_update_rejected_wrong_tenant(self, db, seeded_data):
        """UPDATE setting tenant_id to Tenant B while context is Tenant A should be rejected."""
        set_tenant_context(db, TENANT_A)

        # Try to update a Tenant A chunk to have Tenant B's tenant_id - should fail
        with pytest.raises(Exception) as exc_info:
            db.execute(
                text(
                    "UPDATE chunks SET tenant_id = :new_tenant WHERE id = :id"
                ),
                {
                    "new_tenant": TENANT_B,  # Wrong tenant!
                    "id": seeded_data["tenant_a"]["chunk_id"],
                },
            )
            db.commit()

        assert "policy" in str(exc_info.value).lower() or "violates" in str(exc_info.value).lower()

    def test_insert_allowed_correct_tenant(self, db, seeded_data):
        """INSERT with correct tenant_id while context matches should succeed."""
        set_tenant_context(db, TENANT_A)

        # Insert a new chunk with Tenant A's tenant_id - should succeed
        new_chunk_id = uuid.uuid4()
        db.execute(
            text(
                """
                INSERT INTO chunks (id, tenant_id, version_id, clause_id, text, token_count)
                VALUES (:id, :tenant_id, :version_id, :clause_id, 'test insert', 10)
                """
            ),
            {
                "id": new_chunk_id,
                "tenant_id": TENANT_A,  # Correct tenant
                "version_id": seeded_data["tenant_a"]["version_id"],
                "clause_id": seeded_data["tenant_a"]["clause_id"],
            },
        )
        db.commit()

        # Verify it was inserted and is visible
        result = db.execute(
            text("SELECT id FROM chunks WHERE id = :id"), {"id": new_chunk_id}
        ).fetchone()
        assert result is not None
        assert result.id == new_chunk_id

    # --- Test 4: Cross-tenant JOINs are also isolated ---

    def test_cross_tenant_join_isolation(self, db, seeded_data):
        """JOINs across tenant-scoped tables respect RLS on each table."""
        set_tenant_context(db, TENANT_A)

        # Join chunks -> clauses -> document_versions -> documents
        # All should only return Tenant A data
        result = db.execute(
            text(
                """
                SELECT c.id as chunk_id, c.tenant_id as chunk_tenant,
                       cl.id as clause_id, cl.tenant_id as clause_tenant,
                       dv.id as version_id, dv.tenant_id as version_tenant,
                       d.id as doc_id, d.tenant_id as doc_tenant
                FROM chunks c
                JOIN clauses cl ON c.clause_id = cl.id
                JOIN document_versions dv ON c.version_id = dv.id
                JOIN documents d ON dv.document_id = d.id
                """
            )
        ).fetchall()

        assert len(result) == 1
        row = result[0]
        assert row.chunk_tenant == TENANT_A
        assert row.clause_tenant == TENANT_A
        assert row.version_tenant == TENANT_A
        assert row.doc_tenant == TENANT_A

        # Switch to Tenant B
        set_tenant_context(db, TENANT_B)
        result = db.execute(
            text(
                """
                SELECT c.id as chunk_id, c.tenant_id as chunk_tenant,
                       cl.id as clause_id, cl.tenant_id as clause_tenant,
                       dv.id as version_id, dv.tenant_id as version_tenant,
                       d.id as doc_id, d.tenant_id as doc_tenant
                FROM chunks c
                JOIN clauses cl ON c.clause_id = cl.id
                JOIN document_versions dv ON c.version_id = dv.id
                JOIN documents d ON dv.document_id = d.id
                """
            )
        ).fetchall()

        assert len(result) == 1
        row = result[0]
        assert row.chunk_tenant == TENANT_B
        assert row.clause_tenant == TENANT_B
        assert row.version_tenant == TENANT_B
        assert row.doc_tenant == TENANT_B


class TestRLSServiceIntegration:
    """Test that services work correctly with RLS enabled."""

    def test_search_service_respects_rls(self, db, seeded_data):
        """Search service should only return current tenant's results via RLS."""
        from app.search.service import search_chunks

        # Search as Tenant A
        set_tenant_context(db, TENANT_A)
        results, total = search_chunks(
            db=db,
            tenant_id=TENANT_A,
            query="personal data",
            limit=10,
            mode="fts",
        )
        assert total == 1
        assert results[0].chunk_id == seeded_data["tenant_a"]["chunk_id"]

        # Search as Tenant B
        set_tenant_context(db, TENANT_B)
        results, total = search_chunks(
            db=db,
            tenant_id=TENANT_B,
            query="personal data",
            limit=10,
            mode="fts",
        )
        assert total == 1
        assert results[0].chunk_id == seeded_data["tenant_b"]["chunk_id"]

    def test_impact_service_respects_rls(self, db, seeded_data):
        """Impact service should only return current tenant's data via RLS."""
        from app.impact.service import ImpactService

        service = ImpactService(db)

        # List regulatory changes as Tenant A
        set_tenant_context(db, TENANT_A)
        changes, total = service.list_regulatory_changes(tenant_id=TENANT_A)
        assert total == 1
        assert changes[0].id == seeded_data["tenant_a"]["reg_change_id"]

        # List regulatory changes as Tenant B
        set_tenant_context(db, TENANT_B)
        changes, total = service.list_regulatory_changes(tenant_id=TENANT_B)
        assert total == 1
        assert changes[0].id == seeded_data["tenant_b"]["reg_change_id"]
