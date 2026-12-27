
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.shipment import Shipment
from app.models.ndr import NDR
from app.models.recovery_action import RecoveryAction
from app.schemas.dashboard import (
    DashboardSummary,
    DailyRecoveryMetric,
    RecoveryBreakdown,
    DashboardAnalyticsResponse,
)


class AnalyticsService:

    @staticmethod
    async def get_dashboard_analytics(
        session: AsyncSession,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> DashboardAnalyticsResponse:

        today = datetime.now(timezone.utc).date()
        start_date = start_date or today - timedelta(days=6)
        end_date = end_date or today

        if start_date > end_date:
            raise ValueError("start_date cannot be after end_date")

        start_datetime = datetime.combine(
            start_date, time.min, tzinfo=timezone.utc
        )
        end_datetime = datetime.combine(
            end_date + timedelta(days=1),
            time.min,
            tzinfo=timezone.utc,
        )

        # Shipment and NDR summary
        shipment_count = await session.scalar(
            select(func.count(Shipment.id))
        )

        ndr_count = await session.scalar(
            select(func.count(NDR.id))
        )

        open_ndr_count = await session.scalar(
            select(func.count(NDR.id)).where(
                NDR.status.in_(["open", "contacted"])
            )
        )

        resolved_ndr_count = await session.scalar(
            select(func.count(NDR.id)).where(
                NDR.status == "resolved"
            )
        )

        # Recovery action summary
        pending_count = await session.scalar(
            select(func.count(RecoveryAction.id)).where(
                RecoveryAction.status.in_(
                    ["pending", "processing", "unknown"]
                )
            )
        )

        successful_count = await session.scalar(
            select(func.count(RecoveryAction.id)).where(
                RecoveryAction.status.in_(
                    ["booked", "completed"]
                )
            )
        )

        failed_count = await session.scalar(
            select(func.count(RecoveryAction.id)).where(
                RecoveryAction.status == "failed"
            )
        )

        total_recoveries = successful_count or 0
        recovery_rate = (
            (total_recoveries / (total_recoveries + (failed_count or 0))) * 100
            if total_recoveries + (failed_count or 0) > 0
            else 0.0
        )

        summary = DashboardSummary(
            total_shipments=shipment_count or 0,
            total_ndrs=ndr_count or 0,
            open_ndrs=open_ndr_count or 0,
            resolved_ndrs=resolved_ndr_count or 0,
            pending_recoveries=pending_count or 0,
            successful_recoveries=successful_count or 0,
            failed_recoveries=failed_count or 0,
            recovery_rate=round(recovery_rate, 2),
        )

        # Daily recovery metrics
        daily_query = (
            select(
                func.date(RecoveryAction.created_at).label("day"),
                func.count(RecoveryAction.id).label("total"),
                func.sum(
                    case(
                        (
                            RecoveryAction.status.in_(
                                ["booked", "completed"]
                            ),
                            1,
                        ),
                        else_=0,
                    )
                ).label("successful"),
                func.sum(
                    case(
                        (RecoveryAction.status == "failed", 1),
                        else_=0,
                    )
                ).label("failed"),
            )
            .where(
                RecoveryAction.created_at >= start_datetime,
                RecoveryAction.created_at < end_datetime,
            )
            .group_by(func.date(RecoveryAction.created_at))
            .order_by(func.date(RecoveryAction.created_at))
        )

        daily_result = await session.execute(daily_query)

        daily_rows = {
            row.day: row
            for row in daily_result
        }

        daily_metrics = []

        current_date = start_date
        while current_date <= end_date:
            row = daily_rows.get(current_date)

            daily_metrics.append(
                DailyRecoveryMetric(
                    date=current_date,
                    total=row.total if row else 0,
                    successful=row.successful or 0 if row else 0,
                    failed=row.failed or 0 if row else 0,
                )
            )

            current_date += timedelta(days=1)

        # Recovery breakdown by action type
        breakdown_query = (
            select(
                RecoveryAction.action_type,
                func.count(RecoveryAction.id).label("total"),
                func.sum(
                    case(
                        (
                            RecoveryAction.status.in_(
                                ["booked", "completed"]
                            ),
                            1,
                        ),
                        else_=0,
                    )
                ).label("successful"),
                func.sum(
                    case(
                        (RecoveryAction.status == "failed", 1),
                        else_=0,
                    )
                ).label("failed"),
            )
            .where(
                RecoveryAction.created_at >= start_datetime,
                RecoveryAction.created_at < end_datetime,
            )
            .group_by(RecoveryAction.action_type)
            .order_by(RecoveryAction.action_type)
        )

        breakdown_result = await session.execute(breakdown_query)

        recovery_breakdown = [
            RecoveryBreakdown(
                action_type=row.action_type,
                total=row.total,
                successful=row.successful or 0,
                failed=row.failed or 0,
            )
            for row in breakdown_result
        ]

        # Total value of successfully recovered shipments
        recovery_value = await session.scalar(
            select(
                func.coalesce(
                    func.sum(Shipment.total_amount),
                    Decimal("0.00"),
                )
            )
            .join(
                RecoveryAction,
                RecoveryAction.shipment_id == Shipment.id,
            )
            .where(
                RecoveryAction.status.in_(["booked", "completed"]),
                RecoveryAction.created_at >= start_datetime,
                RecoveryAction.created_at < end_datetime,
            )
        )

        return DashboardAnalyticsResponse(
            summary=summary,
            daily_metrics=daily_metrics,
            recovery_breakdown=recovery_breakdown,
            total_recovery_value=recovery_value or Decimal("0.00"),
        )
