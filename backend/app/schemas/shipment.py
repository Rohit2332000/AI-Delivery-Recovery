
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ShipmentBase(BaseModel):
    tms_awb: str = Field(..., max_length=100)
    order_id: str | None = Field(default=None, max_length=100)
    status: str = Field(default="in_transit", max_length=50)
    payment_mode: str = Field(default="COD", max_length=30)
    total_amount: Decimal | None = None
    address_line1: str | None = Field(default=None, max_length=255)
    landmark: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=100)
    pincode: str | None = Field(default=None, max_length=10)
    delivery_attempts: int = Field(default=0, ge=0)


class ShipmentCreate(ShipmentBase):
    customer_id: UUID


class ShipmentUpdate(BaseModel):
    order_id: str | None = Field(default=None, max_length=100)
    status: str | None = Field(default=None, max_length=50)
    payment_mode: str | None = Field(default=None, max_length=30)
    total_amount: Decimal | None = None
    address_line1: str | None = Field(default=None, max_length=255)
    landmark: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=100)
    pincode: str | None = Field(default=None, max_length=10)
    delivery_attempts: int | None = Field(default=None, ge=0)


class ShipmentResponse(ShipmentBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    customer_id: UUID
    last_synced_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ShipmentListResponse(BaseModel):
    items: list[ShipmentResponse]
    total: int
    page: int = 1
    page_size: int = 50
