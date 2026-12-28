"""Collect the documentation into build/site_src/ for MkDocs (GitHub Pages).

The Markdown files in the repository root and docs/adr/ stay the single
source. This script copies them under site page names and rewrites the
links between them, so they work both on GitHub and on the site:

    python scripts/build_site_docs.py && mkdocs build --strict

It fails when an ADR exists that mkdocs.yml does not list, so a new decision
record cannot silently disappear from the site.

For language models (ADR-052) it also writes ``llms.txt`` (the llmstxt.org
format: what ALPHA is, then links to the pages as Markdown) and
``llms-full.txt`` (the README, the library guide and reference, and the
glossary in one file). MkDocs copies both to the site root;
``scripts/mkdocs_hooks.py`` puts a Markdown copy of every page beside it.
"""

import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "site_src"

# Repository file -> site page.
PAGES = {
    "README.md": "index.md",
    "PROJECT_VISION.md": "vision.md",
    "DATA_MODEL.md": "data-model.md",
    "LIBRARY.md": "library.md",
    "LIBRARY_REFERENCE.md": "library-reference.md",
    "ARCHITECTURE.md": "architecture.md",
    "MVP_ROADMAP.md": "roadmap.md",
    "CHANGELOG.md": "changelog.md",
    "Project_Backlog.md": "backlog.md",
    "PHASE_HISTORY.md": "history.md",
    "CLAUDE.md": "ai-assistants.md",
}
REPO_FILES = "https://github.com/DmitryVas123/alpha_gpx/blob/master"

# llms.txt: the pages a reader of the project needs, then those it may skip.
LLMS_DOCS = [
    ("index.md", "Overview", "what ALPHA is, install, every command, the page"),
    ("library.md", "Library guide", "using alpha.library from Python code"),
    ("library-reference.md", "Library reference", "every public name, generated"),
    ("data-model.md", "Data model", "glossary, metric definitions, formulas, reports"),
    ("vision.md", "Vision", "product, principles, scope, what ALPHA is not"),
    ("architecture.md", "Architecture", "packages and their dependency rules"),
    ("changelog.md", "Changelog", "what changed in each release"),
]
LLMS_OPTIONAL = [
    ("roadmap.md", "Roadmap", "current state, the open phase, open items"),
    ("history.md", "Phase history", "the record of every finished phase"),
    ("backlog.md", "Backlog", "ideas not scheduled yet"),
    ("ai-assistants.md", "Rules for AI coding assistants", "CLAUDE.md"),
]
# llms-full.txt: whole pages, then the glossary section of the data model.
LLMS_FULL_PAGES = ["index.md", "library.md", "library-reference.md"]
GLOSSARY_HEADING = "## 2. Glossary"
LINK = re.compile(r"\]\((?P<target>[^)#\s]+)(?P<anchor>#[^)\s]*)?\)")


def _site_target(target: str, page_dir: str) -> str | None:
    """Where a repository link points on the site (None: leave unchanged)."""
    if target.startswith(REPO_FILES + "/"):
        # The README links by full GitHub address, so that the links also
        # work on PyPI (22.5); on the site, a page is the site's page.
        page = _site_target(target.removeprefix(REPO_FILES + "/"), "")
        if page is None or page.startswith(REPO_FILES):
            return None
        return page if page_dir == "" else f"../{page}"
    if target.startswith(("http://", "https://", "mailto:")):
        return None
    name = Path(target).name
    if target in PAGES or (name in PAGES and "/" not in target):
        page = PAGES[name]
        return page if page_dir == "" else f"../{page}"
    if target.endswith("docs/adr/README.md") or (
        page_dir == "adr" and target == "README.md"
    ):
        return "adr/index.md" if page_dir == "" else "index.md"
    if re.fullmatch(r"(?:docs/adr/)?\d{3}-[\w-]+\.md", target):
        return f"adr/{name}" if page_dir == "" else name
    # Any other file of the repository (LICENSE, source files): on GitHub,
    # since the site publishes only the pages.
    source_dir = ROOT / "docs" / "adr" if page_dir == "adr" else ROOT
    path = (source_dir / target).resolve()
    if path.is_file() and ROOT in path.parents:
        return f"{REPO_FILES}/{path.relative_to(ROOT).as_posix()}"
    return None


def _rewrite(text: str, page_dir: str) -> str:
    def replace(m: re.Match[str]) -> str:
        new = _site_target(m.group("target"), page_dir)
        if new is None:
            return m.group(0)
        return f"]({new}{m.group('anchor') or ''})"

    return LINK.sub(replace, text)


def _listed_adrs() -> set[str]:
    config = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    return set(re.findall(r"adr/(\d{3}-[\w-]+\.md)", config))


def site_url() -> str:
    """``site_url`` of mkdocs.yml, ending in a slash."""
    config = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    match = re.search(r"^site_url:\s*(\S+)", config, re.MULTILINE)
    assert match, "mkdocs.yml has no site_url"
    return match.group(1).rstrip("/") + "/"


def _summary(readme: str) -> str:
    """The README's first paragraph (bold), as the llms.txt summary."""
    body = readme.split("\n\n", 2)[1]
    return " ".join(body.replace("**", "").split())


def _absolute(text: str, page: str, base: str) -> str:
    """Relative links of a site page as absolute links to its Markdown
    copies, so they still work in a single text file."""
    page_dir = page.rpartition("/")[0]

    def replace(m: re.Match[str]) -> str:
        target = m.group("target")
        if re.match(r"[a-z]+:", target):
            return m.group(0)
        path = Path(page_dir, target).as_posix() if page_dir else target
        parts: list[str] = []
        for part in path.split("/"):
            if part == "..":
                parts.pop()
            elif part != ".":
                parts.append(part)
        return f"]({base}{'/'.join(parts)}{m.group('anchor') or ''})"

    return LINK.sub(replace, text)


def _adr_notes(out: Path) -> dict[str, str]:
    """The one-line description of each ADR from the index table."""
    notes = {}
    for line in (out / "adr" / "index.md").read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        match = re.match(r"\[\d{3}\]\((\d{3}-[\w-]+\.md)\)", cells[0])
        if match and len(cells) > 1:
            notes[match.group(1)] = cells[1].replace("`", "")
    return notes


def _title(path: Path) -> str:
    first = path.read_text(encoding="utf-8").splitlines()[0]
    return first.removeprefix("# ").strip()


def llms_txt(out: Path, base: str) -> str:
    readme = (out / "index.md").read_text(encoding="utf-8")
    adr_notes = _adr_notes(out)

    def item(page: str, title: str, note: str) -> str:
        # Brackets in a title (ADR-051's "[app]") would end the link text.
        text = title.replace("`", "").replace("[", "\\[").replace("]", "\\]")
        return f"- [{text}]({base}{page}): {note}"

    lines = [
        "# ALPHA",
        "",
        f"> {_summary(readme)}",
        "",
        "ALPHA is not a navigation system, a weather or avalanche service, a "
        "mountain guide, or a safety service; it never says a route is safe or "
        "that someone should go. Values are in SI units with the unit in the "
        "name (distance_m, duration_s); unknown values are None, never zero. "
        "Each link below is the Markdown source of a page of the documentation "
        f"site ({base}).",
        "",
        "Install the library from PyPI: `pip install alpha-gpx`; the command "
        'line and page: `pip install "alpha-gpx[app]"`. '
        "Use it as `from alpha import library as alpha`. The library reads, "
        "analyses, estimates durations, and fits personal speeds; named "
        "stretches, same-line and same-climb comparisons, trips, the map, "
        "weather, terrain models, and plan export exist only in the `alpha` "
        "command and the page, with no library function.",
        "",
        "Facts a script gets wrong most often: `read_file` takes the file's "
        "bytes and name, `alpha.read_file(path.read_bytes(), path.name)`, and "
        "reads GPX and FIT alike; a planned route has no times, so "
        "`time_utc_s` is all NaN and every time value is None; ascent and "
        "descent are None without complete elevation; distances are in "
        "metres and times in seconds. "
        f"The guide, the reference, and the glossary in one file: {base}llms-full.txt",
        "",
        "## Docs",
        "",
        *[item(*entry) for entry in LLMS_DOCS],
        "",
        "## Decisions",
        "",
        item("adr/index.md", "Decision records", "index with one line each"),
        *[
            item(
                f"adr/{path.name}",
                _title(path),
                adr_notes.get(path.name, "decision record"),
            )
            for path in sorted((out / "adr").glob("[0-9]*.md"))
        ],
        "",
        "## Optional",
        "",
        *[item(*entry) for entry in LLMS_OPTIONAL],
    ]
    return "\n".join(lines) + "\n"


def llms_full_txt(out: Path, base: str) -> str:
    parts = []
    for page in LLMS_FULL_PAGES:
        text = (out / page).read_text(encoding="utf-8")
        parts.append(f"Source: {base}{page}\n\n{_absolute(text, page, base)}")
    data_model = (out / "data-model.md").read_text(encoding="utf-8")
    start = data_model.index(GLOSSARY_HEADING)
    end = data_model.index("\n## ", start + 1)
    glossary = data_model[start:end].strip()
    parts.append(
        f"Source: {base}data-model.md\n\n# ALPHA data model (excerpt)\n\n"
        + _absolute(glossary, "data-model.md", base)
    )
    return "\n\n---\n\n".join(p.rstrip() for p in parts) + "\n"


def build(out: Path) -> int:
    if out.exists():
        shutil.rmtree(out)
    (out / "adr").mkdir(parents=True)
    for source, page in PAGES.items():
        text = (ROOT / source).read_text(encoding="utf-8")
        (out / page).write_text(_rewrite(text, ""), encoding="utf-8", newline="\n")
    adrs = sorted((ROOT / "docs" / "adr").glob("*.md"))
    for path in adrs:
        page = "index.md" if path.name == "README.md" else path.name
        text = path.read_text(encoding="utf-8")
        (out / "adr" / page).write_text(
            _rewrite(text, "adr"), encoding="utf-8", newline="\n"
        )
    missing = {p.name for p in adrs if p.name != "README.md"} - _listed_adrs()
    if missing:
        print(f"ADRs missing from mkdocs.yml nav: {', '.join(sorted(missing))}")
        return 1
    base = site_url()
    for name, text in [
        ("llms.txt", llms_txt(out, base)),
        ("llms-full.txt", llms_full_txt(out, base)),
    ]:
        (out / name).write_bytes(text.encode("utf-8"))
    print(f"wrote {len(PAGES) + len(adrs)} pages and llms.txt to {out}")
    return 0


def main() -> int:
    return build(OUT)


if __name__ == "__main__":
    sys.exit(main())
