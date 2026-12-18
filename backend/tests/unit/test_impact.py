"""Integration tests for Impact Analysis API."""

import uuid
from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.conftest import create_test_data

TENANT_A = uuid.UUID("11111111-1111-1111-1111-111111111111")
TENANT_B = uuid.UUID("22222222-2222-2222-2222-222222222222")


def _create_regulatory_change(
    client: TestClient,
    tenant_id: str,
    amendment_id: str = "RBI-2024-001",
    title: str = "RBI KYC Amendment 2024",
    affected_clauses: list[dict] | None = None,
) -> dict:
    """Helper to create a regulatory change via API."""
    if affected_clauses is None:
        affected_clauses = [
            {
                "id": str(uuid.uuid4()),
                "clause_ref": "3.1",
                "clause_title": "Customer Due Diligence",
                "change_type": "modified",
                "old_text": "Banks shall verify customer identity using valid documents.",
                "new_text": (
                    "Banks shall verify customer identity using valid documents "
                    "and perform enhanced due diligence for high-risk customers."
                ),
                "status": "pending",
                "confidence": "high",
                "confidence_score": 0.85,
                "impacted_policies": [],
            },
            {
                "id": str(uuid.uuid4()),
                "clause_ref": "4.2",
                "clause_title": "Ongoing Monitoring",
                "change_type": "added",
                "old_text": "",
                "new_text": (
                    "Banks shall implement ongoing monitoring of customer "
                    "transactions using automated systems."
                ),
                "status": "pending",
                "confidence": "medium",
                "confidence_score": 0.72,
                "impacted_policies": [],
            },
        ]

    resp = client.post(
        "/impact/changes",
        json={
            "amendment_id": amendment_id,
            "version_from": "1.0",
            "version_to": "2.0",
            "effective_date": datetime.now(UTC).isoformat(),
            "title": title,
            "description": "Updated KYC requirements for banks",
            "affected_clauses": affected_clauses,
        },
        params={"tenant_id": tenant_id},
    )
    assert resp.status_code == 201, f"Failed to create change: {resp.text}"
    return resp.json()


def test_create_regulatory_change(db: Session, client: TestClient):
    """Test creating a regulatory change."""
    # First create test documents for search
    create_test_data(db, str(TENANT_A))
    db.commit()

    change = _create_regulatory_change(client, str(TENANT_A))

    assert change["amendment_id"] == "RBI-2024-001"
    assert change["version_from"] == "1.0"
    assert change["version_to"] == "2.0"
    assert change["title"] == "RBI KYC Amendment 2024"
    assert change["status"] == "pending"
    assert len(change["affected_clauses"]) == 2
    assert change["affected_clause_count"] == 2


def test_list_regulatory_changes(db: Session, client: TestClient):
    """Test listing regulatory changes with pagination."""
    create_test_data(db, str(TENANT_A))
    db.commit()

    # Create multiple changes
    for i in range(3):
        _create_regulatory_change(
            client,
            str(TENANT_A),
            amendment_id=f"RBI-2024-{i:03d}",
            title=f"RBI Amendment {i}",
        )

    resp = client.get(
        "/impact/changes",
        params={"tenant_id": str(TENANT_A), "page_size": 10},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 3
    assert len(data["items"]) == 3
    assert data["page"] == 1
    assert data["page_size"] == 10


def test_get_regulatory_change(db: Session, client: TestClient):
    """Test getting a single regulatory change."""
    create_test_data(db, str(TENANT_A))
    db.commit()

    created = _create_regulatory_change(client, str(TENANT_A))
    change_id = created["id"]

    resp = client.get(
        f"/impact/changes/{change_id}",
        params={"tenant_id": str(TENANT_A)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == change_id
    assert data["amendment_id"] == "RBI-2024-001"
    assert len(data["affected_clauses"]) == 2


def test_tenant_isolation_regulatory_changes(db: Session, client: TestClient):
    """Test tenant isolation: tenant A cannot see tenant B's changes."""
    create_test_data(db, str(TENANT_A))
    create_test_data(db, str(TENANT_B))
    db.commit()

    # Create change for tenant A
    change_a = _create_regulatory_change(client, str(TENANT_A), amendment_id="RBI-2024-A")
    # Create change for tenant B
    _create_regulatory_change(client, str(TENANT_B), amendment_id="RBI-2024-B")

    # Tenant A lists changes
    resp = client.get(
        "/impact/changes",
        params={"tenant_id": str(TENANT_A)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["items"][0]["amendment_id"] == "RBI-2024-A"

    # Tenant A cannot access tenant B's change
    resp = client.get(
        f"/impact/changes/{change_a['id']}",
        params={"tenant_id": str(TENANT_B)},
    )
    assert resp.status_code == 404


def test_analyze_impact_creates_findings(db: Session, client: TestClient):
    """Test impact analysis creates findings against internal policies."""
    # Create test documents with policy content
    doc_id, version_id, clause_id, chunk_id = create_test_data(db, str(TENANT_A))
    db.commit()

    # Create regulatory change with clauses that should match policy
    # Test data has text about personal data processing, lawful fair transparent
    # controller implement technical organizational measure
    change = _create_regulatory_change(
        client,
        str(TENANT_A),
        amendment_id="RBI-2024-IMPACT",
        affected_clauses=[
            {
                "id": str(uuid.uuid4()),
                "clause_ref": "3.1",
                "clause_title": "Data Processing Requirements",
                "change_type": "modified",
                "old_text": "Personal data must be processed lawfully.",
                "new_text": (
                    "Personal data must be processed lawfully and controllers must "
                    "implement appropriate technical and organizational measures "
                    "for data protection."
                ),
                "status": "pending",
                "confidence": "high",
                "confidence_score": 0.85,
                "impacted_policies": [],
            }
        ],
    )
    change_id = change["id"]

    # Run impact analysis
    resp = client.post(
        "/impact/analyze",
        json={
            "regulatory_change_id": change_id,
            "search_mode": "hybrid",
            "top_k": 10,
            "confidence_threshold": 0.1,  # Low threshold to ensure matches
            "force_reanalyze": True,
        },
        params={"tenant_id": str(TENANT_A)},
    )
    assert resp.status_code == 200, f"Analysis failed: {resp.text}"
    data = resp.json()
    assert data["regulatory_change_id"] == change_id
    assert data["status"] == "completed"
    assert data["findings_created"] > 0
    assert data["processing_time_ms"] > 0

    # Verify findings were created
    resp = client.get(
        "/impact/findings",
        params={"tenant_id": str(TENANT_A), "regulatory_change_id": change_id},
    )
    assert resp.status_code == 200
    findings_data = resp.json()
    assert findings_data["total"] > 0
    assert len(findings_data["items"]) > 0

    finding = findings_data["items"][0]
    assert finding["regulatory_change_id"] == change_id
    assert finding["confidence"] in ["high", "medium", "low"]
    assert 0 <= finding["confidence_score"] <= 1
    assert finding["status"] == "pending"
    assert finding["policy_document_id"] == str(doc_id)


def test_analyze_impact_idempotent(db: Session, client: TestClient):
    """Test that re-running analysis without force_reanalyze doesn't duplicate."""
    create_test_data(db, str(TENANT_A))
    db.commit()

    change = _create_regulatory_change(
        client,
        str(TENANT_A),
        amendment_id="RBI-2024-IDEMPOTENT",
        affected_clauses=[
            {
                "id": str(uuid.uuid4()),
                "clause_ref": "3.1",
                "clause_title": "Data Processing Requirements",
                "change_type": "modified",
                "old_text": "Personal data must be processed lawfully.",
                "new_text": (
                    "Personal data must be processed lawfully and controllers must "
                    "implement appropriate technical and organizational measures "
                    "for data protection."
                ),
                "status": "pending",
                "confidence": "high",
                "confidence_score": 0.85,
                "impacted_policies": [],
            }
        ],
    )
    change_id = change["id"]

    # First analysis
    resp1 = client.post(
        "/impact/analyze",
        json={
            "regulatory_change_id": change_id,
            "search_mode": "hybrid",
            "top_k": 10,
            "confidence_threshold": 0.1,
        },
        params={"tenant_id": str(TENANT_A)},
    )
    assert resp1.status_code == 200
    findings_1 = resp1.json()["findings_created"]

    # Second analysis without force (should not create more)
    resp2 = client.post(
        "/impact/analyze",
        json={
            "regulatory_change_id": change_id,
            "search_mode": "hybrid",
            "top_k": 10,
            "confidence_threshold": 0.1,
            "force_reanalyze": False,
        },
        params={"tenant_id": str(TENANT_A)},
    )
    assert resp2.status_code == 200
    assert resp2.json()["message"] == (
        "Already analyzed. Use force_reanalyze=true to re-run."
    )
    assert resp2.json()["findings_created"] == findings_1

    # With force_reanalyze, should work again
    resp3 = client.post(
        "/impact/analyze",
        json={
            "regulatory_change_id": change_id,
            "search_mode": "hybrid",
            "top_k": 10,
            "confidence_threshold": 0.1,
            "force_reanalyze": True,
        },
        params={"tenant_id": str(TENANT_A)},
    )
    assert resp3.status_code == 200
    assert resp3.json()["findings_created"] > 0


def test_confirm_finding(db: Session, client: TestClient):
    """Test confirming an impact finding."""
    create_test_data(db, str(TENANT_A))
    db.commit()

    change = _create_regulatory_change(
        client,
        str(TENANT_A),
        amendment_id="RBI-2024-CONFIRM",
        affected_clauses=[
            {
                "id": str(uuid.uuid4()),
                "clause_ref": "3.1",
                "clause_title": "Data Processing Requirements",
                "change_type": "modified",
                "old_text": "Personal data must be processed lawfully.",
                "new_text": (
                    "Personal data must be processed lawfully and controllers must "
                    "implement appropriate technical and organizational measures "
                    "for data protection."
                ),
                "status": "pending",
                "confidence": "high",
                "confidence_score": 0.85,
                "impacted_policies": [],
            }
        ],
    )
    change_id = change["id"]

    # Run analysis
    client.post(
        "/impact/analyze",
        json={
            "regulatory_change_id": change_id,
            "search_mode": "hybrid",
            "top_k": 10,
            "confidence_threshold": 0.1,
            "force_reanalyze": True,
        },
        params={"tenant_id": str(TENANT_A)},
    )

    # Get findings
    resp = client.get(
        "/impact/findings",
        params={"tenant_id": str(TENANT_A), "regulatory_change_id": change_id},
    )
    findings = resp.json()["items"]
    assert len(findings) > 0
    finding_id = findings[0]["id"]

    # Confirm the finding
    resp = client.post(
        f"/impact/findings/{finding_id}/review",
        json={"action": "confirm", "actor_name": "Test User"},
        params={"tenant_id": str(TENANT_A), "user_id": str(TENANT_A)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["finding_id"] == finding_id
    assert data["status"] == "confirmed"
    assert data["audit_event_id"]

    # Verify finding status updated
    resp = client.get(
        f"/impact/findings/{finding_id}",
        params={"tenant_id": str(TENANT_A)},
    )
    assert resp.status_code == 200
    finding = resp.json()
    assert finding["status"] == "confirmed"
    assert finding["reviewed_by"] is not None


def test_dismiss_finding(db: Session, client: TestClient):
    """Test dismissing an impact finding."""
    create_test_data(db, str(TENANT_A))
    db.commit()

    change = _create_regulatory_change(
        client,
        str(TENANT_A),
        amendment_id="RBI-2024-DISMISS",
        affected_clauses=[
            {
                "id": str(uuid.uuid4()),
                "clause_ref": "3.1",
                "clause_title": "Data Processing Requirements",
                "change_type": "modified",
                "old_text": "Personal data must be processed lawfully.",
                "new_text": (
                    "Personal data must be processed lawfully and controllers must "
                    "implement appropriate technical and organizational measures "
                    "for data protection."
                ),
                "status": "pending",
                "confidence": "high",
                "confidence_score": 0.85,
                "impacted_policies": [],
            }
        ],
    )
    change_id = change["id"]

    client.post(
        "/impact/analyze",
        json={
            "regulatory_change_id": change_id,
            "search_mode": "hybrid",
            "top_k": 10,
            "confidence_threshold": 0.1,
            "force_reanalyze": True,
        },
        params={"tenant_id": str(TENANT_A)},
    )

    resp = client.get(
        "/impact/findings",
        params={"tenant_id": str(TENANT_A), "regulatory_change_id": change_id},
    )
    findings = resp.json()["items"]
    assert len(findings) > 0
    finding_id = findings[0]["id"]

    resp = client.post(
        f"/impact/findings/{finding_id}/review",
        json={"action": "dismiss", "actor_name": "Test User", "review_notes": "Not applicable"},
        params={"tenant_id": str(TENANT_A)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "dismissed"

    resp = client.get(
        f"/impact/findings/{finding_id}",
        params={"tenant_id": str(TENANT_A)},
    )
    assert resp.json()["status"] == "dismissed"
    assert resp.json()["review_notes"] == "Not applicable"


def test_audit_trail_created(db: Session, client: TestClient):
    """Test that audit events are created for all actions."""
    create_test_data(db, str(TENANT_A))
    db.commit()

    change = _create_regulatory_change(
        client,
        str(TENANT_A),
        amendment_id="RBI-2024-AUDIT",
        affected_clauses=[
            {
                "id": str(uuid.uuid4()),
                "clause_ref": "3.1",
                "clause_title": "Data Processing Requirements",
                "change_type": "modified",
                "old_text": "Personal data must be processed lawfully.",
                "new_text": (
                    "Personal data must be processed lawfully and controllers must "
                    "implement appropriate technical and organizational measures "
                    "for data protection."
                ),
                "status": "pending",
                "confidence": "high",
                "confidence_score": 0.85,
                "impacted_policies": [],
            }
        ],
    )
    change_id = change["id"]

    # Analysis should create audit events
    client.post(
        "/impact/analyze",
        json={
            "regulatory_change_id": change_id,
            "search_mode": "hybrid",
            "top_k": 10,
            "confidence_threshold": 0.1,
            "force_reanalyze": True,
        },
        params={"tenant_id": str(TENANT_A)},
    )

    # Check audit events for analysis
    resp = client.get(
        "/impact/audit",
        params={"tenant_id": str(TENANT_A), "regulatory_change_id": change_id},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] > 0

    # Verify event types
    actions = {e["action"] for e in data["items"]}
    assert "analysis-started" in actions or "analysis-completed" in actions
    assert "diff-generated" in actions


def test_audit_trail_for_review(db: Session, client: TestClient):
    """Test audit trail for confirm/dismiss actions."""
    create_test_data(db, str(TENANT_A))
    db.commit()

    change = _create_regulatory_change(
        client,
        str(TENANT_A),
        amendment_id="RBI-2024-AUDIT-REVIEW",
        affected_clauses=[
            {
                "id": str(uuid.uuid4()),
                "clause_ref": "3.1",
                "clause_title": "Data Processing Requirements",
                "change_type": "modified",
                "old_text": "Personal data must be processed lawfully.",
                "new_text": (
                    "Personal data must be processed lawfully and controllers must "
                    "implement appropriate technical and organizational measures "
                    "for data protection."
                ),
                "status": "pending",
                "confidence": "high",
                "confidence_score": 0.85,
                "impacted_policies": [],
            }
        ],
    )
    change_id = change["id"]

    client.post(
        "/impact/analyze",
        json={
            "regulatory_change_id": change_id,
            "search_mode": "hybrid",
            "top_k": 10,
            "confidence_threshold": 0.1,
            "force_reanalyze": True,
        },
        params={"tenant_id": str(TENANT_A)},
    )

    resp = client.get(
        "/impact/findings",
        params={"tenant_id": str(TENANT_A), "regulatory_change_id": change_id},
    )
    finding_id = resp.json()["items"][0]["id"]

    # Confirm
    client.post(
        f"/impact/findings/{finding_id}/review",
        json={"action": "confirm", "actor_name": "Reviewer"},
        params={"tenant_id": str(TENANT_A)},
    )

    # Check audit
    resp = client.get(
        "/impact/audit",
        params={"tenant_id": str(TENANT_A), "impact_finding_id": finding_id},
    )
    assert resp.status_code == 200
    data = resp.json()
    actions = {e["action"] for e in data["items"]}
    assert "confirmed" in actions


def test_clause_diff_endpoint(db: Session, client: TestClient):
    """Test getting diff for a specific clause."""
    create_test_data(db, str(TENANT_A))
    db.commit()

    clause_id = str(uuid.uuid4())
    change = _create_regulatory_change(
        client,
        str(TENANT_A),
        affected_clauses=[
            {
                "id": clause_id,
                "clause_ref": "3.1",
                "clause_title": "Customer Due Diligence",
                "change_type": "modified",
                "old_text": "Old text for clause 3.1",
                "new_text": "New text for clause 3.1 with updated requirements.",
                "status": "pending",
                "confidence": "high",
                "confidence_score": 0.85,
                "impacted_policies": [],
            }
        ],
    )
    change_id = change["id"]

    resp = client.get(
        f"/impact/changes/{change_id}/clauses/{clause_id}/diff",
        params={"tenant_id": str(TENANT_A)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["regulatory_change_id"] == change_id
    assert data["clause_id"] == clause_id
    assert data["old_text"] == "Old text for clause 3.1"
    assert data["new_text"] == "New text for clause 3.1 with updated requirements."
    assert len(data["diff_lines"]) > 0

    # Check diff structure
    for line in data["diff_lines"]:
        assert line["type"] in ["added", "removed", "unchanged"]
        assert "content" in line
        assert "line_number" in line


def test_clause_diff_not_found(db: Session, client: TestClient):
    """Test diff endpoint returns 404 for unknown clause."""
    create_test_data(db, str(TENANT_A))
    db.commit()

    change = _create_regulatory_change(client, str(TENANT_A))
    change_id = change["id"]

    resp = client.get(
        f"/impact/changes/{change_id}/clauses/unknown-clause/diff",
        params={"tenant_id": str(TENANT_A)},
    )
    assert resp.status_code == 404


def test_analyze_nonexistent_change(db: Session, client: TestClient):
    """Test analysis fails gracefully for nonexistent change."""
    create_test_data(db, str(TENANT_A))
    db.commit()

    fake_id = str(uuid.uuid4())
    resp = client.post(
        "/impact/analyze",
        json={
            "regulatory_change_id": fake_id,
            "search_mode": "hybrid",
            "top_k": 10,
            "confidence_threshold": 0.3,
        },
        params={"tenant_id": str(TENANT_A)},
    )
    assert resp.status_code == 404


def test_analyze_with_different_search_modes(db: Session, client: TestClient):
    """Test analysis works with all search modes."""
    create_test_data(db, str(TENANT_A))
    db.commit()

    for mode in ["hybrid", "fts", "vector"]:
        change = _create_regulatory_change(
            client,
            str(TENANT_A),
            amendment_id=f"RBI-2024-{mode.upper()}",
        )
        change_id = change["id"]

        resp = client.post(
            "/impact/analyze",
            json={
                "regulatory_change_id": change_id,
                "search_mode": mode,
                "top_k": 10,
                "confidence_threshold": 0.3,
                "force_reanalyze": True,
            },
            params={"tenant_id": str(TENANT_A)},
        )
        assert resp.status_code == 200, f"Mode {mode} failed: {resp.text}"
        assert resp.json()["status"] == "completed"


def test_filter_findings_by_status(db: Session, client: TestClient):
    """Test filtering findings by status."""
    create_test_data(db, str(TENANT_A))
    db.commit()

    change = _create_regulatory_change(
        client,
        str(TENANT_A),
        amendment_id="RBI-2024-FILTER",
        affected_clauses=[
            {
                "id": str(uuid.uuid4()),
                "clause_ref": "3.1",
                "clause_title": "Data Processing Requirements",
                "change_type": "modified",
                "old_text": "Personal data must be processed lawfully.",
                "new_text": (
                    "Personal data must be processed lawfully and controllers must "
                    "implement appropriate technical and organizational measures "
                    "for data protection."
                ),
                "status": "pending",
                "confidence": "high",
                "confidence_score": 0.85,
                "impacted_policies": [],
            }
        ],
    )
    change_id = change["id"]

    client.post(
        "/impact/analyze",
        json={
            "regulatory_change_id": change_id,
            "search_mode": "hybrid",
            "top_k": 10,
            "confidence_threshold": 0.1,
            "force_reanalyze": True,
        },
        params={"tenant_id": str(TENANT_A)},
    )

    # Confirm one finding
    resp = client.get(
        "/impact/findings",
        params={"tenant_id": str(TENANT_A), "regulatory_change_id": change_id},
    )
    finding_id = resp.json()["items"][0]["id"]
    client.post(
        f"/impact/findings/{finding_id}/review",
        json={"action": "confirm", "actor_name": "Test"},
        params={"tenant_id": str(TENANT_A)},
    )

    # Filter by confirmed
    resp = client.get(
        "/impact/findings",
        params={
            "tenant_id": str(TENANT_A),
            "regulatory_change_id": change_id,
            "status": "confirmed",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert all(f["status"] == "confirmed" for f in data["items"])


def test_pagination_findings(db: Session, client: TestClient):
    """Test pagination of findings list."""
    create_test_data(db, str(TENANT_A))
    db.commit()

    change = _create_regulatory_change(
        client,
        str(TENANT_A),
        amendment_id="RBI-2024-PAGINATION",
        affected_clauses=[
            {
                "id": str(uuid.uuid4()),
                "clause_ref": "3.1",
                "clause_title": "Data Processing Requirements",
                "change_type": "modified",
                "old_text": "Personal data must be processed lawfully.",
                "new_text": (
                    "Personal data must be processed lawfully and controllers must "
                    "implement appropriate technical and organizational measures "
                    "for data protection."
                ),
                "status": "pending",
                "confidence": "high",
                "confidence_score": 0.85,
                "impacted_policies": [],
            }
        ],
    )
    change_id = change["id"]

    client.post(
        "/impact/analyze",
        json={
            "regulatory_change_id": change_id,
            "search_mode": "hybrid",
            "top_k": 10,
            "confidence_threshold": 0.1,
            "force_reanalyze": True,
        },
        params={"tenant_id": str(TENANT_A)},
    )

    resp = client.get(
        "/impact/findings",
        params={
            "tenant_id": str(TENANT_A),
            "regulatory_change_id": change_id,
            "page_size": 1,
            "page": 1,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["page_size"] == 1
    assert data["page"] == 1
    assert len(data["items"]) <= 1


def test_update_regulatory_change_status(db: Session, client: TestClient):
    """Test updating regulatory change status."""
    create_test_data(db, str(TENANT_A))
    db.commit()

    change = _create_regulatory_change(client, str(TENANT_A))
    change_id = change["id"]

    resp = client.patch(
        f"/impact/changes/{change_id}",
        json={"status": "completed"},
        params={"tenant_id": str(TENANT_A)},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "completed"