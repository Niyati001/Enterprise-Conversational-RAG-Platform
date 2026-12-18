import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.db import Base, get_db
from app.documents.models import Chunk, Clause, Document, DocumentVersion, Job, OutboxEvent
from app.main import app


@pytest.fixture(scope="session")
def engine():
    test_db_url = settings.database_url.replace("regintel", "regintel_test")
    engine = create_engine(test_db_url, pool_pre_ping=True)
    with engine.connect() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        conn.commit()
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)


@pytest.fixture
def db(engine) -> Session:
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = SessionLocal()
    try:
        # Clean up before each test
        for model in [Chunk, Clause, DocumentVersion, Document, OutboxEvent, Job]:
            db.execute(delete(model))
        db.commit()
        yield db
    finally:
        db.rollback()
        db.close()


@pytest.fixture
def client(db) -> TestClient:
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def tenant_a() -> str:
    return "11111111-1111-1111-1111-111111111111"


@pytest.fixture
def tenant_b() -> str:
    return "22222222-2222-2222-2222-222222222222"


def create_test_data(
    db: Session,
    tenant_id: str,
    doc_type: str = "regulation",
    status: str = "READY",
    suffix: str = "",
):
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
        content_hash=f"abc123_{tenant_id[:8]}{suffix}",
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
        search_vector=text(
            "to_tsvector('english', 'personal data process lawful fair "
            "transparent controller implement technical organizational measure')"
        ),
    )
    db.add(chunk)
    db.flush()

    return doc.id, version.id, clause.id, chunk.id

