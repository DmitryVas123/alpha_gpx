"""Exit codes, shared options, and helpers of the command-line commands."""

import argparse
import io
import sys
from collections.abc import Callable
from contextvars import ContextVar
from pathlib import Path
from typing import TextIO

from alpha.application.tracks import (
    DemProfileMissingError,
    InvalidEditError,
    TrackNotFoundError,
    Workspace,
    read_source,
)
from alpha.domain.analysis import AnalysisParams
from alpha.domain.scenarios import (
    parse_start_time,
)
from alpha.gpx.reader import GpxDocument, GpxReadError
from alpha.report.common import error_json

# Exit codes (DATA_MODEL.md §6.3). argparse exits 2 on a usage error.
EXIT_OK = 0
EXIT_READ_ERROR = 2  # a file cannot be read; an import with failed files
EXIT_BAD_PARAMS = 3  # an option value is refused
EXIT_NOT_FOUND = 4  # a track, trip, stretch, profile, or the data folder
EXIT_INVALID = 5  # contradicts the stored data (invalid edit, name taken)
EXIT_UNAVAILABLE = 6  # a terrain model, a download, or the local model


DATA_DIR_ENV = "ALPHA_DATA_DIR"


DEFAULT_DATA_DIR = Path("data") / "local"


PROFILE_ENV = "ALPHA_PROFILE"


# (option, AnalysisParams field, unit) exposed on analysing commands.
PARAM_OPTIONS = (
    ("--profile-bin-m", "profile_bin_m", "m"),
    ("--ascent-threshold-m", "ascent_threshold_m", "m"),
    ("--distance-min-step-m", "distance_min_step_m", "m"),
    ("--moving-min-speed-m-s", "moving_min_speed_m_s", "m/s"),
    ("--moving-window-s", "moving_window_s", "s"),
    ("--climb-min-gradient-percent", "climb_min_gradient_percent", "%"),
)


def _add_analysis_options(
    sub: argparse.ArgumentParser, *, elevation: bool = True, json: bool = True
) -> None:
    """The analysis parameters, and ``--json`` where the command prints a
    report (not where it only writes files)."""
    if json:
        sub.add_argument("--json", action="store_true", help="print a JSON report")
    defaults = AnalysisParams()
    if elevation:
        sub.add_argument(
            "--elevation",
            default=defaults.elevation,
            help="'recorded' (default) or 'dem:<dataset>' after 'alpha enrich', "
            "e.g. dem:COP30",
        )
    for option, attr, unit in PARAM_OPTIONS:
        sub.add_argument(
            option,
            dest=attr,
            type=float,
            default=getattr(defaults, attr),
            # argparse formats help with %: a "%" unit must be doubled.
            help=f"default {getattr(defaults, attr):g} {unit}".replace("%", "%%"),
        )


def _params(args: argparse.Namespace) -> AnalysisParams:
    values = {attr: getattr(args, attr) for _, attr, _ in PARAM_OPTIONS}
    return AnalysisParams(
        **values, elevation=getattr(args, "elevation", AnalysisParams().elevation)
    )


# Where errors go from the command line, and whether as JSON (set by ``main``
# for one command). Unset, an error goes to the caller's own ``out`` (tests).
ERRORS: ContextVar[tuple[TextIO, bool] | None] = ContextVar(
    "alpha_errors", default=None
)


def error(out: TextIO, message: str) -> None:
    """An error for people: on stderr from the command line, so stdout holds
    only the result and ``--json`` output stays one parseable document; with
    ``--json`` as one JSON line (``error_json``)."""
    target = ERRORS.get()
    if target is None:
        print(f"error: {message}", file=out)
        return
    stream, as_json = target
    stream.write(error_json(message) if as_json else f"error: {message}\n")
    stream.flush()


def _utf8_stderr() -> TextIO:
    if isinstance(sys.stderr, io.TextIOWrapper):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    return sys.stderr


def _utf8_stdout() -> TextIO:
    # Windows pipes default to the ANSI code page, which cannot print e.g.
    # Cyrillic track names.
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    return sys.stdout


def _read(path: Path, out: TextIO) -> bytes | None:
    try:
        return path.read_bytes()
    except OSError as exc:
        error(out, f"cannot read {path}: {exc.strerror}")
        return None


def _load(path: Path, out: TextIO) -> tuple[bytes, GpxDocument] | None:
    data = _read(path, out)
    if data is None:
        return None
    try:
        return data, read_source(data, path.name).document
    except GpxReadError as exc:
        error(out, f"{path.name}: {exc.code}: {exc.message}")
        return None


# --- stored-track commands -------------------------------------------------------


def _with_workspace(
    args: argparse.Namespace, out: TextIO, action: Callable[[Workspace], int]
) -> int:
    ws = Workspace(args.data_dir, synthetic=args.profile_info.synthetic)
    try:
        return action(ws)
    except TrackNotFoundError as exc:
        error(out, f"{exc}")
        return EXIT_NOT_FOUND
    except InvalidEditError as exc:
        error(out, f"{exc}")
        return EXIT_INVALID
    except DemProfileMissingError as exc:
        error(out, f"{exc}")
        return EXIT_UNAVAILABLE
    finally:
        ws.close()


def _start_time(text: str) -> float:
    """``--start HH:MM`` -> seconds after midnight (Phase 15.8)."""
    try:
        return parse_start_time(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc
