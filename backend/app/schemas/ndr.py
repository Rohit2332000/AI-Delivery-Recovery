
from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class NDRBase(BaseModel):
    reason_code: str = Field(..., max_length=100)
    reason_description: str | None = None
    status: str = Field(default="open", max_length=50)
    language: str | None = Field(default=None, max_length=20)


class NDRCreate(NDRBase):
    tms_event_id: str = Field(..., max_length=150)
    shipment_id: UUID
    raw_event: dict[str, Any] | None = None


class NDRUpdate(BaseModel):
    reason_code: str | None = Field(default=None, max_length=100)
    reason_description: str | None = None
    status: str | None = Field(default=None, max_length=50)
    language: str | None = Field(default=None, max_length=20)
    contacted_at: datetime | None = None
    resolved_at: datetime | None = None


class NDRResponse(NDRBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tms_event_id: str
    shipment_id: UUID
    raw_event: dict[str, Any] | None = None
    received_at: datetime
    contacted_at: datetime | None = None
    resolved_at: datetime | None = None
    created_at: datetime


class NDRListResponse(BaseModel):
    items: list[NDRResponse]
    total: int
    page: int = 1
    page_size: int = 50
