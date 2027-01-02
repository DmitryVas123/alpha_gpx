"""Named stretches (Phase 23.2, ADR-053): a stretch of a stored plan or
activity saved under a name, with a line of its own.

The line is the stretch's points widened to whole profile bins, as the
stretch's numbers are (ADR-048). It is stored apart from the track, so the
stretch outlives it: deleting the track only empties ``source_track_id``.
``walks_over`` finds every pass of the stored activities over a stretch
and measures each one as a stretch of that walk (ADR-048).

Only names, distances, elevations, and times leave this module, never the
line's coordinates (ADR-022).
"""

from dataclasses import dataclass

from alpha.application.progress import LeftOut
from alpha.application.stretch import StretchError
from alpha.application.tracks import (
    DemProfileMissingError,
    InvalidEditError,
    Workspace,
    analysis_for,
    dem_profile_for,
    require_track,
    show_track,
)
from alpha.domain.analysis import AnalysisParams
from alpha.domain.named_stretch import (
    PassParams,
    StretchPass,
    beyond_chance,
    check_length,
    din_moving_s,
    measure_pass,
    passes_over,
    ratios_to_median,
)
from alpha.domain.pacing import moving_along
from alpha.domain.profile import points_between
from alpha.domain.route import reversed_track
from alpha.domain.stretch import Stretch, stretch
from alpha.domain.text import msg
from alpha.domain.track import TrackKind
from alpha.persistence import (
    DemProfileRecord,
    NamedStretchRecord,
    Repository,
    TrackRecord,
)

MAX_NAME_LENGTH = 200


class NamedStretchNotFoundError(Exception):
    def __init__(self, stretch_id: int) -> None:
        super().__init__(
            msg(
                "no named stretch with id {stretch_id}",
                stretch_id=stretch_id,
            )
        )
        self.stretch_id = stretch_id


def _stretch(repo: Repository, stretch_id: int) -> NamedStretchRecord:
    record = repo.get_named_stretch(stretch_id)
    if record is None:
        raise NamedStretchNotFoundError(stretch_id)
    return record


def _name(repo: Repository, name: str, stretch_id: int | None = None) -> str:
    """The name with its spaces tidied; unique without regard to case."""
    cleaned = " ".join(name.split())
    if not cleaned:
        raise InvalidEditError("a named stretch needs a name")
    if len(cleaned) > MAX_NAME_LENGTH:
        raise InvalidEditError(
            msg(
                "a stretch name has at most {MAX_NAME_LENGTH} characters",
                MAX_NAME_LENGTH=MAX_NAME_LENGTH,
            )
        )
    taken = repo.named_stretch_id(cleaned)
    if taken is not None and taken != stretch_id:
        raise InvalidEditError(
            msg(
                "a named stretch called {name} exists already (id {stretch_id})",
                name=cleaned,
                stretch_id=taken,
            )
        )
    return cleaned


def save_named_stretch(
    ws: Workspace,
    track_id: int,
    from_m: float,
    to_m: float,
    name: str,
    params: AnalysisParams | None = None,
) -> NamedStretchRecord:
    """Save the stretch ``from_m`` to ``to_m`` of a plan or activity under
    ``name``. ``StretchError`` for a range the stretch refuses or a line
    shorter than 200 m; ``InvalidEditError`` for the name or a track of
    unknown kind."""
    p = params or AnalysisParams()
    view = show_track(ws, track_id, p)
    if view.record.kind not in (TrackKind.PLANNED, TrackKind.ACTIVITY):
        raise InvalidEditError(
            msg(
                "track {track_id} is neither a plan nor an activity; set its "
                "kind first (alpha edit {track_id} --kind planned)",
                track_id=track_id,
            )
        )
    try:
        chosen = stretch(view.track, view.analysis, from_m, to_m)
        line = points_between(
            view.track,
            chosen.start_distance_m,
            chosen.end_distance_m,
            p.distance_min_step_m,
        )
        check_length(line, p.distance_min_step_m)
    except ValueError as exc:
        raise StretchError(str(exc)) from exc
    with ws.db.transaction() as repo:
        require_track(repo, track_id)
        stretch_id = repo.add_named_stretch(
            name=_name(repo, name),
            source_track_id=track_id,
            source_kind=view.record.kind,
            start_distance_m=chosen.start_distance_m,
            end_distance_m=chosen.end_distance_m,
            ascent_m=chosen.ascent_m,
            descent_m=chosen.descent_m,
            elevation_series=p.elevation,
            line=line,
        )
        return _stretch(repo, stretch_id)


def list_named_stretches(ws: Workspace) -> list[NamedStretchRecord]:
    with ws.db.transaction() as repo:
        return repo.list_named_stretches()


def get_named_stretch(ws: Workspace, stretch_id: int) -> NamedStretchRecord:
    with ws.db.transaction() as repo:
        return _stretch(repo, stretch_id)


def rename_named_stretch(
    ws: Workspace, stretch_id: int, name: str
) -> NamedStretchRecord:
    with ws.db.transaction() as repo:
        _stretch(repo, stretch_id)
        repo.rename_named_stretch(stretch_id, _name(repo, name, stretch_id))
        return _stretch(repo, stretch_id)


def delete_named_stretch(ws: Workspace, stretch_id: int) -> None:
    """The stretch and its line; the track it was cut from stays."""
    with ws.db.transaction() as repo:
        _stretch(repo, stretch_id)
        repo.delete_named_stretch(stretch_id)


# --- every walk over a stretch (Phase 23.3) ---------------------------------------


OTHER_WAY = msg("walked the other way")


@dataclass(frozen=True)
class StretchWalk:
    """One pass of an activity over the stretch, measured as a stretch of
    that walk (widened to its whole profile bins)."""

    record: TrackRecord
    passed: StretchPass
    measured: Stretch
    din_moving_s: float | None  # DIN 33466 for the stretch as walked
    ratio_to_median: float | None  # speed factor / the median of the passes
    beyond_chance: bool | None
    # Moving seconds from the stretch's start at along_positions of the
    # stretch's length (Phase 24.2); None without moving time.
    moving_along: tuple[float, ...] | None = None

    @property
    def speed_factor(self) -> float | None:
        moving = self.measured.moving_s
        if self.din_moving_s is None or moving is None or moving <= 0:
            return None
        return self.din_moving_s / moving


@dataclass(frozen=True)
class StretchWalksView:
    stretch: NamedStretchRecord
    walks: tuple[StretchWalk, ...]  # by date, then along the walk
    left_out: tuple[LeftOut, ...]  # activities over it that could not be used
    activities_compared: int
    params: AnalysisParams
    pass_params: PassParams
    dem: DemProfileRecord | None  # provenance when DEM elevation was used


def _date_key(w: StretchWalk) -> tuple[bool, float, int, float]:
    started = w.record.started_at_utc
    return (
        started is None,
        started.timestamp() if started else 0.0,
        w.record.id,
        w.passed.from_m,
    )


def walks_over(
    ws: Workspace,
    stretch_id: int,
    params: AnalysisParams | None = None,
    pass_params: PassParams | None = None,
) -> StretchWalksView:
    """Every pass of a stored activity over the named stretch, by date."""
    p = params or AnalysisParams()
    pp = pass_params or PassParams()
    found: list[tuple[TrackRecord, StretchPass, Stretch, tuple[float, ...] | None]] = []
    left_out: list[LeftOut] = []
    dem: DemProfileRecord | None = None
    with ws.db.transaction() as repo:
        record = _stretch(repo, stretch_id)
        line = repo.named_stretch_line(stretch_id)
        backwards = reversed_track(line)
        activities = [r for r in repo.list_tracks() if r.kind is TrackKind.ACTIVITY]
        for other in activities:
            walk = repo.load_track(other.id)
            passes = passes_over(line, walk, p.distance_min_step_m, pp)
            if not passes:
                # Walked the other way: said, not hidden (a stretch is
                # compared in the direction it was saved, ADR-053).
                if passes_over(backwards, walk, p.distance_min_step_m, pp):
                    left_out.append(LeftOut(other.id, other.name, OTHER_WAY))
                continue
            if not other.has_timestamps:
                left_out.append(LeftOut(other.id, other.name, "no timestamps"))
                continue
            try:
                track, analysis = analysis_for(repo, other.id, p)
                dem = dem or dem_profile_for(repo, other.id, p)
            except DemProfileMissingError as exc:
                left_out.append(
                    LeftOut(
                        other.id,
                        other.name,
                        msg(
                            "no {dataset_id} elevation stored (alpha enrich)",
                            dataset_id=exc.dataset_id,
                        ),
                    )
                )
                continue
            for passed in passes:
                measured = measure_pass(track, analysis, passed)
                along = moving_along(
                    track,
                    analysis,
                    measured.start_distance_m,
                    measured.end_distance_m,
                    record.distance_m,
                )
                found.append((other, passed, measured, along))
    dins = [din_moving_s(m) for _, _, m, _ in found]
    factors = tuple(
        None if d is None or not m.moving_s else d / m.moving_s
        for d, (_, _, m, _) in zip(dins, found, strict=True)
    )
    ratios = ratios_to_median(factors)
    walks = [
        StretchWalk(rec, passed, measured, din, ratio, beyond_chance(ratio), along)
        for (rec, passed, measured, along), din, ratio in zip(
            found, dins, ratios, strict=True
        )
    ]
    return StretchWalksView(
        record,
        tuple(sorted(walks, key=_date_key)),
        tuple(left_out),
        len(activities),
        p,
        pp,
        dem,
    )
