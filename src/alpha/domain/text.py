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
"""

from collections.abc import Mapping


def msg(template: str, /, **params: object) -> str:
    """The English text of ``template`` with ``params`` filled in."""
    return template.format_map(_Strict(params)) if params else template


class _Strict(dict[str, object]):
    """Fail loudly on a placeholder without a value."""

    def __init__(self, params: Mapping[str, object]) -> None:
        super().__init__(params)

    def __missing__(self, key: str) -> object:
        raise KeyError(f"text template has no value for {{{key}}}")
