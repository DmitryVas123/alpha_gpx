"""Command-line entry point. Parses arguments, calls use cases, renders output.

One module per topic (Phase 20.3); every public name is re-exported here,
so callers import from ``alpha.cli.app``.
"""

from alpha.cli.app.common import (
    DATA_DIR_ENV,
    DEFAULT_DATA_DIR,
    EXIT_BAD_PARAMS,
    EXIT_INVALID,
    EXIT_NOT_FOUND,
    EXIT_OK,
    EXIT_READ_ERROR,
    EXIT_UNAVAILABLE,
    PARAM_OPTIONS,
    PROFILE_ENV,
)
from alpha.cli.app.entry import main

__all__ = [
    "DATA_DIR_ENV",
    "DEFAULT_DATA_DIR",
    "EXIT_BAD_PARAMS",
    "EXIT_INVALID",
    "EXIT_NOT_FOUND",
    "EXIT_OK",
    "EXIT_READ_ERROR",
    "EXIT_UNAVAILABLE",
    "PARAM_OPTIONS",
    "PROFILE_ENV",
    "main",
]
