"""Commands for trips."""

import argparse
from typing import TextIO

from alpha.application.baseline import BaselineNotFittedError
from alpha.application.tracks import (
    Workspace,
)
from alpha.application.trips import (
    TripDayNotFoundError,
    TripNotFoundError,
    add_day,
    create_trip,
    delete_trip,
    edit_day,
    edit_trip,
    list_trips,
    move_day,
    remove_day,
    trip_view,
)
from alpha.cli import render
from alpha.cli.app.common import (
    EXIT_BAD_PARAMS,
    EXIT_INVALID,
    EXIT_NOT_FOUND,
    EXIT_OK,
    _params,
    _with_workspace,
)
from alpha.modelling import BaselineParams
from alpha.report import (
    to_json,
    trip_report,
    trips_report,
)


def _trip(args: argparse.Namespace, out: TextIO) -> int:
    a = args.trip_action
    params = None
    if a == "show":
        try:
            params = _params(args)
        except ValueError as exc:
            print(f"error: {exc}", file=out)
            return EXIT_BAD_PARAMS
    if a == "delete" and not args.yes:
        print(
            f"Would delete trip #{args.trip_id} and its days; the tracks stay. "
            "Add --yes to delete it.",
            file=out,
        )
        return EXIT_OK

    def action(ws: Workspace) -> int:
        if a == "list":
            trips = list_trips(ws)
            if args.json:
                out.write(to_json(trips_report(trips)))
            else:
                render.trip_list(trips, out)
            return EXIT_OK
        if a == "show":
            try:
                view = trip_view(
                    ws,
                    args.trip_id,
                    params,
                    personal=args.personal,
                    baseline_params=BaselineParams(effort=args.effort),
                )
            except BaselineNotFittedError as exc:
                print(f"error: {exc}", file=out)
                return EXIT_INVALID
            if args.json:
                out.write(to_json(trip_report(view)))
            else:
                render.trip(view, out)
            return EXIT_OK
        if a == "create":
            trip = create_trip(ws, args.name, args.first_date)
        elif a == "edit":
            trip = edit_trip(
                ws,
                args.trip_id,
                name=args.name,
                first_date=args.first_date,
                clear_first_date=args.clear_first_date,
            )
        elif a == "delete":
            delete_trip(ws, args.trip_id)
            print(f"Deleted trip #{args.trip_id}; its tracks stay.", file=out)
            return EXIT_OK
        elif a == "add":
            trip = add_day(
                ws,
                args.trip_id,
                planned_track_id=args.plan,
                activity_track_id=args.activity,
                start_s=args.start,
                position=args.at,
            )
        elif a == "day":
            trip = edit_day(
                ws,
                args.trip_id,
                args.position,
                planned_track_id=args.plan,
                clear_plan=args.no_plan,
                activity_track_id=args.activity,
                clear_activity=args.no_activity,
                start_s=args.start,
                clear_start=args.no_start,
            )
        elif a == "move":
            trip = move_day(ws, args.trip_id, args.position, args.to)
        else:
            trip = remove_day(ws, args.trip_id, args.position)
        render.trip_list([trip], out)
        return EXIT_OK

    try:
        return _with_workspace(args, out, action)
    except (TripNotFoundError, TripDayNotFoundError) as exc:
        print(f"error: {exc}", file=out)
        return EXIT_NOT_FOUND
