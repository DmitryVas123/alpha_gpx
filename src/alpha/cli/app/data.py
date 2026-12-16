"""Commands for the data export, backups, the data check, the local model,
profiles, and the server.
"""

import argparse
from datetime import UTC, datetime
from pathlib import Path
from typing import TextIO

from alpha.application.backup import create_backup, list_backups, restore_backup
from alpha.application.check import check_data
from alpha.application.data_export import export_data
from alpha.application.profiles import (
    ProfileError,
    create_profile,
    list_profiles,
)
from alpha.application.tracks import (
    Workspace,
)
from alpha.cli import render
from alpha.cli.app.common import (
    EXIT_BAD_PARAMS,
    EXIT_INVALID,
    EXIT_OK,
    EXIT_UNAVAILABLE,
    _params,
    _with_workspace,
)
from alpha.cli.config import opentopography_api_key
from alpha.llm import ollama_status
from alpha.persistence import BackupError
from alpha.report import (
    data_check_report,
    data_export_files,
    data_export_zip,
    to_json,
)


def _export_data(args: argparse.Namespace, out: TextIO) -> int:
    try:
        params = _params(args)
    except ValueError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_BAD_PARAMS
    target: Path = args.out
    as_zip = target.suffix.lower() == ".zip"
    if target.is_file() and not as_zip:
        print(f"error: {target} is a file; give a folder or a .zip file", file=out)
        return EXIT_BAD_PARAMS
    occupied = target.exists() and (as_zip or any(target.iterdir()))
    if occupied and not args.force:
        print(f"error: {target} exists; add --force to write it anyway", file=out)
        return EXIT_BAD_PARAMS
    if occupied and not as_zip and not (target / "manifest.json").is_file():
        # --force replaces an earlier export, never a folder of other files.
        print(f"error: {target} has other files; give an empty folder", file=out)
        return EXIT_BAD_PARAMS

    def action(ws: Workspace) -> int:
        export = export_data(ws, params)
        files = data_export_files(export, datetime.now(UTC))
        try:
            if as_zip:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data_export_zip(files, target.stem))
            else:
                # Reports of tracks that now have no values must not stay
                # behind from the earlier export.
                for old in (target / "reports").glob("track_*.json"):
                    old.unlink()
                for name, data in files.items():
                    path = target / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data)
        except OSError as exc:
            print(f"error: cannot write {target}: {exc.strerror}", file=out)
            return EXIT_INVALID
        render.data_export(export, target, len(files), out)
        return EXIT_OK

    return _with_workspace(args, out, action)


def _model_status(args: argparse.Namespace, out: TextIO) -> int:
    status = ollama_status(args.model)
    render.model_status(status, out)
    return EXIT_OK if status.reachable and status.model_installed else EXIT_UNAVAILABLE


def _check(args: argparse.Namespace, out: TextIO) -> int:
    def action(ws: Workspace) -> int:
        result = check_data(ws)
        if args.json:
            out.write(to_json(data_check_report(result)))
        else:
            render.data_check(result, out)
        return EXIT_OK

    return _with_workspace(args, out, action)


def _backup(args: argparse.Namespace, out: TextIO) -> int:
    """Works on the files directly: opening the database would upgrade it."""
    if args.all and args.restore:
        print("error: restore one profile at a time (--profile NAME)", file=out)
        return EXIT_BAD_PARAMS
    profiles = (
        [p for p in list_profiles(args.base_dir) if p.exists]
        if args.all
        else [args.profile_info]
    )
    try:
        for profile in profiles:
            if args.all:
                print(f"== profile {profile.name}", file=out)
            if args.list:
                render.backup_list(list_backups(profile.data_dir), out)
            elif args.restore:
                if not args.yes:
                    render.restore_plan(
                        args.restore, list_backups(profile.data_dir), out
                    )
                    continue
                render.restored(restore_backup(profile.data_dir, args.restore), out)
            else:
                render.backup_created(create_backup(profile.data_dir), out)
    except BackupError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_INVALID
    return EXIT_OK


def _profile(args: argparse.Namespace, out: TextIO) -> int:
    try:
        if args.profile_action == "create":
            created = create_profile(args.base_dir, args.name, synthetic=args.synthetic)
            kind = "synthetic" if created.synthetic else "personal"
            print(
                f"created {kind} profile {created.name}: {created.data_dir}", file=out
            )
            print(f"use it with: alpha --profile {created.name} ...", file=out)
            return EXIT_OK
        for profile in list_profiles(args.base_dir):
            kind = "synthetic" if profile.synthetic else "personal"
            print(f"{profile.name:<16}{kind:<11}{profile.data_dir}", file=out)
        return EXIT_OK
    except ProfileError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_INVALID


def _serve(args: argparse.Namespace, out: TextIO) -> int:
    from alpha.api.server import run  # imported lazily: FastAPI is only needed here

    profile = args.profile_info
    print(
        f"ALPHA on http://{args.host}:{args.port}  (profile: {profile.name}"
        f"{', synthetic data' if profile.synthetic else ''}; data: {args.data_dir})",
        file=out,
    )
    if args.host not in ("127.0.0.1", "localhost", "::1"):
        print(
            "warning: listening beyond this computer; the API has no authentication",
            file=out,
        )
    key = opentopography_api_key()
    print(
        "DEM downloads: "
        + (
            "enabled (OpenTopography key found; only on explicit request)"
            if key
            else "disabled (no OPENTOPOGRAPHY_API_KEY; cached tiles only)"
        ),
        file=out,
    )
    run(args.base_dir, args.host, args.port, key, args.llm_model, profile.name)
    return EXIT_OK
