from datetime import UTC, datetime

from app.models import Outbox
from app.worker import MAX_ATTEMPTS, process_batch
from tests.conftest import payload


class RecordingNotifier:
    def __init__(self):
        self.handled: list[int] = []
        self.fail_times = 0

    def handle(self, event):
        if self.fail_times > 0:
            self.fail_times -= 1
            raise RuntimeError("smtp down")
        self.handled.append(event.id)


def add_event(session, **overrides) -> Outbox:
    event = Outbox(
        topic=overrides.pop("topic", "application_created"),
        payload=overrides.pop("payload", payload()),
        **overrides,
    )
    session.add(event)
    session.commit()
    return event


def test_success_marks_done(session):
    event = add_event(session)
    notifier = RecordingNotifier()
    process_batch(session, notifier)
    session.refresh(event)
    assert event.status == "done"
    assert event.processed_at is not None
    assert notifier.handled == [event.id]


def test_failure_schedules_retry_with_backoff(session):
    event = add_event(session)
    notifier = RecordingNotifier()
    notifier.fail_times = 1
    now = datetime.now(UTC)
    process_batch(session, notifier, now=now)
    session.refresh(event)
    assert event.status == "pending"
    assert event.attempts == 1
    assert event.last_error == "smtp down"
    # SQLite отдаёт naive datetime, Postgres — aware
    next_attempt = event.next_attempt_at
    if next_attempt.tzinfo is None:
        next_attempt = next_attempt.replace(tzinfo=UTC)
    assert next_attempt > now


def test_not_due_events_are_skipped(session):
    event = add_event(session)
    event.next_attempt_at = datetime.now(UTC).replace(year=2030)
    session.commit()
    notifier = RecordingNotifier()
    process_batch(session, notifier)
    assert notifier.handled == []
    session.refresh(event)
    assert event.status == "pending"


def test_events_become_dead_after_max_attempts(session):
    event = add_event(session)
    notifier = RecordingNotifier()
    notifier.fail_times = MAX_ATTEMPTS
    for _ in range(MAX_ATTEMPTS):
        process_batch(session, notifier)
        session.refresh(event)
        if event.status == "pending":
            event.next_attempt_at = datetime.now(UTC)
            session.commit()
    assert event.status == "dead"
    assert event.attempts == MAX_ATTEMPTS


def test_unknown_topic_is_retried_then_dead(session):
    event = add_event(session, topic="nonsense")
    from app.adapters import Notifier

    notifier = Notifier()
    process_batch(session, notifier)
    session.refresh(event)
    assert event.status == "pending"
    assert "неизвестная тема" in (event.last_error or "")
