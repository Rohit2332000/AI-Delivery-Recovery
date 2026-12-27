
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.message import MessageResponse


class ConversationBase(BaseModel):
    status: str = Field(default="active", max_length=30)
    current_intent: str | None = Field(default=None, max_length=100)
    language: str | None = Field(default=None, max_length=20)
    is_human_handover: bool = False
    ai_paused: bool = False


class ConversationCreate(BaseModel):
    ndr_id: UUID
    shipment_id: UUID
    customer_id: UUID
    language: str | None = Field(default=None, max_length=20)


class ConversationUpdate(BaseModel):
    status: str | None = Field(default=None, max_length=30)
    current_intent: str | None = Field(default=None, max_length=100)
    language: str | None = Field(default=None, max_length=20)
    assigned_operator_id: UUID | None = None
    is_human_handover: bool | None = None
    ai_paused: bool | None = None
    resolved_at: datetime | None = None


class ConversationResponse(ConversationBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    ndr_id: UUID
    shipment_id: UUID
    customer_id: UUID
    assigned_operator_id: UUID | None = None
    started_at: datetime
    last_message_at: datetime | None = None
    resolved_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ConversationDetailResponse(ConversationResponse):
    messages: list[MessageResponse] = Field(default_factory=list)


class ConversationListResponse(BaseModel):
    items: list[ConversationResponse]
    total: int
    page: int = 1
    page_size: int = 50
