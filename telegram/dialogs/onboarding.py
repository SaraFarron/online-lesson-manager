import re
from dataclasses import dataclass
from html import escape
from typing import Any

from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from aiogram_dialog import Dialog, DialogManager, ShowMode, StartMode, Window
from aiogram_dialog.widgets.input import ManagedTextInput, TextInput
from aiogram_dialog.widgets.kbd import (
    Button,
    Column,
    Group,
    Multiselect,
    Row,
    Select,
)
from aiogram_dialog.widgets.kbd.select import ManagedMultiselect
from aiogram_dialog.widgets.text import Const, Format

from i18n import plural, t, template
from telegram.api import BackendError, BackendUnavailable, Registration
from telegram.invitations import create_teacher_invitation
from telegram.shared.access import backend
from telegram.shared.command_cleanup import delete_command_message
from telegram.shared.feedback import feedback_block
from telegram.shared.inputs import (
    DAY_NAMES,
    TIMEZONE_PRESETS,
    digest_clock,
    parse_clock,
    parse_integer,
    parse_timezone,
    timezone_preset_items,
)


class Wizard(StatesGroup):
    code = State()
    teacher = State()
    input = State()
    days = State()
    reminder_unit = State()
    review = State()


@dataclass(frozen=True)
class Step:
    key: str

    @property
    def title(self) -> str:
        return t(f"bot.onboarding.step.{self.key}.title")

    @property
    def hint(self) -> str:
        return t(f"bot.onboarding.step.{self.key}.hint")


TEACHER_STEPS = (
    Step("timezone"),
    Step("work_start"),
    Step("work_end"),
    Step("working_days"),
    Step("lesson_length"),
    Step("between_lessons_break"),
    Step("max_consecutive_lessons"),
    Step("max_lessons_per_day"),
    Step("notification_lessons_today"),
)
STUDENT_STEPS = (
    TEACHER_STEPS[0],
    TEACHER_STEPS[-1],
    Step("notification_lesson"),
    Step("notification_homework"),
)


def steps(manager: DialogManager) -> tuple[Step, ...]:
    return (
        TEACHER_STEPS
        if manager.dialog_data["draft"]["role"] == "TEACHER"
        else STUDENT_STEPS
    )


def current_step(manager: DialogManager) -> Step:
    return steps(manager)[int(manager.dialog_data["index"])]


def setting_value(key: str, value: Any) -> str:
    if key == "notification_lessons_today":
        return digest_clock(value)
    if key == "working_days":
        return ", ".join(DAY_NAMES[day - 1] for day in value)
    if key == "notification_lesson":
        return (
            t("bot.common.off")
            if value is None
            else plural("shared.duration.minutes", value)
        )
    if key == "notification_homework":
        return (
            t("bot.common.off") if value is None else plural("bot.common.days", value)
        )
    return str(value)


async def wizard_data(dialog_manager: DialogManager, **_: Any) -> dict[str, Any]:
    draft = dialog_manager.dialog_data["draft"]
    step = current_step(dialog_manager)
    not_confirmed = t("bot.common.not_confirmed")
    value = draft.get(step.key, t("bot.common.utc_unconfirmed"))
    summary = "\n".join(
        f"{item.title}: {setting_value(item.key, draft.get(item.key, not_confirmed))}"
        for item in steps(dialog_manager)
    )
    if draft["role"] == "STUDENT":
        summary = (
            t(
                "bot.onboarding.summary_teacher",
                name=draft.get("teacher_name", not_confirmed),
            )
            + f"\n{summary}"
        )
    unit = draft.get("_lesson_unit")
    unit_text = (
        t(f"bot.common.unit_{unit}")
        if unit in {"hours", "minutes"}
        else t("bot.onboarding.unit_not_chosen")
    )
    return {
        "title": step.title,
        "hint": step.hint
        + (
            "\n" + t("bot.onboarding.input_unit", unit=unit_text)
            if step.key == "notification_lesson"
            else ""
        ),
        "value": escape(setting_value(step.key, value)),
        "feedback": feedback_block(
            error=str(dialog_manager.dialog_data.get("error", ""))
        ),
        "summary": escape(summary),
        "can_disable": step.key.startswith("notification_"),
        "is_timezone": step.key == "timezone",
        "timezone_presets": timezone_preset_items(),
        "days": [(name, index + 1) for index, name in enumerate(DAY_NAMES)],
        "edits": [
            (item.title, str(index)) for index, item in enumerate(steps(dialog_manager))
        ],
        "teacher_name": escape(draft.get("teacher_name", not_confirmed)),
    }


async def show_step(manager: DialogManager) -> None:
    manager.dialog_data["error"] = ""
    state = Wizard.days if current_step(manager).key == "working_days" else Wizard.input
    if current_step(manager).key == "notification_lesson":
        state = Wizard.reminder_unit
    if state == Wizard.days:
        widget = manager.find("working_days")
        if not isinstance(widget, ManagedMultiselect):
            raise TypeError("Working-days widget missing")
        for day in range(1, 8):
            await widget.set_checked(
                day, day in manager.dialog_data["draft"]["working_days"]
            )
    await manager.switch_to(state, show_mode=ShowMode.EDIT)


async def advance(manager: DialogManager) -> None:
    if (
        manager.dialog_data.get("editing")
        or manager.dialog_data["index"] == len(steps(manager)) - 1
    ):
        manager.dialog_data["editing"] = False
        await manager.switch_to(Wizard.review, show_mode=ShowMode.EDIT)
    else:
        manager.dialog_data["index"] += 1
        await show_step(manager)


async def begin_teacher(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await manager.start(
        Wizard.input,
        data={"role": "TEACHER"},
        mode=StartMode.NORMAL,
        show_mode=ShowMode.EDIT,
    )


async def init_wizard(_data: Any, manager: DialogManager) -> None:
    manager.dialog_data.update(
        index=0,
        draft={
            "role": "TEACHER",
            "work_start": "09:00",
            "work_end": "18:00",
            "working_days": [1, 2, 3, 4, 5],
            "lesson_length": 60,
            "between_lessons_break": 5,
            "max_consecutive_lessons": 4,
            "max_lessons_per_day": 6,
            "notification_lessons_today": 540,
        },
    )
    if isinstance(_data, dict) and _data.get("role") == "STUDENT":
        manager.dialog_data["draft"] = {
            "role": "STUDENT",
            "notification_lessons_today": 540,
            "notification_lesson": 15,
            "notification_homework": 2,
        }
        code = _data.get("teacher_code")
        if code is not None:
            await resolve_code(manager, code)
        elif _data.get("invalid_invitation"):
            manager.dialog_data["error"] = t("bot.onboarding.invalid_invitation")


async def begin_student(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await manager.start(Wizard.code, data={"role": "STUDENT"}, show_mode=ShowMode.EDIT)


async def resolve_code(manager: DialogManager, value: str) -> None:
    code = value.strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{1,56}", code) is None:
        manager.dialog_data["error"] = t("bot.onboarding.invalid_code")
        await manager.switch_to(Wizard.code, show_mode=ShowMode.EDIT)
        return
    try:
        teacher = await backend(manager).resolve(code)
    except (BackendError, BackendUnavailable) as exc:
        manager.dialog_data["error"] = str(exc)
        await manager.switch_to(Wizard.code, show_mode=ShowMode.EDIT)
        return
    manager.dialog_data["draft"].update(
        teacher_code=code,
        teacher_name=teacher.full_name or t("bot.onboarding.teacher_fallback"),
    )
    manager.dialog_data["error"] = ""
    await manager.switch_to(Wizard.teacher, show_mode=ShowMode.EDIT)


async def code_input(
    message: Message,
    _widget: ManagedTextInput[str],
    manager: DialogManager,
    value: str,
) -> None:
    await resolve_code(manager, value)
    await delete_command_message(message)


async def confirm_teacher(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data["index"] = 0
    await show_step(manager)


async def change_teacher(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await manager.switch_to(Wizard.code, show_mode=ShowMode.EDIT)


async def select_unit(
    _callback: CallbackQuery, button: Button, manager: DialogManager
) -> None:
    manager.dialog_data["draft"]["_lesson_unit"] = button.widget_id
    await manager.switch_to(Wizard.input, show_mode=ShowMode.EDIT)


async def default_reminder(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await advance(manager)


def parse_setting(step: Step, value: str, draft: dict[str, Any]) -> str | int:
    if step.key == "timezone":
        return parse_timezone(value)
    if step.key == "notification_lesson":
        unit = draft.get("_lesson_unit")
        if unit not in {"hours", "minutes"}:
            raise ValueError(t("bot.common.choose_unit"))
        result = parse_integer(value, maximum=10 if unit == "hours" else 600)
        return result * 60 if unit == "hours" else result
    if step.key == "notification_homework":
        return parse_integer(value)
    if step.key in {"work_start", "work_end", "notification_lessons_today"}:
        clock = parse_clock(value)
        if step.key == "work_end" and clock <= draft["work_start"]:
            raise ValueError(t("bot.common.work_end_after_start"))
        if (
            step.key == "work_start"
            and draft.get("_review_edit")
            and clock >= draft["work_end"]
        ):
            raise ValueError(t("bot.common.work_start_before_end"))
        if step.key == "notification_lessons_today":
            hour, minute = map(int, clock.split(":"))
            return hour * 60 + minute
        return clock
    result = parse_integer(
        value, minimum=0 if step.key == "between_lessons_break" else 1
    )
    if step.key == "max_lessons_per_day" and result < draft["max_consecutive_lessons"]:
        raise ValueError(t("bot.onboarding.daily_limit_below_consecutive"))
    if (
        step.key == "max_consecutive_lessons"
        and draft.get("_review_edit")
        and result > draft["max_lessons_per_day"]
    ):
        raise ValueError(t("bot.onboarding.consecutive_exceeds_daily"))
    return result


async def value_input(
    _message: Message,
    _widget: ManagedTextInput[str],
    manager: DialogManager,
    value: str,
) -> None:
    await apply_value(manager, value)


async def apply_value(manager: DialogManager, value: str) -> None:
    manager.show_mode = ShowMode.EDIT
    draft = manager.dialog_data["draft"]
    step = current_step(manager)
    try:
        parsed = parse_setting(step, value, draft)
    except ValueError as exc:
        manager.dialog_data["error"] = str(exc)
        return
    draft[step.key] = parsed
    manager.dialog_data["error"] = ""
    await advance(manager)


async def use_default(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    step = current_step(manager)
    draft = manager.dialog_data["draft"]
    value = draft.get(step.key, "UTC")
    if value is None:
        await advance(manager)
        return
    if step.key == "notification_lessons_today":
        value = digest_clock(value)
    if step.key == "notification_lesson":
        await advance(manager)
        return
    # Defaults are explicitly confirmed, not inferred from user language.
    await apply_value(manager, str(value))


async def choose_timezone_preset(
    _callback: CallbackQuery,
    _widget: Select[str],
    manager: DialogManager,
    item: str,
) -> None:
    await apply_value(manager, TIMEZONE_PRESETS[int(item)][1])


async def disable(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data["draft"][current_step(manager).key] = None
    await advance(manager)


async def choose_days(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    widget = manager.find("working_days")
    if not isinstance(widget, ManagedMultiselect):
        raise TypeError("Working-days widget missing")
    selected = sorted(int(value) for value in widget.get_checked())
    if not selected:
        manager.dialog_data["error"] = t("bot.common.select_working_day")
        return
    manager.dialog_data["draft"]["working_days"] = selected
    await advance(manager)


async def go_back(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data["editing"] = False
    if (
        manager.dialog_data["index"] == 0
        and manager.dialog_data["draft"]["role"] == "STUDENT"
    ):
        await manager.switch_to(Wizard.teacher, show_mode=ShowMode.EDIT)
        return
    manager.dialog_data["index"] = max(0, manager.dialog_data["index"] - 1)
    await show_step(manager)


async def cancel(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await manager.done(show_mode=ShowMode.EDIT)


async def edit_setting(
    _callback: CallbackQuery,
    _widget: Select[str],
    manager: DialogManager,
    item: str,
) -> None:
    manager.dialog_data.update(index=int(item), editing=True)
    manager.dialog_data["draft"]["_review_edit"] = True
    await show_step(manager)


async def submit(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if manager.dialog_data.get("submitted"):
        return
    if callback.message is None:
        raise ValueError("Registration requires a private chat")
    draft = manager.dialog_data["draft"]
    data = Registration(
        telegram_user_id=callback.from_user.id,
        telegram_private_chat_id=callback.message.chat.id,
        telegram_username=callback.from_user.username,
        full_name=callback.from_user.full_name,
        role=draft["role"],
        timezone=draft["timezone"],
        notification_lessons_today=draft["notification_lessons_today"],
        teacher_code=draft.get("teacher_code"),
        profile={
            item.key: draft[item.key]
            for item in steps(manager)
            if item.key not in {"timezone", "notification_lessons_today"}
        },
    )
    try:
        view = await backend(manager).register(data)
    except (BackendError, BackendUnavailable) as exc:
        manager.dialog_data["error"] = str(exc)
        return
    manager.dialog_data["submitted"] = True
    invitation = ""
    if view.teacher is not None:
        invitation = await create_teacher_invitation(
            manager.middleware_data["bot"], view.teacher.code
        )
    await manager.done(
        result={"view": view.model_dump(mode="json"), "invitation": invitation},
        show_mode=ShowMode.EDIT,
    )


def build_wizard() -> Dialog:
    def navigation() -> Row:
        return Row(
            Button(Const(t("bot.common.back")), id="back", on_click=go_back),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=cancel),
        )

    return Dialog(
        Window(
            Format(template("bot.onboarding.code_prompt", "feedback")),
            TextInput("teacher_code", on_success=code_input),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=cancel),
            state=Wizard.code,
        ),
        Window(
            Format(
                template("bot.onboarding.confirm_teacher", "feedback", "teacher_name")
            ),
            Button(
                Const(t("bot.onboarding.confirm_teacher_button")),
                id="confirm_teacher",
                on_click=confirm_teacher,
            ),
            Button(
                Const(t("bot.onboarding.change_code_button")),
                id="change_code",
                on_click=change_teacher,
            ),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=cancel),
            state=Wizard.teacher,
        ),
        Window(
            Format(
                template(
                    "bot.onboarding.input_window", "feedback", "title", "hint", "value"
                )
            ),
            TextInput("value", on_success=value_input),
            Group(
                Select(
                    Format("{item[0]}"),
                    id="timezone_preset",
                    item_id_getter=lambda item: item[1],
                    items="timezone_presets",
                    on_click=choose_timezone_preset,
                ),
                width=2,
                when="is_timezone",
            ),
            Button(
                Const(t("bot.onboarding.use_default_button")),
                id="default",
                on_click=use_default,
            ),
            Button(
                Const(t("bot.common.disable")),
                id="disable",
                on_click=disable,
                when="can_disable",
            ),
            navigation(),
            state=Wizard.input,
        ),
        Window(
            Format(template("bot.onboarding.working_days_window", "feedback")),
            Column(
                Multiselect(
                    Format("✓ {item[0]}"),
                    Format("{item[0]}"),
                    id="working_days",
                    item_id_getter=lambda item: item[1],
                    items="days",
                    type_factory=int,
                ),
            ),
            Button(Const(t("bot.common.next")), id="next", on_click=choose_days),
            navigation(),
            state=Wizard.days,
        ),
        Window(
            Format(
                template("bot.onboarding.reminder_unit_window", "feedback", "value")
            ),
            Row(
                Button(
                    Const(t("bot.common.minutes_button")),
                    id="minutes",
                    on_click=select_unit,
                ),
                Button(
                    Const(t("bot.common.hours_button")),
                    id="hours",
                    on_click=select_unit,
                ),
            ),
            Button(
                Const(t("bot.onboarding.use_default_reminder_button")),
                id="default_reminder",
                on_click=default_reminder,
            ),
            Button(Const(t("bot.common.disable")), id="disable", on_click=disable),
            navigation(),
            state=Wizard.reminder_unit,
        ),
        Window(
            Format(template("bot.onboarding.review_window", "feedback", "summary")),
            Column(
                Select(
                    Format("{item[0]}"),
                    id="edit",
                    item_id_getter=lambda item: item[1],
                    items="edits",
                    on_click=edit_setting,
                ),
            ),
            Button(
                Const(t("bot.onboarding.register_button")),
                id="submit",
                on_click=submit,
            ),
            navigation(),
            state=Wizard.review,
        ),
        getter=wizard_data,
        on_start=init_wizard,
    )
