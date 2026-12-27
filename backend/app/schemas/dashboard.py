
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field


class DashboardSummary(BaseModel):
    total_shipments: int = 0
    total_ndrs: int = 0
    open_ndrs: int = 0
    resolved_ndrs: int = 0
    pending_recoveries: int = 0
    successful_recoveries: int = 0
    failed_recoveries: int = 0
    recovery_rate: float = Field(default=0.0, ge=0.0, le=100.0)


class DailyRecoveryMetric(BaseModel):
    date: date
    total: int = 0
    successful: int = 0
    failed: int = 0


class RecoveryBreakdown(BaseModel):
    action_type: str
    total: int = 0
    successful: int = 0
    failed: int = 0


class DashboardAnalyticsResponse(BaseModel):
    summary: DashboardSummary
    daily_metrics: list[DailyRecoveryMetric] = Field(default_factory=list)
    recovery_breakdown: list[RecoveryBreakdown] = Field(default_factory=list)
    total_recovery_value: Decimal = Decimal("0.00")
