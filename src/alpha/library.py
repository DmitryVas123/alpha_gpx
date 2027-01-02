"""ALPHA as a library (ADR-045).

The plain functions another project may call, for example a benchmark that
reads many hikes. They need no database, no profile, and no network:

    from alpha import library as alpha

    document = alpha.read_file(data, "hike.gpx")   # GPX or FIT bytes
    analysis = alpha.analyse(document.tracks[0].track)
    sample = alpha.sample_from_summary(
        analysis.summary, track_id=1, group=1, warnings=analysis.warnings
    )
    fit = alpha.fit_speed_multiplier(samples)       # validated by route
    result = alpha.run_scenarios(analysis, alpha.din_assumptions())

LIBRARY.md is the guide; LIBRARY_REFERENCE.md lists every public name.
Only the names in ``__all__`` are the interface; the rest of the package may
change without notice. ``tests/integration/test_library.py`` pins the names
and their parameters; a change to them is noted in the CHANGELOG.
"""

from alpha import __version__
from alpha.domain.analysis import (
    ALGORITHM_VERSION,
    Analysis,
    AnalysisParams,
    TrackSummary,
    analyse,
)
from alpha.domain.climbs import ClimbSection, Direction
from alpha.domain.heights import HeightParams
from alpha.domain.profile import ProfileBin
from alpha.domain.quality import QualityParams, QualityWarning, WarningCode
from alpha.domain.route_groups import RouteGroup, RouteGroupParams, route_groups
from alpha.domain.scenarios import (
    SCENARIO_METHODS,
    DinAssumptions,
    ScenarioInputError,
    ScenarioInputs,
    ScenarioMethod,
    ScenarioResult,
    din_assumptions,
    method_inputs,
    run_scenarios,
)
from alpha.domain.text import msg
from alpha.domain.track import Effort, ElevationSource, Inference, Track, TrackKind
from alpha.fit import reader as fit_reader
from alpha.gpx.reader import (
    GpxDocument,
    GpxReadError,
    ReadErrorCode,
    SourceTrack,
    read_gpx,
)
from alpha.modelling import (
    ActivitySample,
    BaselineParams,
    FitStatus,
    MethodComparison,
    MethodSample,
    MultiplierFit,
    SplitFit,
    compare_methods,
    fit_speed_multiplier,
    fit_split_speeds,
    method_reference_times,
)
from alpha.modelling.baseline import sample_from_summary

__all__ = [
    "ALGORITHM_VERSION",
    "SCENARIO_METHODS",
    "ActivitySample",
    "Analysis",
    "AnalysisParams",
    "BaselineParams",
    "ClimbSection",
    "DinAssumptions",
    "Direction",
    "Effort",
    "ElevationSource",
    "FitStatus",
    "GpxDocument",
    "GpxReadError",
    "HeightParams",
    "Inference",
    "MethodComparison",
    "MethodSample",
    "MultiplierFit",
    "ProfileBin",
    "QualityParams",
    "QualityWarning",
    "ReadErrorCode",
    "RouteGroup",
    "RouteGroupParams",
    "ScenarioInputError",
    "ScenarioInputs",
    "ScenarioMethod",
    "ScenarioResult",
    "SourceTrack",
    "SplitFit",
    "Track",
    "TrackKind",
    "TrackSummary",
    "WarningCode",
    "__version__",
    "analyse",
    "compare_methods",
    "din_assumptions",
    "fit_speed_multiplier",
    "fit_split_speeds",
    "method_inputs",
    "method_reference_times",
    "read_file",
    "route_groups",
    "run_scenarios",
    "sample_from_summary",
]


def read_file(data: bytes, file_name: str = "") -> GpxDocument:
    """GPX or FIT bytes as a document of tracks, told apart by the FIT header.

    The name only makes the error clearer: a ".fit" file without a FIT header
    is not read as GPX. Raises ``GpxReadError`` if the file cannot be read,
    and ``TypeError`` for anything but bytes: pass ``path.read_bytes()`` and
    ``path.name``, not the path.
    """
    if not isinstance(data, bytes | bytearray | memoryview):
        raise TypeError(
            "read_file takes the file's bytes, not "
            f"{type(data).__name__}: read_file(path.read_bytes(), path.name)"
        )
    if file_name.lower().endswith(".fit") and data and not fit_reader.is_fit(data):
        raise GpxReadError(
            ReadErrorCode.INVALID_FIT,
            msg("The file has no FIT header: not a FIT file."),
        )
    if fit_reader.is_fit(data):
        return fit_reader.read_fit(data)
    return read_gpx(data)
