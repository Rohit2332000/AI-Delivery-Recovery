
import logging
from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.nodes.validate_request import validate_reattempt_date
from app.integrations.tms_client import TMSClient
from app.services.idempotency_service import IdempotencyService
from app.services.shipment_service import ShipmentService

logger = logging.getLogger(__name__)

ALLOWED_SLOTS = {"morning", "afternoon", "evening"}


class ReattemptWorkflow:

    def __init__(self, tms_client: TMSClient | None = None):
        self.tms = tms_client or TMSClient()

    async def execute(
        self,
        session: AsyncSession,
        conversation_id: UUID,
        requested_date: str,
        requested_slot: str,
        note: str = "Customer requested delivery reattempt",
    ) -> dict[str, Any]:

        # 1. Validate the requested delivery slot.
        if requested_slot not in ALLOWED_SLOTS:
            return {
                "success": False,
                "status": "rejected",
                "message": "Invalid delivery slot.",
            }

        # 2. Validate the requested delivery date.
        date_validation_error = validate_reattempt_date(requested_date)

        if date_validation_error is not None:
            return {
                "success": False,
                "status": "rejected",
                "message": date_validation_error,
            }

        try:
            scheduled_date = date.fromisoformat(requested_date)
        except ValueError:
            return {
                "success": False,
                "status": "rejected",
                "message": "Invalid delivery date.",
            }

        # 3. Retrieve the conversation and linked records.
        conversation = await ShipmentService.get_conversation(
            session,
            conversation_id,
        )

        if conversation is None:
            return {
                "success": False,
                "status": "rejected",
                "message": "Conversation not found.",
            }

        if conversation.ai_paused or conversation.status != "active":
            return {
                "success": False,
                "status": "rejected",
                "message": "Conversation is not eligible for AI recovery.",
            }

        shipment = conversation.shipment
        ndr = conversation.ndr

        if shipment is None or ndr is None:
            return {
                "success": False,
                "status": "rejected",
                "message": "Shipment or NDR record is missing.",
            }

        if ndr.status != "open":
            return {
                "success": False,
                "status": "rejected",
                "message": "NDR is no longer open.",
            }

        awb = shipment.tms_awb

        if not awb:
            return {
                "success": False,
                "status": "rejected",
                "message": "Shipment AWB is missing.",
            }

        # 4. Create or retrieve the persistent recovery action.
        payload = {
            "date": requested_date,
            "slot": requested_slot,
            "note": note,
        }

        action = await IdempotencyService.get_or_create_action(
            session=session,
            shipment_id=shipment.id,
            ndr_id=ndr.id,
            action_type="reattempt",
            request_payload=payload,
            conversation_id=conversation.id,
            scheduled_date=scheduled_date,
            scheduled_slot=requested_slot,
        )

        # 5. Return immediately if this booking was already confirmed.
        if action.status in {"booked", "completed"}:
            return {
                "success": True,
                "status": "booked",
                "message": "This reattempt was already recorded.",
                "recovery_action_id": str(action.id),
            }

        # 6. Reconcile actions with uncertain or ongoing outcomes.
        # Never blindly submit another booking in these states.
        if action.status in {"processing", "unknown"}:
            try:
                reconciliation = await self.tms.reconcile_reattempt(
                    awb=awb,
                    requested_date=requested_date,
                    requested_slot=requested_slot,
                )

                if reconciliation.get("confirmed"):
                    await IdempotencyService.update_action(
                        session,
                        action,
                        "booked",
                        response_payload=reconciliation,
                    )

                    return {
                        "success": True,
                        "status": "booked",
                        "message": "Previous TMS booking was confirmed.",
                        "recovery_action_id": str(action.id),
                    }

            except Exception:
                logger.exception(
                    "TMS reattempt reconciliation failed."
                )

            return {
                "success": False,
                "status": "unknown",
                "message": (
                    "Booking outcome remains uncertain. "
                    "No new booking was submitted."
                ),
                "recovery_action_id": str(action.id),
            }

        # 7. Verify shipment eligibility using the TMS.
        try:
            tms_shipment = await self.tms.get_shipment(awb)

            if not tms_shipment:
                return {
                    "success": False,
                    "status": "failed",
                    "message": "Shipment could not be verified with TMS.",
                }

            # Shipment must still be in NDR status.
            tms_status = str(
                tms_shipment.get("status", "")
            ).upper()

            if tms_status != "NDR":
                return {
                    "success": False,
                    "status": "rejected",
                    "message": (
                        "Shipment is not in an eligible NDR state."
                    ),
                }

            # Respect customer opt-out.
            if tms_shipment.get("opted_out") is True:
                return {
                    "success": False,
                    "status": "rejected",
                    "message": (
                        "Customer has opted out of delivery recovery."
                    ),
                }

            # Do not create another booking if one already exists.
            existing_attempt = tms_shipment.get("next_attempt")

            if existing_attempt:
                return {
                    "success": False,
                    "status": "rejected",
                    "message": (
                        "A delivery reattempt is already scheduled."
                    ),
                    "existing_attempt": existing_attempt,
                }

        except Exception:
            logger.exception("TMS shipment verification failed.")

            return {
                "success": False,
                "status": "failed",
                "message": "Unable to verify shipment eligibility with TMS.",
            }

        # 8. Atomically claim the recovery action.
        # Only one concurrent request can claim a pending action.
        claimed = await IdempotencyService.claim_action(
            session=session,
            action=action,
        )

        if not claimed:
            return {
                "success": False,
                "status": "processing",
                "message": (
                    "Another request is already processing this recovery "
                    "action. No additional TMS booking was submitted."
                ),
                "recovery_action_id": str(action.id),
            }

        # 9. Submit the booking with the persistent idempotency key.
        try:
            result = await self.tms.create_reattempt(
                awb=awb,
                date=requested_date,
                slot=requested_slot,
                note=note,
                idempotency_key=action.idempotency_key,
            )

            await IdempotencyService.update_action(
                session,
                action,
                "booked",
                response_payload=(
                    result if isinstance(result, dict) else {}
                ),
            )

            return {
                "success": True,
                "status": "booked",
                "awb": awb,
                "requested_date": requested_date,
                "requested_slot": requested_slot,
                "recovery_action_id": str(action.id),
                "message": "TMS confirmed the reattempt booking.",
            }

        except Exception:
            logger.exception(
                "Reattempt booking outcome requires reconciliation."
            )

            await IdempotencyService.update_action(
                session,
                action,
                "unknown",
                error_message=(
                    "TMS write outcome could not be confirmed."
                ),
            )

            return {
                "success": False,
                "status": "unknown",
                "recovery_action_id": str(action.id),
                "message": (
                    "Booking outcome is unknown. "
                    "Reconciliation is required."
                ),
            }
