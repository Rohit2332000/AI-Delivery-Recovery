import uuid
from datetime import date, datetime, timezone

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class RecoveryAction(Base):
    __tablename__ = "recovery_actions"

    __table_args__ = (
        Index("ix_recovery_actions_status", "status"),
        Index("ix_recovery_actions_action_type", "action_type"),
        Index("ix_recovery_actions_shipment_id", "shipment_id"),
        Index("ix_recovery_actions_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    shipment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("shipments.id"),
        nullable=False,
    )

    ndr_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ndr_events.id"),
        nullable=False,
    )

    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("conversations.id"),
        nullable=True,
    )

    operator_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("operators.id"),
        nullable=True,
    )

    action_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(40),
        default="pending",
        nullable=False,
    )

    idempotency_key: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
        unique=True,
    )

    request_payload: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    response_payload: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    scheduled_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    scheduled_slot: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    customer_confirmed: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    executed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    shipment: Mapped["Shipment"] = relationship(
        back_populates="recovery_actions",
    )

    ndr: Mapped["NDR"] = relationship(
        back_populates="recovery_actions",
    )

    conversation: Mapped["Conversation | None"] = relationship(
        back_populates="recovery_actions",
    )

    operator: Mapped["Operator | None"] = relationship(
        back_populates="recovery_actions",
    )

    def __repr__(self) -> str:
        return f"<RecoveryAction(id={self.id}, type={self.action_type}, status={self.status})>"