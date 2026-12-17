# ADR-051: A core install and an `[app]` extra

-   Status: Accepted
-   Date: 2026-12-17
-   Phase: 22.2

## Context

`alpha.library` (ADR-045) is the interface for other projects. It needs
NumPy, pyproj, and gpxpy, but `pip install alpha-gpx` also installed
SQLAlchemy, FastAPI, uvicorn, rasterio, pmtiles, and osmium: everything
the command line and the page use. rasterio and osmium bring compiled
GDAL and libosmium builds, the largest part of the install. The sibling
project `alpha_dataset` uses only `alpha.library` and pulled all of it.

A fresh interpreter that imports `alpha.library` and runs an analysis
loads none of the six packages (checked before this step); the split
needed no change in the library.

The owner chose "core + `[app]` extra" (2026-12-17) over one install for
everything.

## Decision

-   **Core install** (`pip install alpha-gpx`): gpxpy, NumPy, pyproj;
    enough for `alpha.library`.
-   **`[app]` extra** (`pip install "alpha-gpx[app]"`): SQLAlchemy,
    FastAPI, uvicorn, rasterio, pmtiles, osmium, for the command line,
    the page, storage, terrain models, the basemap, and OSM paths. All
    of the command line needs the extra; commands are not split by which
    package they need.
-   **`alpha.launcher`** is the entry point of the `alpha` command and of
    `python -m alpha`. It imports only the standard library, looks for
    the six packages with `importlib.util.find_spec` (no import), and
    without them prints which are missing and the install command, and
    exits with `EXIT_UNAVAILABLE` (6) instead of a traceback. Otherwise
    it imports `alpha.cli` and runs it.
-   **Development** installs `.[app,dev]` (CI and README).
-   **Tests** (`tests/integration/test_core_install.py`): a fresh
    interpreter runs the library example (read, analyse, DIN durations)
    with the six packages blocked, and none of them, Starlette, or
    Pydantic is imported; the command with them blocked prints the
    install line; the launcher's list matches the extra in
    `pyproject.toml`. `tests/test_architecture.py` keeps the launcher on
    the standard library.

## Alternatives

-   **One install for everything (as before):** simplest, but every
    library user downloads GDAL and libosmium builds for code they never
    import.
-   **Two distributions** (`alpha-gpx-core` and `alpha-gpx`): a clean
    split, but two version numbers and two releases for one repository.
-   **An extra per feature** (`[api]`, `[dem]`, `[osm]`, ...): smaller
    installs, but most commands open the database and many read terrain
    or path data; a user would meet missing packages command by command.
-   **Checking inside `alpha.cli`:** `import alpha.cli` would have to
    exit or define `main` conditionally; a separate stdlib-only module
    keeps the check out of the command line's import graph.

## Consequences

-   A library user installs four packages (with certifi from pyproj).
    `alpha_dataset` lists rasterio itself, so moving its pin to 0.7.0
    needs no change.
-   Upgrading an existing checkout needs `pip install -e ".[app,dev]"`;
    without it `alpha` says so (README, release notes of 0.7.0).
-   A new package used by the command line or page goes into the
    `[app]` extra and into `APP_MODULES` of `alpha.launcher`; the test
    fails when the two differ.
