
from datetime import date
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class AgentMessageRequest(BaseModel):
    conversation_id: UUID
    message: str = Field(..., min_length=1, max_length=5000)
    language: str | None = Field(default=None, max_length=20)


class AgentMessageResponse(BaseModel):
    conversation_id: UUID
    response: str
    intent: str | None = None
    status: str
    requires_human: bool = False
    missing_information: list[str] = Field(default_factory=list)
    recovery_action_id: UUID | None = None
    recovery_result: dict[str, Any] | None = None


class AgentStateSummary(BaseModel):
    conversation_id: UUID
    intent: str | None = None
    customer_confirmed: bool = False
    requested_date: date | None = None
    requested_slot: str | None = None
    new_address: dict[str, Any] | None = None
    is_human_handover: bool = False


class AgentIntentResult(BaseModel):
    intent: Literal[
        "reschedule",
        "address_correction",
        "prepaid_conversion",
        "rto_request",
        "opt_out",
        "abuse",
        "order_not_recognized",
        "unknown",
    ]
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
