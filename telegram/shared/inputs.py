import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from i18n import plural, t
from telegram.api import LocalIntervalResolution

# Monday-first, indexed by ``date.weekday()``; the ISO number is index + 1.
DAY_NAMES = tuple(t(f"date.weekday_short.{day}") for day in range(1, 8))
_DATE_PATTERNS = (
    re.compile(
        r"(?P<day>[0-9]{1,2})\s+(?P<month>[0-9]{1,2})(?:\s+(?P<year>[0-9]{4}))?"
    ),
    re.compile(r"(?P<day>[0-9]{1,2}):(?P<month>[0-9]{1,2})(?::(?P<year>[0-9]{4}))?"),
    re.compile(r"(?P<day>[0-9]{1,2})/(?P<month>[0-9]{1,2})(?:/(?P<year>[0-9]{4}))?"),
)
_SCHEDULE_CLOCK_PATTERN = re.compile(r"[0-9]{1,2}(?::| )[0-9]{1,2}")


def format_working_days(days: Sequence[int]) -> str:
    ordered = sorted(set(days))
    if any(day < 1 or day > 7 for day in ordered):
        raise ValueError(t("shared.working_days_invalid"))
    if not ordered:
        return t("shared.none")

    ranges: list[tuple[int, int]] = []
    start = end = ordered[0]
    for day in ordered[1:]:
        if day == end + 1:
            end = day
        else:
            ranges.append((start, end))
            start = end = day
    ranges.append((start, end))

    labels: list[str] = []
    for start, end in ranges:
        if end - start >= 2:
            labels.append(f"{DAY_NAMES[start - 1]} - {DAY_NAMES[end - 1]}")
        else:
            labels.extend(DAY_NAMES[day - 1] for day in range(start, end + 1))
    return ", ".join(labels)


def format_duration(minutes: int) -> str:
    if minutes < 0:
        raise ValueError(t("shared.duration_negative"))
    hours, remaining_minutes = divmod(minutes, 60)
    parts = []
    if hours:
        parts.append(plural("shared.duration.hours", hours))
    if remaining_minutes or not hours:
        parts.append(plural("shared.duration.minutes", remaining_minutes))
    return " ".join(parts)


@dataclass(frozen=True)
class ParsedScheduleDate:
    value: date
    inferred_year: bool
    reference_date: date

    @property
    def requires_confirmation(self) -> bool:
        return self.inferred_year


def parse_schedule_date(value: str, today: date) -> ParsedScheduleDate:
    value = value.strip()
    match = None
    for pattern in _DATE_PATTERNS:
        match = pattern.fullmatch(value)
        if match is not None:
            break
    if match is None:
        raise ValueError(t("shared.date_format_hint"))

    day, month = int(match["day"]), int(match["month"])
    explicit_year = match["year"]
    if explicit_year is not None:
        return ParsedScheduleDate(
            _calendar_date(int(explicit_year), month, day),
            inferred_year=False,
            reference_date=today,
        )

    candidate = _calendar_date(today.year, month, day)
    if candidate < today:
        try:
            candidate = _calendar_date(today.year + 1, month, day)
        except ValueError as exc:
            raise ValueError(t("shared.date_next_year_missing")) from exc
        return ParsedScheduleDate(candidate, inferred_year=True, reference_date=today)
    return ParsedScheduleDate(candidate, inferred_year=False, reference_date=today)


def _calendar_date(year: int, month: int, day: int) -> date:
    try:
        return date(year, month, day)
    except (OverflowError, ValueError) as exc:
        raise ValueError(t("shared.date_invalid")) from exc


def format_schedule_date_confirmation(
    parsed: ParsedScheduleDate, *, weekday: bool = False
) -> str:
    human_date = format_human_date(
        parsed.value, reference_date=parsed.reference_date, weekday=weekday
    )
    if parsed.requires_confirmation:
        return t("shared.date_next_year_confirm", date=human_date)
    return t("shared.date_label", date=human_date)


def _month_name(month: int, *, short: bool) -> str:
    return t(f"date.month_short.{month}" if short else f"date.month.{month}")


def format_human_date(
    value: date,
    *,
    reference_date: date,
    short_month: bool = False,
    weekday: bool = False,
) -> str:
    year = f" ({value.year})" if value.year != reference_date.year else ""
    month = _month_name(value.month, short=short_month)
    if weekday:
        text = t(
            "date.weekday_day_month",
            weekday=DAY_NAMES[value.weekday()],
            day=value.day,
            month=month,
        )
    else:
        text = t("date.day_month", day=value.day, month=month)
    return f"{text}{year}"


def format_human_datetime(
    value: datetime, *, reference_date: date, short_month: bool = False
) -> str:
    year = f" ({value.year})" if value.year != reference_date.year else ""
    text = t(
        "date.day_month_time",
        day=value.day,
        month=_month_name(value.month, short=short_month),
        time=format_human_time(value),
    )
    return f"{text}{year}"


def format_human_time(value: datetime) -> str:
    return f"{_format_clock(value)}{_format_fold(value)}"


def format_weekday_times_in_timezone(
    start: datetime, timezone: str, *, end: datetime | None = None
) -> str:
    """Return ``Mon 10:00`` or ``Mon 10:00 - 10:30`` in the viewer's timezone."""
    zone = ZoneInfo(timezone)
    local_start = start.astimezone(zone)
    text = t(
        "date.weekday_time",
        weekday=DAY_NAMES[local_start.weekday()],
        time=format_human_time(local_start),
    )
    if end is None:
        return text
    local_end = end.astimezone(zone)
    end_day = (
        ""
        if local_end.date() == local_start.date()
        else f"{DAY_NAMES[local_end.weekday()]} "
    )
    return f"{text} - {end_day}{format_human_time(local_end)}"


def format_compact_schedule_date(value: date, *, reference_date: date) -> str:
    year = f" ({value.year})" if value.year != reference_date.year else ""
    text = t(
        "date.weekday_day_month",
        weekday=DAY_NAMES[value.weekday()],
        day=value.day,
        month=_month_name(value.month, short=True),
    )
    return f"{text}{year}"


def format_local_interval(
    start: datetime,
    end: datetime,
    *,
    reference_date: date,
    short_month: bool = False,
    weekday: bool = False,
) -> str:
    start_date = format_human_date(
        start.date(),
        reference_date=reference_date,
        short_month=short_month,
        weekday=weekday,
    )
    start_clock = f"{_format_clock(start)}{_format_fold(start)}"
    end_clock = f"{_format_clock(end)}{_format_fold(end)}"
    if start.date() == end.date():
        return f"{start_date} {start_clock} - {end_clock}"
    end_date = format_human_date(
        end.date(),
        reference_date=reference_date,
        short_month=short_month,
        weekday=weekday,
    )
    return f"{start_date} {start_clock} - {end_date} {end_clock}"


def format_human_datetime_in_timezone(
    value: datetime,
    timezone: str,
    *,
    reference_date: date,
    short_month: bool = False,
) -> str:
    return format_human_datetime(
        value.astimezone(ZoneInfo(timezone)),
        reference_date=reference_date,
        short_month=short_month,
    )


def format_local_interval_in_timezone(
    start: datetime,
    end: datetime,
    timezone: str,
    *,
    reference_date: date,
    short_month: bool = False,
    weekday: bool = False,
) -> str:
    zone = ZoneInfo(timezone)
    return format_local_interval(
        start.astimezone(zone),
        end.astimezone(zone),
        reference_date=reference_date,
        short_month=short_month,
        weekday=weekday,
    )


def _format_clock(value: datetime) -> str:
    return f"{value.hour}:{value.minute:02d}"


def _format_fold(value: datetime) -> str:
    if value.tzinfo is None:
        return ""
    first = value.replace(fold=0).utcoffset()
    second = value.replace(fold=1).utcoffset()
    if first == second:
        return ""
    return t("shared.fold_first") if value.fold == 0 else t("shared.fold_second")


def parse_schedule_time(value: str) -> str:
    value = value.strip()
    if _SCHEDULE_CLOCK_PATTERN.fullmatch(value) is None:
        raise ValueError(t("shared.time_hint"))
    return parse_clock(value)


def combine_schedule_date_time(day: date, clock: str) -> datetime:
    hour, minute = (int(part) for part in parse_schedule_time(clock).split(":"))
    return datetime.combine(day, time(hour, minute))


def format_local_interval_review(
    resolution: LocalIntervalResolution,
    *,
    reference_date: date,
    duration_minutes: int | None = None,
) -> str:
    start = resolution.start
    end = resolution.end
    if duration_minutes is not None:
        try:
            end_utc = start.utc + timedelta(minutes=duration_minutes)
        except OverflowError as exc:
            raise ValueError(t("shared.lesson_duration_range")) from exc
        if end_utc <= start.utc:
            raise ValueError(t("shared.lesson_duration_positive"))
        zone = ZoneInfo(resolution.timezone)
        start_local = start.utc.astimezone(zone)
        end_local = end_utc.astimezone(zone)
    else:
        zone = ZoneInfo(resolution.timezone)
        start_local = start.utc.astimezone(zone)
        end_local = end.utc.astimezone(zone)
    interval = format_local_interval(
        start_local, end_local, reference_date=reference_date
    )
    return t("shared.timezone_label", interval=interval, timezone=resolution.timezone)


TIMEZONE_PRESETS = (
    ("shared.timezone_preset.london", "Europe/London"),
    ("shared.timezone_preset.belgrade", "Europe/Belgrade"),
    ("shared.timezone_preset.moscow", "Europe/Moscow"),
    ("shared.timezone_preset.krasnoyarsk", "Asia/Krasnoyarsk"),
    ("shared.timezone_preset.shanghai", "Asia/Shanghai"),
    ("shared.timezone_preset.vladivostok", "Asia/Vladivostok"),
)


def timezone_preset_items() -> list[tuple[str, str]]:
    """Button label and item ID (preset index) pairs for timezone selection."""
    return [
        (t(label_key), str(index))
        for index, (label_key, _) in enumerate(TIMEZONE_PRESETS)
    ]


def parse_timezone(value: str) -> str:
    value = value.strip()
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(t("shared.timezone_invalid")) from exc
    return value


def parse_clock(value: str) -> str:
    match = re.fullmatch(r"([0-9]{1,2})[ :/]([0-9]{1,2})", value.strip())
    if match is None:
        raise ValueError(t("shared.time_hint_flexible"))
    hour, minute = map(int, match.groups())
    if hour > 23 or minute > 59:
        raise ValueError(t("shared.clock_range"))
    return f"{hour:02d}:{minute:02d}"


def parse_integer(value: str, minimum: int = 1, maximum: int = 2**31 - 1) -> int:
    if re.fullmatch(r"[0-9]+", value.strip()) is None:
        raise ValueError(t("shared.whole_number"))
    number = int(value)
    if not minimum <= number <= maximum:
        raise ValueError(t("shared.value_range", minimum=minimum, maximum=maximum))
    return number


def digest_clock(value: int | None) -> str:
    if value is None:
        return t("bot.common.off")
    return f"{value // 60:02d}:{value % 60:02d}"


def next_weekday_strictly_after(today: date, weekday: int) -> date:
    """Return the closest date after ``today`` whose ``weekday()`` matches.

    A matching ``today`` yields the same weekday one week later.
    """
    delta = (weekday - today.weekday()) % 7 or 7
    return today + timedelta(days=delta)


# (label, callback id) pairs for a weekday picker; the id is ``date.weekday()``.
WEEKDAY_CHOICES: tuple[tuple[str, str], ...] = tuple(
    (name, str(index)) for index, name in enumerate(DAY_NAMES)
)
