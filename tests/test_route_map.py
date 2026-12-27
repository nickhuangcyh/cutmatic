"""video-route-map: GPX geometry, legs, climb, GPX checks, overlay drawing (no GPU, no network)."""

import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "media" / "video-route-map" / "scripts"))
gpx = pytest.importorskip("gpx")
terrain = pytest.importorskip("terrain")

LAT0, LON0 = 25.17, 121.53


def make_gpx(tmp_path, track, wpts, name="測試步道（A－B）", times=None):
    pts = "".join(
        f'<trkpt lat="{la:.6f}" lon="{lo:.6f}"><ele>{e}</ele>{f"<time>{times[i]}</time>" if times else ""}</trkpt>'
        for i, (la, lo, e) in enumerate(track))
    wp = "".join(f'<wpt lat="{la:.6f}" lon="{lo:.6f}"><ele>{e}</ele><name>{n}</name></wpt>' for n, la, lo, e in wpts)
    p = tmp_path / "t.gpx"
    p.write_text(f'<?xml version="1.0"?><gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1">'
                 f'<metadata><name>{name}</name></metadata>{wp}<trk><trkseg>{pts}</trkseg></trk></gpx>', encoding="utf-8")
    return p


def test_parse_and_frame_roundtrip(tmp_path):
    p = make_gpx(tmp_path, [(LAT0, LON0, 500), (LAT0 + 0.01, LON0, 600)], [("A", LAT0, LON0, 500)])
    g = gpx.parse(p)
    assert g["name"] == "測試步道（A－B）" and len(g["track"]) == 2 and g["waypoints"][0]["name"] == "A"
    fr = gpx.frame_for(g["track"])
    x, y = fr.xy(LAT0 + 0.01, LON0)
    assert y == pytest.approx(556, rel=0.01)    # half of 0.01° latitude ≈ 556 m north of the centre
    assert fr.latlon(x, y) == pytest.approx((LAT0 + 0.01, LON0))


def test_smooth_path_is_evenly_spaced_and_keeps_ends():
    xy = [(0, 0), (100, 0), (100, 100), (200, 100)]
    p = gpx.smooth_path(xy, step=5)
    gaps = [math.dist(a, b) for a, b in zip(p, p[1:])]
    assert p[0] == (0, 0) and math.dist(p[-1], (200, 100)) < 1e-6
    assert max(gaps[:-1]) == pytest.approx(5, abs=0.05) and min(gaps[:-1]) == pytest.approx(5, abs=0.05)
    assert gpx.cumulative(p)[-1] > 290          # corners rounded, but close to 300 m


def test_nearest_in_order_never_goes_back_on_an_out_and_back():
    path = [(float(i), 0.0) for i in range(11)] + [(float(10 - i), 0.5) for i in range(1, 11)]   # there and back
    marks = [(0, 0), (10, 0), (2, 0.5)]
    idx = [i for i, _ in gpx.nearest_in_order(path, marks)]
    assert idx == [0, 10, 18]                   # the third mark matches the way back, not index 2


def test_climb_ignores_small_wiggles_and_corrected_profile_hits_waypoints():
    up, down = gpx.climb([100, 102, 101, 103, 150, 148, 120])
    assert (up, down) == (50, 30)
    dist = [0, 100, 200, 300]
    prof = gpx.corrected_profile(dist, [800, 900, 950, 900], [(0, 820), (2, 985)])
    assert prof[0] == 820 and prof[2] == 985 and prof[1] == pytest.approx(900 + 27.5)
    assert prof[3] == pytest.approx(935)        # beyond the last waypoint: its correction holds


def test_tile_math_roundtrip():
    x, y = terrain.tile_xy(25.1769, 121.5218, 14)
    assert (int(x), int(y)) == (13722, 7007)
    assert terrain.tile_latlon(x, y, 14) == pytest.approx((25.1769, 121.5218), abs=1e-9)


@pytest.fixture
def hill(monkeypatch):
    """Fake elevation tiles: a 1000 m cone at the summit point, 400 m around it."""
    sx, sy = terrain.tile_xy(LAT0 + 0.005, LON0 + 0.005, 14)

    def fake_fetch(z, x, y, cache, url=None):
        cols = x + (np.arange(256) + 0.5) / 256
        rows = y + (np.arange(256) + 0.5) / 256
        C, R = np.meshgrid(cols, rows)
        d = np.hypot((C - sx) * 2400, (R - sy) * 2400)       # ~m at z14
        return (400 + np.clip(600 - d * 0.6, 0, None)).astype(np.float32)
    monkeypatch.setattr(terrain, "fetch", fake_fetch)


def test_build_model_legs_stats_and_warnings(tmp_path, hill):
    route = pytest.importorskip("route")
    from editkit.paths import Workspace
    track = [(LAT0 + k * 0.0005, LON0 + k * 0.0005, 0) for k in range(21)]      # straight line over the hill
    wpts = [("起點", LAT0, LON0, 400), ("山頂", LAT0 + 0.005, LON0 + 0.005, 1000),
            ("終點", LAT0 + 0.01, LON0 + 0.01, 700)]                           # 終點 really is ~400 m
    g = make_gpx(tmp_path, track, wpts)
    ws = Workspace(tmp_path)
    m = route.build_model(ws, g, None)
    assert [leg["id"] for leg in m["legs"]] == ["route-01", "route-02"]
    assert m["legs"][0]["from"] == "起點" and m["legs"][1]["to"] == "終點"
    assert m["legs"][0]["up"] == pytest.approx(600, abs=40) and m["legs"][0]["down"] < 20
    assert m["title"] == "測試步道"
    assert any("終點" in w and "misplaced" in w for w in m["warnings"])
    assert any("drawn rather than recorded" in w for w in m["warnings"])
    assert not any("山頂" in w for w in m["warnings"])
    with pytest.raises(SystemExit, match="not in the GPX"):
        route.build_model(ws, g, ["起點", "沒有這個"])
    with pytest.raises(SystemExit, match="before"):
        route.build_model(ws, g, ["山頂", "起點"])


def test_slipped_summit_waypoint_is_moved_onto_the_track(tmp_path, hill):
    route = pytest.importorskip("route")
    from editkit.paths import Workspace
    track = [(LAT0 + k * 0.0005, LON0 + k * 0.0005, 0) for k in range(21)]
    wpts = [("起點", LAT0, LON0, 400), ("山頂", LAT0 + 0.0025, LON0 + 0.005, 1000),   # ~280 m south, on the slope
            ("終點", LAT0 + 0.01, LON0 + 0.01, 400)]
    ws = Workspace(tmp_path)
    m = route.build_model(ws, make_gpx(tmp_path, track, wpts), None)
    top = m["waypoints"][1]
    assert top["moved_from"]["distance"] == pytest.approx(280, abs=40)
    assert top["lat"] == pytest.approx(LAT0 + 0.005, abs=0.0004) and top["off_track"] < 10
    assert any("山頂" in w and "moved it" in w for w in m["warnings"])
    assert m["legs"][0]["distance"] == pytest.approx(m["legs"][1]["distance"], rel=0.1)   # split at the real top
    kept = route.build_model(ws, make_gpx(tmp_path, track, wpts), None, snap=False)
    assert "moved_from" not in kept["waypoints"][1]
    assert any("山頂" in w and "misplaced" in w for w in kept["warnings"])


def test_overlay_draws_card_labels_and_profile():
    ov = pytest.importorskip("overlay")
    from editkit import fonts
    route = {"dist": [0, 500, 1000], "elev": [400, 1000, 700], "elev_range": (350, 1050),
             "waypoints": [{"name": "起點", "dist": 0}, {"name": "山頂", "dist": 500}]}
    hud = ov.Overlay(640, 360, fonts.any_font(), route, "zh")
    st = {"card": {"line1": "測試", "title": "起點 → 山頂", "stats": "0.5 km", "alpha": 1.0, "dx": 0},
          "progress": {"d_head": 250, "d_leg0": 0}, "head_elev": 700,
          "labels": [{"x": 300, "y": 200, "name": "山頂", "elev": "1,000 m", "alpha": 1, "emphasis": True, "pulse": 0.5},
                     {"x": 320, "y": 5, "name": "off the top", "elev": "", "alpha": 1, "emphasis": False}]}
    img = hud.draw(st)
    assert img.size == (640, 360)
    a = np.asarray(img)[..., 3]
    assert a[20:60, 20:120].max() > 100        # title card
    assert a[300:340, 200:600].max() > 100     # bottom panel
    frame = np.zeros((360, 640, 3), np.uint8)
    out = ov.composite(frame, img, ov.vignette_mask(640, 360))
    assert out.shape == (360, 640, 3) and out[30:50, 30:100].mean() > 0


def test_prepare_matches_the_apps_distance_and_places_waypoints(tmp_path, capsys):
    route = pytest.importorskip("route")
    from argparse import Namespace

    from editkit.jsonio import write_json
    from editkit.paths import Workspace
    # 1 point every 10 s going north, with ± 4 m of GPS noise sideways
    track = [(LAT0 + k * 0.00005, LON0 + (0.00004 if k % 2 else -0.00004), 100 + k) for k in range(200)]
    times = [f"2026-01-02T01:{k // 6:02d}:{k % 6 * 10:02d}Z" for k in range(200)]
    src = make_gpx(tmp_path, track, [("中點", LAT0, LON0, 5)], times=times)
    before = src.read_bytes()
    write_json(tmp_path / ".edit" / "project.json", {"version": 1, "timezone": "+08:00"})
    write_json(tmp_path / ".edit" / "media" / "index.json", {"version": 1, "media": [
        {"id": "DJI_20260102091500_0007_D", "path": "a.mp4", "creation_time": "2026-01-02T01:15:00+00:00"}]})
    ws, out = Workspace(tmp_path), tmp_path / "out.gpx"
    straight = 199 * 0.00005 * 111.195
    args = Namespace(gpx=str(src), distance=straight, waypoint=["終點=end", "中點=09:10", "山頂=DJI_0007"], out=str(out))
    assert route.cmd_prepare(args, ws) == 0
    raw, g = gpx.parse(src), gpx.parse(out)
    dist = lambda t: gpx.length([(p["lat"], p["lon"]) for p in t]) / 1000  # noqa: E731
    assert dist(raw["track"]) > straight * 1.3 and dist(g["track"]) == pytest.approx(straight, rel=0.03)
    assert [w["name"] for w in g["waypoints"]] == ["中點", "山頂", "終點"]      # walking order; the old 中點 replaced
    assert [w["ele"] for w in g["waypoints"]] == [160, 190, 299]
    assert [p["time"] for p in g["track"]] == [p["time"] for p in raw["track"]] and g["name"] == raw["name"]
    assert src.read_bytes() == before
    with pytest.raises(SystemExit, match="outside the recorded track"):
        route.cmd_prepare(Namespace(**{**vars(args), "waypoint": ["晚上=20:00"]}), ws)
    with pytest.raises(SystemExit, match="recorded GPX itself"):
        route.cmd_prepare(Namespace(**{**vars(args), "out": str(src)}), ws)


def test_stops_split_the_route_and_the_other_waypoints_stay_labels(tmp_path, hill):
    route = pytest.importorskip("route")
    from editkit.paths import Workspace
    track = [(LAT0 + k * 0.0005, LON0 + k * 0.0005, 0) for k in range(21)]
    wpts = [("起點", LAT0, LON0, 400), ("山頂", LAT0 + 0.005, LON0 + 0.005, 1000), ("終點", LAT0 + 0.01, LON0 + 0.01, 400)]
    ws, g = Workspace(tmp_path), make_gpx(tmp_path, track, wpts)
    m = route.build_model(ws, g, None, stops=["起點", "終點"], app_climb=[164, 184])
    assert [(leg["from"], leg["to"]) for leg in m["legs"]] == [("起點", "終點")]
    assert [w["name"] for w in m["waypoints"]] == ["起點", "山頂", "終點"]
    assert (m["up"], m["down"]) == (164, 184) and m["stops"] == ["起點", "終點"]        # the app's total, kept in the plan
    with pytest.raises(SystemExit, match="沒有這個"):
        route.build_model(ws, g, None, stops=["起點", "沒有這個"])
    with pytest.raises(SystemExit, match="walking order"):
        route.build_model(ws, g, None, stops=["終點", "起點"])


def test_altitude_never_dips_below_the_sea_under_a_bridge():
    route = pytest.importorskip("route")
    assert route.above_water([5.0, -13.0, 4.0], [5, None, 4]) == [5.0, 0.0, 4.0]
    assert route.above_water([5.0, -13.0], [-3.0, 5]) == [5.0, -13.0]              # really below sea level


def test_a_voiceover_or_a_borrowed_clip_does_not_make_it_another_days_gpx(tmp_path):
    route = pytest.importorskip("route")
    from editkit.jsonio import write_json
    from editkit.paths import Workspace
    ws = Workspace(tmp_path)

    def clip(k, when, path=None, source="metadata"):
        return {"id": f"C{k}", "path": path or f"C{k}.MP4", "creation_time": when, "creation_time_source": source}
    walk = [clip(k, f"2026-12-24T{6 + k:02d}:10:00+00:00") for k in range(4)]
    other = [clip(8, "2026-12-26T02:00:00+00:00", "voiceover/VO01.m4a"), clip(9, "2026-12-20T02:00:00+00:00"),
             clip(10, "2026-12-27T02:00:00+00:00", source="mtime")]
    write_json(ws.media_index, {"version": 1, "media": walk + other})
    assert len(route.filming_times(ws)) == 5
    track = [(LAT0 + k * 0.001, LON0, 10) for k in range(9)]
    for day, warned in (("24", False), ("10", True)):
        times = [f"2026-12-{day}T{6 + k // 2:02d}:{30 * (k % 2):02d}:00Z" for k in range(9)]
        p = make_gpx(tmp_path, track, [("A", LAT0, LON0, 10), ("B", LAT0 + 0.008, LON0, 10)], times=times)
        got = [w for w in route.track_warnings(gpx.parse(p), track, ws) if "clips were filmed" in w]
        assert bool(got) is warned


@pytest.mark.parametrize("title, counted", [("台北大縱走第八段", False), ("Taipei Grand Trail Section 8", False),
                                            ("七星山主東峰", True)])
def test_a_trail_section_is_not_counted_twice(title, counted):
    route = pytest.importorskip("route")
    assert bool(route.SECTION.search(title)) is not counted
