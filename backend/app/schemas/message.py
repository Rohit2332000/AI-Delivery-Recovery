
from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class MessageCreate(BaseModel):
    sender_type: str = Field(..., max_length=30)
    content: str
    language: str | None = Field(default=None, max_length=20)
    intent: str | None = Field(default=None, max_length=100)
    message_metadata: dict[str, Any] | None = None


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    conversation_id: UUID
    sender_type: str
    content: str
    language: str | None = None
    intent: str | None = None
    message_metadata: dict[str, Any] | None = None
    created_at: datetime
