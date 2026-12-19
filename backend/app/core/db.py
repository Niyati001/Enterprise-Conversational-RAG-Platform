import uuid
from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

engine = create_engine(settings.effective_database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def set_tenant_context(db: Session, tenant_id: uuid.UUID) -> None:
    """
    Set the PostgreSQL session context for RLS tenant isolation.

    Uses set_config() with is_local=false (equivalent to SET) which:
    - Is session-scoped (persists for the entire database session/request)
    - Works with the RLS policy using current_setting('app.current_tenant_id', true)
    - The 'true' parameter in current_setting means return NULL if unset (fail-closed behavior)
    - Does not require pre-defining the custom GUC in postgresql.conf

    Args:
        db: SQLAlchemy session
        tenant_id: UUID of the tenant to set as current context
    """
    db.execute(
        text("SELECT set_config('app.current_tenant_id', :tid, false)"),
        {"tid": str(tenant_id)},
    )