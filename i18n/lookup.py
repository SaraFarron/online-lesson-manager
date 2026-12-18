from collections.abc import Mapping

from i18n import ru
from i18n.types import Message, PluralForms

DEFAULT_LOCALE = "ru"

# Adding a language means adding a catalog here; call sites keep using keys.
CATALOGS: Mapping[str, Mapping[str, Message]] = {DEFAULT_LOCALE: ru.MESSAGES}


def t(key: str, /, **params: object) -> str:
    """Return the Russian text for ``key`` with ``params`` substituted.

    A missing key falls back to the key itself so the screen still renders;
    the catalog completeness test prevents that from shipping.
    """
    message = CATALOGS[DEFAULT_LOCALE].get(key)
    if message is None:
        return key
    if isinstance(message, PluralForms):
        raise TypeError(f"Key {key!r} has plural forms; use plural()")
    return message.format(**params)


def plural(key: str, count: int, /, **params: object) -> str:
    """Return the plural form of ``key`` that matches ``count`` in Russian."""
    message = CATALOGS[DEFAULT_LOCALE].get(key)
    if message is None:
        return key
    if not isinstance(message, PluralForms):
        raise TypeError(f"Key {key!r} has no plural forms")
    return _select_form(message, count).format(count=count, **params)


def template(key: str, /, *names: str) -> str:
    """Return ``key`` with ``{name}`` placeholders left intact for later formatting.

    Used where a runtime formatter (for example aiogram-dialog ``Format``) fills
    the placeholders after the catalog text has been chosen.
    """
    return t(key, **{name: "{" + name + "}" for name in names})


def _select_form(forms: PluralForms, count: int) -> str:
    last_two = abs(count) % 100
    last = abs(count) % 10
    if last == 1 and last_two != 11:
        return forms.one
    if 2 <= last <= 4 and not 12 <= last_two <= 14:
        return forms.few
    return forms.many
