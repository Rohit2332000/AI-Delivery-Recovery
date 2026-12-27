import uuid
from datetime import datetime, timezone


from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    String,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Conversation(Base):
    __tablename__ = "conversations"

    __table_args__ = (
        Index("ix_conversations_status", "status"),
        Index("ix_conversations_customer_id", "customer_id"),
        Index("ix_conversations_assigned_operator", "assigned_operator_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    ndr_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ndr_events.id"),
        nullable=False,
        unique=True,
    )

    shipment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("shipments.id"),
        nullable=False,
    )

    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("customers.id"),
        nullable=False,
    )

    assigned_operator_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("operators.id"),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(40),
        default="active",
        nullable=False,
    )

    current_intent: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    language: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    pending_agent_state: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )
    is_human_handover: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    ai_paused: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    last_message_at: Mapped[datetime | None] = mapped_column(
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

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    ndr: Mapped["NDR"] = relationship(
        back_populates="conversation",
    )

    shipment: Mapped["Shipment"] = relationship(
        back_populates="conversations",
    )

    customer: Mapped["Customer"] = relationship(
        back_populates="conversations",
    )

    assigned_operator: Mapped["Operator | None"] = relationship(
        back_populates="assigned_conversations",
        foreign_keys=[assigned_operator_id],
    )

    messages: Mapped[list["Message"]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="Message.created_at",
    )

    recovery_actions: Mapped[list["RecoveryAction"]] = relationship(
        back_populates="conversation",
    )

    def __repr__(self) -> str:
        return f"<Conversation(id={self.id}, status={self.status})>"