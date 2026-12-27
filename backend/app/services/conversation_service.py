
import logging
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.conversation import Conversation
from app.models.ndr import NDR


logger = logging.getLogger(__name__)


class ConversationService:

    @staticmethod
    async def create_conversation(
        session: AsyncSession,
        ndr_id: uuid.UUID,
    ) -> Conversation:
        """Create one conversation for an NDR event."""

        result = await session.execute(
            select(NDR)
            .options(selectinload(NDR.shipment))
            .where(NDR.id == ndr_id)
        )

        ndr = result.scalar_one_or_none()

        if ndr is None:
            raise ValueError("NDR event not found.")

        existing_result = await session.execute(
            select(Conversation).where(
                Conversation.ndr_id == ndr.id
            )
        )

        existing = existing_result.scalar_one_or_none()

        if existing:
            return existing

        shipment = ndr.shipment

        if shipment is None or shipment.customer_id is None:
            raise ValueError(
                "NDR shipment or customer relationship is missing."
            )

        conversation = Conversation(
            ndr_id=ndr.id,
            shipment_id=shipment.id,
            customer_id=shipment.customer_id,
            language=ndr.language,
            status="active",
            ai_paused=False,
            is_human_handover=False,
        )

        session.add(conversation)
        await session.flush()

        logger.info(
            "Conversation created | conversation_id=%s",
            conversation.id,
        )

        return conversation
