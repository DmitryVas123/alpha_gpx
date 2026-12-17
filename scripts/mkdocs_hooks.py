"""MkDocs hook (mkdocs.yml ``hooks:``): a Markdown copy of every page.

After the build, each page's Markdown source (as collected by
``scripts/build_site_docs.py``) is copied to the site under the same path,
``library.md`` beside ``library/``, so ``llms.txt`` can link to plain
Markdown (ADR-052). The relative links between the copies stay valid.
"""

import shutil
from pathlib import Path
from typing import Any


def copy_markdown(docs_dir: Path, site_dir: Path) -> int:
    """Copy every ``.md`` under ``docs_dir`` to the same path under
    ``site_dir``; returns how many."""
    count = 0
    for source in sorted(docs_dir.rglob("*.md")):
        target = site_dir / source.relative_to(docs_dir)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        count += 1
    return count


def on_post_build(config: Any, **kwargs: Any) -> None:
    copy_markdown(Path(config["docs_dir"]), Path(config["site_dir"]))
