"""Entry point of the ``alpha`` command: checks the ``[app]`` extra (ADR-051).

``pip install alpha-gpx`` installs the library only (``alpha.library``); the
command line, the page, storage, terrain models, the basemap, and OSM paths
need ``pip install "alpha-gpx[app]"``. This module imports only the standard
library, so that a core install gets a message instead of a traceback.
"""

import sys
from collections.abc import Sequence
from importlib.util import find_spec

# Import names of the packages in the [app] extra (pyproject.toml).
APP_MODULES = ("sqlalchemy", "fastapi", "uvicorn", "rasterio", "pmtiles", "osmium")

# Same value as alpha.cli.EXIT_UNAVAILABLE (pinned by a test); alpha.cli
# cannot be imported here without the extra.
EXIT_UNAVAILABLE = 6


def missing_app_modules() -> list[str]:
    """Return the import names from APP_MODULES that are not installed."""
    return [name for name in APP_MODULES if find_spec(name) is None]


def main(argv: Sequence[str] | None = None) -> int:
    missing = missing_app_modules()
    if missing:
        print(
            "error: the alpha command needs the [app] extra, which is not "
            f"installed (missing: {', '.join(missing)}).\n"
            '  Install it with: pip install "alpha-gpx[app]"\n'
            "  The library works without it: from alpha import library",
            file=sys.stderr,
        )
        return EXIT_UNAVAILABLE
    from alpha.cli import main as cli_main

    return cli_main(argv)
