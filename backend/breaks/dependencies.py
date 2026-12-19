from typing import Annotated

from fastapi import Depends

from backend.breaks.validators import (
    default_break_validator,
    exists_break_validator,
)
from backend.events.validators import (
    EventExistsValidator,
    EventValidator,
)


async def validated_break_data(
    validator: Annotated[EventValidator, Depends(lambda: default_break_validator)],
) -> EventValidator:
    return validator


ValidatedBreak = Annotated[EventValidator, Depends(validated_break_data)]
ValidatedBreakExists = Annotated[
    EventExistsValidator, Depends(lambda: exists_break_validator)
]
