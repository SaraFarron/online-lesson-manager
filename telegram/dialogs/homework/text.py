from dataclasses import dataclass
from html import escape
from typing import Any

from aiogram_dialog import DialogManager, ShowMode

from i18n import t
from telegram.shared.utf16 import split_utf16

MAX_HOMEWORK_TEXT_PAGE_UNITS = 1300


@dataclass(frozen=True)
class HomeworkTextPage:
    heading: str
    content: str
    has_previous: bool
    has_next: bool


def homework_text_page(
    text: str | None,
    page_index: int,
    *,
    label: str,
    max_units: int = MAX_HOMEWORK_TEXT_PAGE_UNITS,
) -> HomeworkTextPage:
    source = text or t("bot.homework.text_empty")
    if max_units < 2:
        raise ValueError("Text page size must fit a UTF-16 surrogate pair")
    pages = split_utf16(source, max_units)
    index = min(max(page_index, 0), len(pages) - 1)
    heading = (
        t(
            "bot.homework.text_page_heading",
            label=label,
            page=index + 1,
            total=len(pages),
        )
        if len(pages) > 1
        else t("bot.homework.text_heading", label=label)
    )
    return HomeworkTextPage(
        heading=heading,
        content=escape(pages[index], quote=True),
        has_previous=index > 0,
        has_next=index + 1 < len(pages),
    )


async def change_homework_text_page(
    manager: DialogManager, key: str, offset: int
) -> None:
    data: dict[str, Any] = manager.dialog_data
    data[key] = max(0, int(data.get(key, 0)) + offset)
    await manager.show(show_mode=ShowMode.EDIT)
