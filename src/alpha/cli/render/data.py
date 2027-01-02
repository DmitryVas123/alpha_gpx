"""Plain text for backups, imports, the data check, the local model status, and
the data export.
"""

from collections.abc import Sequence
from pathlib import Path
from typing import TextIO

from alpha.application.archive import ArchiveOutcome
from alpha.application.backup import BackupInfo, BackupOutcome, RestoreOutcome
from alpha.application.check import DataCheck
from alpha.application.data_export import DataExport
from alpha.application.tracks import (
    LikelyDuplicate,
)
from alpha.cli.render.baseline import _plural
from alpha.cli.render.tracks import record_line
from alpha.llm import OllamaStatus

# --- backups ------------------------------------------------------------------------


def _size(n: int) -> str:
    return f"{n / 1e6:.1f} MB" if n >= 1e5 else f"{n / 1e3:.0f} kB"


def _contents(b: BackupInfo) -> str:
    c = b.contents
    if c is None:
        return "unreadable"
    tracks = "?" if c.tracks is None else str(c.tracks)
    return f"schema {c.schema_version}, {tracks} tracks"


def backup_created(o: BackupOutcome, out: TextIO) -> None:
    b = o.backup
    print(
        f"Backed up to backups/{b.name} ({_contents(b)}, {_size(b.size_bytes)})",
        file=out,
    )
    print(
        f"Original GPX and FIT files: {o.files_total}, {o.files_copied} new in "
        "backups/files/",
        file=out,
    )


def backup_list(backups: Sequence[BackupInfo], out: TextIO) -> None:
    if not backups:
        print("No backups yet. Make one with: alpha backup", file=out)
        return
    width = max(len(b.name) for b in backups) + 2
    print(
        f"  {'NAME':<{width}}{'CREATED (UTC)':<18}{'CONTENTS':<24}{'SIZE':>9}", file=out
    )
    for b in backups:
        print(
            f"  {b.name:<{width}}{b.created_utc:%Y-%m-%d %H:%M}  "
            f"{_contents(b):<24}{_size(b.size_bytes):>9}",
            file=out,
        )
    print("Restore with: alpha backup --restore NAME --yes", file=out)


def restore_plan(name: str, backups: Sequence[BackupInfo], out: TextIO) -> None:
    match = next((b for b in backups if b.name == name), None)
    if match is None:
        print(f"No backup {name}. See: alpha backup --list", file=out)
        return
    print(f"Would restore backups/{match.name} ({_contents(match)}).", file=out)
    print(
        "The current database is backed up first (before-restore); original GPX "
        "files it refers to are put back from backups/files/.",
        file=out,
    )
    print("Stop alpha serve first. Nothing changed yet. Repeat with --yes.", file=out)


def restored(o: RestoreOutcome, out: TextIO) -> None:
    print(f"Restored backups/{o.restored.name} ({_contents(o.restored)}).", file=out)
    print(f"The database before the restore: backups/{o.safety.backup.name}", file=out)
    if o.files_restored:
        print(f"Original GPX files put back: {o.files_restored}", file=out)
    for relative in o.files_missing:
        print(
            f"  warning: {relative} is in neither files/ nor backups/files/", file=out
        )
    print("Restart alpha serve if it is running.", file=out)


def import_summary(
    files: int,
    new: int,
    known: int,
    failed: int,
    duplicates: Sequence[LikelyDuplicate],
    out: TextIO,
) -> None:
    if files > 1:
        print(
            f"{files} files: {new} new, {known} already stored, {failed} failed",
            file=out,
        )
    for d in duplicates:
        print(
            f"  likely duplicate: #{d.track_id} starts "
            f"{d.start_difference_s / 60:.0f} min from #{d.of_track_id} and its "
            f"length differs by {d.length_difference:.1%}. Keep both, or remove "
            f"one with: alpha delete {d.track_id}",
            file=out,
        )


def archive_summary(name: str, o: ArchiveOutcome, out: TextIO) -> None:
    """One archive: new tracks listed, the rest counted."""
    for member, result in o.imported:
        if result.created:
            for record in result.tracks:
                print(f"  {member}: {record_line(record)}", file=out)
    print(
        f"{name}: {len(o.imported) + len(o.failed)} GPX and FIT files: {o.new} new, "
        f"{o.known} already stored, {len(o.failed)} failed",
        file=out,
    )
    for member, reason in o.failed:
        print(f"  failed: {member}: {reason}", file=out)
    duplicates = [d for _, r in o.imported for d in r.likely_duplicates]
    import_summary(0, 0, 0, 0, duplicates, out)
    if o.unsupported:
        kinds = ", ".join(f"{n} {k.upper()}" for k, n in sorted(o.unsupported.items()))
        print(
            f"  not read: {kinds} files (ALPHA reads GPX and FIT only; export these "
            "activities as GPX, e.g. from the activity's page)",
            file=out,
        )


def data_check(c: DataCheck, out: TextIO) -> None:
    fix = [i for i in c.items if any(x.to_fix for x in i.issues)]
    if fix:
        print(
            f"To check ({_plural(len(fix), 'track', 'tracks')} of {c.tracks_checked}):",
            file=out,
        )
        for i in fix:
            print(f"  #{i.track_id} {i.name or '(unnamed)'} ({i.kind})", file=out)
            for x in i.issues:
                if x.to_fix:
                    print(f"    {x.code}: {x.message}", file=out)
    else:
        print(f"Nothing to fix in {c.tracks_checked} tracks.", file=out)
    notes = [i for i in c.items if any(not x.to_fix for x in i.issues)]
    if notes:
        print(
            "Recording notes (usual for GPS; shown, not to fix: gaps and stops "
            "are not counted as moving, the distance of GPS jumps stays in): "
            + "; ".join(
                f"#{i.track_id} " + ", ".join(x.code for x in i.issues if not x.to_fix)
                for i in notes
            ),
            file=out,
        )
    # Each example adds only what is missing: a stated effort is never reset.
    if c.without_effort_ids:
        ids = " ".join(str(i) for i in c.without_effort_ids)
        n = _plural(len(c.without_effort_ids), "activity", "activities")
        print(f"No effort noted yet: {n}: {ids}", file=out)
        print(f"  e.g. alpha edit {ids} --effort normal", file=out)
    if c.without_notes_ids:
        ids = " ".join(str(i) for i in c.without_notes_ids)
        n = _plural(len(c.without_notes_ids), "activity", "activities")
        print(f"No condition or equipment noted yet: {n}: {ids}", file=out)
        print(f"  e.g. alpha edit {ids} --add-conditions dry", file=out)


def model_status(s: OllamaStatus, out: TextIO) -> None:
    if not s.reachable:
        print(f"Local model: not available. {s.problem}", file=out)
        return
    print(f"Ollama {s.version or '(version unknown)'} is running.", file=out)
    if not s.model_installed:
        print(f"  {s.problem}", file=out)
        return
    where = (
        "loaded on the GPU"
        if s.on_gpu
        else "loaded on the CPU only (slower)"
        if s.model_loaded
        else "installed, loaded on the next request"
    )
    print(f"  model {s.model}: {where}", file=out)
    if s.model_loaded and not s.on_gpu:
        print(
            "  If the GPU should be used: restart Ollama (or the computer); a CUDA "
            "error after long uptime is the usual cause.",
            file=out,
        )


def data_export(v: DataExport, path: Path, files: int, out: TextIO) -> None:
    """Counts only: no values, names, or coordinates are printed."""
    missing = [t for t in v.tracks if t.view is None]
    print(
        f"Wrote {path}: {len(v.tracks)} tracks in tracks.csv (tracks_de.csv: German "
        f"spreadsheets), {len(v.trips)} "
        f"trips in trips.csv, {files} files "
        f"(elevation: {v.params.elevation}). No coordinates or places.",
        file=out,
    )
    if missing and len(missing) == len(v.tracks):
        print(f"  No track has values: {missing[0].note}", file=out)
        return
    for t in missing:
        print(f"  #{t.record.id} without values: {t.note}", file=out)
