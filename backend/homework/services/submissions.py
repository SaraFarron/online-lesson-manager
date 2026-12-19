import logging
import uuid
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.activity import service as activity_service
from backend.activity.constants import StudentActionType
from backend.auth.constants import Roles
from backend.auth.models import User
from backend.events.mutations.serialization import (
    run_serialized_schedule_mutation,
)
from backend.exceptions import Conflict, Forbidden, NotFound
from backend.homework.models import Homework, HomeworkAttachment, HomeworkSubmission
from backend.homework.schemas import (
    HomeworkCompletionSource,
    HomeworkStatus,
    HomeworkSubmissionCreate,
    HomeworkSubmissionCreated,
)
from backend.homework.services.staged_attachments import load_staged_attachments
from backend.notifications import service as notification_service
from i18n import t

logger = logging.getLogger(__name__)


def _submission_response(
    homework: Homework,
    submission: HomeworkSubmission,
) -> HomeworkSubmissionCreated:
    if (
        homework.status != HomeworkStatus.COMPLETE.value
        or homework.completion_source is None
    ):
        raise Conflict(t("api.homework.submission_state_invalid"))
    return HomeworkSubmissionCreated(
        version=submission.version,
        assignment_status=HomeworkStatus(homework.status),
        completion_source=HomeworkCompletionSource(homework.completion_source),
    )


async def _existing_submission(
    session: AsyncSession,
    homework_id: uuid.UUID,
    payload: HomeworkSubmissionCreate,
) -> HomeworkSubmissionCreated | None:
    try:
        homework = await session.get(Homework, homework_id)
        if (
            homework is None
            or homework.deleted_at is not None
            or homework.cleanup_pending
        ):
            return None

        submission = await session.scalar(
            select(HomeworkSubmission).where(
                HomeworkSubmission.homework_id == homework_id,
                HomeworkSubmission.operation_key == payload.operation_key,
            )
        )
        if submission is None:
            return None
        attachment_ids = set(
            await session.scalars(
                select(HomeworkAttachment.id).where(
                    HomeworkAttachment.submission_id == submission.id,
                )
            )
        )
        if submission.text != payload.text or attachment_ids != set(
            payload.attachment_ids
        ):
            raise Conflict(t("api.homework.operation_key_reused_submission"))
        return _submission_response(homework, submission)
    except SQLAlchemyError as exc:
        logger.exception("Unable to reconcile homework submission operation")
        raise HTTPException(
            status_code=503,
            detail=t("api.homework.submission_reconcile_failed"),
        ) from exc


async def create_submission(
    session: AsyncSession,
    student: User,
    homework_id: uuid.UUID,
    payload: HomeworkSubmissionCreate,
) -> HomeworkSubmissionCreated:
    if student.role != Roles.STUDENT:
        raise Forbidden(t("api.homework.only_students_submit"))
    teacher_id = await session.scalar(
        select(Homework.teacher_id).where(
            Homework.id == homework_id,
            Homework.student_id == student.id,
            Homework.deleted_at.is_(None),
            Homework.cleanup_pending.is_(False),
        )
    )
    if teacher_id is None:
        raise NotFound(t("api.homework.not_found"))
    return await run_serialized_schedule_mutation(
        session,
        teacher_id,
        lambda: _create_submission_in_transaction(
            session, student, homework_id, payload
        ),
        rollback_domain_errors=True,
    )


async def _create_submission_in_transaction(
    session: AsyncSession,
    student: User,
    homework_id: uuid.UUID,
    payload: HomeworkSubmissionCreate,
) -> HomeworkSubmissionCreated:
    if student.role != Roles.STUDENT:
        raise Forbidden(t("api.homework.only_students_submit"))

    active_student = await session.scalar(
        select(User)
        .where(
            User.id == student.id,
            User.role == Roles.STUDENT,
            User.is_active.is_(True),
        )
        .execution_options(populate_existing=True)
        .with_for_update()
    )
    if active_student is None:
        raise Forbidden(t("api.homework.student_inactive"))

    homework = await session.scalar(
        select(Homework)
        .where(
            Homework.id == homework_id,
            Homework.student_id == active_student.id,
            Homework.deleted_at.is_(None),
            Homework.cleanup_pending.is_(False),
        )
        .with_for_update()
    )
    if homework is None:
        raise NotFound(t("api.homework.not_found"))
    if active_student.teacher_id != homework.teacher_id:
        raise NotFound(t("api.homework.not_found"))
    active_teacher = await session.scalar(
        select(User)
        .where(
            User.id == homework.teacher_id,
            User.role == Roles.TEACHER,
            User.is_active.is_(True),
        )
        .options(selectinload(User.teacher_profile))
    )
    if active_teacher is None:
        raise NotFound(t("api.homework.not_found"))

    replay = await _existing_submission(session, homework_id, payload)
    if replay is not None:
        return replay
    if homework.status == HomeworkStatus.COMPLETE.value:
        if homework.completion_source == HomeworkCompletionSource.TEACHER.value:
            raise Conflict(t("api.homework.teacher_completed_no_submission"))
        if homework.completion_source != HomeworkCompletionSource.STUDENT_SUBMISSION:
            raise Conflict(t("api.homework.not_available_for_submission"))

    try:
        attachments = await load_staged_attachments(
            session,
            active_student.id,
            payload.attachment_ids,
            count_error="A submission may contain at most 5 attachments",
            size_error="Submission attachments exceed the 50 MiB limit",
        )
    except NotFound:
        replay = await _existing_submission(session, homework_id, payload)
        if replay is not None:
            return replay
        raise

    current_version = await session.scalar(
        select(func.max(HomeworkSubmission.version)).where(
            HomeworkSubmission.homework_id == homework_id
        )
    )
    submission = HomeworkSubmission(
        id=uuid.uuid4(),
        homework_id=homework_id,
        student_id=active_student.id,
        version=(current_version or 0) + 1,
        text=payload.text,
        operation_key=payload.operation_key,
    )
    submitted_at = datetime.now(UTC)
    completion_source = None
    if homework.status == HomeworkStatus.INCOMPLETE.value:
        completion_source = HomeworkCompletionSource.STUDENT_SUBMISSION.value
    lock_statement = (
        update(Homework)
        .where(
            Homework.id == homework_id,
            Homework.student_id == active_student.id,
            Homework.deleted_at.is_(None),
            Homework.cleanup_pending.is_(False),
        )
        .values(id=Homework.id)
        .execution_options(synchronize_session=False)
    )
    if completion_source is not None:
        lock_statement = lock_statement.values(
            status=HomeworkStatus.COMPLETE.value,
            completion_source=completion_source,
            completed_at=submitted_at,
        )
    try:
        locked = await session.scalar(lock_statement.returning(Homework.id))
        if locked is None:
            raise NotFound(t("api.homework.not_found"))
        if completion_source is not None:
            homework.status = HomeworkStatus.COMPLETE.value
            homework.completion_source = completion_source
            homework.completed_at = submitted_at
        notification_service.add_submission_received_intent(
            session,
            homework,
            submission,
            active_teacher,
        )
        session.add(submission)
        await session.flush()
        for attachment in attachments:
            attachment.homework_id = homework_id
            attachment.submission_id = submission.id
            attachment.staged_until = None
        await activity_service.record_student_action(
            session,
            active_student,
            StudentActionType.HOMEWORK_SUBMISSION_CREATED,
            resource_type="homework_submission",
            resource_id=submission.id,
            occurred_at=submitted_at,
        )
        if completion_source is not None:
            await activity_service.record_student_action(
                session,
                active_student,
                StudentActionType.HOMEWORK_COMPLETED,
                resource_type="homework",
                resource_id=homework.id,
                occurred_at=submitted_at,
            )
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        replay = await _existing_submission(session, homework_id, payload)
        if replay is not None:
            return replay
        raise Conflict(t("api.homework.submission_finalize_failed")) from exc
    except SQLAlchemyError as exc:
        await session.rollback()
        logger.exception("Homework submission finalization outcome is unknown")
        replay = await _existing_submission(session, homework_id, payload)
        if replay is not None:
            return replay
        raise HTTPException(
            status_code=503,
            detail=t("api.homework.submission_outcome_unknown"),
        ) from exc

    return _submission_response(homework, submission)
