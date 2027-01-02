"""ALPHA as a library (Phase 19.1, ADR-045).

The interface is ``alpha.library.__all__``: these tests pin its names and the
parameters of its functions, and run it end to end on generated hikes with a
known pace, without a database or a profile.
"""

import importlib.util
import inspect
import sys
from pathlib import Path
from types import ModuleType

import pytest

from alpha import library
from alpha.gpx.reader import ReadErrorCode
from tests.fit_writer import Point, fit_file

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "synthetic_hikes.py"

# The interface. A change here is a change for other projects: note it in the
# CHANGELOG (ADR-045).
NAMES = {
    "MethodComparison",
    "MethodSample",
    "ScenarioInputs",
    "compare_methods",
    "method_inputs",
    "method_reference_times",
    "ALGORITHM_VERSION",
    "SCENARIO_METHODS",
    "ActivitySample",
    "Analysis",
    "AnalysisParams",
    "BaselineParams",
    "DinAssumptions",
    "Effort",
    "GpxDocument",
    "GpxReadError",
    "MultiplierFit",
    "RouteGroup",
    "RouteGroupParams",
    "ScenarioResult",
    "SourceTrack",
    "SplitFit",
    "Track",
    "TrackSummary",
    "__version__",
    "analyse",
    "din_assumptions",
    "fit_speed_multiplier",
    "fit_split_speeds",
    "read_file",
    "route_groups",
    "run_scenarios",
    "sample_from_summary",
    # 0.8.0: types the signatures and results use (UX session, Phase 23.5)
    "FitStatus",
    "HeightParams",
    "QualityParams",
    "ReadErrorCode",
    "ScenarioInputError",
    "ScenarioMethod",
    "TrackKind",
    "WarningCode",
    # 0.9.0: the result types, so typed code needs no internal module (UX
    # session 2026-12-27)
    "ClimbSection",
    "Direction",
    "ElevationSource",
    "Inference",
    "ProfileBin",
    "QualityWarning",
}

PARAMETERS = {
    "read_file": ["data", "file_name"],
    "analyse": ["track", "params"],
    "sample_from_summary": [
        "summary",
        "track_id",
        "group",
        "name",
        "started_at_utc",
        "effort",
        "params",
        "warnings",
    ],
    "fit_speed_multiplier": ["samples", "params"],
    "fit_split_speeds": ["samples", "params"],
    "run_scenarios": [
        "analysis",
        "assumptions",
        "speed_multipliers",
        "method",
        "extra_notes",
        "timeline_marks",
        "height_params",
    ],
    "din_assumptions": [
        "horizontal_speed_m_h",
        "ascent_rate_m_h",
        "descent_rate_m_h",
        "break_s",
        "delay_s",
    ],
    "route_groups": ["tracks", "params"],
    "method_inputs": ["analysis"],
    "method_reference_times": ["inputs", "reference"],
    "compare_methods": ["samples", "params"],
}


def test_the_interface_is_exactly_the_pinned_names() -> None:
    assert set(library.__all__) == NAMES
    for name in NAMES:
        assert hasattr(library, name), name


@pytest.mark.parametrize("name", sorted(PARAMETERS))
def test_function_parameters_are_pinned(name: str) -> None:
    signature = inspect.signature(getattr(library, name))
    assert list(signature.parameters) == PARAMETERS[name]


def test_reads_fit_and_refuses_a_fit_name_without_a_fit_header() -> None:
    points = [
        Point(47.0 + 4.5e-5 * k, 11.0, 600.0 + k, 1.9e9 + 5 * k) for k in range(40)
    ]
    document = library.read_file(fit_file(points), "watch.fit")
    assert len(document.tracks) == 1
    assert document.tracks[0].track.time_utc_s is not None
    with pytest.raises(library.GpxReadError) as info:
        library.read_file(b"<gpx/>", "watch.fit")
    assert info.value.code is ReadErrorCode.INVALID_FIT


@pytest.fixture(scope="module")
def hikes(tmp_path_factory: pytest.TempPathFactory) -> list[Path]:
    """Six invented loops by a hiker 1.3 times as fast as DIN, flat and
    climbing, with no hard efforts (ADR-021)."""
    spec = importlib.util.spec_from_file_location("synthetic_hikes", SCRIPT)
    assert spec and spec.loader
    generator: ModuleType = importlib.util.module_from_spec(spec)
    sys.modules["synthetic_hikes"] = generator
    spec.loader.exec_module(generator)
    base = tmp_path_factory.mktemp("library")
    args = ["--invented", "--count", "6", "--interval-s", "5", "--data-dir", str(base)]
    args += ["--kh", "1.3", "--kv", "1.3", "--hard-share", "0"]
    assert generator.main(args) == 0
    return sorted((base / "synthetic").glob("*.gpx"))


def test_end_to_end_without_a_database(hikes: list[Path]) -> None:
    samples = []
    method_samples = []
    tracks = []
    for i, path in enumerate(hikes, start=1):
        document = library.read_file(path.read_bytes(), path.name)
        track = document.tracks[0].track
        analysis = library.analyse(track)
        sample = library.sample_from_summary(analysis.summary, track_id=i, group=i)
        assert isinstance(sample, library.ActivitySample)
        samples.append(sample)
        method_samples.append(
            library.MethodSample(
                sample,
                library.method_reference_times(
                    library.method_inputs(analysis), library.din_assumptions()
                ),
            )
        )
        tracks.append((i, track))

    # Six different invented loops: no two follow the same line.
    assert all(len(g.members) == 1 for g in library.route_groups(tracks))
    fit = library.fit_speed_multiplier(samples)
    assert fit.status == "fitted"
    assert fit.multiplier is not None and 1.15 < fit.multiplier < 1.45
    assert fit.validation is not None
    # The same leave-one-route-out step on every published method (19.3).
    comparison = library.compare_methods(method_samples)
    assert [m.method for m in comparison.methods] == list(library.SCENARIO_METHODS)
    assert comparison.methods[0].validation == fit.validation
    assert comparison.lowest

    analysis = library.analyse(tracks[0][1])
    result = library.run_scenarios(analysis, library.din_assumptions())
    assert result.method == "din33466"
    by_speed = sorted(result.scenarios, key=lambda s: s.speed_multiplier)
    durations = [s.estimated_duration_s for s in by_speed]
    assert durations == sorted(durations, reverse=True)  # slower is never shorter


def test_a_sample_says_why_it_cannot_be_one() -> None:
    points = [Point(47.0 + 4.5e-5 * k, 11.0, 600.0, 1.9e9 + 5 * k) for k in range(40)]
    track = library.read_file(fit_file(points)).tracks[0].track
    reason = library.sample_from_summary(
        library.analyse(track).summary, track_id=1, group=1
    )
    assert isinstance(reason, str) and "moving time" in reason


def test_read_file_says_it_takes_bytes_and_refuses_xml_that_is_not_gpx() -> None:
    with pytest.raises(TypeError, match=r"read_file\(path.read_bytes\(\), path.name\)"):
        library.read_file(Path("hike.gpx"))  # type: ignore[arg-type]
    kml = b'<?xml version="1.0"?><!-- a map --><kml xmlns="x"><Document/></kml>'
    with pytest.raises(library.GpxReadError) as refused:
        library.read_file(kml, "hike.gpx")
    assert refused.value.code is ReadErrorCode.INVALID_GPX
    assert "<kml>" in refused.value.message
