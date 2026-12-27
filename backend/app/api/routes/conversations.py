
import logging
from datetime import datetime, timezone
from uuid import UUID

from app.models.customer import Customer
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.core.security import decode_access_token
from app.models.shipment import Shipment
from app.models.ndr import NDR
from app.services.conversation_service import ConversationService
from app.core.security import create_access_token
from datetime import timedelta
from app.models.shipment_event import ShipmentEvent
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.dependencies import get_db
from app.models.conversation import Conversation
from app.models.message import Message
from app.models.operator import Operator
from app.models.audit_log import AuditLog
from app.agents.delivery_agent import DeliveryAgent
import logging
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.dependencies import get_db
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from app.models.conversation import Conversation
from app.models.message import Message
from app.agents.delivery_agent import DeliveryAgent


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/conversations",
    tags=["Conversations"],
)

customer_bearer = HTTPBearer()

async def get_customer_chat_claims(
    credentials: HTTPAuthorizationCredentials = Depends(customer_bearer),
) -> dict:
    try:
        claims = decode_access_token(credentials.credentials)
    except Exception:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired customer access token.",
        )

    if claims.get("token_type") != "customer_chat":
        raise HTTPException(
            status_code=403,
            detail="Customer chat access required.",
        )

    if not claims.get("sub") or not claims.get("shipment_id"):
        raise HTTPException(
            status_code=401,
            detail="Customer access token is incomplete.",
        )

    return claims

class CustomerMessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=5000)


class CustomerChatAccessRequest(BaseModel):
    awb: str = Field(min_length=1, max_length=100)
    phone: str = Field(
        min_length=10,
        max_length=10,
        pattern=r"^\d{10}$",
    )

class OperatorMessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=5000)


class HumanTakeoverRequest(BaseModel):
    operator_id: UUID | None = None
    note: str | None = Field(default=None, max_length=500)

def mask_customer_phone(phone: str | None) -> str | None:
    """Mask customer phone number, preserving the last four digits."""
    if not phone:
        return None

    if len(phone) <= 4:
        return "*" * len(phone)

    return "*" * (len(phone) - 4) + phone[-4:]


@router.post("/customer/access")
async def open_customer_chat(
    payload: CustomerChatAccessRequest,
    session: AsyncSession = Depends(get_db),
):
    """Verify shipment ownership and issue customer chat access."""

    awb = payload.awb.strip().upper()
    phone = payload.phone.strip()

    # Find shipment and its registered customer.
    result = await session.execute(
        select(Shipment)
        .options(selectinload(Shipment.customer))
        .where(Shipment.tms_awb == awb)
    )

    shipment = result.scalar_one_or_none()

    # Use a generic error to avoid revealing shipment ownership.
    if (
        shipment is None
        or shipment.customer is None
        or shipment.customer.phone != phone
    ):
        raise HTTPException(
            status_code=401,
            detail="Unable to verify shipment details.",
        )

    # Find the latest NDR associated with this shipment.
    ndr_result = await session.execute(
        select(NDR)
        .where(NDR.shipment_id == shipment.id)
        .order_by(NDR.received_at.desc())
        .limit(1)
    )

    ndr = ndr_result.scalar_one_or_none()

    if ndr is None:
        raise HTTPException(
            status_code=404,
            detail="No delivery issue is available for this shipment.",
        )

    # Retrieve the existing conversation or create one.
    try:
        conversation = await ConversationService.create_conversation(
            session=session,
            ndr_id=ndr.id,
        )
        await session.commit()

    except ValueError:
        await session.rollback()
        raise HTTPException(
            status_code=404,
            detail="Unable to open a conversation for this shipment.",
        )

    # Issue a short-lived customer-specific JWT.
    access_token = create_access_token(
        subject=str(conversation.id),
        expires_delta=timedelta(minutes=30),
        additional_claims={
            "token_type": "customer_chat",
            "shipment_id": str(shipment.id),
        },
    )

    return {
        "status": "verified",
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": 1800,
        "conversation_id": str(conversation.id),
        "customer_name": shipment.customer.name,
        "awb": shipment.tms_awb,
        "shipment_status": shipment.status,
        "conversation_status": conversation.status,
        "language": conversation.language or "en",
        "ai_paused": conversation.ai_paused,
        "is_human_handover": conversation.is_human_handover,
        "is_opted_out": shipment.customer.is_opted_out,
    }

@router.get("/")
async def list_conversations(
    status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
):
    """List conversations with customer and shipment information."""

    allowed_statuses = {
        "active",
        "resolved",
        "handed_over",
        "closed",
    }

    if status and status not in allowed_statuses:
        raise HTTPException(
            status_code=400,
            detail="Invalid conversation status.",
        )

    query = (
        select(Conversation)
        .options(
            selectinload(Conversation.customer),
            selectinload(Conversation.shipment),
        )
    )

    count_query = select(func.count(Conversation.id))

    if status:
        query = query.where(Conversation.status == status)
        count_query = count_query.where(
            Conversation.status == status
        )

    total_result = await session.execute(count_query)
    total = total_result.scalar_one()

    query = (
        query
        .order_by(
            Conversation.last_message_at.desc().nullslast(),
            Conversation.created_at.desc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    result = await session.execute(query)
    conversations = result.scalars().all()

    items = []

    for conversation in conversations:
        customer = conversation.customer
        shipment = conversation.shipment

        items.append({
            "id": str(conversation.id),
            "status": conversation.status,
            "current_intent": conversation.current_intent,
            "language": conversation.language,
            "is_human_handover": conversation.is_human_handover,
            "ai_paused": conversation.ai_paused,
            "last_message_at": conversation.last_message_at,
            "created_at": conversation.created_at,
            "customer": {
                "id": str(customer.id),
                "name": customer.name,
                "phone": mask_customer_phone(customer.phone),
                "preferred_language": customer.preferred_language,
                "is_opted_out": customer.is_opted_out,
            },
            "shipment": {
                "id": str(shipment.id),
                "awb": shipment.tms_awb,
                "order_id": shipment.order_id,
                "status": shipment.status,
                "payment_mode": shipment.payment_mode,
                "total_amount": (
                    float(shipment.total_amount)
                    if shipment.total_amount is not None
                    else None
                ),
            },
        })

    return {
        "items": items,
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": (
                (total + page_size - 1) // page_size
            ),
        },
    }


@router.post("/{conversation_id}/takeover")
async def take_over_conversation(
    conversation_id: UUID,
    payload: HumanTakeoverRequest,
    session: AsyncSession = Depends(get_db),
):
    """Pause AI and assign a conversation for human assistance."""

    result = await session.execute(
        select(Conversation)
        .where(Conversation.id == conversation_id)
        .with_for_update()
    )

    conversation = result.scalar_one_or_none()

    if conversation is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )

    if conversation.status in {"resolved", "closed"}:
        raise HTTPException(
            status_code=409,
            detail="Cannot take over a closed conversation.",
        )
    previous_status = conversation.status

    conversation.ai_paused = True
    conversation.is_human_handover = True
    conversation.status = "handed_over"
    operator = None

    if payload.operator_id:
        operator_result = await session.execute(
            select(Operator).where(
                Operator.id == payload.operator_id
            )
        )

        operator = operator_result.scalar_one_or_none()

        if operator is None or not operator.is_active:
            raise HTTPException(
                status_code=404,
                detail="Active operator not found.",
            )

    conversation.ai_paused = True
    conversation.is_human_handover = True
    conversation.status = "handed_over"

    if operator:
        conversation.assigned_operator_id = operator.id

    audit_log = AuditLog(
        operator_id=operator.id if operator else None,
        entity_type="conversation",
        entity_id=conversation.id,
        action="human_takeover",
        description=payload.note or "Conversation assigned for human assistance.",
        details={
            "previous_status": conversation.status,
            "operator_id": str(operator.id) if operator else None,
        },
    )

    session.add(audit_log)

    await session.commit()

    return {
        "status": "handed_over",
        "conversation_id": str(conversation.id),
        "ai_paused": True,
        "is_human_handover": True,
        "assigned_operator": (
            {
                "id": str(operator.id),
                "name": operator.name,
                "role": operator.role,
            }
            if operator
            else None
        ),
        "message": "AI paused. Conversation handed over for human assistance.",
    }


@router.post("/{conversation_id}/resume")
async def resume_conversation(
    conversation_id: UUID,
    session: AsyncSession = Depends(get_db),
):
    """Resume AI handling after human assistance."""

    result = await session.execute(
        select(Conversation)
        .options(selectinload(Conversation.customer))
        .where(Conversation.id == conversation_id)
        .with_for_update()
    )

    conversation = result.scalar_one_or_none()

    if conversation is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )

    if conversation.status in {"resolved", "closed"}:
        raise HTTPException(
            status_code=409,
            detail="Cannot resume a closed conversation.",
        )

    if conversation.customer.is_opted_out:
        raise HTTPException(
            status_code=409,
            detail="Cannot resume AI because the customer opted out.",
        )

    if not conversation.ai_paused and not conversation.is_human_handover:
        raise HTTPException(
            status_code=409,
            detail="Conversation is not paused for human assistance.",
        )

    previous_operator_id = conversation.assigned_operator_id

    conversation.ai_paused = False
    conversation.is_human_handover = False
    conversation.status = "active"
    conversation.assigned_operator_id = None

    audit_log = AuditLog(
        operator_id=None,
        entity_type="conversation",
        entity_id=conversation.id,
        action="ai_resumed",
        description="AI handling resumed after human assistance.",
        details={
            "previous_operator_id": (
                str(previous_operator_id)
                if previous_operator_id
                else None
            ),
        },
    )

    session.add(audit_log)
    await session.commit()

    return {
        "status": "active",
        "conversation_id": str(conversation.id),
        "ai_paused": False,
        "is_human_handover": False,
        "message": "AI handling successfully resumed.",
    }

@router.get("/{conversation_id}")
async def get_conversation_details(
    conversation_id: UUID,
    session: AsyncSession = Depends(get_db),
):
    """Get complete conversation details."""

    result = await session.execute(
        select(Conversation)
        .options(
            selectinload(Conversation.customer),
            selectinload(Conversation.shipment),
            selectinload(Conversation.ndr),
            selectinload(Conversation.assigned_operator),
            selectinload(Conversation.recovery_actions),
        )
        .where(Conversation.id == conversation_id)
    )

    conversation = result.scalar_one_or_none()

    if conversation is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )

    customer = conversation.customer
    shipment = conversation.shipment
    ndr = conversation.ndr
    operator = conversation.assigned_operator

    return {
        "id": str(conversation.id),
        "status": conversation.status,
        "current_intent": conversation.current_intent,
        "language": conversation.language,
        "is_human_handover": conversation.is_human_handover,
        "ai_paused": conversation.ai_paused,
        "started_at": conversation.started_at,
        "last_message_at": conversation.last_message_at,
        "resolved_at": conversation.resolved_at,
        "created_at": conversation.created_at,
        "customer": {
            "id": str(customer.id),
            "name": customer.name,
            "phone": mask_customer_phone(customer.phone),
            "preferred_language": customer.preferred_language,
            "is_opted_out": customer.is_opted_out,
        },
        "shipment": {
            "id": str(shipment.id),
            "awb": shipment.tms_awb,
            "order_id": shipment.order_id,
            "status": shipment.status,
            "payment_mode": shipment.payment_mode,
            "total_amount": (
                float(shipment.total_amount)
                if shipment.total_amount is not None
                else None
            ),
            "city": shipment.city,
            "pincode": shipment.pincode,
        },
        "ndr": {
            "id": str(ndr.id),
            "reason_code": ndr.reason_code,
            "reason_description": ndr.reason_description,
            "status": ndr.status,
            "received_at": ndr.received_at,
            "contacted_at": ndr.contacted_at,
            "resolved_at": ndr.resolved_at,
        },
        "assigned_operator": (
            {
                "id": str(operator.id),
                "name": operator.name,
                "role": operator.role,
                "is_active": operator.is_active,
            }
            if operator
            else None
        ),
        "recovery_actions": [
            {
                "id": str(action.id),
                "action_type": action.action_type,
                "status": action.status,
                "scheduled_date": action.scheduled_date,
                "scheduled_slot": action.scheduled_slot,
                "customer_confirmed": action.customer_confirmed,
                "error_message": action.error_message,
                "executed_at": action.executed_at,
                "created_at": action.created_at,
            }
            for action in conversation.recovery_actions
        ],
    }

@router.get("/{conversation_id}/messages")
async def get_conversation_messages(
    conversation_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
):
    """Retrieve paginated conversation message history."""

    conversation_result = await session.execute(
        select(Conversation.id).where(
            Conversation.id == conversation_id
        )
    )

    if conversation_result.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )

    count_result = await session.execute(
        select(func.count(Message.id)).where(
            Message.conversation_id == conversation_id
        )
    )

    total = count_result.scalar_one()

    result = await session.execute(
    select(Message)
    .where(Message.conversation_id == conversation_id)
    .order_by(Message.created_at.desc(), Message.id.desc())
    .offset((page - 1) * page_size)
    .limit(page_size)
)

    messages = list(reversed(result.scalars().all()))


    return {
        "conversation_id": str(conversation_id),
        "items": [
            {
                "id": str(message.id),
                "sender_type": message.sender_type,
                "content": message.content,
                "language": message.language,
                "intent": message.intent,
                "metadata": message.message_metadata,
                "created_at": message.created_at,
            }
            for message in messages
        ],
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": (
                (total + page_size - 1) // page_size
            ),
        },
    }

@router.get("/customer-chat/{conversation_id}/messages")
async def get_customer_chat_messages(
    conversation_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    claims: dict = Depends(get_customer_chat_claims),
    session: AsyncSession = Depends(get_db),
):
    """Retrieve customer messages using a customer access token."""

    if claims.get("sub") != str(conversation_id):
        raise HTTPException(
            status_code=403,
            detail="This token cannot access this conversation.",
        )

    conversation_result = await session.execute(
        select(Conversation.id).where(
            Conversation.id == conversation_id
        )
    )

    if conversation_result.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )

    count_result = await session.execute(
        select(func.count(Message.id)).where(
            Message.conversation_id == conversation_id
        )
    )
    total = count_result.scalar_one()

    result = await session.execute(
    select(Message)
    .where(Message.conversation_id == conversation_id)
    .order_by(Message.created_at.desc(), Message.id.desc())
    .offset((page - 1) * page_size)
    .limit(page_size)
)

    messages = list(reversed(result.scalars().all()))

    return {
        "conversation_id": str(conversation_id),
        "items": [
            {
                "id": str(message.id),
                "sender_type": message.sender_type,
                "content": message.content,
                "language": message.language,
                "created_at": message.created_at,
            }
            for message in messages
        ],
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": (
                (total + page_size - 1) // page_size
            ),
        },
    }

@router.post("/{conversation_id}/messages")
async def receive_customer_message(
    conversation_id: UUID,
    payload: CustomerMessageRequest,
    session: AsyncSession = Depends(get_db),
    tms_api_key: str | None = None,
):
    """Process and persist a customer message."""

    message_text = payload.message.strip()

    if not message_text:
        raise HTTPException(
            status_code=422,
            detail="Message cannot be empty.",
        )

    # 1. Retrieve conversation and required relationships.
    result = await session.execute(
        select(Conversation)
        .options(
            selectinload(Conversation.shipment),
            selectinload(Conversation.customer),
            selectinload(Conversation.ndr),
        )
        .where(Conversation.id == conversation_id)
    )

    conversation = result.scalar_one_or_none()

    if conversation is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )

    # 2. Respect opt-out and human handover.
   # 2. Respect customer opt-out.
    if conversation.customer.is_opted_out:
        return {
            "status": "opted_out",
            "conversation_id": str(conversation.id),
            "assistant_response": "",
            "message": "Customer has opted out of communication.",
        }

    # 3. Respect human takeover and AI pause.
    if conversation.is_human_handover or conversation.ai_paused:
        return {
            "status": "human_handover",
            "conversation_id": str(conversation.id),
            "assistant_response": "",
            "message": "This conversation is assigned for human assistance.",
        }
    if conversation.status != "active":
        raise HTTPException(
            status_code=409,
            detail="This conversation is not active.",
        )

    shipment = conversation.shipment
    customer = conversation.customer

    if shipment is None or customer is None:
        raise HTTPException(
            status_code=500,
            detail="Conversation shipment or customer data is missing.",
        )

    # 3. Persist the incoming customer message.
    now = datetime.now(timezone.utc)

    customer_message = Message(
        conversation_id=conversation.id,
        sender_type="customer",
        content=message_text,
        language=customer.preferred_language,
    )

    session.add(customer_message)
    await session.flush()
    session.add(
        ShipmentEvent(
            shipment_id=shipment.id,
            event_type="customer_message",
            title="Customer message received",
            description="Customer sent a message through web chat.",
            source="web_chat",
            details={
                "conversation_id": str(conversation.id),
                "message_id": str(customer_message.id),
            },
        )
    )

    conversation.last_message_at = now

    await session.commit()

    # 4. Build the context required by DeliveryAgent.
    conversation_context = {
        "conversation_id": str(conversation.id),
        "ndr_id": str(conversation.ndr_id),
        "ndr_reason": (
    conversation.ndr.reason_code
    if conversation.ndr
    else "unknown"
),
"ndr_status": (
    conversation.ndr.status
    if conversation.ndr
    else "unknown"
),
        "shipment_id": str(shipment.id),
        "customer_id": str(customer.id),
        "customer_name": customer.name,
        "preferred_language": customer.preferred_language or "en",
                "confirmation_pending": bool(
            (conversation.pending_agent_state or {}).get("confirmation_pending")
        ),
        "pending_intent": (
            conversation.pending_agent_state or {}
        ).get("pending_intent"),
        "pending_requested_date": (
            conversation.pending_agent_state or {}
        ).get("pending_requested_date"),
        "pending_requested_slot": (
            conversation.pending_agent_state or {}
        ).get("pending_requested_slot"),
        "requested_date": (conversation.pending_agent_state or {}).get(
    "requested_date"
),
"requested_slot": (conversation.pending_agent_state or {}).get(
    "requested_slot"
),
        "awb": shipment.tms_awb,
        "payment_mode": shipment.payment_mode,
        "cod_amount": (
            float(shipment.total_amount)
            if shipment.total_amount is not None
            else 0.0
        ),
        "delivery_address": {
            "line1": shipment.address_line1,
            "landmark": shipment.landmark,
            "city": shipment.city,
            "pincode": shipment.pincode,
        },
    }

    # 5. Invoke the delivery recovery agent.
    try:
        agent = DeliveryAgent()

        agent_result = await agent.process_message(
    message=message_text,
    conversation_context=conversation_context,
    tms_api_key=tms_api_key,
)

    except Exception as exc:
        logger.exception(
            "Conversation agent failed | error_type=%s",
            type(exc).__name__,
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to process the customer message.",
        )

    assistant_response = (
        agent_result.get("assistant_response") or ""
    ).strip()

    intent = agent_result.get("intent")
    language = agent_result.get("language")

    # 6. Update conversation metadata.
    conversation.current_intent = intent
    conversation.language = language

        # Persist pending customer confirmation for the next message.
        # Persist reschedule information and pending customer confirmation.
    if agent_result.get("is_opted_out", False) or agent_result.get("is_human_handover"):
        conversation.pending_agent_state = None

    elif agent_result.get("confirmation_pending"):
        conversation.pending_agent_state = {
            "confirmation_pending": True,
            "pending_intent": agent_result.get("pending_intent"),
            "pending_requested_date": agent_result.get(
                "pending_requested_date"
            ),
            "pending_requested_slot": agent_result.get(
                "pending_requested_slot"
            ),
        }

    elif (
        intent == "reschedule"
        and agent_result.get("missing_information")
    ):
        conversation.pending_agent_state = {
            "confirmation_pending": False,
            "pending_intent": "reschedule",
            "requested_date": agent_result.get("requested_date"),
            "requested_slot": agent_result.get("requested_slot"),
        }

    else:
        conversation.pending_agent_state = None

    if agent_result.get("is_human_handover"):
        conversation.is_human_handover = True

    is_opted_out = agent_result.get("is_opted_out", False)

    if is_opted_out:
        conversation.ai_paused = True
        customer.is_opted_out = True

    # 7. Persist assistant response only when non-empty.
    if assistant_response:
        assistant_message = Message(
            conversation_id=conversation.id,
            sender_type="assistant",
            content=assistant_response,
            language=language,
            intent=intent,
            message_metadata={
                "recovery_action": agent_result.get("recovery_action"),
                "recovery_status": (
                    agent_result.get("recovery_result") or {}
                ).get("status"),
            },
        )

        session.add(assistant_message)
        await session.flush()

        conversation.last_message_at = datetime.now(timezone.utc)


        session.add(
    ShipmentEvent(
        shipment_id=shipment.id,
        event_type="assistant_message",
        title="AI response generated",
        description="AI assistant response persisted in web chat.",
        source="web_chat",
        details={
            "conversation_id": str(conversation.id),
            "message_id": str(assistant_message.id),
            "intent": intent,
            "language": language,
        },
    )
)

    await session.commit()

    logger.info(
        "Conversation message processed | intent=%s | opted_out=%s | handover=%s",
        intent,
        is_opted_out,
        agent_result.get("is_human_handover", False),
    )

    # 8. Return the complete processing result.
    return {
        "status": (
            "opted_out"
            if is_opted_out
            else "processed"
        ),
        "conversation_id": str(conversation.id),
        "intent": intent,
        "language": language,
        "assistant_response": assistant_response,
        "is_opted_out": is_opted_out,
        "is_human_handover": agent_result.get(
            "is_human_handover",
            False,
        ),
        "handover_reason": agent_result.get("handover_reason"),
        "recovery_action": agent_result.get("recovery_action"),
        "recovery_result": agent_result.get("recovery_result"),
        "missing_information": agent_result.get(
            "missing_information",
            [],
        ),
        "error": agent_result.get("error"),
    }


@router.post("/customer-chat/{conversation_id}/messages")
async def send_customer_chat_message(
    conversation_id: UUID,
    payload: CustomerMessageRequest,
    claims: dict = Depends(get_customer_chat_claims),
    session: AsyncSession = Depends(get_db),
):
    """Accept messages only from the verified customer."""

    if claims.get("sub") != str(conversation_id):
        raise HTTPException(
            status_code=403,
            detail="This token cannot access this conversation.",
        )

    result = await session.execute(
        select(Conversation)
        .options(selectinload(Conversation.customer))
        .where(Conversation.id == conversation_id)
    )
    conversation = result.scalar_one_or_none()

    if conversation is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )

    if claims.get("shipment_id") != str(conversation.shipment_id):
        raise HTTPException(
            status_code=403,
            detail="This token cannot access this shipment.",
        )

    if conversation.customer.is_opted_out:
        raise HTTPException(
            status_code=409,
            detail="Customer has opted out of communication.",
        )

    # Human handover: persist the message without invoking AI.
    if conversation.is_human_handover or conversation.ai_paused:
        message_text = payload.message.strip()

        if not message_text:
            raise HTTPException(
                status_code=422,
                detail="Message cannot be empty.",
            )

        customer_message = Message(
            conversation_id=conversation.id,
            sender_type="customer",
            content=message_text,
            language=conversation.customer.preferred_language or "en",
        )

        session.add(customer_message)
        await session.flush()

        session.add(
            ShipmentEvent(
                shipment_id=conversation.shipment_id,
                event_type="customer_message",
                title="Customer message received",
                description="Customer sent a message during human handover.",
                source="web_chat",
                details={
                    "conversation_id": str(conversation.id),
                    "message_id": str(customer_message.id),
                },
            )
        )

        conversation.last_message_at = datetime.now(timezone.utc)
        await session.commit()

        return {
            "status": "human_handover",
            "conversation_id": str(conversation.id),
            "assistant_response": "",
            "message": "Your message has been sent to the support operator.",
        }

    # Active conversation: reuse the existing AI processing function.
    return await receive_customer_message(
        conversation_id=conversation_id,
        payload=payload,
        session=session,
    )

@router.post("/{conversation_id}/operator-messages")
async def send_operator_message(
    conversation_id: UUID,
    payload: OperatorMessageRequest,
    session: AsyncSession = Depends(get_db),
):
    """Persist a human operator reply without invoking the AI agent."""

    message_text = payload.message.strip()

    if not message_text:
        raise HTTPException(
            status_code=422,
            detail="Message cannot be empty.",
        )

    result = await session.execute(
        select(Conversation)
        .options(
            selectinload(Conversation.customer),
            selectinload(Conversation.shipment),
        )
        .where(Conversation.id == conversation_id)
        .with_for_update()
    )

    conversation = result.scalar_one_or_none()

    if conversation is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )

    if conversation.customer.is_opted_out:
        raise HTTPException(
            status_code=409,
            detail="Cannot send a message because the customer opted out.",
        )

    if not conversation.ai_paused or not conversation.is_human_handover:
        raise HTTPException(
            status_code=409,
            detail="Take over the conversation before sending an operator message.",
        )

    if conversation.status != "handed_over":
        raise HTTPException(
            status_code=409,
            detail="Conversation is not assigned for human assistance.",
        )

    now = datetime.now(timezone.utc)

    operator_message = Message(
        conversation_id=conversation.id,
        sender_type="operator",
        content=message_text,
        language=conversation.language or "en",
        message_metadata={
            "channel": "web_chat",
            "message_type": "human_operator_reply",
        },
    )

    session.add(operator_message)
    await session.flush()

    session.add(
        ShipmentEvent(
            shipment_id=conversation.shipment.id,
            event_type="operator_message",
            title="Operator message sent",
            description="Human operator reply persisted in web chat.",
            source="web_chat",
            details={
                "conversation_id": str(conversation.id),
                "message_id": str(operator_message.id),
            },
        )
    )

    conversation.last_message_at = now

    await session.commit()
    await session.refresh(operator_message)

    return {
        "status": "sent",
        "conversation_id": str(conversation.id),
        "message": {
            "id": str(operator_message.id),
            "sender_type": operator_message.sender_type,
            "content": operator_message.content,
            "language": operator_message.language,
            "created_at": operator_message.created_at,
        },
        "message_info": "Operator message saved. AI was not invoked.",
    }
