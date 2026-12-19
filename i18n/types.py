from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PluralForms:
    """Russian plural categories: 1 урок, 2 урока, 5 уроков."""

    one: str
    few: str
    many: str


type Message = str | PluralForms
