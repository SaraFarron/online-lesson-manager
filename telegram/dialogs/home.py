from html import escape
from typing import Any

from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from aiogram_dialog import Dialog, DialogManager, ShowMode, StartMode, Window
from aiogram_dialog.widgets.input import ManagedTextInput, TextInput
from aiogram_dialog.widgets.kbd import Button, Group, Row, Select, SwitchTo
from aiogram_dialog.widgets.text import Const, Format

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
        lines = [
            f"{account.role}: {account.full_name or 'Registered account'}",
            f"Timezone: {account.timezone}",
            f"Daily digest (local): {digest_clock(account.notification_lessons_today)}",
        ]
        if dialog_manager.dialog_data.get("homework_notice"):
            lines += ["", str(dialog_manager.dialog_data["homework_notice"])]
        if dialog_manager.dialog_data.get("existing_invitation"):
            lines += [
                "",
                "Already registered. This invitation did not change your role or teacher.",
            ]
        if view.teacher is not None:
            profile = view.teacher
            lines += [
                f"Teacher code: {profile.code}",
                f"Work hours: {profile.work_start}–{profile.work_end}",
                f"Workdays: {format_working_days(profile.working_days)}",
                f"Lesson/break minutes: {profile.lesson_length}/{profile.between_lessons_break}",
                f"Consecutive/daily limits: {profile.max_consecutive_lessons}/{profile.max_lessons_per_day}",
            ]
        elif account.role == "TEACHER":
            warnings.append("Teacher profile unavailable.")
        if view.student is not None:
            lesson = (
                "off"
                if view.student.notification_lesson is None
                else f"{view.student.notification_lesson} minutes"
            )
            homework = (
                "off"
                if view.student.notification_homework is None
                else f"{view.student.notification_homework} days"
            )
            lines += [f"Lesson reminder: {lesson}", f"Homework reminder: {homework}"]
        elif account.role == "STUDENT":
            warnings.append("Student profile unavailable.")
        invitation = dialog_manager.dialog_data.get("invitation", "")
        if invitation:
            lines += ["", f"Student invitation: {invitation}"]
        home = "\n".join(lines)
    return {
        "timezone": escape(dialog_manager.dialog_data.get("timezone", "not confirmed")),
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
            Const(
                "Online Lesson Manager\nRegistration settings are saved in the backend."
            ),
            Button(Const("Register as teacher"), id="teacher", on_click=begin_teacher),
            Button(Const("Register as student"), id="student", on_click=begin_student),
            SwitchTo(
                Const("Continue"), id="continue", state=Screens.details, when="proof"
            ),
            state=Screens.welcome,
        ),
        Window(
            Format("Timezone: {timezone}\nConfirm your timezone before registration."),
            SwitchTo(Const("Timezone"), id="timezone", state=Screens.timezone),
            SwitchTo(Const("Back"), id="back", state=Screens.welcome),
            state=Screens.details,
        ),
        Window(
            Format(
                "{feedback}Choose a timezone below or enter an IANA timezone, "
                "for example Asia/Bangkok."
            ),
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
            Button(Const("Use UTC"), id="utc", on_click=confirm_utc),
            SwitchTo(Const("Back"), id="back", state=Screens.details),
            state=Screens.timezone,
        ),
        Window(
            Format("{feedback}{home}"),
            Button(
                Const("Add lesson"),
                id="add_lesson",
                on_click=open_lesson_creation,
                when="can_book_lessons",
            ),
            Button(
                Const("Manage events"),
                id="manage_events",
                on_click=open_event_management,
                when="can_manage_events",
            ),
            Button(
                Const("Homework"),
                id="homework",
                on_click=open_homework_creation,
                when="can_manage_homework",
            ),
            Button(
                Const("Manage homework"),
                id="manage_homework",
                on_click=open_teacher_homework_management,
                when="can_manage_homework",
            ),
            Button(
                Const("Students"),
                id="student_profiles",
                on_click=open_teacher_student_profiles,
                when="can_view_student_profiles",
            ),
            Button(
                Const("Broadcast"),
                id="broadcast",
                on_click=open_teacher_broadcast,
                when="can_broadcast",
            ),
            Button(
                Const("Homework"),
                id="student_homework",
                on_click=open_student_homework,
                when="can_view_homework",
            ),
            Button(
                Const("Breaks"),
                id="manage_breaks",
                on_click=open_break_management,
                when="can_manage_breaks",
            ),
            Row(
                Button(
                    Const("Today"),
                    id="schedule_today",
                    on_click=open_today,
                    when="can_view_schedule",
                ),
                Button(
                    Const("This week"),
                    id="schedule_week",
                    on_click=open_week,
                    when="can_view_schedule",
                ),
            ),
            state=Screens.home,
        ),
        Window(
            Format(
                "{feedback}Only previously cached schedules are available here. "
                "Send /start when the backend is reachable to restore account actions."
            ),
            Row(
                Button(Const("Today"), id="offline_today", on_click=open_today),
                Button(Const("This week"), id="offline_week", on_click=open_week),
            ),
            state=Screens.offline_schedule,
        ),
        Window(
            Format("{feedback}Send /start to retry. No offline account is created."),
            state=Screens.unavailable,
        ),
        getter=screen_data,
        on_process_result=wizard_result,
    )
