from collections.abc import Mapping

from i18n.types import Message

MESSAGES: Mapping[str, Message] = {
    # Genitive month names used in "4 мая"; short forms are used in compact labels.
    "date.month.1": "января",
    "date.month.2": "февраля",
    "date.month.3": "марта",
    "date.month.4": "апреля",
    "date.month.5": "мая",
    "date.month.6": "июня",
    "date.month.7": "июля",
    "date.month.8": "августа",
    "date.month.9": "сентября",
    "date.month.10": "октября",
    "date.month.11": "ноября",
    "date.month.12": "декабря",
    "date.month_short.1": "янв.",
    "date.month_short.2": "февр.",
    "date.month_short.3": "мар.",
    "date.month_short.4": "апр.",
    "date.month_short.5": "мая",
    "date.month_short.6": "июн.",
    "date.month_short.7": "июл.",
    "date.month_short.8": "авг.",
    "date.month_short.9": "сент.",
    "date.month_short.10": "окт.",
    "date.month_short.11": "нояб.",
    "date.month_short.12": "дек.",
    # ISO weekday numbers: 1 is Monday.
    "date.weekday_short.1": "Пн",
    "date.weekday_short.2": "Вт",
    "date.weekday_short.3": "Ср",
    "date.weekday_short.4": "Чт",
    "date.weekday_short.5": "Пт",
    "date.weekday_short.6": "Сб",
    "date.weekday_short.7": "Вс",
    "date.day_month": "{day} {month}",
    "date.weekday_day_month": "{weekday}, {day} {month}",
    "date.day_month_time": "{day} {month} в {time}",
    "date.weekday_time": "{weekday} {time}",
}
