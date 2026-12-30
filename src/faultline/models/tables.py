# Every table, column and index in one place, to read and to check.
# Queries never use this file: they are plain SQL in repositories/.
# After a migration, change it here too. "alembic check" fails when a column or an index is
# missing. It does not compare index conditions, security rules or permissions.
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, ForeignKey, Identity, Index, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class TenantTable(Base):
    __tablename__ = "tenants"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    name: Mapped[str]
    # Empty means the company's key was revoked and not replaced yet.
    api_key_hash: Mapped[str | None] = mapped_column(unique=True)


class MemberTable(Base):
    __tablename__ = "members"
    __table_args__ = (
        # Someone who was removed can be added again, so only active emails must differ.
        Index(
            "ix_members_active_email",
            "tenant_id",
            "email",
            unique=True,
            postgresql_where=text("revoked_at IS NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenants.id"))
    email: Mapped[str]
    access_key_hash: Mapped[str] = mapped_column(unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DocumentTable(Base):
    __tablename__ = "documents"
    __table_args__ = (
        Index("ix_documents_tenant_id_created_at", "tenant_id", "created_at"),
        # Counted every second, by the view uploads_in_progress.
        Index("ix_documents_pending", "tenant_id", postgresql_where=text("status = 'pending'")),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenants.id"))
    filename: Mapped[str]
    content_type: Mapped[str]
    object_key: Mapped[str] = mapped_column(unique=True)
    status: Mapped[str] = mapped_column(server_default="pending")
    failure_reason: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class OutboxEventTable(Base):
    __tablename__ = "outbox_events"
    __table_args__ = (
        # The relay only looks for unsent events, so the index holds nothing else.
        Index(
            "ix_outbox_events_unsent",
            "tenant_id",
            "id",
            postgresql_where=text("published_at IS NULL AND failed_at IS NULL"),
        ),
        Index(
            "ix_outbox_events_unpublished_uploads",
            "tenant_id",
            postgresql_where=text("published_at IS NULL AND event_type = 'document.uploaded'"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenants.id"))
    event_type: Mapped[str]
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(server_default=text("0"))
    # Set after too many refusals. Clear it to let the relay try again.
    failed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
