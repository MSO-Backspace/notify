"""Ненастроенные Telegram/Plane не должны валить событие в ретраи."""

from types import SimpleNamespace

from app.adapters import Notifier
from app.config import Settings


def _event():
    return SimpleNamespace(
        topic="application_created",
        payload={
            "application_id": "abc123",
            "full_name": "Тест Тестов",
            "email": "test@example.com",
            "course": 1,
            "direction": "web",
            "motivation": "Проверка, что каналы без настройки не ломают доставку.",
        },
    )


def test_unconfigured_channels_are_skipped_not_failed():
    settings = Settings(
        dry_run=False,
        smtp_host="127.0.0.1",
        smtp_port=1,  # недоступен: email обязан упасть, но каналы пропустятся
        telegram_bot_token="",
        telegram_chat_id="",
        plane_api_key="",
        plane_project_id="",
    )
    notifier = Notifier(settings)
    # без dry_run email реально пойдёт в SMTP и упадёт — это ожидаемо,
    # поэтому проверяем только необязательные каналы.
    notifier._telegram(_event().payload)
    notifier._plane(_event().payload, "application-abc123")
