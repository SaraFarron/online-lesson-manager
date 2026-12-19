from typing import Literal

from i18n import t

ErrorContext = Literal[
    "default", "schedule", "scheduling", "settings", "homework", "broadcast"
]


DEFAULT_ERROR_MESSAGES = {
    400: t("api.default.400"),
    401: t("api.default.401"),
    403: t("api.default.403"),
    404: t("api.default.404"),
    409: t("api.default.409"),
    422: t("api.default.422"),
}


SCHEDULE_ERROR_MESSAGES = {
    400: t("api.schedule.400"),
    401: t("api.schedule.401"),
    403: t("api.schedule.403"),
    404: t("api.schedule.404"),
    409: t("api.schedule.409"),
    422: t("api.schedule.422"),
}


SCHEDULING_ERROR_MESSAGES = {
    400: t("api.scheduling.400"),
    401: t("api.scheduling.401"),
    403: t("api.scheduling.403"),
    404: t("api.scheduling.404"),
    409: t("api.scheduling.409"),
    422: t("api.scheduling.422"),
}


SETTINGS_ERROR_MESSAGES = {
    400: t("api.settings.400"),
    401: t("api.settings.401"),
    403: t("api.settings.403"),
    404: t("api.settings.404"),
    409: t("api.settings.409"),
    422: t("api.settings.422"),
}


HOMEWORK_ERROR_MESSAGES = {
    400: t("api.homework.400"),
    401: t("api.homework.401"),
    403: t("api.homework.403"),
    404: t("api.homework.404"),
    409: t("api.homework.409"),
    413: t("api.homework.413"),
    422: t("api.homework.422"),
}

BROADCAST_ERROR_MESSAGES = {
    400: t("api.broadcast.400"),
    401: t("api.broadcast.401"),
    403: t("api.broadcast.403"),
    404: t("api.broadcast.404"),
    409: t("api.broadcast.409"),
    422: t("api.broadcast.422"),
}


STUDENT_SCHEDULE_CONFLICT_MESSAGE = t("api.student_schedule_conflict")


# Keys are backend ``detail`` strings and must stay English; values are shown to users.
POLICY_ERROR_MESSAGES = {
    "Teacher work hours are not configured": t("api.policy.teacher_hours_missing"),
    "Teacher working days are not configured": t("api.policy.teacher_days_missing"),
    "Lesson starts on a non-working day": t("api.policy.non_working_day"),
    "Lesson starts before the teacher's work hours": t("api.policy.before_work_hours"),
    "Lesson ends after the teacher's work hours": t("api.policy.after_work_hours"),
    "Lesson cannot cross local midnight": t("api.policy.crosses_midnight"),
    "Students must use the teacher's configured lesson duration": t(
        "api.policy.duration_must_match"
    ),
    "Default lesson duration is outside the supported range": t(
        "api.policy.default_duration_range"
    ),
    "Event overlaps an applicable vacation": t("api.policy.vacation_overlap"),
    "Event overlaps an automatic post-lesson break": t(
        "api.policy.automatic_break_overlap"
    ),
    "Automatic post-lesson break overlaps another scheduled event": t(
        "api.policy.automatic_break_conflict"
    ),
    "Event overlaps an existing non-lesson event": t("api.policy.non_lesson_overlap"),
    "Event overlaps an existing event": t("api.policy.event_overlap"),
}


_AUTOMATIC_BREAK_ERROR_MESSAGES = frozenset(
    {
        POLICY_ERROR_MESSAGES["Event overlaps an automatic post-lesson break"],
        POLICY_ERROR_MESSAGES[
            "Automatic post-lesson break overlaps another scheduled event"
        ],
    }
)


def student_safe_error(message: str, *, is_teacher: bool) -> str:
    """Hide the teacher's automatic-break details from student-facing errors."""
    if not is_teacher and message in _AUTOMATIC_BREAK_ERROR_MESSAGES:
        return STUDENT_SCHEDULE_CONFLICT_MESSAGE
    return message
