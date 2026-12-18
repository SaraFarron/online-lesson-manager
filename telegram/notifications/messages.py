from html import escape
from unicodedata import category

from i18n import t
from telegram.api.models.notifications import ClaimedNotification

MAX_TELEGRAM_TEXT_UNITS = 4096
MAX_PAGE_BODY_UNITS = 3900

_TITLE_KEYS = {
    "DAILY_DIGEST": "notification.title.daily_digest",
    "LESSON_REMINDER": "notification.title.lesson_reminder",
    "HOMEWORK_REMINDER": "notification.title.homework_reminder",
    "ASSIGNMENT_CREATED": "notification.title.assignment_created",
    "SUBMISSION_RECEIVED": "notification.title.submission_received",
    "TEACHER_BROADCAST": "notification.title.teacher_broadcast",
}


def render_notification(notification: ClaimedNotification) -> list[str]:
    title = t(_TITLE_KEYS[notification.notification_type])
    body = "\n".join(_telegram_safe_text(line) for line in notification.content)
    if not body:
        body = t("notification.open_instruction")
    chunks = _split_utf16(body, MAX_PAGE_BODY_UNITS)
    total = len(chunks)
    pages: list[str] = []
    for index, chunk in enumerate(chunks, start=1):
        page_label = (
            "\n<i>" + t("notification.page_label", index=index, total=total) + "</i>"
            if total > 1
            else ""
        )
        rendered = (
            f"<b>{escape(title, quote=False)}</b>\n\n"
            f"{escape(chunk, quote=False)}{page_label}"
        )
        visible = title + "\n\n" + chunk
        if total > 1:
            visible += "\n" + t("notification.page_label", index=index, total=total)
        if _utf16_length(visible) > MAX_TELEGRAM_TEXT_UNITS:
            raise RuntimeError("Rendered notification exceeds Telegram's text limit")
        pages.append(rendered)
    return pages


def _split_utf16(value: str, limit: int) -> list[str]:
    chunks: list[str] = []
    start = 0
    units = 0
    for index, character in enumerate(value):
        character_units = 2 if ord(character) > 0xFFFF else 1
        if units + character_units > limit:
            chunks.append(value[start:index])
            start = index
            units = 0
        units += character_units
    chunks.append(value[start:])
    return chunks


def _utf16_length(value: str) -> int:
    return len(value.encode("utf-16-le")) // 2


def _telegram_safe_text(value: str) -> str:
    normalized = value.replace("\r\n", "\n").replace("\r", "\n")
    return "".join(
        character
        for character in normalized
        if character in "\n\t" or category(character) not in {"Cc", "Cs"}
    )
