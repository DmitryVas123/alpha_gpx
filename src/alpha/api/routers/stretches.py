"""Named stretches and every walk over one (Phase 23.4, ADR-053). Names,
distances, elevations, and times; the stretch's line never leaves the
backend."""

from typing import Any

from fastapi import APIRouter

from alpha.api import schemas
from alpha.api.context import ParamsDep, WorkspaceDep
from alpha.api.errors import ERROR_RESPONSES, invalid_params
from alpha.application.named_stretches import (
    delete_named_stretch,
    list_named_stretches,
    rename_named_stretch,
    save_named_stretch,
    walks_over,
)
from alpha.application.stretch import StretchError
from alpha.report import (
    named_stretch_item,
    named_stretch_walks_report,
    named_stretches_report,
)

router = APIRouter(tags=["named stretches"])


@router.get(
    "/stretches",
    response_model=schemas.NamedStretchList,
    responses=ERROR_RESPONSES,
    summary="Every named stretch, oldest first",
)
def stretches(ws: WorkspaceDep) -> dict[str, Any]:
    return named_stretches_report(list_named_stretches(ws))


@router.post(
    "/stretches",
    status_code=201,
    response_model=schemas.NamedStretchItem,
    responses=ERROR_RESPONSES,
    summary="Save a stretch of a plan or an activity under a name",
    description=(
        "The range is widened to whole profile bins, as GET "
        "/tracks/{id}/stretch. 409 INVALID_EDIT for a name in use; 422 "
        "INVALID_PARAMS for a range refused or a stretch under 200 m."
    ),
)
def create(
    body: schemas.NamedStretchCreate, ws: WorkspaceDep, params: ParamsDep
) -> dict[str, Any]:
    try:
        saved = save_named_stretch(
            ws, body.track_id, body.from_m, body.to_m, body.name, params
        )
    except StretchError as exc:
        raise invalid_params(str(exc)) from exc
    return named_stretch_item(saved)


@router.get(
    "/stretches/{stretch_id}",
    response_model=schemas.StretchWalks,
    responses=ERROR_RESPONSES,
    summary="Every walk over a named stretch, by date (ADR-053); descriptive",
)
def show(stretch_id: int, ws: WorkspaceDep, params: ParamsDep) -> dict[str, Any]:
    return named_stretch_walks_report(walks_over(ws, stretch_id, params))


@router.patch(
    "/stretches/{stretch_id}",
    response_model=schemas.NamedStretchItem,
    responses=ERROR_RESPONSES,
    summary="Rename a named stretch",
)
def rename(
    stretch_id: int, body: schemas.NamedStretchRename, ws: WorkspaceDep
) -> dict[str, Any]:
    return named_stretch_item(rename_named_stretch(ws, stretch_id, body.name))


@router.delete(
    "/stretches/{stretch_id}",
    response_model=schemas.NamedStretchDeletion,
    responses=ERROR_RESPONSES,
    summary="Delete a named stretch; the tracks stay",
)
def delete(stretch_id: int, ws: WorkspaceDep) -> dict[str, Any]:
    delete_named_stretch(ws, stretch_id)
    return {"stretch_id": stretch_id, "deleted": True}
