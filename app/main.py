import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session

from .adapters import Notifier
from .config import get_settings
from .db import get_engine
from .worker import process_batch

logger = structlog.get_logger()


def configure_logging(level: str) -> None:
    logging.basicConfig(level=level, format="%(message)s")
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.getLevelName(level)),
        cache_logger_on_first_use=True,
    )


async def worker_loop(stop: asyncio.Event) -> None:
    settings = get_settings()
    notifier = Notifier(settings)
    while not stop.is_set():
        try:
            with Session(get_engine()) as session:
                count = await asyncio.to_thread(
                    process_batch, session, notifier, None, settings.batch_size
                )
            if count:
                logger.info("worker_batch", count=count)
        except Exception:
            logger.exception("worker_batch_failed")
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=settings.poll_interval_seconds)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    stop = asyncio.Event()
    task = asyncio.create_task(worker_loop(stop))
    logger.info("notify_started", dry_run=settings.dry_run)
    try:
        yield
    finally:
        stop.set()
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
        logger.info("notify_stopped")


app = FastAPI(title="BackSpace notify", version="0.1.0", lifespan=lifespan)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz")
def readyz() -> dict[str, str]:
    with Session(get_engine()) as session:
        session.execute(text("SELECT 1"))
    return {"status": "ready"}
