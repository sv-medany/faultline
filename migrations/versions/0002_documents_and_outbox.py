"""Documents and the outbox, kept apart by row-level security"""

from alembic import op

revision = "0002"
down_revision = "0001"

TENANT_TABLES = ("documents", "outbox_events")


def upgrade() -> None:
    op.execute("""
        CREATE TABLE documents (
            id uuid PRIMARY KEY,
            tenant_id uuid NOT NULL REFERENCES tenants (id),
            filename varchar NOT NULL,
            content_type varchar NOT NULL,
            object_key varchar NOT NULL UNIQUE,
            status varchar NOT NULL DEFAULT 'pending',
            created_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute(
        "CREATE INDEX ix_documents_tenant_id_created_at ON documents (tenant_id, created_at)"
    )
    op.execute("""
        CREATE TABLE outbox_events (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            tenant_id uuid NOT NULL REFERENCES tenants (id),
            event_type varchar NOT NULL,
            payload jsonb NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            published_at timestamptz
        )
    """)
    op.execute("""
        CREATE INDEX ix_outbox_events_unsent ON outbox_events (tenant_id, id)
        WHERE published_at IS NULL
    """)

    for table in TENANT_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        # With no tenant set, this compares with NULL and matches no rows.
        op.execute(f"""
            CREATE POLICY tenant_only ON {table}
            USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
        """)
    op.execute("GRANT SELECT, INSERT, UPDATE ON documents TO faultline_app")
    op.execute("GRANT SELECT, INSERT ON outbox_events TO faultline_app")


def downgrade() -> None:
    op.execute("DROP TABLE outbox_events, documents")
