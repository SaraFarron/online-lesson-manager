from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from i18n import t

if TYPE_CHECKING:
    from .models.accounts import StudentRemovalConfirmRequest
    from .models.events import BreakDisplacementPreview
    from .models.notifications import TeacherBroadcastPublishRequest


class BackendUnavailable(RuntimeError):
    def __init__(self) -> None:
        super().__init__(t("api.backend_unavailable"))


class BackendContractError(RuntimeError):
    def __init__(self) -> None:
        super().__init__(t("api.backend_contract_error"))


class BackendOutcomeUnknown(BackendUnavailable):
    def __init__(self) -> None:
        RuntimeError.__init__(self, t("api.outcome_unknown"))


class HomeworkOutcomeUnknown(BackendOutcomeUnknown):
    def __init__(self, *, requires_operation_key: bool = True) -> None:
        if requires_operation_key:
            message = t("api.homework_outcome_unknown_key")
        else:
            message = t("api.homework_outcome_unknown")
        RuntimeError.__init__(
            self,
            message,
        )


class BroadcastOutcomeUnknown(BackendOutcomeUnknown):
    def __init__(
        self,
        operation_key: UUID,
        request: TeacherBroadcastPublishRequest,
    ) -> None:
        self.operation_key = operation_key
        self.request = request
        RuntimeError.__init__(self, t("api.broadcast_outcome_unknown"))


class StudentRemovalOutcomeUnknown(BackendOutcomeUnknown):
    def __init__(self, request: StudentRemovalConfirmRequest) -> None:
        self.request = request
        RuntimeError.__init__(self, t("api.removal_outcome_unknown"))


class HomeworkAttachmentTooLarge(ValueError):
    def __init__(self) -> None:
        super().__init__(t("api.homework_attachment_too_large"))


class BackendError(RuntimeError):
    def __init__(
        self,
        status: int,
        detail: str,
        *,
        code: str | None = None,
        displacement_preview: BreakDisplacementPreview | None = None,
    ) -> None:
        self.status = status
        self.detail = detail
        self.code = code
        self.displacement_preview = displacement_preview
        super().__init__(detail)


class BroadcastPreviewStale(BackendError):
    def __init__(self) -> None:
        super().__init__(
            409,
            t("api.broadcast_preview_stale"),
            code="broadcast_preview_stale",
        )
