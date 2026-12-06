# notify — BackSpace outbox worker

Читает таблицу `outbox` (её пишет `api`), шлёт письма кандидатам и заводит issue в Plane. Контракт: `infra/docs/specs/notify.md`.

## Как работает

1. Каждые `POLL_INTERVAL_SECONDS` берёт до `BATCH_SIZE` событий `pending` с `next_attempt_at <= now` (`FOR UPDATE SKIP LOCKED` на Postgres).
2. Обрабатывает: письмо кандидату → issue в Plane (idempotent по `external_id`).
3. Успех → `status=done`. Ошибка → `attempts+1` и backoff 10с/1м/5м/30м/2ч/6ч/12ч/24ч; после 8 попыток → `dead`.

## Локально

```bash
uv sync
export DATABASE_URL="sqlite:///./local.db"
export DRY_RUN=1        # ничего никуда не отправляет, только пишет в лог
uv run uvicorn app.main:app --port 8001
```

Тесты: `uv run pytest` (SQLite, без docker).

## Переменные окружения

| Переменная | Назначение |
|---|---|
| `DATABASE_URL` | общий Postgres с `api` |
| `DRY_RUN` | `1` — не отправлять наружу, только лог |
| `SMTP_HOST`/`SMTP_PORT` | `127.0.0.1:2525` (ssh-туннель до postfix на VPS) |
| `SMTP_FROM` | `noreply@backspace-msu.ru` |
| `PLANE_BASE_URL`/`PLANE_WORKSPACE_SLUG`/`PLANE_PROJECT_ID`/`PLANE_API_KEY` | issue по каждой заявке |

## Важное

Схема `outbox` здесь — копия (см. `app/models.py`). Если меняешь таблицу — меняй обе: `api/app/models.py` + миграция и `notify/app/models.py`.
