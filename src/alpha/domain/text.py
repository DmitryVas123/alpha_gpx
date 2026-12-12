"""Texts ALPHA writes for people, in English, with a template the page can
translate (ADR-043).

``msg(template, **params)`` returns the English text: the template with its
``{name}`` placeholders filled. The template itself is the key of the page's
dictionaries (``js/i18n-de.js``), so the page recognises the text by its
template and shows the translation with the same values. Rules, checked by
``tests/integration/test_server_texts.py``:

-   the template is a string literal (the test reads it from the source);
-   placeholders are plain ``{name}``, without a format spec: the caller
    formats numbers (``f"{x:.1f}"``) and passes the result;
-   every placeholder has exactly one keyword argument;
-   the German dictionary has the template, with the same placeholders.

A value that is itself a text to translate (a kind, an effort) is passed as
it is; the page translates values it has a key for.

The result is a ``Text``: a ``str`` that also keeps its template and values,
and ``listed`` joins texts into one that keeps its items. The explanations
send that structure to the page (``text_tree``), so a sentence made of
phrases and lists is translated part by part (ADR-043, Phase 18.2).
"""

from collections.abc import Iterable, Mapping
from typing import Any


class Text(str):
    """English text that remembers how it was made."""

    template: str | None = None
    params: Mapping[str, object] = {}
    items: tuple[object, ...] | None = None
    separator: str = ""


def msg(template: str, /, **params: object) -> Text:
    """The English text of ``template`` with ``params`` filled in."""
    text = Text(template.format_map(_Strict(params)) if params else template)
    text.template, text.params = template, dict(params)
    return text


def listed(separator: str, items: Iterable[object]) -> Text:
    """``separator.join(items)``, keeping the items (each may be a Text)."""
    parts = tuple(items)
    text = Text(separator.join(str(p) for p in parts))
    text.items, text.separator = parts, separator
    return text


def text_tree(value: object) -> Any:
    """How a text was made, as plain data: a template with its values, a
    list with its separator, or the string itself (a value from a report)."""
    if isinstance(value, Text) and value.template is not None:
        return {
            "template": value.template,
            "params": {k: text_tree(v) for k, v in value.params.items()},
        }
    if isinstance(value, Text) and value.items is not None:
        return {
            "items": [text_tree(v) for v in value.items],
            "separator": value.separator,
        }
    return str(value)


class _Strict(dict[str, object]):
    """Fail loudly on a placeholder without a value."""

    def __init__(self, params: Mapping[str, object]) -> None:
        super().__init__(params)

    def __missing__(self, key: str) -> object:
        raise KeyError(f"text template has no value for {{{key}}}")
