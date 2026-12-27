
import logging
from typing import Any
from uuid import UUID

from app.database.session import AsyncSessionLocal
from sqlalchemy import select

from app.integrations.tms_client import TMSClient
from app.models.recovery_action import RecoveryAction
from app.services.shipment_event_service import ShipmentEventService
from app.workflows.reattempt import ReattemptWorkflow
from app.workflows.address_correction import AddressCorrectionWorkflow
from app.workflows.prepaid_conversion import PrepaidConversionWorkflow
from app.workflows.rto import RTOWorkflow
from app.workflows.opt_out import OptOutWorkflow

from app.agents.state import DeliveryAgentState


logger = logging.getLogger(__name__)


async def execute_recovery(
    state: DeliveryAgentState,
) -> dict[str, Any]:
    """Execute the appropriate recovery workflow."""

    intent = state.get("intent", "other")
    conversation_id = state.get("conversation_id")

    # Prevent unconfirmed reschedule requests from reaching the TMS.
    if intent == "reschedule" and state.get("customer_confirmed") is not True:
        return {
            "recovery_action": intent,
            "recovery_result": {
                "success": False,
                "status": "rejected",
                "message": "Customer confirmation is required before rescheduling.",
            },
            "error": "Reschedule attempted without customer confirmation.",
        }

    if not conversation_id:
        return {
            "recovery_action": intent,
            "recovery_result": {
                "success": False,
                "status": "rejected",
                "message": "Conversation ID is required for recovery.",
            },
            "error": "Missing conversation ID.",
            "is_opted_out": intent == "opt_out",
        }

    try:
        parsed_id = UUID(str(conversation_id))
    except (ValueError, TypeError, AttributeError):
        return {
            "recovery_action": intent,
            "recovery_result": {
                "success": False,
                "status": "rejected",
                "message": "Invalid conversation ID.",
            },
            "error": "Invalid conversation ID.",
            "is_opted_out": intent == "opt_out",
        }

    try:
        async with AsyncSessionLocal() as session:
            async with TMSClient(
                api_key=state.get("tms_api_key")
            ) as tms_client:

                if intent == "reschedule":
                    workflow = ReattemptWorkflow(tms_client=tms_client)

                    result = await workflow.execute(
                        session=session,
                        conversation_id=parsed_id,
                        requested_date=state.get("requested_date") or "",
                        requested_slot=state.get("requested_slot") or "",
                    )

                elif intent == "address_correction":
                    workflow = AddressCorrectionWorkflow(tms_client=tms_client)

                    address = state.get("new_address") or {}

                    if not isinstance(address, dict):
                        address = {}

                    address = {
                        **address,
                        "pincode": (
                            address.get("pincode")
                            or state.get("new_pincode")
                            or ""
                        ),
                    }

                    result = await workflow.execute(
                        session=session,
                        conversation_id=parsed_id,
                        new_address=address,
                    )

                elif intent == "prepaid_conversion":
                    workflow = PrepaidConversionWorkflow(tms_client=tms_client)

                    result = await workflow.execute(
                        session=session,
                        conversation_id=parsed_id,
                        customer_confirmed=(
                            state.get("customer_confirmed") is True
                        ),
                    )

                elif intent == "rto_request":
                    workflow = RTOWorkflow(tms_client=tms_client)

                    result = await workflow.execute(
                        session=session,
                        conversation_id=parsed_id,
                        reason=(
                            state.get("rto_reason")
                            or state.get("customer_message")
                            or ""
                        ),
                        customer_confirmed=(
                            state.get("customer_confirmed") is True
                        ),
                    )

                elif intent == "opt_out":
                    workflow = OptOutWorkflow(tms_client=tms_client)

                    result = await workflow.execute(
                        session=session,
                        conversation_id=parsed_id,
                    )

                else:
                    result = {
                        "success": False,
                        "status": "not_supported",
                        "message": (
                            "No recovery workflow is available for this intent."
                        ),
                    }

                # Record the recovery outcome in the shipment timeline.
                action_types = {
                    "reschedule": "reattempt",
                    "address_correction": "address_correction",
                    "prepaid_conversion": "prepaid_conversion",
                    "rto_request": "rto_request",
                    "opt_out": "opt_out",
                }

                action_type = action_types.get(intent)

                if action_type:
                    action_query = (
                        select(RecoveryAction)
                        .where(
                            RecoveryAction.conversation_id == parsed_id,
                            RecoveryAction.action_type == action_type,
                        )
                        .order_by(RecoveryAction.created_at.desc())
                        .limit(1)
                    )

                    recovery_action = await session.scalar(action_query)

                    if recovery_action:
                        await ShipmentEventService.record_recovery_event(
                            session=session,
                            recovery_action=recovery_action,
                            result=result,
                        )

        logger.info(
            "Recovery workflow completed | intent=%s | status=%s",
            intent,
            result.get("status", "unknown"),
        )

        updates = {
            "recovery_action": intent,
            "recovery_result": result,
        }

        if intent == "opt_out":
            updates["is_opted_out"] = True

        return updates

    except Exception as exc:
        logger.exception(
            "Recovery workflow execution failed | intent=%s | error_type=%s",
            intent,
            type(exc).__name__,
        )

        return {
            "recovery_action": intent,
            "recovery_result": {
                "success": False,
                "status": "unknown",
                "message": (
                    "The recovery outcome could not be confirmed. "
                    "No success should be communicated to the customer."
                ),
            },
            "error": "Recovery workflow execution failed.",
            "is_opted_out": intent == "opt_out",
        }
