"""Тексты сообщений. В одном месте, чтобы их правку делали лиды веба, а не notify."""

DIRECTION_TITLES = {
    "web": "Веб-разработка",
    "api": "Бэкенд",
    "notify": "Интеграции и боты",
    "design": "Дизайн",
    "media": "Медиа и контент",
    "other": "Пока не решил(а)",
}


def confirmation_email(payload: dict, public_url: str) -> tuple[str, str]:
    full_name = str(payload.get("full_name", ""))
    first_name = full_name.split()[0] if full_name else "привет"
    direction = DIRECTION_TITLES.get(payload.get("direction", ""), "наш проект")
    subject = "BackSpace: заявка получена"
    body = (
        f"Привет, {first_name}!\n\n"
        "Мы получили твою заявку в BackSpace. Спасибо, что хочешь делать сайт отряда\n"
        "вместе с нами.\n\n"
        f"Направление: {direction}\n\n"
        "Что дальше:\n"
        "1. Мы прочитаем заявку и добавим тебя в рабочий чат команды.\n"
        "2. Пришлём приглашение в Plane — там живут задачи и обсуждения.\n"
        "3. В начале января стартует первый цикл: знакомство, среда и первая задача.\n\n"
        f"Сайт: {public_url}\n"
        "Если письмо попало не туда или заявка ошибочна — просто ответь на него.\n\n"
        "Помни о космосе внутри себя,\n"
        "комсостав BackSpace"
    )
    return subject, body


def internal_telegram(payload: dict) -> str:
    direction = DIRECTION_TITLES.get(payload.get("direction", ""), payload.get("direction", "?"))
    return (
        "Новая заявка в BackSpace\n"
        f"{payload.get('full_name')} · курс {payload.get('course')} · {direction}\n"
        f"{payload.get('telegram') or '—'} · {payload.get('email')}"
    )


def plane_issue(payload: dict) -> tuple[str, str]:
    direction = DIRECTION_TITLES.get(payload.get("direction", ""), payload.get("direction", "?"))
    title = f"Заявка: {payload.get('full_name')} ({direction})"
    description = "\n".join(
        [
            f"**Направление:** {direction}",
            f"**Курс:** {payload.get('course')}",
            f"**Факультет:** {payload.get('faculty') or '—'}",
            f"**Telegram:** {payload.get('telegram') or '—'}",
            f"**Email:** {payload.get('email')}",
            f"**Телефон:** {payload.get('phone') or '—'}",
            "",
            "**Мотивация:**",
            str(payload.get("motivation", "")),
        ]
    )
    return title, description
