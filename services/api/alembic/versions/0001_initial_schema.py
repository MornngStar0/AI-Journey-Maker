"""Initial AI Journey Maker schema with RLS policies and FTS indexes

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-01
"""
from collections.abc import Sequence

from alembic import op
from app.models import Base

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TENANT_TABLES = [
    "memberships",
    "invitations",
    "retention_policies",
    "audit_logs",
    "notifications",
    "integration_connections",
    "projects",
    "application_environments",
    "capture_sessions",
    "capture_sources",
    "media_assets",
    "transcript_segments",
    "screenshots",
    "capture_events",
    "visual_analysis_results",
    "sync_anchors",
    "processing_jobs",
    "workflows",
    "workflow_versions",
    "workflow_steps",
    "workflow_edges",
    "evidence_links",
    "review_records",
    "comments",
    "exports",
]


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)

    if bind.dialect.name == "postgresql":
        for table in TENANT_TABLES:
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(
                f"""
                CREATE POLICY tenant_isolation_{table} ON {table}
                USING (
                    current_setting('app.rls_bypass', true) = 'true'
                    OR organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
                )
                WITH CHECK (
                    current_setting('app.rls_bypass', true) = 'true'
                    OR organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
                )
                """
            )

        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_workflows_fts ON workflows "
            "USING GIN (to_tsvector('english', coalesce(name, '') || ' ' || coalesce(module, '') || ' ' || coalesce(summary, '')))"
        )
        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_workflow_steps_fts ON workflow_steps "
            "USING GIN (to_tsvector('english', coalesce(title, '') || ' ' || coalesce(action, '')))"
        )
        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_transcript_segments_fts ON transcript_segments "
            "USING GIN (to_tsvector('english', coalesce(text, '')))"
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP INDEX IF EXISTS ix_transcript_segments_fts")
        op.execute("DROP INDEX IF EXISTS ix_workflow_steps_fts")
        op.execute("DROP INDEX IF EXISTS ix_workflows_fts")
        for table in TENANT_TABLES:
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{table} ON {table}")
            op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")

    Base.metadata.drop_all(bind=bind)
