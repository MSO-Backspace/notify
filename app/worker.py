from datetime import UTC, datetime, timedelta

import structlog
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Outbox

logger = structlog.get_logger()

# шаг назад: 10с, 1м, 5м, 30м, 2ч, 6ч, 12ч, 24ч — потом dead
BACKOFF_SECONDS = [10, 60, 300, 1800, 7200, 21600, 43200, 86400]
MAX_ATTEMPTS = len(BACKOFF_SECONDS)


def _utcnow() -> datetime:
    return datetime.now(UTC)


def process_batch(
    session: Session, notifier, now: datetime | None = None, batch_size: int = 10
) -> int:
    """Обрабатывает пачку созревших событий, возвращает число событий в пачке."""
    now = now or _utcnow()
    query = (
        select(Outbox)
        .where(Outbox.status == "pending", Outbox.next_attempt_at <= now)
        .order_by(Outbox.id)
        .limit(batch_size)
    )
    if session.bind is not None and session.bind.dialect.name != "sqlite":
        query = query.with_for_update(skip_locked=True)
    events = session.scalars(query).all()

    for event in events:
        try:
            notifier.handle(event)
        except Exception as exc:  # адаптер упал — это не повод терять событие
            event.attempts += 1
            event.last_error = str(exc)[:500]
            if event.attempts >= MAX_ATTEMPTS:
                event.status = "dead"
                logger.error(
                    "outbox_dead", event_id=event.id, attempts=event.attempts, error=str(exc)
                )
            else:
                delay = BACKOFF_SECONDS[event.attempts - 1]
                event.next_attempt_at = now + timedelta(seconds=delay)
                logger.warning(
                    "outbox_retry",
                    event_id=event.id,
                    attempts=event.attempts,
                    retry_in_s=delay,
                    error=str(exc),
                )
        else:
            event.status = "done"
            event.processed_at = now
            logger.info("outbox_done", event_id=event.id, topic=event.topic)

    session.commit()
    return len(events)
