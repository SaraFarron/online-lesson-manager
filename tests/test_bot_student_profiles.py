from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.activity.constants import StudentActionType
from backend.activity.models import StudentAction
from backend.auth.models import (
    StudentProfile,
    StudentRemovalOperation,
    StudentTeacherRelationship,
    TeacherProfile,
    User,
)
from backend.auth.utils import create_access_token
from i18n import plural, t
from telegram.api import (
    BackendClient,
    StudentActionHistoryItem,
    StudentHomeworkSummary,
    TeacherStudentProfileDetail,
)
from telegram.runtime import build_dispatcher
from tests.bot_support import BotDriver

TEACHER_TELEGRAM_ID = 5_730_000_001
STUDENT_TELEGRAM_ID = TEACHER_TELEGRAM_ID + 1
OUTSIDER_TELEGRAM_ID = TEACHER_TELEGRAM_ID + 10
# Catalog prefix for the homework summary line, used where the value is not checked.
HOMEWORK_PREFIX = (
    t(
        "bot.profiles.homework_line",
        completed=0,
        assigned=0,
        incomplete=0,
        by_student=0,
        by_teacher=0,
    ).split(":")[0]
    + ":"
)
# Stable leading text of the removal preview and result; values vary per fixture.
REMOVAL_HEADING = t(
    "bot.profiles.impact_text",
    one_off=0,
    truncate=0,
    series_delete=0,
    cancellations=0,
    uploads=0,
    notifications=0,
).splitlines()[0]
REMOVAL_RESULT_PREFIX = t("bot.profiles.result_text", removed_at="", one_off=0).split(
    ":"
)[0]
Forward = Callable[[httpx.Request], Awaitable[httpx.Response]]


def _auth(user: User) -> dict[str, str]:
    token = create_access_token(str(user.id))
    return {"Authorization": f"Bearer {token}"}


async def _seed_teacher_and_student(
    session: AsyncSession,
    *,
    teacher_telegram_id: int = TEACHER_TELEGRAM_ID,
    student_telegram_id: int = STUDENT_TELEGRAM_ID,
    student_name: str = "Alice Learner",
    include_action: bool = True,
) -> tuple[User, User, StudentTeacherRelationship]:
    teacher = User(
        id=uuid4(),
        full_name="Profiles Teacher",
        role="TEACHER",
        timezone="UTC",
        telegram_user_id=teacher_telegram_id,
        telegram_private_chat_id=teacher_telegram_id,
        is_active=True,
    )
    student = User(
        id=uuid4(),
        full_name=student_name,
        role="STUDENT",
        timezone="UTC",
        teacher_id=teacher.id,
        telegram_user_id=student_telegram_id,
        telegram_private_chat_id=student_telegram_id,
        is_active=True,
    )
    relationship = StudentTeacherRelationship(
        teacher_id=teacher.id,
        student_id=student.id,
        linked_at=datetime(2026, 1, 2, 3, 4, tzinfo=UTC),
    )
    session.add_all(
        [
            teacher,
            student,
            TeacherProfile(
                teacher_id=teacher.id,
                code=f"t_{teacher_telegram_id % 1_000_000:06d}",
                work_start=None,
                work_end=None,
                working_days=[],
                lesson_length=60,
                between_lessons_break=5,
                max_consecutive_lessons=4,
                max_lessons_per_day=6,
            ),
            StudentProfile(student_id=student.id),
            relationship,
        ]
    )
    await session.flush()
    if include_action:
        session.add(
            StudentAction(
                relationship_id=relationship.id,
                teacher_id=teacher.id,
                student_id=student.id,
                actor_id=student.id,
                action_type=StudentActionType.ACCOUNT_PROFILE_UPDATED,
                occurred_at=datetime(2026, 2, 3, 4, 5, tzinfo=UTC),
            )
        )
    await session.commit()
    return teacher, student, relationship


async def _create_homework(
    client: httpx.AsyncClient, teacher: User, student: User, text: str
) -> UUID:
    response = await client.post(
        "/api/v1/homework/assignments",
        headers={**_auth(teacher), "Idempotency-Key": str(uuid4())},
        json={"student_id": str(student.id), "text": text, "attachment_ids": []},
    )
    assert response.status_code == 201, response.text
    return UUID(response.json()["id"])


async def _make_driver(
    client: httpx.AsyncClient,
    bot_service_key: str,
    telegram_id: int,
    *,
    forward: Forward | None = None,
) -> tuple[BotDriver, httpx.AsyncClient]:
    async def relay(request: httpx.Request) -> httpx.Response:
        if forward is not None:
            return await forward(request)
        return await client.send(request)

    http = httpx.AsyncClient(
        transport=httpx.MockTransport(relay), base_url="http://test"
    )
    driver = BotDriver(
        build_dispatcher(BackendClient(http, bot_service_key)),
        user_id=telegram_id,
    )
    return driver, http


def _button_with_prefix(driver: BotDriver, prefix: str) -> str:
    assert driver.session.last_message is not None
    markup = driver.session.last_message.reply_markup
    assert markup is not None
    labels = [button.text for row in markup.inline_keyboard for button in row]
    match = next((label for label in labels if prefix in label), None)
    assert match is not None, f"No button contains {prefix!r}: {labels!r}"
    return match


def _button_labels(driver: BotDriver) -> list[str]:
    assert driver.session.last_message is not None
    markup = driver.session.last_message.reply_markup
    assert markup is not None
    return [button.text for row in markup.inline_keyboard for button in row]


def _row_sizes(driver: BotDriver) -> list[int]:
    assert driver.session.last_message is not None
    markup = driver.session.last_message.reply_markup
    assert markup is not None
    return [len(row) for row in markup.inline_keyboard]


async def _close(driver: BotDriver, http: httpx.AsyncClient) -> None:
    await driver.close()
    await http.aclose()


@pytest.mark.asyncio
async def test_teacher_profile_removal_and_former_homework_flow(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
) -> None:
    teacher, student, relationship = await _seed_teacher_and_student(db_session)
    await _create_homework(client, teacher, student, "Read the retained chapter")
    reject_first_confirmation = True

    async def forward(request: httpx.Request) -> httpx.Response:
        nonlocal reject_first_confirmation
        if (
            request.method == "POST"
            and request.url.path.endswith("/removal/confirm")
            and reject_first_confirmation
        ):
            reject_first_confirmation = False
            return httpx.Response(
                409,
                json={"detail": "The removal preview is stale."},
                request=request,
            )
        return await client.send(request)

    teacher_driver, teacher_http = await _make_driver(
        client, bot_service_key, TEACHER_TELEGRAM_ID, forward=forward
    )
    forged_student_action: str | None = None
    try:
        await teacher_driver.text("/start")
        assert t("bot.home.students_button") in _button_labels(teacher_driver)
        forged_student_action = teacher_driver.callback_data(
            t("bot.home.students_button")
        )
        initial_message_id = teacher_driver.session.last_message.message_id
        send_count = sum(
            call.__api_method__ == "sendMessage"
            for call in teacher_driver.session.calls
        )

        await teacher_driver.click(t("bot.home.students_button"))
        assert teacher_driver.session.last_message.message_id == initial_message_id
        assert (
            t("shared.page_label", page=1, pages=1)
            not in teacher_driver.session.last_message.text
        )
        assert t("bot.profiles.former_list_title") not in _button_labels(teacher_driver)
        assert "Alice Learner" in _button_labels(teacher_driver)
        assert "• Alice Learner" in teacher_driver.session.last_message.text
        assert (
            t("bot.homework.status_incomplete")
            not in teacher_driver.session.last_message.text
        )
        await teacher_driver.click("Alice Learner")
        detail = teacher_driver.session.last_message.text
        assert t("bot.profiles.username_line", username="No username") in detail
        assert t("bot.profiles.added_line", date="2026-01-02 03:04 UTC") in detail
        assert (
            t(
                "bot.profiles.homework_line",
                completed=0,
                assigned=1,
                incomplete=1,
                by_student=0,
                by_teacher=0,
            )
            in detail
        )
        assert t("bot.profiles.actions_heading") in detail
        assert t("bot.profiles.action.account_profile_updated") in detail

        await teacher_driver.click(t("bot.profiles.view_homework_button"))
        await teacher_driver.click(
            _button_with_prefix(teacher_driver, "Read the retained")
        )
        assert t("bot.homework.mark_complete_button") in _button_labels(teacher_driver)
        assert t("bot.homework.delete_assignment_button") in _button_labels(
            teacher_driver
        )
        await teacher_driver.click(t("bot.homework.back_to_homework"))
        await teacher_driver.click(t("bot.homework.back_to_profile_button"))

        await teacher_driver.click(t("bot.profiles.remove_student_button"))
        assert REMOVAL_HEADING in teacher_driver.session.last_message.text
        await teacher_driver.click(t("bot.profiles.confirm_removal_button"))
        assert (
            t("bot.profiles.impact_changed") in teacher_driver.session.last_message.text
        )
        assert "Alice Learner" in teacher_driver.session.last_message.text

        await teacher_driver.click(_button_with_prefix(teacher_driver, "Alice Learner"))
        await teacher_driver.click(t("bot.profiles.remove_student_button"))
        await teacher_driver.click(t("bot.common.cancel"))
        assert "Alice Learner" in teacher_driver.session.last_message.text
        await teacher_driver.click(t("bot.profiles.remove_student_button"))
        await teacher_driver.click(t("bot.profiles.confirm_removal_button"))
        assert REMOVAL_RESULT_PREFIX in teacher_driver.session.last_message.text

        await db_session.refresh(student)
        await db_session.refresh(relationship)
        assert student.is_active is True
        assert student.teacher_id is None
        assert relationship.removed_at is not None

        assert _button_labels(teacher_driver) == [t("bot.profiles.close_button")]
        assert t("bot.profiles.former_list_title") not in _button_labels(teacher_driver)
        await teacher_driver.click(t("bot.profiles.close_button"))
        await teacher_driver.click(t("bot.home.students_button"))
        assert t("bot.profiles.no_students") in teacher_driver.session.last_message.text
        assert t("bot.profiles.former_list_title") not in _button_labels(teacher_driver)
        assert (
            sum(
                call.__api_method__ == "sendMessage"
                for call in teacher_driver.session.calls
            )
            == send_count
        )
    finally:
        await _close(teacher_driver, teacher_http)

    student_driver, student_http = await _make_driver(
        client, bot_service_key, STUDENT_TELEGRAM_ID
    )
    try:
        await student_driver.text("/start")
        assert t("bot.home.students_button") not in _button_labels(student_driver)
        assert forged_student_action is not None
        await student_driver.click(data=forged_student_action)
        assert t("bot.home.students_button") not in _button_labels(student_driver)
    finally:
        await _close(student_driver, student_http)


@pytest.mark.asyncio
async def test_teacher_student_profile_lists_paginate(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
) -> None:
    teacher, first_student, _relationship = await _seed_teacher_and_student(
        db_session,
        teacher_telegram_id=OUTSIDER_TELEGRAM_ID,
        student_telegram_id=OUTSIDER_TELEGRAM_ID + 1,
        student_name="Learner 00",
    )
    for index in range(1, 21):
        student = User(
            id=uuid4(),
            role="STUDENT",
            timezone="UTC",
            teacher_id=teacher.id,
            full_name=f"Learner {index:02}",
        )
        db_session.add(
            StudentTeacherRelationship(
                teacher_id=teacher.id,
                student_id=student.id,
                linked_at=datetime(2026, 1, 2, tzinfo=UTC),
            )
        )
        db_session.add(student)
    await db_session.commit()

    driver, driver_http = await _make_driver(
        client, bot_service_key, OUTSIDER_TELEGRAM_ID
    )
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.students_button"))
        assert (
            f"{t('shared.page_label', page=1, pages=2)} {plural('bot.profiles.students_count', 21)}"
            in driver.session.last_message.text
        )
        assert _row_sizes(driver)[:20] == [1] * 20
        await driver.click(t("shared.slot_next"))
        assert (
            f"{t('shared.page_label', page=2, pages=2)} {plural('bot.profiles.students_count', 21)}"
            in driver.session.last_message.text
        )
        assert any("Learner 20" in label for label in _button_labels(driver))
        await driver.click(t("shared.slot_previous"))
        assert (
            f"{t('shared.page_label', page=1, pages=2)} {plural('bot.profiles.students_count', 21)}"
            in driver.session.last_message.text
        )
        assert first_student.full_name in driver.session.last_message.text
        await driver.click(first_student.full_name)
        assert HOMEWORK_PREFIX not in driver.session.last_message.text
        assert t("bot.profiles.view_homework_button") not in _button_labels(driver)
    finally:
        await _close(driver, driver_http)


@pytest.mark.asyncio
async def test_ambiguous_student_removal_retries_same_operation(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
) -> None:
    teacher, student, relationship = await _seed_teacher_and_student(
        db_session,
        teacher_telegram_id=OUTSIDER_TELEGRAM_ID,
        student_telegram_id=OUTSIDER_TELEGRAM_ID + 1,
        student_name="Retry Learner",
    )
    lost_first_response = True
    operation_keys: list[str] = []

    async def forward(request: httpx.Request) -> httpx.Response:
        nonlocal lost_first_response
        if request.method == "POST" and request.url.path.endswith("/removal/confirm"):
            operation_keys.append(request.headers["Idempotency-Key"])
            response = await client.send(request)
            if lost_first_response:
                lost_first_response = False
                raise httpx.ReadTimeout("The confirmation response was lost")
            return response
        return await client.send(request)

    driver, driver_http = await _make_driver(
        client, bot_service_key, OUTSIDER_TELEGRAM_ID, forward=forward
    )
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.students_button"))
        await driver.click(_button_with_prefix(driver, "Retry Learner"))
        await driver.click(t("bot.profiles.remove_student_button"))
        await driver.click(t("bot.profiles.confirm_removal_button"))
        assert (
            "результат удаления неизвестен" in driver.session.last_message.text.lower()
        )
        assert t("bot.profiles.retry_same_button") in _button_labels(driver)
        await db_session.refresh(student)
        assert student.teacher_id is None
        await driver.click(t("bot.profiles.retry_same_button"))
        assert REMOVAL_RESULT_PREFIX in driver.session.last_message.text
        assert len(operation_keys) == 2
        assert operation_keys[0] == operation_keys[1]
        operation_count = await db_session.scalar(
            select(func.count())
            .select_from(StudentRemovalOperation)
            .where(StudentRemovalOperation.relationship_id == relationship.id)
        )
        assert operation_count == 1
    finally:
        await _close(driver, driver_http)


@pytest.mark.asyncio
async def test_profile_history_survives_restart_and_scopes_rejoin(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
) -> None:
    teacher, student, old_relationship = await _seed_teacher_and_student(
        db_session, include_action=False
    )
    homework_id = await _create_homework(
        client, teacher, student, "Retained after rejoin"
    )
    updated = await client.patch(
        "/api/v1/auth/me",
        headers=_auth(student),
        json={"full_name": "Updated Learner"},
    )
    assert updated.status_code == 200, updated.text

    driver, driver_http = await _make_driver(
        client, bot_service_key, TEACHER_TELEGRAM_ID
    )
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.students_button"))
        await driver.click(_button_with_prefix(driver, "Updated Learner"))
        detail = driver.session.last_message.text
        assert t("bot.profiles.action.account_profile_updated") in detail
        assert t("bot.profiles.added_line", date="2026-01-02 03:04 UTC") in detail
        await driver.click(t("bot.profiles.remove_student_button"))
        await driver.click(t("bot.common.cancel"))
        assert "Updated Learner" in driver.session.last_message.text
        await driver.click(t("bot.profiles.remove_student_button"))
        await driver.click(t("bot.profiles.confirm_removal_button"))
        assert REMOVAL_RESULT_PREFIX in driver.session.last_message.text
    finally:
        await _close(driver, driver_http)

    new_teacher = User(
        id=uuid4(),
        full_name="Rejoin Teacher",
        role="TEACHER",
        timezone="UTC",
        telegram_user_id=TEACHER_TELEGRAM_ID + 20,
        telegram_private_chat_id=TEACHER_TELEGRAM_ID + 20,
        is_active=True,
    )
    db_session.add(new_teacher)
    await db_session.flush()
    db_session.add(TeacherProfile(teacher_id=new_teacher.id, code="REJOIN08"))
    await db_session.commit()
    rejoined = await client.post(
        "/api/v1/auth/me/teacher",
        headers=_auth(student),
        json={"teacher_code": "REJOIN08"},
    )
    assert rejoined.status_code == 200, rejoined.text
    student_id = student.id
    old_teacher_id = teacher.id
    new_teacher_id = new_teacher.id
    student_headers = _auth(student)
    old_teacher_headers = _auth(teacher)
    new_teacher_headers = _auth(new_teacher)
    await db_session.refresh(student)
    assert student.teacher_id == new_teacher_id

    old_relationship_id = old_relationship.id
    db_session.expire_all()
    relationships = list(
        (
            await db_session.scalars(
                select(StudentTeacherRelationship)
                .where(StudentTeacherRelationship.student_id == student_id)
                .order_by(StudentTeacherRelationship.created_at)
            )
        ).all()
    )
    assert len(relationships) == 2
    old_relationship = next(
        item for item in relationships if item.teacher_id == old_teacher_id
    )
    new_relationship = next(
        item for item in relationships if item.teacher_id == new_teacher_id
    )
    assert old_relationship.id == old_relationship_id
    assert old_relationship.removed_at is not None
    assert new_relationship.removed_at is None
    assert new_relationship.linked_at is not None
    assert new_relationship.linked_at != old_relationship.linked_at

    old_actions = list(
        (
            await db_session.scalars(
                select(StudentAction)
                .where(StudentAction.relationship_id == old_relationship.id)
                .order_by(StudentAction.occurred_at, StudentAction.id)
            )
        ).all()
    )
    new_actions = list(
        (
            await db_session.scalars(
                select(StudentAction)
                .where(StudentAction.relationship_id == new_relationship.id)
                .order_by(StudentAction.occurred_at, StudentAction.id)
            )
        ).all()
    )
    assert [item.action_type for item in old_actions] == [
        StudentActionType.ACCOUNT_PROFILE_UPDATED
    ]
    assert [item.action_type for item in new_actions] == [
        StudentActionType.TEACHER_LINKED
    ]

    former_profile = await client.get(
        f"/api/v1/auth/teacher/former-students/{old_relationship.id}",
        headers=old_teacher_headers,
    )
    current_profile = await client.get(
        f"/api/v1/auth/teacher/students/profiles/{student_id}",
        headers=new_teacher_headers,
    )
    old_homework = await client.get(
        f"/api/v1/homework/assignments/{homework_id}", headers=old_teacher_headers
    )
    student_homework = await client.get(
        f"/api/v1/homework/assignments/{homework_id}", headers=student_headers
    )
    new_teacher_homework = await client.get(
        f"/api/v1/homework/assignments/{homework_id}", headers=new_teacher_headers
    )
    assert former_profile.status_code == 200, former_profile.text
    assert [item["action_type"] for item in former_profile.json()["actions"]] == [
        StudentActionType.ACCOUNT_PROFILE_UPDATED
    ]
    assert current_profile.status_code == 200, current_profile.text
    assert [item["action_type"] for item in current_profile.json()["actions"]] == [
        StudentActionType.TEACHER_LINKED
    ]
    assert old_homework.status_code == student_homework.status_code == 200
    assert new_teacher_homework.status_code == 404

    old_teacher_restart, old_http = await _make_driver(
        client, bot_service_key, TEACHER_TELEGRAM_ID
    )
    new_teacher_restart, new_http = await _make_driver(
        client, bot_service_key, TEACHER_TELEGRAM_ID + 20
    )
    try:
        await old_teacher_restart.text("/start")
        await old_teacher_restart.click(t("bot.home.students_button"))
        assert (
            t("shared.page_label", page=1, pages=1)
            not in old_teacher_restart.session.last_message.text
        )
        assert t("bot.profiles.no_students") in (
            old_teacher_restart.session.last_message.text
        )

        await new_teacher_restart.text("/start")
        await new_teacher_restart.click(t("bot.home.students_button"))
        await new_teacher_restart.click(
            _button_with_prefix(new_teacher_restart, "Updated Learner")
        )
        assert t("bot.profiles.action.account_profile_updated") not in (
            new_teacher_restart.session.last_message.text
        )
        assert (
            t("bot.profiles.added_line", date="")
            in new_teacher_restart.session.last_message.text
        )
    finally:
        await _close(old_teacher_restart, old_http)
        await _close(new_teacher_restart, new_http)


def test_student_list_label_prefers_name_then_username() -> None:
    from backend.auth import constants as auth_constants
    from telegram.shared import student_labels

    assert (
        student_labels.STUDENT_NAME_UNAVAILABLE_LABEL
        == auth_constants.STUDENT_NAME_UNAVAILABLE_LABEL
    )
    assert (
        student_labels.STUDENT_USERNAME_UNAVAILABLE_LABEL
        == auth_constants.STUDENT_USERNAME_UNAVAILABLE_LABEL
    )
    label = student_labels.student_list_label
    assert label("Alice", "alice_t") == "Alice"
    assert label("Name unavailable", "alice_t") == "alice_t"
    assert label("Name unavailable", "No username") == "Name unavailable"


@pytest.mark.parametrize("assigned", [0, 2])
@pytest.mark.parametrize("with_actions", [False, True])
@pytest.mark.parametrize("removed", [False, True])
def test_profile_detail_hides_empty_sections(
    assigned: int, with_actions: bool, removed: bool
) -> None:
    from telegram.dialogs.student_profiles import _profile_detail_text

    moment = datetime(2026, 1, 2, 3, 4, tzinfo=UTC)
    profile = TeacherStudentProfileDetail(
        relationship_id=uuid4(),
        student_id=uuid4(),
        display_name="Alice",
        username_display="No username",
        linked_at=moment,
        removed_at=moment if removed else None,
        homework=StudentHomeworkSummary(
            assigned=assigned,
            completed=0,
            incomplete=assigned,
            completed_by_student=0,
            completed_by_teacher=0,
        ),
        actions=[
            StudentActionHistoryItem(
                id=uuid4(),
                action_type="PROFILE_UPDATED",
                occurred_at=moment,
                resource_type=None,
                resource_id=None,
                resource_occurrence_at=None,
                resource_available=None,
            )
        ]
        if with_actions
        else [],
    )
    text = _profile_detail_text(profile)
    homework_line = t(
        "bot.profiles.homework_line",
        completed=0,
        assigned=assigned,
        incomplete=assigned,
        by_student=0,
        by_teacher=0,
    )

    assert (homework_line in text) is bool(assigned)
    assert (t("bot.profiles.actions_heading") in text) is with_actions
    assert "No recorded actions" not in text
    assert (t("bot.profiles.former_read_only") in text) is removed
    assert "\n\n\n" not in text
    assert not text.endswith("\n")
    if not (assigned or with_actions or removed):
        assert text.splitlines() == [
            "<b>Alice</b>",
            t("bot.profiles.username_line", username="No username"),
            t("bot.profiles.added_line", date="2026-01-02 03:04 UTC"),
        ]
