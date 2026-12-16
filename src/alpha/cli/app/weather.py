"""Command for the weather of a past activity."""

import argparse
from typing import TextIO

from alpha.application.tracks import (
    Workspace,
)
from alpha.application.weather import (
    WeatherNotPossibleError,
    fetch_weather,
    weather_request,
)
from alpha.cli import render
from alpha.cli.app.common import (
    EXIT_INVALID,
    EXIT_OK,
    EXIT_UNAVAILABLE,
    _with_workspace,
)
from alpha.report import (
    to_json,
    weather_report,
)
from alpha.weather import WeatherDownloadError, fetch_hourly


def _weather(args: argparse.Namespace, out: TextIO) -> int:
    def action(ws: Workspace) -> int:
        try:
            view = weather_request(ws, args.track_id)
            if args.yes and (view.stored is None or args.refresh):
                view = fetch_weather(
                    ws, args.track_id, fetch_hourly, refresh=args.refresh
                )
        except WeatherNotPossibleError as exc:
            print(f"error: {exc}", file=out)
            return EXIT_INVALID
        except WeatherDownloadError as exc:
            print(f"error: {exc}", file=out)
            return EXIT_UNAVAILABLE
        if args.json:
            out.write(to_json(weather_report(view)))
        else:
            render.weather(view, asked=args.yes, out=out)
        return EXIT_OK

    return _with_workspace(args, out, action)
