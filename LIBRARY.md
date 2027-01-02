# ALPHA as a library

`alpha.library` is the part of ALPHA another Python project can call: read
GPX and FIT files, analyse them, estimate durations with published hiking
time methods, and fit personal speeds validated by route. It needs no
database, no profile, and no network, and it never writes files.

What the library does not have: named stretches, the comparison of walks
on the same line or the same climb, trips, the map, weather, terrain
models, and the GPX export of a plan are features of the `alpha` command
and the local page (the `[app]` extra), with no library function.

This page shows the library in use. The [library
reference](LIBRARY_REFERENCE.md) lists every public name with its signature
and docstring; [DATA_MODEL.md](DATA_MODEL.md) defines every metric. The
code on this page runs in the tests (`tests/integration/test_library_guide.py`)
on synthetic hikes, so it stays current.

ALPHA calculates; it does not judge. It never says whether a route is safe
or whether to go, and an estimated duration follows from its stated
assumptions only.

## Install

Python 3.12 or newer. The core install brings NumPy, pyproj, and gpxpy,
which is all the library needs:

``` bash
pip install alpha-gpx
```

Pin a release with `alpha-gpx==0.8.0` (https://pypi.org/project/alpha-gpx/).
The
`[app]` extra adds the `alpha` command, the local page, storage, terrain
models, the offline map, and OpenStreetMap paths (ADR-051); the library
does not use them.

## A first analysis

The examples on this page run in order, as one script: later ones use
names from earlier ones (`document`, `analysis`, `samples`, `tracks`).

``` python
from pathlib import Path

from alpha import library as alpha

data = Path("hike.gpx").read_bytes()
document = alpha.read_file(data, "hike.gpx")
analysis = alpha.analyse(document.tracks[0].track)

summary = analysis.summary
print(f"{summary.distance_m / 1000:.1f} km")
if summary.ascent_m is not None:  # None without elevation
    print(f"{summary.ascent_m:.0f} m up")
if summary.moving_time_s is not None:  # None for a plan: no times
    print(f"moving {summary.moving_time_s / 3600:.1f} h")
```

Files are read as bytes: ALPHA finds the encoding itself. Every value is
in SI units, with the unit in its name (`distance_m`, `moving_time_s`,
`gradient_percent`).

## Reading GPX and FIT

`read_file` takes GPX or FIT bytes and tells them apart by the FIT header.
The file name only sharpens the error: a `.fit` name without a FIT header
is refused, not read as GPX.

``` python
watch = alpha.read_file(Path("watch.fit").read_bytes(), "watch.fit")
print(len(watch.tracks), "track from the watch")

for source in document.tracks:
    track = source.track
    print(source.element, source.index_in_element, track.name, track.kind)
    print(len(track.lat_deg), "points")
    for warning in source.read_warnings:
        print(warning.code, warning.message)
```

-   A GPX file can hold several tracks: each `<trk>` and each `<rte>` is
    one `SourceTrack`, with `element` (`trk` or `rte`) and its position.
-   A `Track` holds its points as read-only NumPy arrays of equal length:
    `lat_deg`, `lon_deg`, `ele_raw_m`, `time_utc_s` (POSIX seconds), and
    `source_segment` (the `<trkseg>` index). Missing elevation and times
    are NaN, never zero. Distances and elevation changes are never summed
    across a `source_segment` change.
-   `track.kind` is `activity` (recorded), `planned`, or `unknown`; when
    the file does not say, ALPHA guesses from the data, and the analysis
    says so in a `KIND_INFERRED` warning. To state the kind yourself:
    `dataclasses.replace(track, kind=alpha.TrackKind.ACTIVITY,
    kind_inferred_by="user")`.
-   The codes and statuses (`TrackKind`, `WarningCode`, `FitStatus`,
    `ReadErrorCode`, `Direction`, `ElevationSource`, `Inference`) are
    string enums: `track.kind == "planned"` works. The types of the
    values you get back (`ProfileBin`, `ClimbSection`, `QualityWarning`,
    and the others in the reference) are exported too, for annotations
    under a strict type checker.
-   What the reader leaves out (points with invalid coordinates, for
    example) is in `read_warnings`, with counts; nothing is dropped
    silently.
    `document.warnings` holds the warnings about the file as a whole.

## The analysis

``` python
plan = alpha.analyse(alpha.read_file(Path("plan.gpx").read_bytes()).tracks[0].track)
assert plan.summary.moving_time_s is None  # a plan has no times: unknown

print(analysis.algorithm_version, analysis.params_hash)
print(len(analysis.profile), "profile bins of 50 m")
for climb in analysis.climbs:
    print(climb.direction, climb.start_distance_m, climb.elevation_change_m)
print(analysis.gradient_distribution)  # band -> horizontal metres
for warning in analysis.warnings:
    print(warning.code, warning.message)
```

-   **Unknown is `None`, never zero.** A planned route has no time
    metrics, a track without elevation has no ascent, and a track of one
    point has neither (only its distance, 0 m).
-   **`summary`** has the totals: distance (horizontal, raw, and 3D),
    ascent and descent, lowest and highest point, elapsed, moving, and
    stopped time, recording gaps, and stops.
-   **`profile`** is the track in bins of 50 m along the way, with the
    elevation change, gradient, and time of each; **`climbs`** are the
    longer climbs and descents; **`gradient_distribution`** is how many
    metres lie in each gradient band.
-   **`warnings`** are quality warnings (`QualityWarning`: a `code`, a
    `message`, and the affected points or bins), for example an
    elevation spike or a recording gap. Read them before trusting a value.
-   **Reproducibility:** `algorithm_version` changes whenever an output
    changes, and `params_hash` identifies the parameters. Store both with
    a result.
-   **Parameters:** `AnalysisParams` holds every tunable value (bin
    length, ascent threshold, moving-speed window, ...), with defaults
    explained in DATA_MODEL.md and the decision records.

``` python
track = document.tracks[0].track
coarse = alpha.analyse(track, alpha.AnalysisParams(profile_bin_m=100.0))
assert coarse.params_hash != analysis.params_hash
```

The library analyses the recorded elevation. Terrain-model elevation
(`AnalysisParams(elevation="dem:...")`) needs the terrain model's
heights on the track, which the `[app]` extra provides.

## Estimating durations

``` python
result = alpha.run_scenarios(analysis, alpha.din_assumptions(break_s=1800))
for scenario in result.scenarios:
    hours = scenario.estimated_duration_s / 3600
    print(scenario.label, scenario.speed_multiplier, f"{hours:.1f} h")
    print(scenario.breakdown)  # horizontal, vertical, moving, break, delay
print(result.assumptions.label, result.assumptions.source)
for note in result.uncertainty_notes:
    print(note)
```

-   A result always carries the **method**, the **assumptions** with their
    source (`preset`, `user`, or `fitted`), the **breakdown** of each
    estimate, and **notes** on what the method leaves out.
-   By default there are three scenarios: 1.2 times the speeds (faster),
    the assumptions as given, and 0.8 times (slower). A slower assumption
    never gives a shorter duration. Breaks and delay are added unchanged.
-   `din_assumptions()` gives the DIN 33466 standard speeds (4 km/h,
    300 m/h up, 500 m/h down). Giving any speed labels the assumptions as
    your own:

``` python
mine = alpha.din_assumptions(
    horizontal_speed_m_h=4500, ascent_rate_m_h=350, descent_rate_m_h=550
)
assert mine.source.value == "user"

for name, spec in alpha.SCENARIO_METHODS.items():  # din33466, naismith_langmuir, ...
    estimate = alpha.run_scenarios(analysis, alpha.din_assumptions(), method=name)
    baseline = estimate.scenarios[1]  # the middle of the default (1.2, 1.0, 0.8)
    print(name, round(baseline.estimated_duration_s / 3600, 1), "h")
    print("  ", spec.description)  # the formula
```

-   Only DIN 33466 uses the assumptions' speeds (`spec.uses_din_speeds`).
    The other methods have published speeds of their own, so on their
    results only the break, delay, and label of `assumptions` apply: leave
    the speeds out when you store such a result. Giving them your own
    speeds is refused (`ScenarioInputError`).
-   **How the breakdown adds up:** DIN 33466 combines the horizontal and
    vertical times as `max(h, v) + min(h, v) / 2`; the others add them.
    Tobler's time comes from its speed on each 50 m bin, so its
    `vertical_s` is the time the gradients add to the flat time (less than
    zero where gentle descents are faster than the flat).

## Personal speeds from recorded activities

A fit learns how much faster or slower than DIN 33466 someone walks. Its
unit is the **route**, not the activity: three walks on one route count
as one route, so a favourite walk does not dominate, and validation
leaves out one route at a time (ADR-016).

``` python
paths = sorted(Path("hikes").glob("*.gpx"))
tracks = [
    (track_id, alpha.read_file(p.read_bytes(), p.name).tracks[0].track)
    for track_id, p in enumerate(paths, start=1)
]

# Activities that follow the same line, in either direction, form a group.
# An activity walked only once is in no group: it is a route of its own.
groups = alpha.route_groups(tracks)
route_of = {
    member.track_id: route
    for route, group in enumerate(groups, start=1)
    for member in group.members
}
for track_id, _ in tracks:
    route_of.setdefault(track_id, len(groups) + track_id)

samples = []
for track_id, track in tracks:
    hike = alpha.analyse(track)
    sample = alpha.sample_from_summary(
        hike.summary,
        track_id=track_id,
        group=route_of[track_id],
        warnings=hike.warnings,
    )
    if isinstance(sample, str):
        print(track_id, "left out:", sample)  # the reason, e.g. too short
    else:
        samples.append(sample)

fit = alpha.fit_speed_multiplier(samples)
print(fit.status, fit.n_activities, "activities on", fit.n_groups, "routes")
if fit.multiplier is not None and fit.assumptions is not None:
    print(f"{fit.multiplier:.2f} times the DIN 33466 speeds")
    print("95 % for one new hike:", fit.single_interval)
    print("left-one-route-out error:", fit.validation)
    personal = alpha.run_scenarios(analysis, fit.assumptions)
    assert personal.assumptions.source.value == "fitted"
```

-   `sample_from_summary` returns a sample or the reason why the activity
    cannot be one (no moving time, shorter than 30 minutes, an elevation
    spike, ...).
-   **Not enough data is an answer:** below `BaselineParams.min_groups`
    routes (5) the status is `not enough data` and nothing is fitted.
    There is no fallback to the standard speeds.
-   **Which activities go in is your choice.** The library fits what it
    is given. The `alpha` command leaves out activities that are not
    hiking or walking and those whose effort the user marked as hard or
    easy (`BaselineParams.activity_types`, `.efforts`); a sample takes
    the user's own `effort=alpha.Effort.HARD`, never a guess.
-   `fit_split_speeds` fits separate factors for horizontal and vertical
    speed; it needs more routes (8) whose shares of climbing differ, and
    says why when it cannot fit (`reason`).

``` python
few = alpha.fit_speed_multiplier(samples[:4])
assert few.status.value == "not enough data" and few.multiplier is None

split = alpha.fit_split_speeds(samples)
print(split.status, split.reason)
```

## Comparing the methods

Which published method is closest to someone's recorded times? Each
method gives its moving time at published speeds; `compare_methods`
reports the error of each and, from five routes on, the error after a
personal multiplier, validated by route the same way.

``` python
samples_by_id = {sample.track_id: sample for sample in samples}
method_samples = [
    alpha.MethodSample(
        samples_by_id[track_id],
        alpha.method_reference_times(
            alpha.method_inputs(alpha.analyse(track)), alpha.din_assumptions()
        ),
    )
    for track_id, track in tracks
    if track_id in samples_by_id
]
comparison = alpha.compare_methods(method_samples)
for error in comparison.methods:
    print(error.method, error.published_median_error, error.validation)
print("lowest validated error:", comparison.lowest)
```

A positive `published_median_error` means the method's time is longer
than the recorded moving time. `lowest` names every method within one
percentage point of the best.

## Errors

``` python
try:
    alpha.read_file(b"<gpx", "broken.gpx")
except alpha.GpxReadError as error:
    print(error.code, error.message)  # e.g. INVALID_XML
```

-   `GpxReadError` means a file cannot be read at all; its `code` is one
    of `EMPTY_FILE`, `FILE_TOO_LARGE`, `UNSUPPORTED_ENCODING`,
    `DECODE_ERROR`, `INVALID_XML`, `INVALID_GPX`, `INVALID_FIT`.
    `INVALID_GPX` also covers XML that is not GPX (another root element).
    Smaller problems are warnings on the document, the track, or the
    analysis.
-   `read_file` takes bytes: a `Path` or a `str` raises a `TypeError`
    that shows the call, `read_file(path.read_bytes(), path.name)`.
-   A method that cannot run on an analysis (unknown ascent, or a profile
    method without a profile) raises a `ValueError` with the reason.
-   Invalid parameters (`AnalysisParams(profile_bin_m=0)`) raise
    `ValueError` when they are made.

## What is stable

-   **The interface is `alpha.library.__all__`.** Its names and the
    parameters of its functions are pinned by
    `tests/integration/test_library.py`; a change to them is a line in the
    [CHANGELOG](CHANGELOG.md). Everything else in the `alpha` package may
    change without notice.
-   **`ALGORITHM_VERSION`** changes whenever an analysis output changes
    for the same input and parameters; compare it before comparing
    results from two versions.
-   The library reads only what you pass, opens no network connection,
    and writes nothing.
