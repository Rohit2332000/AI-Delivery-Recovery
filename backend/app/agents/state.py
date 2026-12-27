
from typing import Any, Optional, TypedDict


class DeliveryAgentState(TypedDict, total=False):
    # Conversation context
    conversation_id: str
    ndr_id: str
    ndr_reason: str
    ndr_status: str
    shipment_id: str
    customer_id: str
        # Information collection results
    missing_information: list[str]
    information_complete: bool
        # Evaluation TMS client injection
    tms_api_key: Optional[str]
        # Pending customer confirmation
    confirmation_pending: bool
    pending_intent: Optional[str]
    pending_requested_date: Optional[str]
    pending_requested_slot: Optional[str]

    # Response generation context
    response_context: str
    # Customer message

    customer_message: str
    assistant_response: str

    customer_confirmed: bool
    rto_reason: Optional[str]
    # Intent classification
    intent: str
    confidence: float
    language: str
    requires_human: bool
    intent_reason: str

    # Customer and shipment context
    customer_name: str
    preferred_language: str
    awb: str
    payment_mode: str
    cod_amount: float
    delivery_address: dict[str, Any]

    # Information collected during conversation
    requested_date: Optional[str]
    requested_slot: Optional[str]
    new_address: Optional[dict[str, Any]]
    new_pincode: Optional[str]

    # Validation
    is_valid: bool
    validation_errors: list[str]

    # Recovery workflow
    recovery_action: Optional[str]
    recovery_result: Optional[dict[str, Any]]

    # Safety and handover
    is_opted_out: bool
    is_human_handover: bool
    handover_reason: Optional[str]

    # Execution tracking
    messages: list[dict[str, Any]]
    error: Optional[str]
