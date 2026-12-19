"""Global exception types.

Domain-specific exceptions live inside their own domain package.
Only cross-cutting concerns belong here.
"""

from fastapi import HTTPException, status

from i18n import t


class NotFound(HTTPException):
    def __init__(self, detail: str = t("api.common.not_found")) -> None:
        super().__init__(status_code=status.HTTP_404_NOT_FOUND, detail=detail)


class Forbidden(HTTPException):
    def __init__(self, detail: str = t("api.common.forbidden")) -> None:
        super().__init__(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


class BadRequest(HTTPException):
    def __init__(self, detail: str = t("api.common.bad_request")) -> None:
        super().__init__(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)


class Conflict(HTTPException):
    def __init__(
        self, detail: str | dict[str, object] = t("api.common.conflict")
    ) -> None:
        super().__init__(status_code=status.HTTP_409_CONFLICT, detail=detail)


class ValidationError(HTTPException):
    def __init__(self, detail: str = t("api.common.validation_error")) -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=detail
        )
