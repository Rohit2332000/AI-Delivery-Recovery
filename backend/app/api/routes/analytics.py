
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.schemas.dashboard import DashboardAnalyticsResponse
from app.services.analytics_service import AnalyticsService


router = APIRouter(
    prefix="/analytics",
    tags=["Analytics"],
)


@router.get(
    "/dashboard",
    response_model=DashboardAnalyticsResponse,
)
async def get_dashboard_analytics(
    start_date: date | None = Query(
        default=None,
        description="Start date in YYYY-MM-DD format",
    ),
    end_date: date | None = Query(
        default=None,
        description="End date in YYYY-MM-DD format",
    ),
    session: AsyncSession = Depends(get_db),
):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=400,
            detail="start_date cannot be after end_date.",
        )

    try:
        return await AnalyticsService.get_dashboard_analytics(
            session=session,
            start_date=start_date,
            end_date=end_date,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc
