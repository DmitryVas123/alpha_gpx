"""The data check (Phase 13.5) and the local model status (Phase 13.6)."""

from typing import Any

from alpha.application.check import DataCheck
from alpha.llm import OllamaStatus
from alpha.report.common import REPORT_FORMAT_VERSION

# --- data check (Phase 13.5) -------------------------------------------------


def data_check_report(c: DataCheck) -> dict[str, Any]:
    """Tracks with something to check, and activities not noted yet."""
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "tracks_checked": c.tracks_checked,
        "items": [
            {
                "track_id": i.track_id,
                "name": i.name,
                "kind": str(i.kind),
                "issues": [
                    {
                        "code": x.code,
                        "message": x.message,
                        "to_fix": x.to_fix,
                        "related_track_id": x.related_track_id,
                    }
                    for x in i.issues
                ],
            }
            for i in c.items
        ],
        "unnoted_activity_ids": list(c.unnoted_activity_ids),
        "without_effort_ids": list(c.without_effort_ids),
        "without_notes_ids": list(c.without_notes_ids),
    }


# --- local model status (Phase 13.6) --------------------------------------------


def model_status_report(s: OllamaStatus) -> dict[str, Any]:
    return {
        "reachable": s.reachable,
        "version": s.version,
        "model": s.model,
        "model_installed": s.model_installed,
        "model_loaded": s.model_loaded,
        "on_gpu": s.on_gpu,
        "problem": s.problem,
    }
