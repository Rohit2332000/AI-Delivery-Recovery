import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    JSON,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class NDR(Base):
    __tablename__ = "ndr_events"

    __table_args__ = (
        Index("ix_ndr_tms_event_id", "tms_event_id", unique=True),
        Index("ix_ndr_status", "status"),
        Index("ix_ndr_reason_code", "reason_code"),
        Index("ix_ndr_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    tms_event_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        unique=True,
    )

    shipment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("shipments.id"),
        nullable=False,
    )

    reason_code: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    reason_description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(40),
        default="open",
        nullable=False,
    )

    language: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    raw_event: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    contacted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    shipment: Mapped["Shipment"] = relationship(
        back_populates="ndr_events",
    )

    conversation: Mapped["Conversation | None"] = relationship(
        back_populates="ndr",
        uselist=False,
    )

    recovery_actions: Mapped[list["RecoveryAction"]] = relationship(
        back_populates="ndr",
    )

    def __repr__(self) -> str:
        return f"<NDR(id={self.id}, reason={self.reason_code})>"