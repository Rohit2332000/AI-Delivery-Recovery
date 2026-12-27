
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.shipment import Shipment
from app.models.ndr import NDR

from app.models.conversation import Conversation

class ShipmentService:

    @staticmethod
    async def get_by_awb(
        session: AsyncSession,
        awb: str,
    ) -> Shipment | None:
        """Retrieve a shipment by its TMS AWB."""

        if not awb or not awb.strip():
            return None

        query = (
            select(Shipment)
            .where(Shipment.tms_awb == awb.strip())
            .options(
                selectinload(Shipment.customer),
                selectinload(Shipment.ndr_events),
                selectinload(Shipment.recovery_actions),
            )
        )

        result = await session.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_ndr_for_shipment(
        session: AsyncSession,
        ndr_id: UUID,
        shipment_id: UUID,
    ) -> NDR | None:
        """
        Retrieve the exact NDR associated with a shipment.
        Prevents recovery actions from using an unrelated NDR.
        """

        query = select(NDR).where(
            NDR.id == ndr_id,
            NDR.shipment_id == shipment_id,
        )

        result = await session.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_conversation(
        session: AsyncSession,
        conversation_id: UUID,
    ) -> Conversation | None:
        """Retrieve a conversation with its shipment and NDR."""

        query = (
            select(Conversation)
            .where(Conversation.id == conversation_id)
            .options(
                selectinload(Conversation.shipment),
                selectinload(Conversation.ndr),
            )
        )

        result = await session.execute(query)
        return result.scalar_one_or_none()
