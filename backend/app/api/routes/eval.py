
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.integrations.tms_client import TMSClient
from app.services.polling_service import PollingService
from app.services.ndr_service import NDRService
from app.services.notification_service import NotificationService
from app.models.message import Message
from app.api.routes.conversations import (
    CustomerMessageRequest,
    receive_customer_message,
)


router = APIRouter(
    prefix="/eval",
    tags=["Evaluation"],
)

# Process-local storage for single-worker evaluation deployments.
# Do not use this approach for multi-worker production deployments.
_eval_tms_keys: dict[str, str] = {}


class EvalStartRequest(BaseModel):
    awb: str = Field(min_length=1, max_length=100)
    tms_api_key: str = Field(min_length=1)


class EvalMessageRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


@router.post("/conversations")
async def start_eval_conversation(
    payload: EvalStartRequest,
    session: AsyncSession = Depends(get_db),
):
    """Start an evaluation conversation for a TMS shipment."""

    try:
        async with TMSClient(api_key=payload.tms_api_key) as tms:
            response = await tms.get_ndr_by_awb(payload.awb)

        events = PollingService.extract_events(response)

        event = next(
            (
                item
                for item in events
                if str(item.get("awb", "")).strip() == payload.awb.strip()
            ),
            None,
        )

        if event is None:
            raise HTTPException(
                status_code=404,
                detail="No NDR found for the supplied AWB.",
            )

        result = await NDRService.ingest_event(
            session=session,
            event=event,
        )

        conversation_id = UUID(result["conversation_id"])

        # Retain the supplied key for subsequent evaluation messages.
        _eval_tms_keys[str(conversation_id)] = payload.tms_api_key

        initial_message = await session.scalar(
            select(Message)
            .where(
                Message.conversation_id == conversation_id,
                Message.sender_type == "assistant",
                Message.message_metadata["notification_type"].astext
                == "initial",
            )
            .order_by(Message.created_at.asc())
        )

        # End the implicit transaction opened by the query before
        # NotificationService starts its own transaction.
        await session.commit()

        if initial_message is None:
            notification = await NotificationService.send_initial_message(
                session=session,
                conversation_id=conversation_id,
            )

            if not notification.get("success"):
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Unable to create the initial evaluation message: "
                        f"{notification.get('status')}"
                    ),
                )

            if notification.get("message_id"):
                initial_message = await session.get(
                    Message,
                    UUID(notification["message_id"]),
                )
            else:
                # Handle a concurrent request that created the initial message.
                initial_message = await session.scalar(
                    select(Message)
                    .where(
                        Message.conversation_id == conversation_id,
                        Message.sender_type == "assistant",
                        Message.message_metadata["notification_type"].astext
                        == "initial",
                    )
                    .order_by(Message.created_at.asc())
                )

        if initial_message is None:
            raise HTTPException(
                status_code=500,
                detail="Initial evaluation message was not persisted.",
            )

        return {
            "conversation_id": str(conversation_id),
            "messages": [
                {"text": initial_message.content}
            ],
        }

    except HTTPException:
        raise

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=(
                "Unable to start evaluation conversation: "
                f"{type(exc).__name__}"
            ),
        ) from exc


@router.post("/conversations/{conversation_id}/messages")
async def send_eval_message(
    conversation_id: UUID,
    payload: EvalMessageRequest,
    session: AsyncSession = Depends(get_db),
):
    """Process one evaluation message and wait for agent processing."""

    tms_api_key = _eval_tms_keys.get(str(conversation_id))

    if not tms_api_key:
        raise HTTPException(
            status_code=404,
            detail="Evaluation conversation not found or expired.",
        )

    result = await receive_customer_message(
        conversation_id=conversation_id,
        payload=CustomerMessageRequest(message=payload.text),
        session=session,
        tms_api_key=tms_api_key,
    )

    return {
        "messages": [
            {"text": result.get("assistant_response", "")}
        ],
    }
