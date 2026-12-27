
from fastapi import APIRouter

from app.config import settings
from app.api.routes import (
    webhooks,
    conversations,
    analytics,
    dashboard,
    shipments,
)

api_router = APIRouter()

api_router.include_router(webhooks.router)
api_router.include_router(conversations.router)
api_router.include_router(analytics.router)
api_router.include_router(dashboard.router)
api_router.include_router(shipments.router)

# Enable evaluation endpoints only when EVAL_ENABLED=true.
if settings.EVAL_ENABLED:
    from app.api.routes import eval

    api_router.include_router(eval.router)
