import ast
from pathlib import Path
from string import Formatter

import pytest

from i18n import lookup
from i18n.lookup import plural, t
from i18n.types import PluralForms

ROOT = Path(__file__).resolve().parents[1]
CALL_SOURCE_DIRS = ("backend", "telegram")
PARAM_FUNCTIONS = {"t", "plural", "template"}


def _literal_key_calls() -> list[tuple[str, str, str]]:
    calls: list[tuple[str, str, str]] = []
    for directory in CALL_SOURCE_DIRS:
        for path in sorted((ROOT / directory).rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id in {"t", "plural"}
                    and node.args
                    and isinstance(node.args[0], ast.Constant)
                    and isinstance(node.args[0].value, str)
                ):
                    location = f"{path.relative_to(ROOT)}:{node.lineno}"
                    calls.append((node.func.id, node.args[0].value, location))
    return calls


def _supplied_param_calls() -> list[tuple[str, str, frozenset[str], str]]:
    calls: list[tuple[str, str, frozenset[str], str]] = []
    for directory in CALL_SOURCE_DIRS:
        for path in sorted((ROOT / directory).rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if not (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id in PARAM_FUNCTIONS
                    and node.args
                    and isinstance(node.args[0], ast.Constant)
                    and isinstance(node.args[0].value, str)
                ) or any(keyword.arg is None for keyword in node.keywords):
                    continue
                if node.func.id == "template":
                    names = {
                        arg.value
                        for arg in node.args[1:]
                        if isinstance(arg, ast.Constant) and isinstance(arg.value, str)
                    }
                else:
                    names = {keyword.arg for keyword in node.keywords if keyword.arg}
                    if node.func.id == "plural":
                        names.add("count")
                location = f"{path.relative_to(ROOT)}:{node.lineno}"
                calls.append(
                    (node.func.id, node.args[0].value, frozenset(names), location)
                )
    return calls


def _placeholders(text: str) -> set[str]:
    return {
        field.split(".")[0].split("[")[0]
        for _, field, _, _ in Formatter().parse(text)
        if field is not None
    }


def test_formats_parameters_in_russian_message(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(
        lookup.CATALOGS[lookup.DEFAULT_LOCALE], "test.greet", "Привет, {name}!"
    )

    assert t("test.greet", name="Анна") == "Привет, Анна!"


def test_missing_key_falls_back_to_the_key_itself() -> None:
    assert t("test.absent.key") == "test.absent.key"
    assert plural("test.absent.key", 2) == "test.absent.key"


@pytest.mark.parametrize(
    ("count", "expected"),
    [
        (0, "many"),
        (1, "one"),
        (2, "few"),
        (4, "few"),
        (5, "many"),
        (11, "many"),
        (12, "many"),
        (21, "one"),
        (22, "few"),
        (111, "many"),
        (112, "many"),
    ],
)
def test_plural_selects_russian_category(
    monkeypatch: pytest.MonkeyPatch, count: int, expected: str
) -> None:
    forms = PluralForms(one="one {count}", few="few {count}", many="many {count}")
    monkeypatch.setitem(lookup.CATALOGS[lookup.DEFAULT_LOCALE], "test.items", forms)

    assert plural("test.items", count) == f"{expected} {count}"


def test_plain_and_plural_keys_cannot_be_mixed(monkeypatch: pytest.MonkeyPatch) -> None:
    catalog = lookup.CATALOGS[lookup.DEFAULT_LOCALE]
    monkeypatch.setitem(catalog, "test.plain", "Урок")
    monkeypatch.setitem(catalog, "test.items", PluralForms("a", "b", "c"))

    with pytest.raises(TypeError):
        t("test.items")
    with pytest.raises(TypeError):
        plural("test.plain", 1)


def test_every_key_used_in_code_exists_in_ru_catalog() -> None:
    catalog = lookup.CATALOGS[lookup.DEFAULT_LOCALE]
    calls = _literal_key_calls()

    missing = [f"{location}: {key}" for _, key, location in calls if key not in catalog]
    wrong_kind = [
        f"{location}: {key}"
        for function, key, location in calls
        if key in catalog
        and isinstance(catalog[key], PluralForms) != (function == "plural")
    ]

    assert missing == []
    assert wrong_kind == []


def test_catalog_placeholders_are_supplied_at_every_call_site() -> None:
    catalog = lookup.CATALOGS[lookup.DEFAULT_LOCALE]

    problems: list[str] = []
    for function, key, supplied, location in _supplied_param_calls():
        message = catalog.get(key)
        if message is None:
            continue
        forms = (
            [message]
            if isinstance(message, str)
            else [message.one, message.few, message.many]
        )
        for form in forms:
            missing = sorted(_placeholders(form) - supplied)
            if missing:
                problems.append(f"{location}: {function}({key!r}) lacks {missing}")

    assert problems == []


def test_dynamic_date_keys_exist_in_catalog() -> None:
    for month in range(1, 13):
        assert t(f"date.month.{month}") != f"date.month.{month}"
        assert t(f"date.month_short.{month}") != f"date.month_short.{month}"
    for weekday in range(1, 8):
        assert t(f"date.weekday_short.{weekday}") != f"date.weekday_short.{weekday}"
