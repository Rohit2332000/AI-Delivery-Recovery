
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class NDRWebhookPayload(BaseModel):
    event_id: str = Field(..., min_length=1)
    awb: str = Field(..., min_length=1)
    reason_code: str = Field(..., min_length=1)
    reason_description: str | None = None
    status: str = "open"
    language: str | None = None
    occurred_at: datetime | None = None
    customer: dict[str, Any] | None = None
    shipment: dict[str, Any] | None = None

    model_config = {"extra": "allow"}


class NDRWebhookResponse(BaseModel):
    success: bool
    message: str
    ndr_id: str | None = None
    conversation_id: str | None = None
