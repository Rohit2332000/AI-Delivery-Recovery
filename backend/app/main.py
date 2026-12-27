
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.database.connection import engine
from app.database.session import AsyncSessionLocal
from app.integrations.tms_client import TMSClient
from app.services.polling_service import PollingService


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logger = logging.getLogger(__name__)

POLL_INTERVAL_SECONDS = 60


async def run_ndr_polling():
    """Continuously poll TMS for open NDR events."""

    logger.info("NDR polling loop started.")

    while True:
        try:
            logger.info("Starting automatic NDR polling.")

            async with TMSClient() as tms_client:
                async with AsyncSessionLocal() as session:
                    result = await PollingService.poll_ndrs(
                        tms_client=tms_client,
                        session=session,
                        status="open",
                        per_page=50,
                    )

            logger.info(
                "NDR polling completed | fetched=%s | created=%s | "
                "duplicates=%s | failed=%s | pages=%s | elapsed=%ss",
                result.get("total_fetched", 0),
                result.get("total_created", 0),
                result.get("total_duplicates", 0),
                result.get("total_failed", 0),
                result.get("pages_processed", 0),
                result.get("elapsed_seconds", 0),
            )

        except asyncio.CancelledError:
            logger.info("NDR polling task cancelled.")
            raise

        except Exception as exc:
            logger.exception(
                "NDR polling cycle failed | error_type=%s",
                type(exc).__name__,
            )

        logger.info(
            "Next NDR polling cycle in %s seconds.",
            POLL_INTERVAL_SECONDS,
        )

        await asyncio.sleep(POLL_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Dellivery Recovery Agent.")

    logger.warning("Starting background NDR polling task.")

    polling_task = asyncio.create_task(
        run_ndr_polling(),
        name="ndr-polling-task",
    )

    await asyncio.sleep(2)

    logger.warning(
        "Polling task status | done=%s | cancelled=%s",
        polling_task.done(),
        polling_task.cancelled(),
    )

    if polling_task.done():
        try:
            exception = polling_task.exception()
        except asyncio.CancelledError:
            exception = "Task was cancelled."

        logger.error(
            "Polling task exited during startup | exception=%s",
            exception,
        )

    logger.warning("Application startup completed.")

    try:
        yield

    finally:
        logger.info("Shutting down Dellivery Recovery Agent.")

        polling_task.cancel()

        await asyncio.gather(
            polling_task,
            return_exceptions=True,
        )

        await engine.dispose()

        logger.info("Application shutdown completed.")


app = FastAPI(
    title="Dellivery AI Delivery Recovery Agent",
    description="AI-powered NDR and delivery recovery platform.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "https://ai-delivery-recovery.vercel.app"
],
    
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api")


@app.get("/health", tags=["Health"])
async def health_check():
    return {
        "status": "healthy",
        "service": "dellivery-recovery-agent",
    }
