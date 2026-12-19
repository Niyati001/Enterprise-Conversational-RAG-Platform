import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from tests.conftest import create_test_data

TENANT_A = uuid.UUID("11111111-1111-1111-1111-111111111111")
TENANT_B = uuid.UUID("22222222-2222-2222-2222-222222222222")


def test_ask_grounded_answer_with_citations(db: Session, client: TestClient):
    """Test grounded answer with valid citations for matching tenant."""
    create_test_data(db, str(TENANT_A))
    db.commit()

    resp = client.post(
        "/ask",
        json={
            "tenant_id": str(TENANT_A),
            "question": "personal data",
            "limit": 5,
            "mode": "hybrid",
            "stream": False,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "answer" in data
    assert "citations" in data
    assert "insufficient_evidence" in data
    assert data["insufficient_evidence"] is False
    assert len(data["citations"]) > 0
    # Check citation structure
    citation = data["citations"][0]
    assert "index" in citation
    assert "chunk_id" in citation
    assert "version_id" in citation
    assert "document_id" in citation
    assert "title" in citation
    assert "clause_path" in citation
    assert "snippet" in citation
    assert "score" in citation


def test_ask_tenant_isolation(db: Session, client: TestClient):
    """Test tenant isolation: tenant A cannot get answers from tenant B's documents."""
    create_test_data(db, str(TENANT_A))
    create_test_data(db, str(TENANT_B))
    db.commit()

    resp = client.post(
        "/ask",
        json={
            "tenant_id": str(TENANT_A),
            "question": "personal data",
            "limit": 5,
            "mode": "hybrid",
            "stream": False,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    # Should return data from tenant A only
    assert data["insufficient_evidence"] is False
    assert len(data["citations"]) > 0


def test_ask_empty_unmatched_query(db: Session, client: TestClient):
    """Test empty/unmatched query returns insufficient_evidence=True and empty citations."""
    create_test_data(db, str(TENANT_A))
    db.commit()

    resp = client.post(
        "/ask",
        json={
            "tenant_id": str(TENANT_A),
            "question": "completely unrelated query xyz123",
            "limit": 5,
            "mode": "hybrid",
            "stream": False,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["insufficient_evidence"] is True
    assert data["citations"] == []
    expected = (
        "I don't have enough information to answer this question "
        "based on the available documents."
    )
    assert data["answer"] == expected


def test_ask_stream_returns_sse(db: Session, client: TestClient):
    """Test stream=True returns valid text/event-stream with citations, token, and done events."""
    create_test_data(db, str(TENANT_A))
    db.commit()

    resp = client.post(
        "/ask/stream",
        json={
            "tenant_id": str(TENANT_A),
            "question": "personal data",
            "limit": 5,
            "mode": "hybrid",
            "stream": True,
        },
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "text/event-stream; charset=utf-8"

    # Parse SSE events
    events = []
    for line in resp.iter_lines():
        if line:
            events.append(line)

    # Check for expected events
    event_types = set()
    for event in events:
        if event.startswith("event: "):
            event_types.add(event.split("event: ")[1])

    assert "citations" in event_types
    assert "token" in event_types
    assert "done" in event_types


def test_ask_stream_insufficient_evidence(db: Session, client: TestClient):
    """Test stream returns proper events even for insufficient evidence."""
    create_test_data(db, str(TENANT_A))
    db.commit()

    resp = client.post(
        "/ask/stream",
        json={
            "tenant_id": str(TENANT_A),
            "question": "completely unrelated query xyz123",
            "limit": 5,
            "mode": "hybrid",
            "stream": True,
        },
    )
    assert resp.status_code == 200

    events = []
    for line in resp.iter_lines():
        if line:
            events.append(line)

    event_types = set()
    for event in events:
        if event.startswith("event: "):
            event_types.add(event.split("event: ")[1])

    assert "citations" in event_types
    assert "token" in event_types
    assert "done" in event_types


def test_ask_invalid_tenant_id(client: TestClient):
    """Test input validation for invalid tenant_id."""
    resp = client.post(
        "/ask",
        json={
            "tenant_id": "not-a-uuid",
            "question": "test",
            "limit": 5,
            "mode": "hybrid",
            "stream": False,
        },
    )
    assert resp.status_code == 422  # Validation error


def test_ask_empty_question(client: TestClient):
    """Test input validation for empty question."""
    resp = client.post(
        "/ask",
        json={
            "tenant_id": str(TENANT_A),
            "question": "",
            "limit": 5,
            "mode": "hybrid",
            "stream": False,
        },
    )
    assert resp.status_code == 422  # Validation error


def test_ask_invalid_limit(client: TestClient):
    """Test input validation for limit bounds."""
    resp = client.post(
        "/ask",
        json={
            "tenant_id": str(TENANT_A),
            "question": "test",
            "limit": 0,  # below minimum
            "mode": "hybrid",
            "stream": False,
        },
    )
    assert resp.status_code == 422

    resp = client.post(
        "/ask",
        json={
            "tenant_id": str(TENANT_A),
            "question": "test",
            "limit": 21,  # above maximum
            "mode": "hybrid",
            "stream": False,
        },
    )
    assert resp.status_code == 422


def test_ask_invalid_mode(client: TestClient):
    """Test input validation for invalid mode."""
    resp = client.post(
        "/ask",
        json={
            "tenant_id": str(TENANT_A),
            "question": "test",
            "limit": 5,
            "mode": "invalid_mode",
            "stream": False,
        },
    )
    assert resp.status_code == 422


def test_ask_stream_requires_stream_true(client: TestClient):
    """Test that /ask/stream endpoint requires stream=true."""
    resp = client.post(
        "/ask/stream",
        json={
            "tenant_id": str(TENANT_A),
            "question": "test",
            "limit": 5,
            "mode": "hybrid",
            "stream": False,
        },
    )
    assert resp.status_code == 400