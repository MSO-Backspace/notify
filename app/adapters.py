import smtplib
from email.message import EmailMessage

import httpx
import structlog

from .config import Settings, get_settings
from .templates import confirmation_email, internal_telegram, plane_issue

logger = structlog.get_logger()


class AdapterError(RuntimeError):
    pass


def send_email(to: str, subject: str, body: str, settings: Settings) -> None:
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    try:
        with smtplib.SMTP(
            settings.smtp_host, settings.smtp_port, timeout=settings.smtp_timeout
        ) as smtp:
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        raise AdapterError(f"smtp: {exc}") from exc


def send_telegram(text: str, settings: Settings) -> None:
    if not settings.telegram_bot_token or not settings.telegram_chat_id:
        raise AdapterError("telegram не настроен: TELEGRAM_BOT_TOKEN/TELEGRAM_CHAT_ID")
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    try:
        response = httpx.post(
            url,
            json={"chat_id": settings.telegram_chat_id, "text": text},
            timeout=10,
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise AdapterError(f"telegram: {exc}") from exc


def create_plane_issue(payload: dict, event_key: str, settings: Settings) -> None:
    if not settings.plane_api_key or not settings.plane_project_id:
        raise AdapterError("plane не настроен: PLANE_API_KEY/PLANE_PROJECT_ID")
    title, description = plane_issue(payload)
    url = (
        f"{settings.plane_base_url.rstrip('/')}/api/v1/workspaces/"
        f"{settings.plane_workspace_slug}/projects/{settings.plane_project_id}/issues/"
    )
    body = {
        "name": title,
        "description_html": f"<p>{description}</p>",
        "external_id": event_key,
    }
    try:
        response = httpx.post(
            url,
            json=body,
            headers={"X-Api-Key": settings.plane_api_key},
            timeout=15,
        )
        if response.status_code in (200, 201):
            return
        if response.status_code == 409:
            logger.info("plane_issue_exists", event_key=event_key)
            return
        raise AdapterError(f"plane: HTTP {response.status_code}")
    except httpx.HTTPError as exc:
        raise AdapterError(f"plane: {exc}") from exc


class Notifier:
    """Раздаёт одно событие outbox по каналам. dry_run только логирует."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def handle(self, event) -> None:
        payload = event.payload
        if event.topic == "application_created":
            self._email(payload)
            self._telegram(payload)
            self._plane(payload, f"application-{payload.get('application_id')}")
            return
        if event.topic == "confirmation_email":
            self._email(payload)
            return
        raise AdapterError(f"неизвестная тема: {event.topic}")

    def _email(self, payload: dict) -> None:
        subject, body = confirmation_email(payload, self.settings.public_url)
        if self.settings.dry_run:
            logger.info("dry_run_email", to=payload.get("email"), subject=subject)
            return
        send_email(payload["email"], subject, body, self.settings)

    def _telegram(self, payload: dict) -> None:
        text = internal_telegram(payload)
        if self.settings.dry_run:
            logger.info("dry_run_telegram", text=text)
            return
        if not self.settings.telegram_bot_token or not self.settings.telegram_chat_id:
            logger.warning("telegram_skipped_unconfigured")
            return
        send_telegram(text, self.settings)

    def _plane(self, payload: dict, event_key: str) -> None:
        if self.settings.dry_run:
            logger.info("dry_run_plane", event_key=event_key)
            return
        if not self.settings.plane_api_key or not self.settings.plane_project_id:
            logger.warning("plane_skipped_unconfigured")
            return
        create_plane_issue(payload, event_key, self.settings)
