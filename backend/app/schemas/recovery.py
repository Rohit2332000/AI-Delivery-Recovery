
from datetime import date, datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class RecoveryActionCreate(BaseModel):
    shipment_id: UUID
    ndr_id: UUID
    conversation_id: UUID | None = None
    action_type: str = Field(..., max_length=50)
    request_payload: dict[str, Any] | None = None
    scheduled_date: date | None = None
    scheduled_slot: str | None = Field(default=None, max_length=50)
    customer_confirmed: bool = False


class RecoveryActionUpdate(BaseModel):
    status: str | None = Field(default=None, max_length=30)
    response_payload: dict[str, Any] | None = None
    scheduled_date: date | None = None
    scheduled_slot: str | None = Field(default=None, max_length=50)
    customer_confirmed: bool | None = None
    error_message: str | None = None
    executed_at: datetime | None = None


class RecoveryActionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    shipment_id: UUID
    ndr_id: UUID
    conversation_id: UUID | None = None
    operator_id: UUID | None = None
    action_type: str
    status: str
    idempotency_key: str
    request_payload: dict[str, Any] | None = None
    response_payload: dict[str, Any] | None = None
    scheduled_date: date | None = None
    scheduled_slot: str | None = None
    customer_confirmed: bool
    error_message: str | None = None
    executed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class RecoveryActionListResponse(BaseModel):
    items: list[RecoveryActionResponse]
    total: int
    page: int = 1
    page_size: int = 50
