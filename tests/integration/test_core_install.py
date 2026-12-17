"""The core install and the [app] extra (ADR-051).

``pip install alpha-gpx`` installs NumPy, pyproj, and gpxpy: enough for
``alpha.library``. Everything else is the ``[app]`` extra. These tests run
fresh interpreters, some with the extra's packages blocked
(``sys.modules[name] = None`` makes both ``import`` and ``find_spec`` fail),
so a core install is checked without building a second environment.
"""

import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

import alpha.cli
from alpha import launcher

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "tests" / "fixtures" / "activity_two_segments.gpx"

# Packages that only the [app] extra brings, with what they pull in.
APP_ONLY = (*launcher.APP_MODULES, "starlette", "pydantic", "httpx", "httpx2")

BLOCK_APP = (
    f"import sys\nfor name in {launcher.APP_MODULES!r}:\n    sys.modules[name] = None\n"
)

# The example a core install runs: read, analyse, estimate a duration.
EXAMPLE = f"""
import json, sys
from pathlib import Path
from alpha import library as alpha

data = Path({str(FIXTURE)!r}).read_bytes()
document = alpha.read_file(data, "walk.gpx")
analysis = alpha.analyse(document.tracks[0].track)
result = alpha.run_scenarios(analysis, alpha.din_assumptions())
roots = sorted({{n.split(".")[0] for n, m in sys.modules.items() if m is not None}})
print(json.dumps({{
    "distance_m": analysis.summary.distance_m,
    "method": result.method,
    "durations_s": [s.estimated_duration_s for s in result.scenarios],
    "modules": roots,
}}))
"""


def _run(code: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=ROOT,
        check=False,
        timeout=120,
    )


@pytest.mark.parametrize("blocked", [False, True], ids=["full", "core-only"])
def test_the_library_example_runs_without_the_app_extra(blocked: bool) -> None:
    done = _run((BLOCK_APP if blocked else "") + EXAMPLE)
    assert done.returncode == 0, done.stderr
    out = json.loads(done.stdout)
    assert out["distance_m"] > 0
    assert out["method"] == "din33466"
    assert len(out["durations_s"]) == 3
    imported = set(out["modules"]) & set(APP_ONLY)
    assert not imported, f"alpha.library imported {sorted(imported)}"


def test_the_command_without_the_extra_says_what_to_install() -> None:
    run_help = "from alpha.launcher import main\nraise SystemExit(main(['--help']))"
    done = _run(BLOCK_APP + run_help)
    assert done.returncode == alpha.cli.EXIT_UNAVAILABLE
    assert done.stdout == ""
    assert 'pip install "alpha-gpx[app]"' in done.stderr
    assert "missing: sqlalchemy, fastapi, uvicorn, rasterio, pmtiles, osmium" in (
        done.stderr
    )
    assert "Traceback" not in done.stderr


def test_python_dash_m_alpha_goes_through_the_check() -> None:
    run_module = "import runpy\nrunpy.run_module('alpha', run_name='__main__')"
    done = _run(BLOCK_APP + run_module)
    assert done.returncode == alpha.cli.EXIT_UNAVAILABLE
    assert "alpha-gpx[app]" in done.stderr


def test_the_command_with_the_extra_runs_the_cli(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[object] = []

    def fake_main(argv: object = None) -> int:
        calls.append(argv)
        return 0

    monkeypatch.setattr(alpha.cli, "main", fake_main)
    assert launcher.missing_app_modules() == []
    assert launcher.main(["profile", "list"]) == 0
    assert calls == [["profile", "list"]]


def test_the_readme_links_work_on_pypi() -> None:
    """PyPI shows the README as the package page and cannot follow links
    relative to the repository (22.5)."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for target in re.findall(r"\]\(([^)\s]+)\)", readme):
        assert target.startswith(("https://", "http://", "#")), target


def test_the_launcher_matches_the_package_metadata() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    extra = project["project"]["optional-dependencies"]["app"]
    names = [req.split(">")[0].split("<")[0].split("=")[0].strip() for req in extra]
    assert tuple(names) == launcher.APP_MODULES
    core = [req.split(">")[0] for req in project["project"]["dependencies"]]
    assert core == ["gpxpy", "numpy", "pyproj"]
    assert project["project"]["scripts"]["alpha"] == "alpha.launcher:main"
    assert launcher.EXIT_UNAVAILABLE == alpha.cli.EXIT_UNAVAILABLE
