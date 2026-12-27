
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.tms_client import TMSClient
from app.services.shipment_service import ShipmentService
from app.services.idempotency_service import IdempotencyService
from app.agents.nodes.validate_request import validate_address


class AddressCorrectionWorkflow:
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

    
    @staticmethod
    def _is_pincode_serviceable(response: dict) -> bool | None:
        if not isinstance(response, dict):
            return None

        data = response.get("data")
        candidate = data if isinstance(data, dict) else response

        if candidate.get("valid") is False:
            return False

        serviceable = candidate.get("serviceable")

        if isinstance(serviceable, bool):
            return serviceable

        return None


    async def execute(
        self,
        session: AsyncSession,
        conversation_id: UUID,
        new_address: dict[str, str],
    ) -> dict[str, Any]:

        # 1. Validate the supplied address.
        if not isinstance(new_address, dict):
            return self._result(
                False,
                "rejected",
                "Address must contain house number, landmark, city and pincode.",
            )

        address = {
            "line1": str(new_address.get("line1") or "").strip(),
            "landmark": str(new_address.get("landmark") or "").strip(),
            "city": str(new_address.get("city") or "").strip(),
            "pincode": str(new_address.get("pincode") or "").strip(),
        }

        validation_errors = validate_address(address)

        if validation_errors:
            return self._result(
                False,
                "rejected",
                "The supplied address is incomplete or invalid.",
                errors=validation_errors,
            )

        # 2. Retrieve the conversation and related shipment/NDR.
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
                "This conversation is not available for AI address correction.",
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

        # 3. Check that the shipment is still eligible in the TMS.
        try:
            tms_shipment = await self.tms.get_shipment(awb)
        except Exception:
            return self._result(
                False,
                "unknown",
                "Could not verify shipment status with the TMS.",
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

        # 4. Verify pincode serviceability before creating a write action.
        try:
            pincode_response = await self.tms.check_pincode(
                address["pincode"]
            )
        except Exception:
            return self._result(
                False,
                "unknown",
                "Could not verify pincode serviceability.",
            )

        serviceable = self._is_pincode_serviceable(pincode_response)

        if serviceable is False:
            return self._result(
                False,
                "rejected",
                "The supplied pincode is not serviceable.",
            )

        if serviceable is None:
            return self._result(
                False,
                "unknown",
                "TMS did not confirm pincode serviceability. Address was not updated.",
            )

        # 5. Generate a deterministic idempotency action.
        payload = {
            "line1": address["line1"],
            "landmark": address["landmark"],
            "city": address["city"],
            "pincode": address["pincode"],
        }

        action = await IdempotencyService.get_or_create_action(
            session=session,
            shipment_id=shipment.id,
            ndr_id=ndr.id,
            action_type="address_correction",
            request_payload=payload,
            conversation_id=conversation.id,
        )

        if action.status in ("booked", "completed"):
            return self._result(
                True,
                "booked",
                "This address correction has already been recorded.",
            )

        # Never blindly repeat an action with an uncertain outcome.
        if action.status in ("processing", "unknown"):
            return self._result(
                False,
                "unknown",
                "Address update has an uncertain outcome. Manual reconciliation is required.",
            )

        # 6. Atomically claim the action.
        claimed = await IdempotencyService.claim_action(
            session,
            action,
        )

        if not claimed:
            return self._result(
                False,
                "processing",
                "Another process is already handling this address correction.",
            )

        # 7. Submit the address update exactly once.
        try:
            response = await self.tms.update_address(
                awb=awb,
                line1=address["line1"],
                landmark=address["landmark"],
                city=address["city"],
                pincode=address["pincode"],
                idempotency_key=action.idempotency_key,
            )

            if not isinstance(response, dict):
                await IdempotencyService.update_action(
                    session,
                    action,
                    status="unknown",
                    error_message="TMS returned an unexpected address update response.",
                )

                return self._result(
                    False,
                    "unknown",
                    "TMS response could not confirm the address update.",
                )

            # 8. Update local shipment data only after TMS success.
            shipment.address_line1 = address["line1"]
            shipment.landmark = address["landmark"]
            shipment.city = address["city"]
            shipment.pincode = address["pincode"]

            await IdempotencyService.update_action(
                session,
                action,
                status="booked",
                response_payload=response,
            )

            return self._result(
                True,
                "booked",
                "Address correction was successfully submitted to the TMS.",
                awb=awb,
            )

        except Exception:
            await IdempotencyService.update_action(
                session,
                action,
                status="unknown",
                error_message="Address update outcome could not be confirmed.",
            )

            return self._result(
                False,
                "unknown",
                "Address update outcome is uncertain. It will not be submitted again automatically.",
            )
