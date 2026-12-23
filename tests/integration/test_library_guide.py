"""The library guide and reference (Phase 22.3).

The ``python`` blocks of LIBRARY.md run in order, in one namespace, in a
folder of synthetic hikes (ADR-021): so the guide cannot drift from the
library. LIBRARY_REFERENCE.md must be what scripts/library_reference.py
writes, and every public name needs a docstring of its own.
"""

import importlib.util
import inspect
import re
import shutil
import sys
from pathlib import Path
from types import ModuleType

import pytest

from alpha import library
from tests.fit_writer import Point, fit_file

ROOT = Path(__file__).resolve().parents[2]
GUIDE = ROOT / "LIBRARY.md"
REFERENCE = ROOT / "LIBRARY_REFERENCE.md"
BLOCK = re.compile(r"^``` python\n(.*?)^```$", re.MULTILINE | re.DOTALL)


def _script(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def folder(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """hike.gpx, plan.gpx, watch.fit, and hikes/ with six invented loops,
    each walked both ways, and one more loop walked once (13 activities on 7
    routes): an activity in no group must not break the guide."""
    base = tmp_path_factory.mktemp("guide")
    args = ["--invented", "--count", "6", "--variants", "original,reversed"]
    args += ["--interval-s", "5", "--kh", "1.3", "--kv", "1.3", "--hard-share", "0"]
    args += ["--out", str(base / "hikes"), "--data-dir", str(base)]
    assert _script("synthetic_hikes").main(args) == 0
    once = ["--invented", "--count", "1", "--seed", "99", "--interval-s", "5"]
    once += ["--kh", "1.3", "--kv", "1.3", "--hard-share", "0"]
    once += ["--out", str(base / "once"), "--data-dir", str(base)]
    assert _script("synthetic_hikes").main(once) == 0
    walked_once = next((base / "once").glob("*.gpx"))
    shutil.copy(walked_once, base / "hikes" / "zz_walked_once.gpx")
    hikes = sorted((base / "hikes").glob("*.gpx"))
    shutil.copy(hikes[0], base / "hike.gpx")
    shutil.copy(ROOT / "tests" / "fixtures" / "route_only.gpx", base / "plan.gpx")
    points = [
        Point(47.0 + 4.5e-5 * k, 11.0, 600.0 + k, 1.9e9 + 5 * k) for k in range(40)
    ]
    (base / "watch.fit").write_bytes(fit_file(points))
    return base


def test_the_guide_runs(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    blocks = BLOCK.findall(GUIDE.read_text(encoding="utf-8"))
    assert len(blocks) >= 8
    monkeypatch.chdir(folder)
    namespace: dict[str, object] = {"__name__": "guide"}
    for number, code in enumerate(blocks, start=1):
        try:
            exec(compile(code, f"LIBRARY.md block {number}", "exec"), namespace)
        except Exception as exc:
            pytest.fail(f"LIBRARY.md block {number} failed: {exc!r}\n{code}")
    # The data is enough for what the guide shows: a fit, a method ranking.
    fit = namespace["fit"]
    assert isinstance(fit, library.MultiplierFit)
    assert fit.status.value == "fitted" and fit.n_groups == 7
    groups = namespace["groups"]
    assert isinstance(groups, tuple) and len(groups) == 6  # the loop walked once: none
    comparison = namespace["comparison"]
    assert isinstance(comparison, library.MethodComparison)
    assert comparison.lowest


def test_the_reference_is_current() -> None:
    expected = _script("library_reference").reference_markdown()
    assert REFERENCE.read_bytes().decode("utf-8") == expected, (
        "LIBRARY_REFERENCE.md is stale: run python scripts/library_reference.py"
    )


@pytest.mark.parametrize("name", sorted(library.__all__))
def test_every_public_name_has_a_docstring(name: str) -> None:
    obj = getattr(library, name)
    if not (inspect.isfunction(obj) or isinstance(obj, type)):
        return  # constants are described by the reference itself
    assert _script("library_reference").own_doc(obj), f"{name} has no docstring"


def test_the_reference_lists_every_public_name() -> None:
    text = REFERENCE.read_text(encoding="utf-8")
    for name in library.__all__:
        assert f"### `{name}`" in text, name
