
import hashlib
import json
from datetime import date
from typing import Any
from uuid import UUID, uuid5, NAMESPACE_URL
from sqlalchemy import update
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.recovery_action import RecoveryAction


class IdempotencyService:

    @staticmethod
    def generate_key(
        shipment_id: UUID,
        ndr_id: UUID,
        action_type: str,
        request_payload: dict[str, Any],
    ) -> str:
        """
        Generate a deterministic key for the same business action.
        """

        canonical_payload = json.dumps(
            request_payload,
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        )

        identity = (
            f"{shipment_id}:{ndr_id}:{action_type}:{canonical_payload}"
        )

        return str(uuid5(NAMESPACE_URL, identity))

    @staticmethod
    async def get_or_create_action(
        session: AsyncSession,
        shipment_id: UUID,
        ndr_id: UUID,
        action_type: str,
        request_payload: dict[str, Any],
        conversation_id: UUID | None = None,
        scheduled_date: date | None = None,
        scheduled_slot: str | None = None,
    ) -> RecoveryAction:
        """
        Retrieve an existing action or persist a new one.

        The action is committed before the external TMS write.
        """

        key = IdempotencyService.generate_key(
            shipment_id=shipment_id,
            ndr_id=ndr_id,
            action_type=action_type,
            request_payload=request_payload,
        )

        query = select(RecoveryAction).where(
            RecoveryAction.idempotency_key == key
        )

        existing = await session.scalar(query)

        if existing:
            return existing

        action = RecoveryAction(
            shipment_id=shipment_id,
            ndr_id=ndr_id,
            conversation_id=conversation_id,
            action_type=action_type,
            status="pending",
            idempotency_key=key,
            request_payload=request_payload,
            scheduled_date=scheduled_date,
            scheduled_slot=scheduled_slot,
        )

        session.add(action)

        try:
            await session.commit()
            await session.refresh(action)
            return action

        except IntegrityError:
            # Another request may have created the same action.
            await session.rollback()

            existing = await session.scalar(query)

            if existing:
                return existing

            raise

    @staticmethod
    async def update_action(
        session: AsyncSession,
        action: RecoveryAction,
        status: str,
        response_payload: dict[str, Any] | None = None,
        error_message: str | None = None,
    ) -> RecoveryAction:

        action.status = status
        action.response_payload = response_payload
        action.error_message = error_message

        await session.commit()
        await session.refresh(action)

        return action

    @staticmethod
    async def claim_action(
        session: AsyncSession,
        action: RecoveryAction,
    ) -> bool:
        """
        Atomically claim a pending action.

        Only one concurrent request can change pending to processing.
        """

        statement = (
            update(RecoveryAction)
            .where(
                RecoveryAction.id == action.id,
                RecoveryAction.status == "pending",
            )
            .values(status="processing")
            .returning(RecoveryAction.id)
        )

        result = await session.execute(statement)
        claimed_id = result.scalar_one_or_none()

        await session.commit()
        await session.refresh(action)

        return claimed_id is not None
