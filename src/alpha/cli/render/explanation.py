"""Plain text for explanations."""

from collections.abc import Sequence
from typing import TextIO

from alpha.explain import Explanation

# --- explanations (Phase 8) ----------------------------------------------------------


def explanation(e: Explanation, notes: Sequence[str], out: TextIO) -> None:
    import textwrap

    for s in e.statements:
        print(textwrap.fill(s.text, width=88), file=out)
        print(file=out)
    if e.source == "model":
        print(
            f"(Worded by the local model {e.model}; every number was checked "
            "against ALPHA's report.)",
            file=out,
        )
    else:
        print("(Explained by ALPHA's templates.)", file=out)
    for reason in e.fallback_reasons:
        print(f"  The model's text was not used: {reason}", file=out)
    for note in notes:
        print(f"  Note: {note}", file=out)
    print(textwrap.fill(e.boundary, width=88), file=out)
