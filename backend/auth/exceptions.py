from fastapi import HTTPException, status

from i18n import t


class InvalidCredentials(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=t("api.auth.invalid_credentials"),
            headers={"WWW-Authenticate": "Bearer"},
        )


class InactiveUser(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=t("api.auth.inactive_user"),
        )


class InsufficientPermissions(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=t("api.auth.insufficient_permissions"),
        )


class EmailAlreadyExists(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail=t("api.auth.email_registered"),
        )


class UserNotFound(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=t("api.auth.user_not_found"),
        )


class TeacherCodeNotFound(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="teacher_code_not_found",
        )


class TeacherCodeAlreadyExists(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail=t("api.auth.teacher_code_in_use"),
        )


class TeacherCodeGenerationFailed(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="teacher_code_generation_failed",
        )


class NotAStudent(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=t("api.auth.not_a_student"),
        )


class StudentAlreadyLinked(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=t("api.auth.student_already_linked"),
        )
