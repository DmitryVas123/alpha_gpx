"""Value formatting shared by the plain-text output."""

from alpha.domain.track import Inference

UNKNOWN = "unknown"


# --- value formatting --------------------------------------------------------------


def km(metres: float | None) -> str:
    return UNKNOWN if metres is None else f"{metres / 1000:.2f} km"


def m(metres: float | None) -> str:
    return UNKNOWN if metres is None else f"{metres:.0f} m"


def hm(seconds: float | None) -> str:
    if seconds is None:
        return UNKNOWN
    minutes = round(seconds / 60)
    return f"{minutes // 60}:{minutes % 60:02d} h"


def _signed(value: float | None, fmt: str) -> str:
    if value is None:
        return "-"
    sign = "+" if value >= 0 else "-"
    magnitude = abs(value)
    if fmt == "km":
        return f"{sign}{magnitude / 1000:.2f} km"
    if fmt == "h":
        return f"{sign}{hm(magnitude)}"
    return f"{sign}{magnitude:.0f} m"


def _guess(inferred_by: Inference) -> str:
    return "?" if inferred_by is Inference.HEURISTIC else ""
