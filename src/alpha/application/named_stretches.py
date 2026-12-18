"""Named stretches (Phase 23.2, ADR-053): a stretch of a stored plan or
activity saved under a name, with a line of its own.

The line is the stretch's points widened to whole profile bins, as the
stretch's numbers are (ADR-048). It is stored apart from the track, so the
stretch outlives it: deleting the track only empties ``source_track_id``.
Only names, distances, and elevations leave this module, never the line's
coordinates (ADR-022).
"""

from alpha.application.stretch import StretchError
from alpha.application.tracks import (
    InvalidEditError,
    Workspace,
    require_track,
    show_track,
)
from alpha.domain.analysis import AnalysisParams
from alpha.domain.named_stretch import check_length
from alpha.domain.profile import points_between
from alpha.domain.stretch import stretch
from alpha.domain.text import msg
from alpha.domain.track import TrackKind
from alpha.persistence import NamedStretchRecord, Repository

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
