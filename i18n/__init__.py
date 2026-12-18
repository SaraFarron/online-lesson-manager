"""Keyed user-facing message catalog.

Keys are lowercase dotted paths ``<area>.<screen>.<name>`` (for example
``bot.home.title``). Call sites pass literal keys to ``t`` or ``plural``;
``tests/test_i18n_catalog.py`` checks that every such key exists in the catalog.
Machine contracts (error codes, API fields, callback IDs) are never translated.
"""

from i18n.lookup import DEFAULT_LOCALE, plural, t, template

__all__ = ["DEFAULT_LOCALE", "plural", "t", "template"]
