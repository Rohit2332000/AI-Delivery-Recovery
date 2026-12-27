
import logging
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import TMSDataError
from app.dependencies import get_db
from app.services.ndr_service import NDRService
from app.services.notification_service import NotificationService


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/webhooks",
    tags=["Webhooks"],
)


class NDRWebhookRequest(BaseModel):
    event: str = "ndr.created"
    data: dict[str, Any]


@router.post("/ndr")
async def receive_ndr_webhook(
    payload: NDRWebhookRequest,
    session: AsyncSession = Depends(get_db),
):
    if payload.event != "ndr.created":
        raise HTTPException(
            status_code=400,
            detail="Unsupported webhook event.",
        )

    try:
        result = await NDRService.ingest_event(
            session=session,
            event=payload.data,
        )

        notification_result = None

        if result.get("created"):
            notification_result = (
                await NotificationService.send_initial_message(
                    session=session,
                    conversation_id=UUID(result["conversation_id"]),
                )
            )

        logger.info(
            "NDR webhook processed | created=%s | notification=%s",
            result.get("created", False),
            (
                notification_result.get("status")
                if notification_result
                else "not_required"
            ),
        )

        return {
            "status": "processed",
            **result,
            "notification": notification_result,
        }

    except TMSDataError:
        logger.warning(
            "NDR webhook rejected due to invalid event data."
        )
        raise HTTPException(
            status_code=422,
            detail="Invalid NDR event data.",
        )
