
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.shipment_event import ShipmentEvent

from app.core.exceptions import TMSDataError
from app.models.customer import Customer
from app.models.shipment import Shipment
from app.models.ndr import NDR
from app.services.conversation_service import ConversationService


def get_value(data: dict, *keys: str) -> Any:
    """Return the first non-empty value from a dictionary."""

    if not isinstance(data, dict):
        return None

    for key in keys:
        value = data.get(key)

        if value is not None and value != "":
            return value

    return None


def get_nested_value(data: dict, *path: str) -> Any:
    """Safely read a nested dictionary value."""

    current = data

    for key in path:
        if not isinstance(current, dict):
            return None

        current = current.get(key)

    return current


def extract_customer_data(event: dict) -> dict:
    """Extract customer information from a TMS NDR event."""

    customer = event.get("customer")

    if not isinstance(customer, dict):
        customer = {}

    return {
        "name": (
            get_value(event, "customer_name")
            or get_value(customer, "name")
            or "Unknown"
        ),
        "phone": (
            get_value(event, "customer_phone", "phone", "mobile")
            or get_value(customer, "phone", "mobile")
        ),
        "language": (
            get_value(event, "language", "preferred_language")
            or get_value(
                customer,
                "language",
                "preferred_language",
            )
            or "en"
        ),
    }


def extract_address_data(event: dict) -> dict:
    """Extract shipment address fields."""

    address = event.get("address")

    if not isinstance(address, dict):
        address = {}

    return {
        "line1": get_value(address, "line1", "address_line1"),
        "landmark": get_value(address, "landmark"),
        "city": get_value(address, "city"),
        "pincode": get_value(
            address,
            "pincode",
            "pin_code",
            "postal_code",
        ),
    }


def sanitize_event(event: dict) -> dict:
    """Remove customer PII before storing the raw event."""

    sanitized = dict(event)

    for key in (
        "address",
        "customer_name",
        "customer_phone",
        "phone",
        "mobile",
    ):
        sanitized.pop(key, None)

    customer = sanitized.get("customer")

    if isinstance(customer, dict):
        sanitized["customer"] = {
            key: value
            for key, value in customer.items()
            if key not in {"name", "phone", "mobile"}
        }

    return sanitized


class NDRService:

    @staticmethod
    async def ingest_event(
        session: AsyncSession,
        event: dict,
    ) -> dict:
        """
        Persist one TMS NDR event and ensure it has a conversation.

        NDR and conversation creation happen in the same transaction.
        """

        if not isinstance(event, dict):
            raise TMSDataError(
                "NDR event must be a JSON object."
            )

        # 1. Extract and validate essential event information.

        tms_event_id = get_value(
            event,
            "ndr_id",
            "event_id",
            "id",
        )

        awb = get_value(
            event,
            "awb",
            "awb_number",
            "tracking_number",
        )

        reason_code = get_value(
            event,
            "reason_code",
            "ndr_reason",
            "reason",
        )

        if not tms_event_id or not awb or not reason_code:
            raise TMSDataError(
                "NDR event is missing its event ID, AWB, or reason code."
            )

        customer_data = extract_customer_data(event)
        address_data = extract_address_data(event)

        phone = customer_data["phone"]

        if not phone:
            raise TMSDataError(
                "NDR event has no customer phone."
            )

        # 2. Database transaction.

        async with session.begin():

            # Check for an existing NDR.

            existing_ndr = await session.scalar(
                select(NDR).where(
                    NDR.tms_event_id == str(tms_event_id)
                )
            )

            if existing_ndr:

                # Backfill a conversation if this older NDR
                # does not already have one.
                conversation = (
                    await ConversationService.create_conversation(
                        session=session,
                        ndr_id=existing_ndr.id,
                    )
                )

                return {
                    "created": False,
                    "duplicate": True,
                    "ndr_id": str(existing_ndr.id),
                    "conversation_id": str(conversation.id),
                    "awb": str(awb),
                }

            # 3. Find or create customer.

            customer = await session.scalar(
                select(Customer).where(
                    Customer.phone == str(phone)
                )
            )

            if customer is None:

                customer = Customer(
                    name=str(customer_data["name"]),
                    phone=str(phone),
                    preferred_language=str(
                        customer_data["language"]
                    ),
                )

                session.add(customer)
                await session.flush()

            else:

                if customer_data["name"] != "Unknown":
                    customer.name = str(customer_data["name"])

                customer.preferred_language = str(
                    customer_data["language"]
                )

            # 4. Find or create shipment.

            shipment = await session.scalar(
                select(Shipment).where(
                    Shipment.tms_awb == str(awb)
                )
            )

            if shipment is None:

                cod_amount = get_value(
                    event,
                    "cod_amount",
                    "total_amount",
                )

                shipment = Shipment(
                    tms_awb=str(awb),
                    customer_id=customer.id,
                    status=str(
                        get_value(event, "shipment_status")
                        or "in_transit"
                    ),
                    payment_mode=str(
                        get_value(event, "payment_mode")
                        or "COD"
                    ),
                    order_id=get_value(event, "order_id"),
                    total_amount=(
                        Decimal(str(cod_amount))
                        if cod_amount is not None
                        else Decimal("0")
                    ),
                    address_line1=address_data["line1"],
                    landmark=address_data["landmark"],
                    city=address_data["city"],
                    pincode=(
                        str(address_data["pincode"])
                        if address_data["pincode"] is not None
                        else None
                    ),
                )

                session.add(shipment)
                await session.flush()

            else:

                shipment.customer_id = customer.id

                if get_value(event, "payment_mode"):
                    shipment.payment_mode = str(
                        event["payment_mode"]
                    )

                if address_data["line1"]:
                    shipment.address_line1 = address_data["line1"]

                if address_data["landmark"]:
                    shipment.landmark = address_data["landmark"]

                if address_data["city"]:
                    shipment.city = address_data["city"]

                if address_data["pincode"]:
                    shipment.pincode = str(
                        address_data["pincode"]
                    )

            # 5. Create NDR event.

            ndr = NDR(
                tms_event_id=str(tms_event_id),
                shipment_id=shipment.id,
                reason_code=str(reason_code),
                reason_description=get_value(
                    event,
                    "courier_remark",
                    "reason_description",
                    "description",
                ),
                status=str(
                    get_value(event, "status") or "open"
                ),
                language=str(customer_data["language"]),
                raw_event=sanitize_event(event),
            )

            session.add(ndr)
            await session.flush()
            # Record the NDR arrival in the shipment timeline.
            session.add(
                ShipmentEvent(
                    shipment_id=shipment.id,
                    event_type="ndr_received",
                    title="NDR received",
                    description=f"Delivery failed: {reason_code}",
                    source="tms",
                    details={
                        "ndr_id": str(ndr.id),
                        "reason_code": str(reason_code),
                    },
                )
            )

            await session.flush()

            # 6. Automatically create the conversation.

            conversation = (
                await ConversationService.create_conversation(
                    session=session,
                    ndr_id=ndr.id,
                )
            )

            return {
                "created": True,
                "duplicate": False,
                "ndr_id": str(ndr.id),
                "conversation_id": str(conversation.id),
                "awb": str(awb),
            }
