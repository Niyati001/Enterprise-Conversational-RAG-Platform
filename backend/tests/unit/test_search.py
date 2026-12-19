import uuid

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.documents.models import Chunk, Clause, Document, DocumentVersion
from app.search.service import search_chunks


def test_tenant_isolation(db: Session, client: TestClient, tenant_a: str, tenant_b: str):
    doc_a_id, version_a_id, clause_a_id, chunk_a_id = create_test_data(
        db, tenant_a, doc_type="regulation"
    )
    doc_b_id, version_b_id, clause_b_id, chunk_b_id = create_test_data(
        db, tenant_b, doc_type="regulation"
    )
    db.commit()

    resp = client.get("/search", params={"tenant_id": tenant_a, "q": "personal data"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert len(data["results"]) == 1
    assert data["results"][0]["chunk_id"] == str(chunk_a_id)

    resp = client.get("/search", params={"tenant_id": tenant_b, "q": "personal data"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["results"][0]["chunk_id"] == str(chunk_b_id)


def test_ready_only_filter(db: Session, client: TestClient, tenant_a: str):
    from tests.conftest import create_test_data as create_data
    create_data(db, tenant_a, status="READY", suffix="_ready")
    create_data(db, tenant_a, status="PENDING", suffix="_pending")
    db.commit()

    resp = client.get("/search", params={"tenant_id": tenant_a, "q": "personal data"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1


def test_doc_type_filter(db: Session, client: TestClient, tenant_a: str):
    from tests.conftest import create_test_data as create_data
    create_data(db, tenant_a, doc_type="regulation", suffix="_reg")
    create_data(db, tenant_a, doc_type="guidance", suffix="_guid")
    db.commit()

    params_reg = {"tenant_id": tenant_a, "q": "personal data", "doc_type": "regulation"}
    resp = client.get("/search", params=params_reg)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["results"][0]["doc_type"] == "regulation"

    params_guid = {"tenant_id": tenant_a, "q": "personal data", "doc_type": "guidance"}
    resp = client.get("/search", params=params_guid)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["results"][0]["doc_type"] == "guidance"


def test_ranking_multi_clause(db: Session, client: TestClient, tenant_a: str):
    from app.core.db import set_tenant_context
    set_tenant_context(db, uuid.UUID(tenant_a))

    doc_id = uuid.uuid4()
    version_id = uuid.uuid4()

    doc = Document(
        id=doc_id,
        tenant_id=uuid.UUID(tenant_a),
        doc_type="regulation",
        title="Multi Clause Doc",
    )
    db.add(doc)

    version = DocumentVersion(
        id=version_id,
        tenant_id=uuid.UUID(tenant_a),
        document_id=doc_id,
        version_no=1,
        content_hash="hash1_ranking",
        storage_key="key1",
        status="READY",
    )
    db.add(version)
    db.flush()

    clause1 = Clause(
        id=uuid.uuid4(),
        tenant_id=uuid.UUID(tenant_a),
        version_id=version_id,
        path="1.1",
        text="Data protection principles and lawful processing requirements.",
        order_index=1,
    )
    clause2 = Clause(
        id=uuid.uuid4(),
        tenant_id=uuid.UUID(tenant_a),
        version_id=version_id,
        path="1.2",
        text="Data subject rights including access, rectification, and erasure.",
        order_index=2,
    )
    db.add_all([clause1, clause2])
    db.flush()

    chunk1 = Chunk(
        id=uuid.uuid4(),
        tenant_id=uuid.UUID(tenant_a),
        version_id=version_id,
        clause_id=clause1.id,
        text="Personal data shall be processed lawfully, fairly and in a transparent manner.",
        token_count=12,
        search_vector=text(
            "to_tsvector('english', 'personal data process lawful fair transparent manner')"
        ),
    )
    chunk2 = Chunk(
        id=uuid.uuid4(),
        tenant_id=uuid.UUID(tenant_a),
        version_id=version_id,
        clause_id=clause2.id,
        text=(
            "The data subject has the right to obtain confirmation as to whether "
            "personal data concerning them is being processed."
        ),
        token_count=20,
        search_vector=text(
            "to_tsvector('english', 'data subject right obtain confirmation "
            "personal data concern process')"
        ),
    )
    db.add_all([chunk1, chunk2])
    db.commit()

    resp = client.get("/search", params={"tenant_id": tenant_a, "q": "personal data process"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 2
    scores = [r["score"] for r in data["results"]]
    assert scores == sorted(scores, reverse=True)

    resp = client.get("/search", params={"tenant_id": tenant_a, "q": "data subject right"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["results"][0]["clause_path"] == "1.2"
    scores = [r["score"] for r in data["results"]]
    assert scores == sorted(scores, reverse=True)


def test_version_filter(db: Session, client: TestClient, tenant_a: str):
    from app.core.db import set_tenant_context
    set_tenant_context(db, uuid.UUID(tenant_a))

    doc_id = uuid.uuid4()
    version1_id = uuid.uuid4()
    version2_id = uuid.uuid4()

    doc = Document(
        id=doc_id,
        tenant_id=uuid.UUID(tenant_a),
        doc_type="regulation",
        title="Versioned Doc",
    )
    db.add(doc)

    version1 = DocumentVersion(
        id=version1_id,
        tenant_id=uuid.UUID(tenant_a),
        document_id=doc_id,
        version_no=1,
        content_hash="hash1_version",
        storage_key="key1",
        status="READY",
    )
    version2 = DocumentVersion(
        id=version2_id,
        tenant_id=uuid.UUID(tenant_a),
        document_id=doc_id,
        version_no=2,
        content_hash="hash2_version",
        storage_key="key2",
        status="READY",
    )
    db.add_all([version1, version2])
    db.flush()

    clause1 = Clause(
        id=uuid.uuid4(),
        tenant_id=uuid.UUID(tenant_a),
        version_id=version1_id,
        path="1.1",
        text="Version one clause about data processing.",
        order_index=1,
    )
    clause2 = Clause(
        id=uuid.uuid4(),
        tenant_id=uuid.UUID(tenant_a),
        version_id=version2_id,
        path="1.1",
        text="Version two clause about data protection.",
        order_index=1,
    )
    db.add_all([clause1, clause2])
    db.flush()

    chunk1 = Chunk(
        id=uuid.uuid4(),
        tenant_id=uuid.UUID(tenant_a),
        version_id=version1_id,
        clause_id=clause1.id,
        text="Version one data processing requirements for controllers.",
        token_count=8,
        search_vector=text(
            "to_tsvector('english', 'version one data processing requirement controller')"
        ),
    )
    chunk2 = Chunk(
        id=uuid.uuid4(),
        tenant_id=uuid.UUID(tenant_a),
        version_id=version2_id,
        clause_id=clause2.id,
        text="Version two data protection principles for processors.",
        token_count=8,
        search_vector=text(
            "to_tsvector('english', 'version two data protection principle processor')"
        ),
    )
    db.add_all([chunk1, chunk2])
    db.commit()

    resp = client.get(
        "/search",
        params={"tenant_id": tenant_a, "q": "data", "version_id": str(version1_id)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["results"][0]["version_id"] == str(version1_id)

    resp = client.get(
        "/search",
        params={"tenant_id": tenant_a, "q": "data", "version_id": str(version2_id)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["results"][0]["version_id"] == str(version2_id)


def test_pagination(db: Session, client: TestClient, tenant_a: str):
    from app.core.db import set_tenant_context
    set_tenant_context(db, uuid.UUID(tenant_a))

    doc_id = uuid.uuid4()
    version_id = uuid.uuid4()

    doc = Document(
        id=doc_id,
        tenant_id=uuid.UUID(tenant_a),
        doc_type="regulation",
        title="Paginated Doc",
    )
    db.add(doc)

    version = DocumentVersion(
        id=version_id,
        tenant_id=uuid.UUID(tenant_a),
        document_id=doc_id,
        version_no=1,
        content_hash="hash1_pagination",
        storage_key="key1",
        status="READY",
    )
    db.add(version)
    db.flush()

    for i in range(5):
        clause = Clause(
            id=uuid.uuid4(),
            tenant_id=uuid.UUID(tenant_a),
            version_id=version_id,
            path=f"1.{i+1}",
            text=f"Clause {i+1} about data protection requirements.",
            order_index=i,
        )
        db.add(clause)
        db.flush()

        chunk = Chunk(
            id=uuid.uuid4(),
            tenant_id=uuid.UUID(tenant_a),
            version_id=version_id,
            clause_id=clause.id,
            text=(
                f"Data protection clause {i+1} with detailed requirements "
                "for controllers and processors."
            ),
            token_count=12,
            search_vector=text(
                f"to_tsvector('english', 'data protection clause {i+1} "
                "detailed requirement controller processor')"
            ),
        )
        db.add(chunk)
    db.commit()

    resp = client.get("/search", params={"tenant_id": tenant_a, "q": "data protection", "limit": 2})
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 5
    assert len(data["results"]) == 2
    assert data["limit"] == 2
    assert data["offset"] == 0

    params_page2 = {"tenant_id": tenant_a, "q": "data protection", "limit": 2, "offset": 2}
    resp = client.get("/search", params=params_page2)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 5
    assert len(data["results"]) == 2
    assert data["offset"] == 2


def test_search_service_direct(db: Session, tenant_a: str):
    create_test_data(db, tenant_a)
    db.commit()

    results, total = search_chunks(db, uuid.UUID(tenant_a), "personal data", limit=10)
    assert total == 1
    assert len(results) == 1
    assert results[0].score > 0
    assert "<mark>" in results[0].snippet
    assert "</mark>" in results[0].snippet


def test_empty_query_rejected(client: TestClient, tenant_a: str):
    resp = client.get("/search", params={"tenant_id": tenant_a, "q": ""})
    assert resp.status_code == 422


def test_limit_bounds(client: TestClient, tenant_a: str):
    resp = client.get("/search", params={"tenant_id": tenant_a, "q": "test", "limit": 0})
    assert resp.status_code == 422

    resp = client.get("/search", params={"tenant_id": tenant_a, "q": "test", "limit": 51})
    assert resp.status_code == 422


def test_invalid_tenant_id(client: TestClient):
    resp = client.get("/search", params={"tenant_id": "not-a-uuid", "q": "test"})
    assert resp.status_code == 422


def create_test_data(
    db: Session,
    tenant_id: str,
    doc_type: str = "regulation",
    status: str = "READY",
) -> tuple:
    import uuid

    from sqlalchemy import text

    from app.core.db import set_tenant_context

    # Set tenant context for RLS WITH CHECK on inserts
    set_tenant_context(db, uuid.UUID(tenant_id))

    doc = Document(
        id=uuid.uuid4(),
        tenant_id=uuid.UUID(tenant_id),
        doc_type=doc_type,
        title=f"Test Document {tenant_id[:8]}",
    )
    db.add(doc)
    db.flush()

    version = DocumentVersion(
        id=uuid.uuid4(),
        tenant_id=uuid.UUID(tenant_id),
        document_id=doc.id,
        version_no=1,
        content_hash=f"abc123_{tenant_id[:8]}",
        storage_key=f"{tenant_id}/abc123/test.pdf",
        status=status,
    )
    db.add(version)
    db.flush()

    clause = Clause(
        id=uuid.uuid4(),
        tenant_id=uuid.UUID(tenant_id),
        version_id=version.id,
        path="1.1",
        text="This clause covers data protection requirements for personal data processing.",
        order_index=1,
    )
    db.add(clause)
    db.flush()

    sv = "to_tsvector('english', 'personal data process lawful fair "
    sv += "transparent controller implement technical organizational measure')"
    chunk = Chunk(
        id=uuid.uuid4(),
        tenant_id=uuid.UUID(tenant_id),
        version_id=version.id,
        clause_id=clause.id,
        text=(
            "Personal data must be processed lawfully, fairly, and transparently. "
            "Controllers must implement appropriate technical and organizational measures."
        ),
        token_count=25,
        search_vector=text(sv),
    )
    db.add(chunk)
    db.flush()

    return doc.id, version.id, clause.id, chunk.id
