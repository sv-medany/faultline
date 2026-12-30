"""Let the relay read the outbox of every company, and record what it delivered"""

from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE outbox_events
        ADD COLUMN attempts integer NOT NULL DEFAULT 0,
        ADD COLUMN failed_at timestamptz
    """)
    op.execute("DROP INDEX ix_outbox_events_unsent")
    op.execute("""
        CREATE INDEX ix_outbox_events_unsent ON outbox_events (tenant_id, id)
        WHERE published_at IS NULL AND failed_at IS NULL
    """)
    op.execute("GRANT SELECT ON outbox_events TO faultline_relay")
    op.execute("""
        GRANT UPDATE (published_at, attempts, failed_at) ON outbox_events TO faultline_relay
    """)
    op.execute("CREATE POLICY relay_sees_all ON outbox_events TO faultline_relay USING (true)")


def downgrade() -> None:
    op.execute("DROP POLICY relay_sees_all ON outbox_events")
    op.execute("REVOKE ALL ON outbox_events FROM faultline_relay")
    op.execute("""
        REVOKE UPDATE (published_at, attempts, failed_at) ON outbox_events FROM faultline_relay
    """)
    op.execute("DROP INDEX ix_outbox_events_unsent")
    op.execute("ALTER TABLE outbox_events DROP COLUMN attempts, DROP COLUMN failed_at")
    op.execute("""
        CREATE INDEX ix_outbox_events_unsent ON outbox_events (tenant_id, id)
        WHERE published_at IS NULL
    """)
