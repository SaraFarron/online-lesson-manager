import logging
import re

from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message

logger = logging.getLogger(__name__)

_COMMAND_PATTERN = re.compile(r"^/\w+(?:@\w+)?(?:\s|$)")


def is_private_command(message: Message) -> bool:
    return (
        message.chat.type == "private"
        and message.text is not None
        and _COMMAND_PATTERN.match(message.text) is not None
    )


async def delete_command_message(message: Message) -> bool:
    try:
        await message.delete()
    except TelegramAPIError as exc:
        logger.warning(
            "Could not delete command message (message_id=%s): %s",
            message.message_id,
            exc,
        )
        return False
    return True
