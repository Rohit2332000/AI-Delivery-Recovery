import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Shipment(Base):
    __tablename__ = "shipments"

    __table_args__ = (
        Index("ix_shipments_tms_awb", "tms_awb", unique=True),
        Index("ix_shipments_status", "status"),
        Index("ix_shipments_customer_id", "customer_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    tms_awb: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        unique=True,
    )

    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("customers.id"),
        nullable=False,
    )

    order_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(50),
        default="in_transit",
        nullable=False,
    )

    payment_mode: Mapped[str] = mapped_column(
        String(30),
        default="COD",
        nullable=False,
    )

    total_amount: Mapped[float | None] = mapped_column(
        Numeric(12, 2),
        nullable=True,
    )

    address_line1: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    landmark: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    city: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    pincode: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
    )

    delivery_attempts: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    last_synced_at: Mapped[datetime | None] = mapped_column(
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

    customer: Mapped["Customer"] = relationship(
        back_populates="shipments",
    )

    ndr_events: Mapped[list["NDR"]] = relationship(
        back_populates="shipment",
    )

    conversations: Mapped[list["Conversation"]] = relationship(
        back_populates="shipment",
    )

    recovery_actions: Mapped[list["RecoveryAction"]] = relationship(
        back_populates="shipment",
    )

    events: Mapped[list["ShipmentEvent"]] = relationship(
    back_populates="shipment",
    cascade="all, delete-orphan",
    order_by="ShipmentEvent.created_at",
)

    def __repr__(self) -> str:
        return f"<Shipment(id={self.id}, awb={self.tms_awb})>"