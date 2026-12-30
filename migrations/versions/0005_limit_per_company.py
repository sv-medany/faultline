"""Tell the relay how many uploads each company has in progress"""

from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade() -> None:
    # Both hold only unfinished work, so they stay small however many documents there are.
    op.execute("""
        CREATE INDEX ix_documents_pending ON documents (tenant_id)
        WHERE status = 'pending'
    """)
    op.execute("""
        CREATE INDEX ix_outbox_events_unpublished_uploads ON outbox_events (tenant_id)
        WHERE published_at IS NULL AND event_type = 'document.uploaded'
    """)
    # In progress means: not finished, and no longer waiting in the outbox.
    # The view runs with the rights of its owner, so the relay sees one number and no documents.
    op.execute("""
        CREATE VIEW uploads_in_progress AS
        SELECT tenant_id, greatest(unfinished.amount - coalesce(waiting.amount, 0), 0) AS amount
        FROM (
            SELECT tenant_id, count(*) AS amount
            FROM documents
            WHERE status = 'pending'
            GROUP BY tenant_id
        ) AS unfinished
        LEFT JOIN (
            SELECT tenant_id, count(*) AS amount
            FROM outbox_events
            WHERE published_at IS NULL AND event_type = 'document.uploaded'
            GROUP BY tenant_id
        ) AS waiting USING (tenant_id)
    """)
    op.execute("GRANT SELECT ON uploads_in_progress TO faultline_relay")


def downgrade() -> None:
    op.execute("DROP VIEW uploads_in_progress")
    op.execute("DROP INDEX ix_outbox_events_unpublished_uploads")
    op.execute("DROP INDEX ix_documents_pending")
