from datetime import UTC, date, datetime, time, timedelta
from html import unescape
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError

from i18n import t
from telegram.api import ScheduleDay, ScheduleItem, ScheduleResponse
from telegram.dialogs.schedule.formatting import (
    MAX_LABEL_CODEPOINTS,
    MAX_MESSAGE_UTF16_UNITS,
)
from telegram.dialogs.schedule.formatting import (
    format_schedule_pages as _format_schedule_pages,
)

LESSON = t("bot.schedule.event.lesson")
BREAK = t("bot.schedule.event.break")
AUTOMATIC_BREAK = t("bot.schedule.automatic_break")
NOW = t("bot.schedule.now")
NO_EVENTS = t("bot.schedule.no_events")
OFFLINE_TITLE = t("bot.schedule.offline_title")
DAY_TITLE = t("bot.schedule.day_title", date="Пн, 19 окт.")
TIMEZONE_UTC = t("bot.schedule.timezone_line", timezone="UTC")
UPDATED_LINE = t("bot.schedule.updated_line", date="Пн, 19 окт.", time="12:00")
SNAPSHOT_LINE = t(
    "bot.schedule.snapshot_status",
    date="Пн, 19 окт.",
    time="12:00",
    timezone="America/Los_Angeles",
)


def format_schedule_pages(
    response: ScheduleResponse,
    role: str,
    *,
    source: str = "live",
    now: datetime | None = None,
) -> tuple[str, ...]:
    """Format as if the snapshot was just generated unless a clock is given."""
    return _format_schedule_pages(
        response,
        role,  # type: ignore[arg-type]
        source=source,  # type: ignore[arg-type]
        now=response.generated_at if now is None else now,
    )


def _item(
    source_id: int,
    start: str,
    end: str,
    *,
    status: str = "upcoming",
    event_type: str = "LESSON",
    subject_label: str | None = "Student",
) -> ScheduleItem:
    return ScheduleItem(
        source_kind="event",
        source_id=UUID(f"00000000-0000-0000-0000-{source_id:012d}"),
        event_type=event_type,
        start=datetime.fromisoformat(start),
        end=datetime.fromisoformat(end),
        status=status,
        subject_label=subject_label,
    )


def _automatic_break(
    source_id: int,
    start: datetime,
    end: datetime,
    parent_start: datetime,
    *,
    parent_kind: str = "event",
    status: str = "upcoming",
) -> ScheduleItem:
    return ScheduleItem(
        source_kind="automatic_break",
        source_id=UUID(f"00000000-0000-0000-0000-{source_id:012d}"),
        event_type="BREAK",
        parent_kind=parent_kind,
        parent_start=parent_start,
        start=start,
        end=end,
        status=status,
    )


def _response(
    days: list[ScheduleDay],
    *,
    period: str = "day",
    timezone: str = "UTC",
    generated_at: str = "2026-10-19T12:00:00+00:00",
) -> ScheduleResponse:
    zone = ZoneInfo(timezone)
    range_start = datetime.combine(days[0].date, time.min, zone).astimezone(UTC)
    range_end = datetime.combine(
        days[-1].date + timedelta(days=1), time.min, zone
    ).astimezone(UTC)
    return ScheduleResponse(
        period=period,
        timezone=timezone,
        generated_at=datetime.fromisoformat(generated_at),
        range_start=range_start,
        range_end=range_end,
        days=days,
    )


def _visible_text(markup: str) -> str:
    return unescape(markup.replace("<b>", "").replace("</b>", ""))


def _utf16_length(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def test_week_includes_all_empty_days_and_snapshot_context() -> None:
    days = [ScheduleDay(date=date(2026, 10, day), items=[]) for day in range(19, 26)]
    response = _response(
        days,
        period="week",
        generated_at="2026-10-19T12:00:00+00:00",
    )
    pages = format_schedule_pages(response, "STUDENT")

    assert len(pages) == 1
    plain = _visible_text(pages[0])
    assert "This week's schedule" not in plain
    assert plain.startswith("Пн, 19 окт.")
    assert UPDATED_LINE not in plain
    assert plain.count(NO_EVENTS) == 7
    weekdays = ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")
    assert all(
        f"{weekdays[datetime(2026, 10, day).weekday()]}, {day} окт." in plain
        for day in range(19, 26)
    )
    assert plain.endswith(TIMEZONE_UTC)
    assert "Page " not in plain


def test_cached_schedule_shows_local_snapshot_context_without_live_now() -> None:
    response = _response(
        [
            ScheduleDay(
                date=date(2026, 10, 19),
                items=[
                    _item(
                        1,
                        "2026-10-19T16:00:00+00:00",
                        "2026-10-19T17:00:00+00:00",
                        status="past",
                    ),
                    _item(
                        2,
                        "2026-10-19T19:00:00+00:00",
                        "2026-10-19T20:00:00+00:00",
                        status="ongoing",
                    ),
                    _item(
                        3,
                        "2026-10-19T21:00:00+00:00",
                        "2026-10-19T22:00:00+00:00",
                        status="upcoming",
                    ),
                ],
            )
        ],
        timezone="America/Los_Angeles",
        generated_at="2026-10-19T19:00:00+00:00",
    )

    teacher_text = _visible_text(
        format_schedule_pages(response, "TEACHER", source="cached")[0]
    )
    student_text = _visible_text(
        format_schedule_pages(response, "STUDENT", source="cached")[0]
    )

    for text in (teacher_text, student_text):
        assert OFFLINE_TITLE in text
        assert DAY_TITLE in text
        assert SNAPSHOT_LINE in text
        assert "Today's schedule" not in text
        assert NOW not in text
        assert "[PAST]" not in text
        assert "[ONGOING]" not in text
        assert "✅" in text
        assert "▶️" in text
        assert "⏳" in text
    assert f"{LESSON} — Student" in teacher_text
    assert f"{LESSON} — Student" not in student_text


def test_automatic_break_schedule_items_require_parent_reference() -> None:
    item = ScheduleItem(
        source_kind="automatic_break",
        source_id=UUID("00000000-0000-0000-0000-000000000001"),
        event_type="BREAK",
        parent_kind="event",
        parent_start=datetime.fromisoformat("2026-10-19T09:00:00+00:00"),
        start=datetime.fromisoformat("2026-10-19T10:00:00+00:00"),
        end=datetime.fromisoformat("2026-10-19T10:05:00+00:00"),
        status="upcoming",
    )
    assert item.parent_kind == "event"

    with pytest.raises(ValidationError):
        ScheduleItem(
            source_kind="automatic_break",
            source_id=UUID("00000000-0000-0000-0000-000000000001"),
            event_type="BREAK",
            start=datetime.fromisoformat("2026-10-19T10:00:00+00:00"),
            end=datetime.fromisoformat("2026-10-19T10:05:00+00:00"),
            status="upcoming",
        )
    with pytest.raises(ValidationError):
        ScheduleItem(
            source_kind="event",
            source_id=UUID("00000000-0000-0000-0000-000000000001"),
            event_type="BREAK",
            parent_kind="event",
            parent_start=datetime.fromisoformat("2026-10-19T09:00:00+00:00"),
            start=datetime.fromisoformat("2026-10-19T10:00:00+00:00"),
            end=datetime.fromisoformat("2026-10-19T10:05:00+00:00"),
            status="upcoming",
        )


def test_automatic_and_manual_breaks_have_distinct_read_only_labels() -> None:
    lesson = _item(
        1,
        "2026-10-19T02:00:00+00:00",
        "2026-10-19T03:00:00+00:00",
        status="past",
    )
    automatic_break = _automatic_break(
        1,
        datetime.fromisoformat("2026-10-19T03:00:00+00:00"),
        datetime.fromisoformat("2026-10-19T03:05:00+00:00"),
        datetime.fromisoformat("2026-10-19T02:00:00+00:00"),
    )
    manual_break = _item(
        2,
        "2026-10-19T03:05:00+00:00",
        "2026-10-19T04:05:00+00:00",
        event_type="BREAK",
        subject_label=None,
    )
    assert lesson.source_id == automatic_break.source_id
    assert lesson.source_kind != automatic_break.source_kind
    day = ScheduleDay(
        date=date(2026, 10, 19),
        items=[lesson, automatic_break, manual_break],
    )
    response = _response(
        [day],
        timezone="Asia/Bangkok",
        generated_at="2026-10-18T00:00:00+00:00",
    )

    teacher_text = _visible_text(format_schedule_pages(response, "TEACHER")[0])

    assert f"9:00–10:00  {LESSON} — Student  ✅" in teacher_text
    assert f"10:00–10:05  {AUTOMATIC_BREAK}  ⏳" in teacher_text
    assert f"10:05–11:05  {BREAK}  ⏳" in teacher_text


def test_automatic_break_local_times_disambiguate_dst_fold() -> None:
    day = ScheduleDay(
        date=date(2026, 11, 1),
        items=[
            _automatic_break(
                1,
                datetime.fromisoformat("2026-11-01T05:30:00+00:00"),
                datetime.fromisoformat("2026-11-01T05:45:00+00:00"),
                datetime.fromisoformat("2026-11-01T04:30:00+00:00"),
            ),
            _automatic_break(
                2,
                datetime.fromisoformat("2026-11-01T06:30:00+00:00"),
                datetime.fromisoformat("2026-11-01T06:45:00+00:00"),
                datetime.fromisoformat("2026-11-01T05:30:00+00:00"),
                parent_kind="recurrent_event",
            ),
        ],
    )
    response = _response(
        [day],
        timezone="America/New_York",
        generated_at="2026-11-01T04:00:00+00:00",
    )

    text = _visible_text(format_schedule_pages(response, "TEACHER")[0])

    assert "1:30 (первое вхождение)" in text
    assert "1:30 (второе вхождение)" in text
    assert text.count(AUTOMATIC_BREAK) == 2


def test_automatic_breaks_paginate_without_omitting_rows() -> None:
    items = []
    for index in range(160):
        start = datetime(2026, 10, 19, 8, tzinfo=UTC) + timedelta(minutes=index * 5)
        items.append(
            _automatic_break(
                index + 1,
                start,
                start + timedelta(minutes=3),
                start - timedelta(hours=1),
            )
        )
    days = [ScheduleDay(date=date(2026, 10, 19), items=items)] + [
        ScheduleDay(date=date(2026, 10, day), items=[]) for day in range(20, 26)
    ]
    response = _response(
        days,
        period="week",
        generated_at="2026-10-18T00:00:00+00:00",
    )

    pages = format_schedule_pages(response, "TEACHER")
    visible_pages = [_visible_text(page) for page in pages]
    all_text = "\n".join(visible_pages)

    assert len(pages) > 1
    assert all(_utf16_length(page) <= MAX_MESSAGE_UTF16_UNITS for page in visible_pages)
    assert all(page.endswith(TIMEZONE_UTC) for page in visible_pages)
    assert all_text.count(AUTOMATIC_BREAK) == 160
    assert "[UPCOMING]" not in all_text
    assert "(read-only)" not in all_text
    assert "Page " not in all_text


def test_teacher_names_are_html_escaped_but_student_labels_are_suppressed() -> None:
    day = ScheduleDay(
        date=date(2026, 10, 19),
        items=[
            _item(
                1,
                "2026-10-19T09:00:00+00:00",
                "2026-10-19T10:00:00+00:00",
                subject_label="A <B & C>",
            )
        ],
    )
    response = _response([day])

    teacher_text = format_schedule_pages(response, "TEACHER")[0]
    student_text = format_schedule_pages(response, "STUDENT")[0]

    assert "A &lt;B &amp; C&gt;" in teacher_text
    assert "A <B & C>" not in teacher_text
    assert "A <B & C>" not in student_text
    assert LESSON in _visible_text(student_text)


def test_now_divider_is_only_on_current_date_and_between_status_groups() -> None:
    days = [
        ScheduleDay(
            date=date(2026, 10, 19),
            items=[
                _item(
                    1,
                    "2026-10-19T08:00:00+00:00",
                    "2026-10-19T09:00:00+00:00",
                    status="past",
                ),
                _item(
                    2,
                    "2026-10-19T11:00:00+00:00",
                    "2026-10-19T13:00:00+00:00",
                    status="ongoing",
                ),
                _item(
                    3,
                    "2026-10-19T14:00:00+00:00",
                    "2026-10-19T15:00:00+00:00",
                    status="upcoming",
                ),
                _automatic_break(
                    4,
                    datetime.fromisoformat("2026-10-19T15:00:00+00:00"),
                    datetime.fromisoformat("2026-10-19T15:05:00+00:00"),
                    datetime.fromisoformat("2026-10-19T14:00:00+00:00"),
                ),
            ],
        ),
        ScheduleDay(date=date(2026, 10, 20), items=[]),
        *[ScheduleDay(date=date(2026, 10, day), items=[]) for day in range(21, 26)],
    ]
    response = _response(
        days,
        period="week",
        generated_at="2026-10-19T12:00:00+00:00",
    )

    text = "\n".join(format_schedule_pages(response, "TEACHER"))
    plain = _visible_text(text)

    assert plain.count(NOW) == 1
    assert plain.index("✅") < plain.index(NOW)
    assert plain.index(NOW) < plain.index("▶️")
    assert plain.index("▶️") < plain.index("⏳")
    assert plain.index("⏳") < plain.index(AUTOMATIC_BREAK)


def test_current_empty_day_omits_now_and_timezone_footer() -> None:
    response = _response(
        [ScheduleDay(date=date(2026, 10, 19), items=[])],
        generated_at="2026-10-19T12:00:00+00:00",
    )

    text = _visible_text(format_schedule_pages(response, "STUDENT")[0])

    assert NO_EVENTS in text
    assert "Today's schedule" not in text
    assert "Пн, 19 окт." in text
    assert NOW not in text
    assert TIMEZONE_UTC not in text


def test_repeated_hour_times_include_fold_label_without_zone_offset() -> None:
    response = _response(
        [
            ScheduleDay(
                date=date(2026, 11, 1),
                items=[
                    _item(
                        1,
                        "2026-11-01T05:30:00+00:00",
                        "2026-11-01T05:45:00+00:00",
                        subject_label=None,
                    ),
                    _item(
                        2,
                        "2026-11-01T06:30:00+00:00",
                        "2026-11-01T06:45:00+00:00",
                        subject_label=None,
                    ),
                ],
            )
        ],
        timezone="America/New_York",
        generated_at="2026-11-01T12:00:00+00:00",
    )

    text = _visible_text(format_schedule_pages(response, "STUDENT")[0])

    assert "1:30 (первое вхождение)" in text
    assert "1:30 (второе вхождение)" in text
    assert "UTC-04:00" not in text
    assert "UTC-05:00" not in text
    cached_text = _visible_text(
        format_schedule_pages(response, "STUDENT", source="cached")[0]
    )
    assert "1:30 (первое вхождение)" in cached_text
    assert "1:30 (второе вхождение)" in cached_text
    assert NOW not in cached_text


def test_cross_midnight_item_is_rendered_on_start_date_with_full_interval() -> None:
    response = _response(
        [
            ScheduleDay(
                date=date(2026, 10, 19),
                items=[
                    _item(
                        1,
                        "2026-10-19T16:30:00+00:00",
                        "2026-10-19T18:30:00+00:00",
                        subject_label=None,
                    )
                ],
            ),
            ScheduleDay(date=date(2026, 10, 20), items=[]),
            *[ScheduleDay(date=date(2026, 10, day), items=[]) for day in range(21, 26)],
        ],
        period="week",
        timezone="Asia/Bangkok",
        generated_at="2026-10-18T00:00:00+00:00",
    )

    text = _visible_text("\n".join(format_schedule_pages(response, "STUDENT")))
    cached_text = _visible_text(
        "\n".join(format_schedule_pages(response, "STUDENT", source="cached"))
    )

    assert "Пн, 19 окт. 23:30–Вт, 20 окт. 1:30" in text
    assert text.count("Пн, 19 окт. 23:30–Вт, 20 окт. 1:30") == 1
    assert "Пн, 19 окт. 23:30–Вт, 20 окт. 1:30" in cached_text
    assert NOW not in cached_text


def test_cross_midnight_interval_includes_year_at_year_boundary() -> None:
    response = _response(
        [
            ScheduleDay(
                date=date(2026, 12, 31),
                items=[
                    _item(
                        1,
                        "2026-12-31T23:00:00+00:00",
                        "2027-01-01T01:00:00+00:00",
                        subject_label=None,
                    )
                ],
            )
        ],
        generated_at="2026-12-31T12:00:00+00:00",
    )

    text = _visible_text(format_schedule_pages(response, "STUDENT")[0])

    assert "Чт, 31 дек. 23:00–Пт, 1 янв. (2027) 1:00" in text


def test_oversized_week_paginates_complete_rows_with_safe_labels_and_budget() -> None:
    items = [
        _item(
            index + 1,
            f"2026-10-19T{index // 60:02d}:{index % 60:02d}:00+00:00",
            f"2026-10-19T{index // 60:02d}:{index % 60:02d}:30+00:00",
            subject_label=f"Student {index:03d} 😀 <&>" + "x" * 100,
        )
        for index in range(160)
    ]
    days = [ScheduleDay(date=date(2026, 10, 19), items=items)] + [
        ScheduleDay(date=date(2026, 10, day), items=[]) for day in range(20, 26)
    ]
    response = _response(
        days,
        period="week",
        generated_at="2026-10-18T00:00:00+00:00",
    )

    pages = format_schedule_pages(response, "TEACHER")
    visible_pages = [_visible_text(page) for page in pages]
    cached_pages = format_schedule_pages(response, "TEACHER", source="cached")
    cached_visible_pages = [_visible_text(page) for page in cached_pages]

    assert len(pages) > 1
    assert all(_utf16_length(page) <= MAX_MESSAGE_UTF16_UNITS for page in visible_pages)
    assert len(cached_pages) > 1
    assert all(
        _utf16_length(page) <= MAX_MESSAGE_UTF16_UNITS for page in cached_visible_pages
    )
    assert all(OFFLINE_TITLE in page for page in cached_visible_pages)
    assert (
        sum(
            line.count(f"{LESSON} — Student")
            for page in cached_visible_pages
            for line in page.splitlines()
        )
        == 160
    )
    assert all(NOW not in page for page in cached_visible_pages)
    assert all(page.endswith(TIMEZONE_UTC) for page in visible_pages)
    assert all("Page " not in page for page in visible_pages)
    assert (
        sum(
            line.count(f"{LESSON} — Student")
            for page in visible_pages
            for line in page.splitlines()
        )
        == 160
    )
    assert all("[UPCOMING]" not in page for page in visible_pages)
    assert all("(read-only)" not in page for page in visible_pages)
    assert all(
        f"Student {index:03d}" in "\n".join(visible_pages) for index in range(160)
    )
    rendered_label = (
        next(label for label in visible_pages[0].splitlines() if "Student 000" in label)
        .split(" — ", maxsplit=1)[1]
        .rsplit("  ⏳", maxsplit=1)[0]
    )
    assert len(rendered_label) == MAX_LABEL_CODEPOINTS
    assert "\n".join(visible_pages).count(NO_EVENTS) == 6


def _stale_response() -> ScheduleResponse:
    return _response(
        [
            ScheduleDay(
                date=date(2026, 10, 19),
                items=[
                    _item(1, "2026-10-19T13:00:00+00:00", "2026-10-19T14:00:00+00:00")
                ],
            )
        ],
        generated_at="2026-10-19T12:00:00+00:00",
    )


def test_footer_has_blank_line_and_updated_follows_timezone_only_when_stale() -> None:
    response = _stale_response()
    generated_at = response.generated_at

    fresh = _visible_text(
        _format_schedule_pages(
            response, "STUDENT", now=generated_at + timedelta(hours=1)
        )[0]
    )
    stale = _visible_text(
        _format_schedule_pages(
            response, "STUDENT", now=generated_at + timedelta(hours=1, seconds=1)
        )[0]
    )

    assert fresh.endswith(f"\n\n{TIMEZONE_UTC}")
    assert UPDATED_LINE not in fresh
    assert stale.endswith(f"\n\n{TIMEZONE_UTC}\n{UPDATED_LINE}")
    assert not stale.startswith("\n")
    assert "schedule" not in stale.lower()


def test_empty_day_shows_updated_last_without_timezone_when_stale() -> None:
    response = _response(
        [ScheduleDay(date=date(2026, 10, 19), items=[])],
        generated_at="2026-10-19T12:00:00+00:00",
    )

    text = _visible_text(
        _format_schedule_pages(
            response, "STUDENT", now=response.generated_at + timedelta(hours=3)
        )[0]
    )

    assert text.endswith(f"{NO_EVENTS}\n\n{UPDATED_LINE}")
    assert TIMEZONE_UTC not in text


def test_cached_pages_keep_their_header_and_never_show_updated() -> None:
    response = _stale_response()

    text = _visible_text(
        _format_schedule_pages(
            response,
            "STUDENT",
            source="cached",
            now=response.generated_at + timedelta(days=2),
        )[0]
    )

    assert text.startswith(f"{OFFLINE_TITLE}\n{DAY_TITLE}")
    assert UPDATED_LINE not in text
    assert text.endswith(f"\n{TIMEZONE_UTC}")


@pytest.mark.parametrize("stale", [False, True])
def test_pagination_budget_holds_with_two_line_footer_and_emoji_markers(
    stale: bool,
) -> None:
    items = [
        _item(
            index + 1,
            f"2026-10-19T{index // 60:02d}:{index % 60:02d}:00+00:00",
            f"2026-10-19T{index // 60:02d}:{index % 60:02d}:30+00:00",
            status=("past", "ongoing", "upcoming")[index % 3],
            subject_label="😀" * 40,
        )
        for index in range(200)
    ]
    response = _response(
        [ScheduleDay(date=date(2026, 10, 19), items=items)],
        generated_at="2026-10-19T12:00:00+00:00",
    )
    now = response.generated_at + timedelta(hours=2 if stale else 0)

    pages = _format_schedule_pages(response, "TEACHER", now=now)
    visible = [_visible_text(page) for page in pages]

    assert len(pages) > 1
    assert all(_utf16_length(page) <= MAX_MESSAGE_UTF16_UNITS for page in visible)
    assert all(TIMEZONE_UTC in page for page in visible)
    assert all(page.endswith(UPDATED_LINE) == stale for page in visible)
    assert sum(page.count(f"{LESSON} —") for page in visible) == 200
