
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.tms_client import TMSClient
from app.services.shipment_service import ShipmentService
from app.services.idempotency_service import IdempotencyService


class RTOWorkflow:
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
        reason: str,
        customer_confirmed: bool = False,
    ) -> dict[str, Any]:

        # 1. Require explicit customer confirmation.
        if customer_confirmed is not True:
            return self._result(
                False,
                "rejected",
                "Explicit customer confirmation is required before requesting RTO.",
            )

        reason = reason.strip() if isinstance(reason, str) else ""

        if not reason:
            return self._result(
                False,
                "rejected",
                "An RTO reason is required.",
            )

        # 2. Retrieve conversation and related records.
        conversation = await ShipmentService.get_conversation(
            session,
            conversation_id,
        )

        if conversation is None:
            return self._result(
                False,
                "rejected",
                "Conversation was not found.",
            )

        if conversation.ai_paused or conversation.status != "active":
            return self._result(
                False,
                "rejected",
                "Conversation is not available for AI recovery.",
            )

        shipment = conversation.shipment
        ndr = conversation.ndr

        if shipment is None or ndr is None:
            return self._result(
                False,
                "rejected",
                "Shipment or NDR information is missing.",
            )

        if ndr.status != "open":
            return self._result(
                False,
                "rejected",
                "This NDR is no longer open.",
            )

        awb = shipment.tms_awb

        if not awb:
            return self._result(
                False,
                "rejected",
                "Shipment AWB is missing.",
            )

        # 3. Verify current shipment status with TMS.
        try:
            tms_shipment = await self.tms.get_shipment(awb)
        except Exception:
            return self._result(
                False,
                "unknown",
                "Could not verify shipment status with TMS.",
            )

        if not isinstance(tms_shipment, dict):
            return self._result(
                False,
                "unknown",
                "TMS returned an invalid shipment response.",
            )

        if tms_shipment.get("status") != "NDR":
            return self._result(
                False,
                "rejected",
                "Shipment is no longer in NDR status.",
            )

        if tms_shipment.get("opted_out") is True:
            return self._result(
                False,
                "rejected",
                "Customer has opted out of recovery.",
            )

        # 4. Create deterministic idempotency action.
        action = await IdempotencyService.get_or_create_action(
            session=session,
            shipment_id=shipment.id,
            ndr_id=ndr.id,
            action_type="rto_request",
            request_payload={
                "reason": reason,
            },
            conversation_id=conversation.id,
        )

        action.customer_confirmed = True
        await session.commit()

        if action.status in ("booked", "completed"):
            return self._result(
                True,
                "completed",
                "RTO request has already been recorded.",
                awb=awb,
            )

        # Never resubmit an action with an uncertain outcome.
        if action.status in ("processing", "unknown"):
            return self._result(
                False,
                "unknown",
                "RTO request has an uncertain outcome. Manual reconciliation is required.",
            )

        # 5. Atomically claim the action.
        claimed = await IdempotencyService.claim_action(
            session,
            action,
        )

        if not claimed:
            return self._result(
                False,
                "processing",
                "Another process is already handling this RTO request.",
            )

        # 6. Submit the RTO request exactly once.
        try:
            await self.tms.mark_rto(
                awb=awb,
                reason=reason,
                idempotency_key=action.idempotency_key,
            )

            # 7. Verify the result using TMS.
            verified_shipment = await self.tms.get_shipment(awb)

            if not isinstance(verified_shipment, dict):
                raise ValueError("Invalid shipment verification response.")

            verified_status = str(
                verified_shipment.get("status", "")
            ).upper()

            if verified_status != "RTO":
                await IdempotencyService.update_action(
                    session,
                    action,
                    status="unknown",
                    error_message="TMS did not confirm RTO status.",
                )

                return self._result(
                    False,
                    "unknown",
                    "TMS has not confirmed RTO. Manual reconciliation is required.",
                )

            # 8. Update local state only after TMS confirmation.
            shipment.status = "RTO"

            await IdempotencyService.update_action(
                session,
                action,
                status="completed",
                response_payload={
                    "status": "RTO",
                    "verified": True,
                },
            )

            return self._result(
                True,
                "completed",
                "TMS confirmed the RTO request.",
                awb=awb,
            )

        except Exception:
            await IdempotencyService.update_action(
                session,
                action,
                status="unknown",
                error_message="RTO outcome could not be verified.",
            )

            return self._result(
                False,
                "unknown",
                "RTO outcome is uncertain. It will not be submitted again automatically.",
            )
