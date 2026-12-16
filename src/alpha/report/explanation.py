"""Explanations as reports."""

from collections.abc import Sequence
from typing import Any

from alpha.domain.text import text_tree
from alpha.explain import Explanation
from alpha.report.common import REPORT_FORMAT_VERSION


def explanation_report(e: Explanation, notes: Sequence[str] = ()) -> dict[str, Any]:
    """A plain-language explanation and the facts it may use (ADR-020)."""
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "topic": e.topic,
        "source": e.source,
        "model": e.model,
        "statements": [
            {
                "text": s.text,
                "facts": list(s.facts),
                "caveat": s.caveat,
                "template": _statement_template(s.text),
            }
            for s in e.statements
        ],
        "boundary": e.boundary,
        "fallback_reasons": list(e.fallback_reasons),
        "notes": list(notes),
        "facts": [
            {
                "key": f.key,
                "label": f.label,
                "display": f.display(),
                "provenance": f.provenance,
            }
            for f in (e.facts or ())
        ],
    }


def _statement_template(text: str) -> Any:
    """How a template statement was made (Phase 18.2, ADR-043): the page
    builds the same sentence in its language from it. None for a model's text
    or a text taken from a report."""
    tree = text_tree(text)
    return None if isinstance(tree, str) else tree
