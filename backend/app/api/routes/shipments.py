
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.shipment_event import ShipmentEvent
from app.dependencies import get_db
from app.models.shipment import Shipment
from app.schemas.shipment import (
    ShipmentListResponse,
    ShipmentResponse,
)
from app.services.shipment_service import ShipmentService


router = APIRouter(
    prefix="/shipments",
    tags=["Shipments"],
)


@router.get("/", response_model=ShipmentListResponse)
async def list_shipments(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    status: str | None = Query(default=None),
    payment_mode: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db),
):
    query = select(Shipment)

    if status:
        query = query.where(Shipment.status == status)

    if payment_mode:
        query = query.where(
            Shipment.payment_mode == payment_mode
        )

    count_query = select(func.count()).select_from(query.subquery())
    total = await session.scalar(count_query)

    query = (
        query
        .order_by(Shipment.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    result = await session.execute(query)
    shipments = result.scalars().all()

    return ShipmentListResponse(
        items=shipments,
        total=total or 0,
        page=page,
        page_size=page_size,
    )


@router.get("/{awb}/timeline")
async def get_shipment_timeline(
    awb: str,
    session: AsyncSession = Depends(get_db),
):
    """Return chronological events for a shipment."""

    shipment = await ShipmentService.get_by_awb(session, awb)

    if not shipment:
        raise HTTPException(
            status_code=404,
            detail="Shipment not found.",
        )

    query = (
        select(ShipmentEvent)
        .where(ShipmentEvent.shipment_id == shipment.id)
        .order_by(ShipmentEvent.created_at.asc())
    )

    result = await session.scalars(query)
    events = result.all()

    return {
        "shipment_id": str(shipment.id),
        "awb": shipment.tms_awb,
        "total_events": len(events),
        "events": [
            {
                "id": str(event.id),
                "event_type": event.event_type,
                "title": event.title,
                "description": event.description,
                "source": event.source,
                "details": event.details,
                "created_at": event.created_at,
            }
            for event in events
        ],
    }



@router.get("/id/{shipment_id}", response_model=ShipmentResponse)
async def get_shipment_by_id(
    shipment_id: UUID,
    session: AsyncSession = Depends(get_db),
):
    result = await session.execute(
        select(Shipment).where(Shipment.id == shipment_id)
    )
    shipment = result.scalar_one_or_none()

    if shipment is None:
        raise HTTPException(
            status_code=404,
            detail="Shipment not found.",
        )

    return shipment


@router.get("/{awb}", response_model=ShipmentResponse)
async def get_shipment_by_awb(
    awb: str,
    session: AsyncSession = Depends(get_db),
):
    shipment = await ShipmentService.get_by_awb(
        session=session,
        awb=awb,
    )

    if shipment is None:
        raise HTTPException(
            status_code=404,
            detail="Shipment not found.",
        )

    return shipment



