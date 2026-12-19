"""enable_rls_on_tenant_scoped_tables

Revision ID: 4fa9491f0826
Revises: fd18e09233e8
Create Date: 2026-12-19 03:09:21.355181

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '4fa9491f0826'
down_revision: Union[str, Sequence[str], None] = 'fd18e09233e8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Tables that require tenant isolation via RLS
TENANT_TABLES = [
    "documents",
    "document_versions",
    "clauses",
    "chunks",
    "regulatory_changes",
    "impact_findings",
    "audit_events",
]

# Helper to generate the USING/WITH CHECK expression
# Uses NULLIF to treat empty string as NULL, then casts to UUID
RLS_USING_EXPR = "tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid"


def _enable_rls_on_table(table_name: str) -> None:
    """Enable RLS and create policy for a tenant-scoped table."""
    # Enable row level security
    op.execute(f"ALTER TABLE {table_name} ENABLE ROW LEVEL SECURITY")
    # Force RLS so even table owners must pass the policy
    op.execute(f"ALTER TABLE {table_name} FORCE ROW LEVEL SECURITY")
    # Create the tenant isolation policy
    op.execute(
        f"""
        CREATE POLICY tenant_isolation_policy ON {table_name}
        USING ({RLS_USING_EXPR})
        WITH CHECK ({RLS_USING_EXPR})
        """
    )


def _disable_rls_on_table(table_name: str) -> None:
    """Disable RLS and drop policy for a tenant-scoped table."""
    op.execute(f"DROP POLICY IF EXISTS tenant_isolation_policy ON {table_name}")
    op.execute(f"ALTER TABLE {table_name} NO FORCE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table_name} DISABLE ROW LEVEL SECURITY")


def upgrade() -> None:
    """Upgrade schema: enable RLS on all tenant-scoped tables."""
    # Ensure the custom GUC exists (idempotent)
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_settings WHERE name = 'app.current_tenant_id'
            ) THEN
                EXECUTE 'CREATE EXTENSION IF NOT EXISTS pgcrypto';
            END IF;
        END $$;
        """
    )
    # The app.current_tenant_id setting is created automatically when first SET
    # No explicit CREATE needed for custom GUCs in PostgreSQL

    for table in TENANT_TABLES:
        _enable_rls_on_table(table)


def downgrade() -> None:
    """Downgrade schema: disable RLS on all tenant-scoped tables."""
    for table in reversed(TENANT_TABLES):
        _disable_rls_on_table(table)
