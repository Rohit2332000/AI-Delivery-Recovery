
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.tms_client import TMSClient
from app.services.shipment_service import ShipmentService
from app.services.idempotency_service import IdempotencyService


class PrepaidConversionWorkflow:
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
    customer_confirmed: bool = False,
) -> dict[str, Any]:

        if customer_confirmed is not True:
            return self._result(
                False,
                "rejected",
                "Explicit customer confirmation is required before converting COD to prepaid.",
            )
        
        # 1. Retrieve conversation and related shipment/NDR.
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

        # 2. Verify the current shipment state with TMS.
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

        current_payment_mode = str(
            tms_shipment.get("payment_mode", "")
        ).upper()

        if current_payment_mode == "PREPAID":
            return self._result(
                True,
                "completed",
                "Shipment is already prepaid.",
            )

        if current_payment_mode != "COD":
            return self._result(
                False,
                "rejected",
                "Shipment payment mode could not be verified as COD.",
            )

        # 3. Create deterministic idempotency action.
        action = await IdempotencyService.get_or_create_action(
            session=session,
            shipment_id=shipment.id,
            ndr_id=ndr.id,
            action_type="prepaid_conversion",
            request_payload={
                "payment_mode": "prepaid",
            },
            conversation_id=conversation.id,
        )

        action.customer_confirmed = True
        await session.commit()

        if action.status in ("booked", "completed"):
            return self._result(
                True,
                "completed",
                "Prepaid conversion has already been recorded.",
            )

        # Never repeat a write with an uncertain outcome.
        if action.status == "processing":
            return self._result(
                False,
                "processing",
                "Another process is already handling this conversion.",
            )

        if action.status == "unknown":
            return self._result(
                False,
                "unknown",
                "Prepaid conversion has an uncertain outcome. Manual reconciliation is required.",
            )

        # 4. Atomically claim action.
        claimed = await IdempotencyService.claim_action(
            session,
            action,
        )

        if not claimed:
            return self._result(
                False,
                "processing",
                "Another process is already handling this conversion.",
            )

        # 5. Submit prepaid conversion once.
        
        # 5. Submit prepaid conversion once.
        try:
            await self.tms.convert_to_prepaid(
                awb=awb,
                idempotency_key=action.idempotency_key,
            )

            # 6. Verify the result directly with TMS.
            verified_shipment = await self.tms.get_shipment(awb)

            if not isinstance(verified_shipment, dict):
                raise ValueError("Invalid shipment verification response.")

            verified_mode = str(
                verified_shipment.get("payment_mode", "")
            ).upper()

            if verified_mode != "PREPAID":
                await IdempotencyService.update_action(
                    session,
                    action,
                    status="unknown",
                    error_message="TMS did not confirm prepaid payment mode.",
                )

                return self._result(
                    False,
                    "unknown",
                    "TMS has not confirmed the prepaid conversion. Manual reconciliation is required.",
                )

            # 7. Update local database only after TMS confirmation.
            shipment.payment_mode = "PREPAID"

            await IdempotencyService.update_action(
                session,
                action,
                status="completed",
                response_payload={
                    "payment_mode": "PREPAID",
                    "verified": True,
                },
            )

            return self._result(
                True,
                "completed",
                "TMS confirmed the prepaid conversion.",
                awb=awb,
            )

        except Exception:
            await IdempotencyService.update_action(
                session,
                action,
                status="unknown",
                error_message="Prepaid conversion could not be verified.",
            )

            return self._result(
                False,
                "unknown",
                "Prepaid conversion outcome is uncertain. It will not be submitted again automatically.",
            )
