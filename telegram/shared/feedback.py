from html import escape

from aiogram.types import Message
from aiogram_dialog import DialogManager, ShowMode
from aiogram_dialog.widgets.input import ManagedTextInput

from i18n import t


def feedback_block(*, error: str | None = None, warning: str | None = None) -> str:
    blocks = []
    if error:
        blocks.append(
            f"<b>{t('shared.feedback_error')}</b>\n{escape(error, quote=True)}"
        )
    if warning:
        blocks.append(
            f"<b>{t('shared.feedback_warning')}</b>\n{escape(warning, quote=True)}"
        )
    if not blocks:
        return ""
    return "\n\n".join(blocks) + "\n\n"


async def input_error(
    _message: Message,
    _widget: ManagedTextInput[str],
    manager: DialogManager,
    error: ValueError,
) -> None:
    manager.dialog_data["error"] = str(error)
    manager.show_mode = ShowMode.EDIT
