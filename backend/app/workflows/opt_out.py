
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.tms_client import TMSClient
from app.services.shipment_service import ShipmentService
from app.services.idempotency_service import IdempotencyService


class OptOutWorkflow:
    def __init__(self, tms_client: TMSClient | None = None):
        self.tms = tms_client or TMSClient()

    @staticmethod
    def _result(
        success: bool,
        status: str,
        message: str,
        **extra: Any,
    ) -> dict[str, Any]:
        return {
            "success": success,
            "status": status,
            "message": message,
            **extra,
        }

    async def execute(
        self,
        session: AsyncSession,
        conversation_id: UUID,
    ) -> dict[str, Any]:

        # 1. Retrieve the conversation.
        conversation = await ShipmentService.get_conversation(
            session,
            conversation_id,
        )

        if conversation is None:
            return self._result(
                False,
                "rejected",
                "Conversation was not found. Do not send further recovery messages until opt-out is recorded.",
            )

        # 2. Pause messaging locally immediately.
        conversation.ai_paused = True

        try:
            await session.commit()
        except Exception:
            await session.rollback()
            return self._result(
                False,
                "unknown",
                "Could not persist the local opt-out. Stop all recovery messaging and escalate for manual handling.",
            )

        # Refresh the conversation's related records after committing.
        shipment = conversation.shipment
        ndr = conversation.ndr

        if shipment is None or ndr is None:
            return self._result(
                False,
                "unknown",
                "Local messaging is paused, but shipment or NDR information is missing. TMS opt-out requires manual handling.",
            )

        awb = shipment.tms_awb

        if not awb:
            return self._result(
                False,
                "unknown",
                "Local messaging is paused, but shipment AWB is missing. TMS opt-out requires manual handling.",
            )

        # 3. Create an idempotent opt-out action.
        try:
            action = await IdempotencyService.get_or_create_action(
                session=session,
                shipment_id=shipment.id,
                ndr_id=ndr.id,
                action_type="opt_out",
                request_payload={
                    "opt_out": True,
                },
                conversation_id=conversation.id,
            )
        except Exception:
            return self._result(
                False,
                "unknown",
                "Local messaging is paused, but the TMS opt-out action could not be recorded.",
                awb=awb,
            )

        if action.status in ("booked", "completed"):
            return self._result(
                True,
                "completed",
                "Customer is opted out. Recovery messaging remains paused.",
                awb=awb,
            )

        # Never repeat a write with an uncertain outcome.
        if action.status in ("processing", "unknown"):
            return self._result(
                False,
                "unknown",
                "Local messaging is paused. TMS opt-out has an uncertain outcome and requires reconciliation.",
                awb=awb,
            )

        # 4. Atomically claim the action.
        claimed = await IdempotencyService.claim_action(
            session,
            action,
        )

        if not claimed:
            return self._result(
                False,
                "processing",
                "Local messaging is paused. Another process is handling the TMS opt-out.",
                awb=awb,
            )

        # 5. Submit the opt-out request exactly once.
        try:
            await self.tms.opt_out(
                awb=awb,
                idempotency_key=action.idempotency_key,
            )

            # 6. Verify opt-out status directly with TMS.
            verified_shipment = await self.tms.get_shipment(awb)

            if not isinstance(verified_shipment, dict):
                raise ValueError("Invalid TMS verification response.")

            if verified_shipment.get("opted_out") is not True:
                await IdempotencyService.update_action(
                    session,
                    action,
                    status="unknown",
                    error_message="TMS did not confirm opt-out status.",
                )

                return self._result(
                    False,
                    "unknown",
                    "Local messaging is paused, but TMS has not confirmed opt-out. Manual reconciliation is required.",
                    awb=awb,
                )

            # 7. Record confirmed completion.
            await IdempotencyService.update_action(
                session,
                action,
                status="completed",
                response_payload={
                    "opted_out": True,
                    "verified": True,
                },
            )

            return self._result(
                True,
                "completed",
                "Opt-out confirmed by TMS. Recovery messaging remains paused.",
                awb=awb,
            )

        except Exception:
            await IdempotencyService.update_action(
                session,
                action,
                status="unknown",
                error_message="TMS opt-out outcome could not be verified.",
            )

            return self._result(
                False,
                "unknown",
                "Local messaging is paused. TMS opt-out outcome is uncertain and will not be resubmitted automatically.",
                awb=awb,
            )
