import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from psycopg import sql
from sqlalchemy import create_engine, delete, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.db import Base, get_db
from app.documents.models import Chunk, Clause, Document, DocumentVersion, Job, OutboxEvent
from app.impact.models import AuditEvent, ImpactFinding, RegulatoryChange
from app.main import app


def _run_migrations(engine):
    """Run alembic migrations on the given engine."""
    # Get the alembic.ini path (in backend directory)
    alembic_ini = Path(__file__).parent.parent / "alembic.ini"
    alembic_cfg = Config(str(alembic_ini))
    # Use render_as_string(hide_password=False) to get the actual password
    url = engine.url.render_as_string(hide_password=False)
    alembic_cfg.set_main_option("sqlalchemy.url", url)
    # Stamp to base first to ensure clean migration (alembic_version not dropped by drop_all)
    from sqlalchemy import text
    with engine.connect() as conn:
        conn.execute(text("DROP TABLE IF EXISTS alembic_version"))
        conn.commit()
    command.upgrade(alembic_cfg, "head")


def _get_superuser_engine():
    """Create an engine using the superuser (regintel_app) for DDL operations."""
    superuser_url = (
        f"postgresql+psycopg://{settings.postgres_user}:{settings.postgres_password}"
        f"@{settings.postgres_host}:{settings.postgres_port}/regintel_test"
    )
    return create_engine(superuser_url)


def _ensure_test_database():
    """Create the test database and RLS role when they do not exist."""
    admin_url = (
        f"postgresql+psycopg://{settings.postgres_user}:{settings.postgres_password}"
        f"@{settings.postgres_host}:{settings.postgres_port}/{settings.postgres_db}"
    )
    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT")

    with admin_engine.connect() as conn:
        database_exists = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = 'regintel_test'")
        ).first()
        role_exists = conn.execute(
            text("SELECT 1 FROM pg_roles WHERE rolname = 'regintel_app_rls'")
        ).first()

        raw_conn = conn.connection.driver_connection
        with raw_conn.cursor() as cursor:
            if role_exists:
                cursor.execute(
                    sql.SQL("ALTER ROLE {} PASSWORD {}").format(
                        sql.Identifier("regintel_app_rls"),
                        sql.Literal(settings.postgres_password),
                    )
                )
            else:
                cursor.execute(
                    sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                        sql.Identifier("regintel_app_rls"),
                        sql.Literal(settings.postgres_password),
                    )
                )

        if not database_exists:
            raw_conn = conn.connection.driver_connection
            with raw_conn.cursor() as cursor:
                cursor.execute(
                    sql.SQL("CREATE DATABASE {}").format(
                        sql.Identifier("regintel_test")
                    )
                )

    admin_engine.dispose()


@pytest.fixture(scope="session")
def engine():
    """Create engine using the RLS user (regintel_app_rls) for test operations."""
    _ensure_test_database()

    # Construct test database URL using the RLS user from settings
    test_db_url = (
        f"postgresql+psycopg://regintel_app_rls:{settings.postgres_password}"
        f"@{settings.postgres_host}:{settings.postgres_port}/regintel_test"
    )
    engine = create_engine(test_db_url)

    # Use superuser for setup/teardown (DDL requires ownership)
    superuser_engine = _get_superuser_engine()

    # Clean slate: drop all tables first (as superuser)
    Base.metadata.drop_all(superuser_engine)
    with superuser_engine.connect() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        conn.commit()
    # Run alembic migrations instead of create_all to include RLS policies
    _run_migrations(superuser_engine)

    # Grant permissions to RLS user on all tables
    with superuser_engine.connect() as conn:
        grant_tables = (
            "GRANT SELECT, INSERT, UPDATE, DELETE "
            "ON ALL TABLES IN SCHEMA public TO regintel_app_rls"
        )
        grant_seqs = (
            "GRANT USAGE, SELECT ON ALL SEQUENCES "
            "IN SCHEMA public TO regintel_app_rls"
        )
        conn.execute(text(grant_tables))
        conn.execute(text(grant_seqs))
        conn.commit()

    yield engine

    # Teardown as superuser
    Base.metadata.drop_all(superuser_engine)
    superuser_engine.dispose()


@pytest.fixture
def db(engine) -> Session:
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = SessionLocal()

    # Create superuser session for cleanup (bypasses RLS)
    superuser_engine = _get_superuser_engine()
    SuperuserSessionLocal = sessionmaker(bind=superuser_engine, autoflush=False, autocommit=False)
    superuser_db = SuperuserSessionLocal()

    try:
        # Clean up before each test using superuser (bypasses RLS)
        for model in [
            AuditEvent,
            ImpactFinding,
            RegulatoryChange,
            Chunk,
            Clause,
            DocumentVersion,
            Document,
            OutboxEvent,
            Job,
        ]:
            try:
                superuser_db.execute(delete(model))
            except Exception:
                superuser_db.rollback()
        superuser_db.commit()

        # Reset tenant context to ensure fail-closed behavior for each test
        db.execute(text("SELECT set_config('app.current_tenant_id', '', false)"))
        db.commit()

        yield db
    finally:
        # Clean up after test using superuser
        for model in [
            AuditEvent,
            ImpactFinding,
            RegulatoryChange,
            Chunk,
            Clause,
            DocumentVersion,
            Document,
            OutboxEvent,
            Job,
        ]:
            try:
                superuser_db.execute(delete(model))
            except Exception:
                superuser_db.rollback()
        superuser_db.commit()
        superuser_db.close()
        db.rollback()
        db.close()
        superuser_engine.dispose()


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
    # Set tenant context for RLS WITH CHECK on inserts
    from app.core.db import set_tenant_context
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

