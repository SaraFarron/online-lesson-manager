from html import escape
from typing import Any

from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from aiogram_dialog import Dialog, DialogManager, ShowMode, StartMode, Window
from aiogram_dialog.widgets.input import ManagedTextInput, TextInput
from aiogram_dialog.widgets.kbd import Button, Group, Row, Select, SwitchTo
from aiogram_dialog.widgets.text import Const, Format

from i18n import plural, t, template
from telegram.api import SessionView
from telegram.dialogs.breaks import open_break_management
from telegram.dialogs.broadcast import open_teacher_broadcast
from telegram.dialogs.homework.student import open_student_homework
from telegram.dialogs.homework.teacher_creation import open_homework_creation
from telegram.dialogs.homework.teacher_management import (
    open_teacher_homework_management,
)
from telegram.dialogs.lessons.creation import open_lesson_creation
from telegram.dialogs.lessons.management import open_event_management
from telegram.dialogs.onboarding import begin_student, begin_teacher
from telegram.dialogs.schedule.dialog import open_today, open_week
from telegram.dialogs.student_profiles import open_teacher_student_profiles
from telegram.invitations import create_teacher_invitation
from telegram.shared.feedback import feedback_block
from telegram.shared.inputs import (
    TIMEZONE_PRESETS,
    digest_clock,
    format_working_days,
    parse_timezone,
    timezone_preset_items,
)


class Screens(StatesGroup):
    welcome = State()
    details = State()
    timezone = State()
    home = State()
    offline_schedule = State()
    unavailable = State()


async def screen_data(dialog_manager: DialogManager, **_: Any) -> dict[str, Any]:
    raw_view = dialog_manager.dialog_data.get("view")
    view = SessionView.model_validate(raw_view) if raw_view is not None else None
    home = ""
    warnings = []
    warning = str(dialog_manager.dialog_data.get("warning", ""))
    if warning:
        warnings.append(warning)
    if view is not None:
        account = view.account
        role_label = {
            "TEACHER": t("bot.common.role_teacher"),
            "STUDENT": t("bot.common.role_student"),
        }.get(account.role, account.role)
        lines = [
            f"{role_label}: {account.full_name or t('bot.home.registered_account')}",
            t("bot.home.timezone_line", timezone=account.timezone),
            t(
                "bot.home.digest_line",
                digest=digest_clock(account.notification_lessons_today),
            ),
        ]
        if dialog_manager.dialog_data.get("homework_notice"):
            lines += ["", str(dialog_manager.dialog_data["homework_notice"])]
        if dialog_manager.dialog_data.get("existing_invitation"):
            lines += ["", t("bot.home.already_registered")]
        if view.teacher is not None:
            profile = view.teacher
            lines += [
                t("bot.home.teacher_code", code=profile.code),
                t(
                    "bot.home.work_hours",
                    start=profile.work_start,
                    end=profile.work_end,
                ),
                t(
                    "bot.home.workdays",
                    days=format_working_days(profile.working_days),
                ),
                t(
                    "bot.home.lesson_break_minutes",
                    lesson=profile.lesson_length,
                    break_minutes=profile.between_lessons_break,
                ),
                t(
                    "bot.home.limits",
                    consecutive=profile.max_consecutive_lessons,
                    daily=profile.max_lessons_per_day,
                ),
            ]
        elif account.role == "TEACHER":
            warnings.append(t("bot.home.teacher_profile_unavailable"))
        if view.student is not None:
            lesson = (
                t("bot.common.off")
                if view.student.notification_lesson is None
                else plural("shared.duration.minutes", view.student.notification_lesson)
            )
            homework = (
                t("bot.common.off")
                if view.student.notification_homework is None
                else plural("bot.common.days", view.student.notification_homework)
            )
            lines += [
                t("bot.home.lesson_reminder_line", value=lesson),
                t("bot.home.homework_reminder_line", value=homework),
            ]
        elif account.role == "STUDENT":
            warnings.append(t("bot.home.student_profile_unavailable"))
        invitation = dialog_manager.dialog_data.get("invitation", "")
        if invitation:
            lines += ["", t("bot.home.student_invitation", invitation=invitation)]
        home = "\n".join(lines)
    return {
        "timezone": escape(
            dialog_manager.dialog_data.get("timezone", t("bot.common.not_confirmed"))
        ),
        "timezone_presets": timezone_preset_items(),
        "feedback": feedback_block(
            error=str(dialog_manager.dialog_data.get("error", "")),
            warning="\n".join(warnings),
        ),
        "home": escape(home),
        "proof": "backend_client" not in dialog_manager.middleware_data,
        "can_view_schedule": view is not None
        and view.account.role in {"TEACHER", "STUDENT"},
        "can_book_lessons": view is not None
        and view.account.role in {"TEACHER", "STUDENT"},
        "can_manage_events": view is not None
        and view.account.role in {"TEACHER", "STUDENT"},
        "can_manage_breaks": view is not None and view.account.role == "TEACHER",
        "can_manage_homework": view is not None and view.account.role == "TEACHER",
        "can_view_student_profiles": view is not None
        and view.account.role == "TEACHER",
        "can_broadcast": view is not None and view.account.role == "TEACHER",
        "can_view_homework": view is not None and view.account.role == "STUDENT",
    }


async def timezone_input(
    _message: Message,
    _widget: ManagedTextInput[str],
    manager: DialogManager,
    value: str,
) -> None:
    manager.dialog_data.update(timezone=value, error="")
    await manager.switch_to(Screens.details, show_mode=ShowMode.EDIT)


async def choose_timezone_preset(
    _callback: CallbackQuery,
    _widget: Select[str],
    manager: DialogManager,
    item: str,
) -> None:
    manager.dialog_data.update(timezone=TIMEZONE_PRESETS[int(item)][1], error="")
    await manager.switch_to(Screens.details, show_mode=ShowMode.EDIT)


async def input_error(
    _message: Message,
    _widget: ManagedTextInput[str],
    manager: DialogManager,
    error: ValueError,
) -> None:
    manager.dialog_data["error"] = str(error)
    manager.show_mode = ShowMode.EDIT


async def confirm_utc(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data.update(timezone="UTC", error="")
    await manager.switch_to(Screens.details, show_mode=ShowMode.EDIT)


async def open_home(manager: DialogManager, view: SessionView) -> None:
    """Replace the whole stack with the home screen for an already loaded view."""
    await manager.start(
        Screens.welcome, mode=StartMode.RESET_STACK, show_mode=ShowMode.NO_UPDATE
    )
    manager.dialog_data["view"] = view.model_dump(mode="json")
    if view.teacher is not None:
        manager.dialog_data["invitation"] = await create_teacher_invitation(
            manager.middleware_data["bot"], view.teacher.code
        )
    await manager.switch_to(Screens.home, show_mode=ShowMode.EDIT)
    await manager.show(show_mode=ShowMode.EDIT)


async def wizard_result(_start_data: Any, result: Any, manager: DialogManager) -> None:
    manager.dialog_data.pop("homework_notice", None)
    if result is not None:
        manager.dialog_data.update(result)
        await manager.switch_to(Screens.home, show_mode=ShowMode.EDIT)


def build_dialog() -> Dialog:
    return Dialog(
        Window(
            Const(t("bot.home.welcome")),
            Button(
                Const(t("bot.home.register_teacher_button")),
                id="teacher",
                on_click=begin_teacher,
            ),
            Button(
                Const(t("bot.home.register_student_button")),
                id="student",
                on_click=begin_student,
            ),
            SwitchTo(
                Const(t("bot.home.continue_button")),
                id="continue",
                state=Screens.details,
                when="proof",
            ),
            state=Screens.welcome,
        ),
        Window(
            Format(template("bot.home.details", "timezone")),
            SwitchTo(
                Const(t("bot.home.timezone_button")),
                id="timezone",
                state=Screens.timezone,
            ),
            SwitchTo(Const(t("bot.common.back")), id="back", state=Screens.welcome),
            state=Screens.details,
        ),
        Window(
            Format(template("bot.home.timezone_window", "feedback")),
            TextInput(
                "timezone_input",
                type_factory=parse_timezone,
                on_success=timezone_input,
                on_error=input_error,
            ),
            Group(
                Select(
                    Format("{item[0]}"),
                    id="timezone_preset",
                    item_id_getter=lambda item: item[1],
                    items="timezone_presets",
                    on_click=choose_timezone_preset,
                ),
                width=2,
            ),
            Button(Const(t("bot.home.use_utc_button")), id="utc", on_click=confirm_utc),
            SwitchTo(Const(t("bot.common.back")), id="back", state=Screens.details),
            state=Screens.timezone,
        ),
        Window(
            Format("{feedback}{home}"),
            Button(
                Const(t("bot.home.add_lesson_button")),
                id="add_lesson",
                on_click=open_lesson_creation,
                when="can_book_lessons",
            ),
            Button(
                Const(t("bot.home.manage_events_button")),
                id="manage_events",
                on_click=open_event_management,
                when="can_manage_events",
            ),
            Button(
                Const(t("bot.home.teacher_homework_button")),
                id="homework",
                on_click=open_homework_creation,
                when="can_manage_homework",
            ),
            Button(
                Const(t("bot.home.manage_homework_button")),
                id="manage_homework",
                on_click=open_teacher_homework_management,
                when="can_manage_homework",
            ),
            Button(
                Const(t("bot.home.students_button")),
                id="student_profiles",
                on_click=open_teacher_student_profiles,
                when="can_view_student_profiles",
            ),
            Button(
                Const(t("bot.home.broadcast_button")),
                id="broadcast",
                on_click=open_teacher_broadcast,
                when="can_broadcast",
            ),
            Button(
                Const(t("bot.home.student_homework_button")),
                id="student_homework",
                on_click=open_student_homework,
                when="can_view_homework",
            ),
            Button(
                Const(t("bot.home.breaks_button")),
                id="manage_breaks",
                on_click=open_break_management,
                when="can_manage_breaks",
            ),
            Row(
                Button(
                    Const(t("bot.home.today_button")),
                    id="schedule_today",
                    on_click=open_today,
                    when="can_view_schedule",
                ),
                Button(
                    Const(t("bot.home.week_button")),
                    id="schedule_week",
                    on_click=open_week,
                    when="can_view_schedule",
                ),
            ),
            state=Screens.home,
        ),
        Window(
            Format(template("bot.home.offline_window", "feedback")),
            Row(
                Button(
                    Const(t("bot.home.today_button")),
                    id="offline_today",
                    on_click=open_today,
                ),
                Button(
                    Const(t("bot.home.week_button")),
                    id="offline_week",
                    on_click=open_week,
                ),
            ),
            state=Screens.offline_schedule,
        ),
        Window(
            Format(template("bot.home.unavailable_window", "feedback")),
            state=Screens.unavailable,
        ),
        getter=screen_data,
        on_process_result=wizard_result,
    )
