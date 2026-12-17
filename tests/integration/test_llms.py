"""Facts for language models (Phase 22.4, ADR-052).

The docs build writes llms.txt and llms-full.txt, and the MkDocs hook puts a
Markdown copy of every page on the site. These tests build both into a
temporary folder (no MkDocs needed) and check the format, that every link
reaches a file, and that nothing personal is published (CLAUDE.md §8).
"""

import importlib.util
import json
import re
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
LOCAL = ROOT / "data" / "local"
LINK = re.compile(r"\]\((?P<url>[^)\s]+)\)")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[A-Za-z]{2,}\b")
# Two decimal degrees with five or more decimals: GPS precision.
COORDINATES = re.compile(r"-?\d{1,3}\.\d{5,}\s*[,;/ ]\s*-?\d{1,3}\.\d{5,}")


def _script(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The site as GitHub Pages serves it, without the HTML: the collected
    pages, llms.txt, llms-full.txt, and the hook's Markdown copies."""
    base = tmp_path_factory.mktemp("site")
    docs = _script("build_site_docs")
    assert docs.build(base / "src") == 0
    site = base / "site"
    (site).mkdir()
    for name in ("llms.txt", "llms-full.txt"):
        (site / name).write_bytes((base / "src" / name).read_bytes())
    assert _script("mkdocs_hooks").copy_markdown(base / "src", site) > 50
    return site


def _base() -> str:
    url: str = _script("build_site_docs").site_url()
    return url


def test_llms_txt_follows_the_format(site: Path) -> None:
    text = (site / "llms.txt").read_text(encoding="utf-8")
    lines = text.splitlines()
    assert lines[0] == "# ALPHA"
    assert lines[2].startswith("> ALPHA analyses planned hiking routes")
    sections = [line for line in lines if line.startswith("## ")]
    assert sections == ["## Docs", "## Decisions", "## Optional"]
    assert "never says a route is safe" in text  # CLAUDE.md §1
    for line in lines:
        if line.startswith("- "):
            assert re.fullmatch(r"- \[(?:\\.|[^\]\\])+\]\(\S+\.md\): \S.*", line), line
    adrs = sorted(p.name for p in (ROOT / "docs" / "adr").glob("[0-9]*.md"))
    for name in adrs:
        assert f"/adr/{name})" in text, name


def test_every_link_reaches_a_published_file(site: Path) -> None:
    base = _base()
    for name in ("llms.txt", "llms-full.txt"):
        for match in LINK.finditer((site / name).read_text(encoding="utf-8")):
            url = match.group("url").split("#")[0]
            if not url.startswith(base):
                assert url.startswith(("https://", "http://", "mailto:")) or (
                    match.group("url").startswith("#")
                ), f"{name}: relative link {url}"
                continue
            path = site / url[len(base) :]
            assert path.is_file(), f"{name}: {url} is not on the site"


def test_llms_full_holds_the_readme_library_and_glossary(site: Path) -> None:
    text = (site / "llms-full.txt").read_text(encoding="utf-8")
    assert "# ALPHA as a library" in text
    assert "# Library reference" in text
    assert "## 2. Glossary" in text
    assert "### `run_scenarios`" in text
    assert text.count("\nSource: ") + text.startswith("Source: ") == 4


def _personal_names() -> set[str]:
    """Names of the owner's own files, which must never be published."""
    names: set[str] = set()
    mapping = LOCAL / "references.json"
    if mapping.is_file():
        data = json.loads(mapping.read_text(encoding="utf-8"))
        names |= {Path(str(v)).stem for v in data.values()}
    if LOCAL.is_dir():
        for pattern in ("*.gpx", "*.fit", "*.GPX", "*.FIT"):
            names |= {p.stem for p in LOCAL.glob(pattern)}
    return {n.lower() for n in names if len(n) >= 6}


def test_nothing_personal_is_published(site: Path) -> None:
    personal = _personal_names()
    for path in [site / "llms.txt", site / "llms-full.txt", *site.rglob("*.md")]:
        text = path.read_text(encoding="utf-8")
        assert not EMAIL.findall(text), f"{path.name}: e-mail address"
        assert not COORDINATES.findall(text), f"{path.name}: coordinates"
        lowered = text.lower()
        for name in personal:
            assert name not in lowered, f"{path.name}: a personal file name"


def test_mkdocs_runs_the_hook() -> None:
    config = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    assert re.search(r"^hooks:\n  - scripts/mkdocs_hooks\.py$", config, re.MULTILINE)
