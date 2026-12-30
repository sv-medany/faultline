"""Let the workers move documents along, and say why a document failed"""

from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    op.execute("ALTER TABLE documents ADD COLUMN failure_reason varchar")
    # Row-level security still applies: a worker names the tenant of the event it is handling.
    op.execute("GRANT SELECT, UPDATE (status, failure_reason) ON documents TO faultline_worker")
    op.execute("GRANT INSERT ON outbox_events TO faultline_worker")


def downgrade() -> None:
    op.execute("REVOKE ALL ON documents, outbox_events FROM faultline_worker")
    op.execute("REVOKE UPDATE (status, failure_reason) ON documents FROM faultline_worker")
    op.execute("ALTER TABLE documents DROP COLUMN failure_reason")
