"""ALPHA's own texts for people and how the page recognises them (ADR-043).

Reads every ``msg("template", ...)`` call in ``src/alpha`` from the source,
and mirrors the page's matching (``serverText`` in ``js/notes.js``): a text is
translatable when it is a dictionary key, or when it matches a key with
placeholders, the longest literal text first.
"""

import ast
import re
from dataclasses import dataclass
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "alpha"
PLACEHOLDER = re.compile(r"\{(\w+)\}")


@dataclass(frozen=True)
class Template:
    text: str
    where: str
    params: frozenset[str]
    problem: str | None = None


def _call_name(node: ast.Call) -> str | None:
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return None


def templates() -> list[Template]:
    found: list[Template] = []
    for path in sorted(SRC.rglob("*.py")):
        tree = ast.parse(path.read_text("utf-8"))
        rel = path.relative_to(SRC.parent).as_posix()
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and _call_name(node) == "msg"):
                continue
            where = f"{rel}:{node.lineno}"
            first = node.args[0] if node.args else None
            if not (isinstance(first, ast.Constant) and isinstance(first.value, str)):
                found.append(Template("", where, frozenset(), "not a literal"))
                continue
            text = first.value
            names = {k.arg for k in node.keywords}
            problem = None
            if None in names:
                problem = "**params"
            elif re.search(r"\{[^}]*[^\w}][^}]*\}", text):
                problem = "a placeholder with a format spec"
            elif set(PLACEHOLDER.findall(text)) != names:
                problem = "placeholders and keyword arguments differ"
            found.append(
                Template(text, where, frozenset(n for n in names if n), problem)
            )
    return found


def template_keys() -> set[str]:
    return {t.text for t in templates() if t.problem is None}


def _pattern(key: str) -> re.Pattern[str]:
    parts = PLACEHOLDER.split(key)
    body = "".join(re.escape(p) if i % 2 == 0 else "(.+?)" for i, p in enumerate(parts))
    return re.compile("^" + body + "$", re.S)


def _literal_length(key: str) -> int:
    return len(PLACEHOLDER.sub("", key))


class Matcher:
    """What the page does with a server text (js/notes.js, serverText)."""

    def __init__(self, keys: set[str]) -> None:
        self.keys = keys
        self.patterns = [
            (k, _pattern(k))
            for k in sorted(
                (k for k in keys if PLACEHOLDER.search(k)),
                key=lambda k: (-_literal_length(k), k),
            )
        ]

    def key_of(self, text: str) -> str | None:
        if text in self.keys:
            return text
        for key, pattern in self.patterns:
            if pattern.match(text):
                return key
        return None
