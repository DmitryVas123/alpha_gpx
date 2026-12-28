"""Track geometry for the map (ADR-022): the only response with coordinates."""

import hashlib
import json
import logging
import re
import shutil
import subprocess
import urllib.error
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from alpha.api import create_app
from tests.helpers import DEG_PER_METRE, gpx_doc, trk, trkpt

# Distinctive coordinates, so any leak into another response is findable.
LAT, LON = 47.4321987, 11.6543219
START = datetime(2026, 6, 1, 8, 0, tzinfo=UTC)


def _hike(name: str, metres: float, climb: float) -> bytes:
    n = int(metres / 10)
    points = [
        trkpt(
            LAT + i * 10 * DEG_PER_METRE,
            LON + (i % 7) * 0.00001,
            ele=900 + climb * i / n,
            time=(START + timedelta(seconds=10 * i)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        )
        for i in range(n + 1)
    ]
    return gpx_doc(trk(points, name=name, type_="hiking"))


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    with TestClient(create_app(tmp_path), base_url="http://127.0.0.1") as c:
        for name, metres, climb in (("a", 2000, 300), ("b", 1500, 100)):
            r = c.post(
                "/files",
                params={"filename": f"{name}.gpx"},
                content=_hike(name, metres, climb),
            )
            assert r.status_code == 201, r.text
            track_id = r.json()["tracks"][0]["id"]
            c.patch(f"/tracks/{track_id}", json={"kind": "activity"})
        yield c


def test_geometry_matches_the_profile(client: TestClient) -> None:
    g = client.get("/tracks/1/geometry").json()
    assert g["track"]["id"] == 1
    (part,) = g["parts"]
    assert len(part["lat_deg"]) == len(part["lon_deg"]) == len(part["distance_m"])
    assert 2 <= g["point_count"] < g["point_count_raw"]  # simplified
    assert part["lat_deg"][0] == pytest.approx(LAT, abs=1e-6)
    west, south, east, north = g["bbox_deg"]
    eps = 1e-6  # coordinates are rounded to 6 decimals (~0.1 m)
    assert west - eps <= LON <= east + eps and south - eps <= LAT <= north + eps
    profile = client.get("/tracks/1").json()["profile"]
    assert part["distance_m"][-1] == pytest.approx(
        profile[-1]["end_distance_m"], abs=0.1
    )
    tight = client.get("/tracks/1/geometry", params={"tolerance_m": 0}).json()
    assert tight["point_count"] >= g["point_count"]


def test_geometry_errors(client: TestClient) -> None:
    assert client.get("/tracks/99/geometry").status_code == 404
    bad = client.get("/tracks/1/geometry", params={"tolerance_m": -1})
    assert (bad.status_code, bad.json()["error"]["code"]) == (422, "INVALID_PARAMS")


# The responses that carry coordinates, each with its decision record.
WITH_COORDINATES = {
    "/tracks/{track_id}/geometry": "ADR-022",
    "/tracks/{track_id}/export.gpx": "ADR-031, a download the user asks for",
    "/map/tracks": "ADR-049",
}
# Responses that are not JSON; their own tests check them for coordinates.
NOT_JSON = {"/export.zip": "test_data_export"}
PATH_VALUES = {
    "track_id": "1",
    "trip_id": "1",
    "stretch_id": "1",
    "dataset": "COP30",
}
# Routes that cannot answer with data here; every other route must give 200,
# so the check reads real responses, not error messages.
NOT_200 = {
    "/tracks/{track_id}/activity-suggestions": 409,  # track 1 is no plan
    "/tracks/{track_id}/paths": 409,  # no OpenStreetMap data
    "/comparisons/paths": 409,  # no OpenStreetMap data
    "/tracks/{track_id}/dem/{dataset}": 409,  # no terrain-model profile
}
QUERIES = {
    "/tracks/{track_id}/stretch": "from_m=0&to_m=500",
    "/alternatives": "ids=1,2",
    "/comparisons": "a=1&b=2",
    "/comparisons/paths": "a=1&b=2",
    "/comparisons/explanation": "a=1&b=2",
    "/tracks/{track_id}/explanation": "topic=scenarios",
}


def test_no_other_response_contains_coordinates(
    client: TestClient,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Exit criterion of Phase 9, kept for every route since Phase 21:
    coordinates leave only through the responses in WITH_COORDINATES. The
    list of routes comes from the app, so a new route is checked without
    being added here."""

    def no_network(*args: object, **kwargs: object) -> None:
        raise urllib.error.URLError("no network in tests")

    monkeypatch.setattr("urllib.request.urlopen", no_network)
    lat_text, lon_text = f"{LAT:.3f}", f"{LON:.3f}"
    caplog.set_level(logging.INFO)
    assert client.post("/trips", json={"name": "t"}).status_code == 201
    assert (
        client.post("/trips/1/days", json={"activity_track_id": 2}).status_code == 201
    )
    saved = client.post(
        "/stretches", json={"track_id": 1, "from_m": 0, "to_m": 500, "name": "s"}
    )
    assert saved.status_code == 201, saved.text
    assert lat_text not in saved.text and lon_text not in saved.text
    routes = client.app.openapi()["paths"]  # type: ignore[attr-defined]
    gets = [path for path, ops in routes.items() if "get" in ops]
    assert set(WITH_COORDINATES) | set(NOT_JSON) <= set(gets)
    checked = []
    for route in gets:
        if route in WITH_COORDINATES or route in NOT_JSON:
            continue
        path = route.format(**PATH_VALUES)
        if route in QUERIES:
            path += "?" + QUERIES[route]
        response = client.get(path)
        assert response.status_code == NOT_200.get(route, 200), (path, response.text)
        text = json.dumps(response.json())
        assert lat_text not in text and lon_text not in text, path
        checked.append(route)
    assert len(checked) >= 30
    client.get("/tracks/1/geometry")
    client.get("/map/tracks")
    # The other file with coordinates, on request (ADR-031): not logged either.
    client.patch("/tracks/1", json={"kind": "planned"})
    assert client.get("/tracks/1/export.gpx").status_code == 200
    logged = caplog.text
    assert lat_text not in logged and lon_text not in logged


def test_lines_of_all_tracks(client: TestClient) -> None:
    body = client.get("/map/tracks").json()
    assert body["spacing_m"] == 25.0
    assert [t["id"] for t in body["tracks"]] == [1, 2]
    # 2000 m and 1500 m due north (plus a few metres of zigzag): about 81
    # and 61 points at 25 m, both ends included.
    counts = [len(t["parts"][0]["lat_deg"]) for t in body["tracks"]]
    assert 81 <= counts[0] <= 83 and 61 <= counts[1] <= 63
    assert body["track_count"] == 2 and body["point_count"] == sum(counts)
    first = body["tracks"][0]["parts"][0]
    assert first["lat_deg"][0] == pytest.approx(LAT, abs=1e-5)
    west, south, east, north = body["bbox_deg"]
    assert south == pytest.approx(LAT, abs=1e-5) and west <= LON <= east
    assert north == pytest.approx(LAT + 2000 * DEG_PER_METRE, abs=1e-4)
    coarse = client.get("/map/tracks", params={"spacing_m": 200}).json()
    assert coarse["point_count"] < body["point_count"] / 6
    for bad in (5, 500):
        r = client.get("/map/tracks", params={"spacing_m": bad})
        assert r.status_code == 422
        assert r.json()["error"]["code"] == "INVALID_PARAMS"


def test_lines_without_tracks(tmp_path: Path) -> None:
    with TestClient(create_app(tmp_path), base_url="http://127.0.0.1") as c:
        body = c.get("/map/tracks").json()
    assert body["tracks"] == [] and body["bbox_deg"] is None


# --- static files and the offline basemap --------------------------------------

STATIC = Path(__file__).resolve().parents[2] / "src" / "alpha" / "api" / "static"


def test_map_files_are_served_locally(client: TestClient) -> None:
    js = client.get("/static/vendor/maplibre-gl/maplibre-gl.mjs")
    assert js.status_code == 200
    assert js.headers["content-type"].startswith("text/javascript")
    assert client.get("/static/map.js").status_code == 200
    font = "/static/vendor/basemaps-assets/fonts/Noto Sans Regular/0-255.pbf"
    assert client.get(font).status_code == 200


def _page_files() -> list[Path]:
    """ALPHA's own page files (not the vendored libraries)."""
    files = [STATIC / "index.html", STATIC / "app.css", STATIC / "map.js"]
    return files + sorted((STATIC / "js").glob("*.js"))


def test_page_and_map_module_load_nothing_from_the_internet() -> None:
    for path in _page_files():
        name = path.name
        text = path.read_text(encoding="utf-8")
        assert not re.search(
            r"""(?:src|href|from|import)\s*=?\s*\(?\s*["']https?://""", text
        ), name
        assert not re.search(r"""fetch\(\s*["'`]https?://""", text), name
        assert "innerHTML" not in text, name
        assert "outerHTML" not in text and "insertAdjacentHTML" not in text, name
        assert not re.search(r"""url\(\s*["']?https?://""", text), name
        assert "@import" not in text, name


def test_vendored_files_match_the_manifest() -> None:
    manifest = json.loads((STATIC / "vendor" / "MANIFEST.json").read_text("utf-8"))
    for path, digest in manifest["files"].items():
        data = (STATIC / "vendor" / path).read_bytes()
        assert hashlib.sha256(data).hexdigest() == digest, path


def test_basemap_is_optional_and_served_with_ranges(
    client: TestClient, tmp_path: Path
) -> None:
    assert client.get("/map/info").json()["basemap"] is False
    missing = client.get("/map/basemap.pmtiles")
    assert (missing.status_code, missing.json()["error"]["code"]) == (
        404,
        "BASEMAP_MISSING",
    )
    (tmp_path / "map").mkdir()
    (tmp_path / "map" / "basemap.pmtiles").write_bytes(bytes(range(256)) * 4)
    info = client.get("/map/info").json()
    assert info["basemap"] is True and "OpenStreetMap" in info["attribution"]
    part = client.get("/map/basemap.pmtiles", headers={"Range": "bytes=10-19"})
    assert part.status_code == 206 and part.content == bytes(range(10, 20))


def test_glyph_url_tokens_stay_literal() -> None:
    """new URL() percent-encodes braces, which MapLibre rejects (live finding)."""
    text = (STATIC / "map.js").read_text(encoding="utf-8")
    assert '"{fontstack}/{range}.pbf"' in text
    assert not re.search(r"new URL\([^)]*\{fontstack\}", text)


def test_path_colours_are_defined_in_both_themes() -> None:
    """The map colours path type and surface with fixed page tokens (ADR-025)."""
    css = (STATIC / "app.css").read_text(encoding="utf-8")
    light, dark = css.split("@media (prefers-color-scheme: dark)", 1)
    paths = (STATIC / "js" / "paths.js").read_text(encoding="utf-8")
    used = set(re.findall(r'"(--[ps]-[a-z]+)"', paths))
    assert {"--p-path", "--p-track", "--s-unpaved", "--p-none"} <= used
    for token in used:
        assert f"{token}:" in light and f"{token}:" in dark, token
    assert "colourTrack" in paths
    assert "export async function colourTrack" in (STATIC / "map.js").read_text("utf-8")


def test_every_colour_token_of_the_modules_is_defined() -> None:
    """Colours come from fixed tokens in app.css, in light and dark mode."""
    css = (STATIC / "app.css").read_text(encoding="utf-8")
    light, dark = css.split("@media (prefers-color-scheme: dark)", 1)
    used: set[str] = set()
    for path in sorted((STATIC / "js").glob("*.js")):
        used |= set(re.findall(r'"(--[a-z]-[a-z]+)"', path.read_text("utf-8")))
    assert {"--e-easy", "--e-hard", "--e-none", "--p-path"} <= used
    for token in used:
        assert f"{token}:" in light and f"{token}:" in dark, token


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_page_scripts_parse(tmp_path: Path) -> None:
    """Syntax check of every page module (ES modules: checked as .mjs)."""
    for path in _page_files():
        if path.suffix != ".js":
            continue
        module = tmp_path / f"{path.stem}.mjs"
        module.write_text(path.read_text("utf-8"), "utf-8")
        result = subprocess.run(
            ["node", "--check", str(module)], capture_output=True, text=True
        )
        assert result.returncode == 0, f"{path.name}: {result.stderr}"


def test_hiding_the_ends_and_the_box_of_the_shown_tracks(tmp_path: Path) -> None:
    """js/lines.js (Phase 21.2): the ends of the whole track are left out
    by whole points (n points = n x spacing metres along the way), as much
    at each end as endCut_m gives for the track."""
    lines_js = (STATIC / "js" / "lines.js").resolve().as_uri()
    script = tmp_path / "check.mjs"
    script.write_text(
        f"""import {{ endCut_m, shownBbox, withoutEnds }} from "{lines_js}";
const part = (first, n) => ({{ lat_deg: [...Array(n).keys()].map((i) => first + i),
  lon_deg: [...Array(n).keys()].map((i) => -(first + i)) }});
const lats = (parts) => parts && parts.map((p) => p.lat_deg);
console.log(JSON.stringify({{
  one: lats(withoutEnds([part(0, 50)], 20)),
  two: lats(withoutEnds([part(0, 15), part(100, 30)], 20)),
  short: withoutEnds([part(0, 41)], 20),
  just: lats(withoutEnds([part(0, 42)], 20)),
  none: lats(withoutEnds([part(0, 3)], 0)),
  box: shownBbox({{ tracks: [{{ id: 1, parts: [part(0, 3)] }},
    {{ id: 2, parts: [part(10, 2)] }}] }}, new Set([2])),
  empty: shownBbox({{ tracks: [{{ id: 1, parts: [part(0, 3)] }}] }}, new Set()),
  cuts: [...Array(500).keys()].map((i) => endCut_m(i + 1)),
  again: endCut_m(17) === endCut_m(17),
}}));
""",
        "utf-8",
    )
    result = subprocess.run(["node", str(script)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    out = json.loads(result.stdout)
    assert out["one"] == [list(range(20, 30))]
    # 15 points of the first part and 5 of the second at the start, the last
    # 20 of the second at the end.
    assert out["two"] == [list(range(105, 110))]
    assert out["short"] is None
    assert out["just"] == [[20, 21]]
    assert out["none"] == [[0, 1, 2]]
    assert out["box"] == [-11, 10, -10, 11]
    assert out["empty"] is None
    # UX review 21.4: 400 to 900 m, fixed per track, and spread over the range.
    cuts = out["cuts"]
    assert all(isinstance(c, int) and 400 <= c <= 900 for c in cuts)
    assert out["again"]
    assert len(set(cuts)) > 250
    assert min(cuts) < 450 and max(cuts) > 850


def test_page_modules_import_what_exists() -> None:
    """Every relative import names an existing file and exported names."""
    exported: dict[Path, set[str]] = {}
    for path in _page_files():
        if path.suffix == ".js":
            text = path.read_text("utf-8")
            names = set(
                re.findall(
                    r"export\s+(?:async\s+)?(?:function|const|let|class)\s+([\w$]+)",
                    text,
                )
            )
            for group in re.findall(r"export\s*\{([^}]*)\}", text):
                names |= {
                    n.split(" as ")[-1].strip() for n in group.split(",") if n.strip()
                }
            exported[path.resolve()] = names
    for path in _page_files():
        if path.suffix != ".js":
            continue
        text = path.read_text("utf-8")
        for target in re.findall(r"""(?:from|import\()\s*["'](\.[^"']+)["']""", text):
            if "/vendor/" in target:
                continue
            assert (path.parent / target).resolve() in exported, (
                f"{path.name}: {target}"
            )
        for group, target in re.findall(
            r"import\s*\{([^}]*)\}\s*from\s*\"(\.[^\"]+)\"", text, re.S
        ):
            names = exported[(path.parent / target).resolve()]
            for name in (n.split(" as ")[0].strip() for n in group.split(",")):
                assert not name or name in names, f"{path.name}: {name} from {target}"


def test_page_files_are_served(client: TestClient) -> None:
    for path in _page_files():
        url = "/static/" + path.relative_to(STATIC).as_posix()
        response = client.get(url)
        assert response.status_code == 200, url
        if path.suffix == ".js":
            assert response.headers["content-type"].startswith("text/javascript"), url
        assert response.headers["cache-control"] == "no-cache", url  # no stale modules
    vendor = client.get("/static/vendor/maplibre-gl/maplibre-gl.mjs")
    assert "cache-control" not in vendor.headers
    assert client.get("/").headers["cache-control"] == "no-cache"
