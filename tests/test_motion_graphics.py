"""video-motion-graphics: card planning, GPX numbers, frame-exact placement, and cards drawn
into the preview (with a synthetic alpha card, so no Node.js is needed) checked by video-qc."""

import json
import os
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "skills" / "media" / "video-motion-graphics" / "scripts"
sys.path[:0] = [str(SCRIPTS), str(SCRIPTS / "_shared")]
cards = pytest.importorskip("cards")
from editkit import ffmpeg, gpx, overlays, timemap  # noqa: E402

needs_ffmpeg = pytest.mark.skipif(ffmpeg.find("ffmpeg") is None, reason="ffmpeg not installed")

GPX = """<?xml version="1.0"?>
<gpx xmlns="http://www.topografix.com/GPX/1/1" version="1.1">
  <wpt lat="25.1726" lon="121.5126"><ele>985</ele><name>大屯山西峰</name></wpt>
  <wpt lat="25.2000" lon="121.6000"><ele>500</ele><name>遠方</name></wpt>
  <trk><trkseg>
    <trkpt lat="25.1700" lon="121.5100"><ele>800</ele><time>2026-11-28T02:00:00Z</time></trkpt>
    <trkpt lat="25.1710" lon="121.5110"><ele>850</ele><time>2026-11-28T02:10:00Z</time></trkpt>
    <trkpt lat="25.1720" lon="121.5120"><ele>900</ele><time>2026-11-28T02:20:00Z</time></trkpt>
    <trkpt lat="25.1726" lon="121.5126"><ele>980</ele><time>2026-11-28T02:30:00Z</time></trkpt>
  </trkseg></trk>
</gpx>"""


def _tl():
    return timemap.normalize({"settings": {"width": 640, "height": 360, "fps": 30}, "scenes": [
        {"id": "S01"}, {"id": "S02"}], "clips": [
        {"id": "c1", "scene": "S01", "media": "A", "in": 0, "out": 10},
        {"id": "c2", "scene": "S02", "media": "B", "in": 5, "out": 15}]})


def test_cards_are_checked_against_the_scenes():
    tmpls = cards.templates()
    plan = {"version": 1, "cards": [
        {"id": "P1", "scene": "S01", "at": 2, "title": "二子坪"},
        {"id": "P2", "scene": "S01", "at": 4, "title": "重疊"},                      # P1 still on screen
        {"id": "P3", "scene": "S09", "at": 0, "title": "沒有"},                      # no such scene
        {"id": "P4", "scene": "S02", "at": 9.8, "title": "太晚"},                    # past the scene's end
        {"id": "P5", "scene": "S01", "at": 8, "title": "跨場", "subtitle": "{alt}"},  # unknown field
        {"id": "P6", "scene": "S01", "at": 7.5, "duration": 3, "title": "跨到下一場"}]}
    got, errors, warnings = cards.plan_cards(plan, _tl(), tmpls)
    assert [c["id"] for c in got] == ["P1", "P2", "P6"]
    assert got[0]["at"] == 2 and got[0]["duration"] == tmpls["place"]["duration"]
    text = " | ".join(errors)
    assert "P2: starts while P1" in text and "S09" in text and "P4" in text and "{alt}" in text
    assert any("P6: runs 0.5 s into the next scene" in w for w in warnings)
    assert any("P6" in w for w in warnings)


def test_numbers_come_from_a_named_waypoint(tmp_path):
    (tmp_path / "t.gpx").write_text(GPX)
    g = cards.load_track(tmp_path / "t.gpx")
    card = {"id": "P1", "title": "大屯山西峰", "subtitle": "海拔 {ele} m · 第 {km} km", "at": 1.0, "duration": 4.0}
    values, source, errors, _ = cards.numbers(card, _tl(), {}, g)
    assert not errors and values["ele"] == "985" and source == "GPX waypoint 大屯山西峰"
    assert values["km"] == f"{gpx.along(g['track'])[-1] / 1000:.1f}"
    assert cards.fill(card["subtitle"], values) == f"海拔 985 m · 第 {values['km']} km"


def test_numbers_come_from_the_track_at_the_filming_moment(tmp_path):
    (tmp_path / "t.gpx").write_text(GPX)
    g = cards.load_track(tmp_path / "t.gpx")
    # clip c2 shows B from source 5 s at output 10 s; B was started at 02:14:55Z, so the
    # picture at output 11 s (card at 10 + 1 s) was filmed at 02:15:01 — between 850 and 900 m
    media = {"B": {"creation_time": "2026-11-28T02:14:55+00:00"}}
    card = {"id": "P2", "title": "路上", "subtitle": "海拔 {ele} m", "at": 10.0, "duration": 4.0}
    values, source, errors, _ = cards.numbers(card, _tl(), media, g)
    assert not errors and source.startswith("GPX track at")
    assert values["ele"] == f"{round(850 + 50 * (301 / 600)):d}"
    # filmed long after the recording ended: no guess, a clear error
    late = {"B": {"creation_time": "2026-11-28T05:00:00+00:00"}}
    values, _, errors, _ = cards.numbers(card, _tl(), late, g)
    assert not values and "no recording at the moment" in errors[0] and "大屯山西峰" in errors[0]
    # no GPX at all
    _, _, errors, _ = cards.numbers(card, _tl(), media, None)
    assert "needs a GPX" in errors[0]
    # plain text needs nothing
    assert cards.numbers({**card, "subtitle": "海拔 1120 m"}, _tl(), media, None) == ({}, "", [], [])


def test_a_drawn_track_makes_distances_approximate(tmp_path):
    drawn = [{"lat": 25.0 + i * 0.001, "lon": 121.5, "ele": 100.0, "time": None} for i in range(10)]
    assert gpx.sparse(drawn) == pytest.approx(111, abs=2)                    # a point every ~111 m
    walked = [{"lat": 25.0 + i * 0.0001, "lon": 121.5, "ele": 100.0, "time": None} for i in range(10)]
    assert gpx.sparse(walked) is None                                        # every ~11 m: recorded
    assert not gpx.timed(drawn)                                              # no times: no lookup by time
    (tmp_path / "t.gpx").write_text(GPX)
    g = cards.load_track(tmp_path / "t.gpx")
    two = [{"id": "P1", "subtitle": "第 {km} km"}, {"id": "P2", "subtitle": "海拔 {ele} m"},
           {"id": "P3", "subtitle": "全程 {km} km"}]
    msg = cards.drawn_warning(two, g)                                        # GPX above: ~140 m between points
    assert msg.startswith("P1, P3:") and "approximate" in msg               # one line for every {km}
    assert cards.drawn_warning(two[1:2], g) is None


def _line_gpx(n: int = 21) -> str:
    """A straight track north from 25.0 N, a point every ~111 m, waypoints at both ends and the middle."""
    pts = "".join(f'<trkpt lat="{25.0 + i * 0.001:.3f}" lon="121.5"><ele>{100 + i}</ele></trkpt>' for i in range(n))
    return ('<?xml version="1.0"?><gpx xmlns="http://www.topografix.com/GPX/1/1" version="1.1">'
            '<wpt lat="25.000" lon="121.5"><ele>100</ele><name>起點</name></wpt>'
            f'<wpt lat="{25.0 + (n // 2) * 0.001:.3f}" lon="121.5"><ele>110</ele><name>中點</name></wpt>'
            f'<wpt lat="{25.0 + (n - 1) * 0.001:.3f}" lon="121.5"><ele>120</ele><name>終點</name></wpt>'
            f"<trk><trkseg>{pts}</trkseg></trk></gpx>")


def test_km_follows_the_route_map_scale(tmp_path):
    (tmp_path / "t.gpx").write_text(_line_gpx())
    g = cards.load_track(tmp_path / "t.gpx")
    raw = g["dists"][-1]                                                     # ~2224 m
    half = g["dists"][10]
    # the map's smoothed track is shorter, and not evenly: 1000 m to the middle, 1900 m in all
    plan = {"version": 1, "gpx": "t.gpx", "gpx_sha": cards.gpx_sha(tmp_path / "t.gpx"), "distance": 1900.0,
            "legs": [{"i0": 0, "i1": 50, "distance": 1000.0}, {"i0": 50, "i1": 99, "distance": 900.0}],
            "waypoints": [{"name": "起點", "lat": 25.0, "lon": 121.5, "dist": 0.0},
                          {"name": "中點", "lat": 25.01, "lon": 121.5, "dist": 1000.0},
                          {"name": "終點", "lat": 25.02, "lon": 121.5, "dist": 1900.0}]}
    route = cards.route_scale(plan, g)
    assert cards.to_route(route, 0) == 0 and cards.to_route(route, raw) == pytest.approx(1900)
    assert cards.to_route(route, half) == pytest.approx(1000)
    assert cards.to_route(route, half / 2) == pytest.approx(500)             # linear inside a leg
    assert cards.to_route(route, half + (raw - half) / 2) == pytest.approx(1450)
    # a waypoint the map labels gets the map's number; {total_km} is the map's total
    card = {"id": "P1", "title": "終點", "subtitle": "第 {km} km · 全程 {total_km} km", "at": 1.0, "duration": 4.0}
    values, source, errors, _ = cards.numbers(card, _tl(), {}, g, route)
    assert not errors and values == {"km": "1.9", "total_km": "1.9"} and "as on the route map" in source
    # without a plan: the raw track, as before
    values, source, _, _ = cards.numbers(card, _tl(), {}, g)
    assert values == {"km": f"{raw / 1000:.1f}", "total_km": f"{raw / 1000:.1f}"} and "route map" not in source
    # {total_km} alone needs no waypoint
    only = {**card, "title": "某處", "subtitle": "全程 {total_km} km"}
    assert cards.numbers(only, _tl(), {}, g, route)[:3] == ({"total_km": "1.9"}, "total as on the route map", [])
    assert cards.numbers(only, _tl(), {}, g)[:3] == ({"total_km": f"{raw / 1000:.1f}"}, "GPX track length", [])


def test_route_map_scale_needs_the_same_gpx(tmp_path):
    import graphics
    from editkit.paths import Workspace
    (tmp_path / "t.gpx").write_text(_line_gpx())
    g = cards.load_track(tmp_path / "t.gpx")
    ws = Workspace(tmp_path)
    assert graphics.route_for(ws, tmp_path / "t.gpx", g) == (None, "")     # no route map: raw distances
    plan = {"gpx_sha": cards.gpx_sha(tmp_path / "t.gpx"), "distance": 2000.0,
            "waypoints": [{"name": "終點", "lat": 25.02, "lon": 121.5, "dist": 2000.0}]}
    (tmp_path / ".edit" / "assets" / "route").mkdir(parents=True)
    (tmp_path / ".edit" / "assets" / "route" / "plan.json").write_text(json.dumps(plan))
    route, note = graphics.route_for(ws, tmp_path / "t.gpx", g)
    assert note == "" and route["total"] == 2000.0
    (tmp_path / ".edit" / "assets" / "route" / "plan.json").write_text(json.dumps({**plan, "gpx_sha": "other"}))
    route, note = graphics.route_for(ws, tmp_path / "t.gpx", g)
    assert route is None and "another GPX" in note


def test_the_spoken_arrival_line_is_offered_as_the_card_time():
    spans = {"S06": (266.9, 340.0), "S08": (400.0, 460.0)}
    cues = [{"start": 266.9, "end": 270.1, "text": "前面那邊應該就是擎天崗了", "scene": "S06"},
            {"start": 299.0, "end": 301.5, "text": "水牛在吃草", "scene": "S06"},
            {"start": 301.6, "end": 304.6, "text": "我人現在已經抵達了擎天崗", "scene": "S06"},
            {"start": 304.62, "end": 306.0, "text": "這裡的舊稱是叫嶺頭喦", "scene": "S06"},
            {"start": 417.4, "end": 418.6, "text": "我們現在已經抵達", "scene": "S08"},
            {"start": 418.7, "end": 419.1, "text": "冷水坑了", "scene": "S08"}]
    first_shot = {"id": "P3", "scene": "S06", "at": 294.9, "title": "擎天崗", "waypoint": None}
    hints = cards.arrival_lines([first_shot], cues, spans)
    assert hints == ['P3: the vlogger says "…抵達了擎天崗" at 05:01.6 — at: 34.7 puts the card on that line']
    assert cards.arrival_lines([{**first_shot, "at": 302.2}], cues, spans) == []      # already on the line
    split = {"id": "P4", "scene": "S08", "at": 405.0, "title": "冷水坑"}               # name in the next caption
    assert "at 06:57.4" in cards.arrival_lines([split], cues, spans)[0]
    assert cards.arrival_lines([{**split, "scene": "S06"}], cues, spans) == []        # other scene: nothing
    en = [{"start": 10.0, "end": 12.0, "text": "And we're at Hut Two", "scene": "S06"}]
    hint = cards.arrival_lines([{"id": "P9", "scene": "S06", "at": 280.0, "title": "Hut two"}], en, {"S06": (0.0, 60.0)})
    assert hint and '"…we\'re at Hut Two"' in hint[0]


def test_title_is_a_picture_template_not_a_card():
    assert "title" not in cards.templates() and "title" in cards.templates("asset")
    tmpl = cards.templates("asset")["title"]
    assert tmpl["background"] == "#222222" and tmpl["duration"] == 3.0 and "black" in tmpl["notes"]
    plan = {"version": 1, "cards": [{"id": "T1", "template": "title", "scene": "S01", "at": 1, "title": "問句"}]}
    _, errors, _ = cards.plan_cards(plan, _tl(), cards.templates())
    assert "full-frame picture" in errors[0] and "asset" in errors[0]
    import graphics
    params, errors, _ = graphics.title_params(tmpl, " 能順利登上台北第一高峰嗎？ ", "", None, None)
    assert not errors and params == {"text": "能順利登上台北第一高峰嗎？", "sub": "", "seconds": 3.0,
                                     "background": "#222222"}
    for bg in ("#000000", "#111111"):
        assert "too dark" in graphics.title_params(tmpl, "x", "", None, bg)[1][0]
    assert "#RRGGBB" in graphics.title_params(tmpl, "x", "", None, "black")[1][0]
    assert "--duration" in graphics.title_params(tmpl, "x", "", 20, None)[1][0]
    assert "no --text" in graphics.title_params(tmpl, "  ", "", None, None)[1][0]
    assert graphics.title_params(tmpl, "一" * 30, "", None, None)[2]           # long: warned, shrinks
    assert graphics.text_size("一" * 30) < graphics.text_size("能順利登上台北第一高峰嗎？") == 120


@needs_ffmpeg
def test_title_asset_is_rendered_once_and_registered(tmp_path, monkeypatch):
    import argparse

    import graphics
    from editkit.paths import Workspace
    edit = tmp_path / ".edit"
    edit.mkdir()
    (edit / "timeline.json").write_text(json.dumps({"version": 1, "settings": {"width": 640, "height": 360,
                                                                              "fps": 30000 / 1001}, "clips": []}))
    (edit / "assets").mkdir()
    (edit / "assets" / "index.json").write_text(json.dumps({"version": 1, "assets": [
        {"id": "route-01", "path": ".edit/assets/route/route-01.mp4", "generator": "video-route-map",
         "duration": 5, "fps": 29.97, "width": 640, "height": 360}]}))
    calls = []

    def fake_render(work, fps, fmt_, out, name):                             # stand-in for HyperFrames
        calls.append((work, fmt_))
        html = (work / "index.html").read_text()
        assert "background: #222222" in html and not re.search(r"__[A-Z_]+__", html.split("-->", 1)[1])  # all filled
        assert json.loads((work / "variables.json").read_text())["text"] == "能順利登上台北第一高峰嗎？"
        subprocess.run([ffmpeg.require("ffmpeg"), "-loglevel", "error", "-y", "-f", "lavfi",
                        "-i", f"color=c=0x222222:s=640x360:r={graphics.fps_arg(fps)}", "-f", "lavfi", "-t", "3",
                        "-i", "anullsrc", "-frames:v", "90", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        str(out)], check=True)                                   # with sound: dropped

    monkeypatch.setattr(graphics, "hyperframes", fake_render)
    monkeypatch.setattr(graphics, "npx", lambda: "npx")
    args = argparse.Namespace(id="title-01", template="title", text="能順利登上台北第一高峰嗎？", sub="",
                              duration=None, background=None)
    ws = Workspace(tmp_path)
    assert graphics.cmd_asset(args, ws) == 0 and len(calls) == 1 and calls[0][1] == "mp4"
    index = json.loads((edit / "assets" / "index.json").read_text())["assets"]
    a = next(x for x in index if x["id"] == "title-01")
    assert a["generator"] == "video-motion-graphics" and a["path"] == ".edit/assets/title/title-01.mp4"
    assert (a["width"], a["height"], a["fps"]) == (640, 360, pytest.approx(29.97, abs=0.01)) and a["audio"] is None
    assert a["duration"] == pytest.approx(3.003, abs=0.01) and a["params"]["background"] == "#222222"
    assert any(x["id"] == "route-01" for x in index)                         # others' assets kept
    streams = json.loads(subprocess.run([ffmpeg.require("ffprobe"), "-v", "error", "-show_streams", "-of", "json",
                                         str(tmp_path / a["path"])], capture_output=True, text=True).stdout)["streams"]
    assert [s["codec_type"] for s in streams] == ["video"] and streams[0]["codec_name"] == "h264"
    assert graphics.cmd_asset(args, ws) == 0 and len(calls) == 1             # same text: nothing to do
    args2 = argparse.Namespace(**{**vars(args), "id": "title-02", "sub": "第三段"})
    assert graphics.cmd_asset(args2, ws) == 0 and len(calls) == 2
    ids = [x["id"] for x in json.loads((edit / "assets" / "index.json").read_text())["assets"]]
    assert ids.count("title-01") == 1 and "title-02" in ids                  # both titles kept
    clash = argparse.Namespace(**{**vars(args), "id": "route-01"})
    assert graphics.cmd_asset(clash, ws) == 1 and len(calls) == 2           # refused before rendering


def test_cards_land_on_whole_frames_across_span_edges():
    ov = [{"file": "a.mov", "at": 3.0, "duration": 2.0}, {"file": "b.mov", "at": 9.0, "duration": 1.0}]
    assert overlays.span_cards(ov, 0, 120, 30) == [("a.mov", 90)]            # starts 90 frames in
    assert overlays.span_cards(ov, 120, 180, 30) == [("a.mov", -30), ("b.mov", 150)]
    assert overlays.span_cards(ov, 150, 30, 30) == []                        # ends exactly at 150
    assert overlays.plan_key({"cards": [{"id": "P1", "why": "a"}]}) == overlays.plan_key({"cards": [{"id": "P1", "why": "b"}]})


def _write(path: Path, y: np.ndarray, sr: int = 48000):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(np.stack([y, y], 1), -1, 1) * 32767).astype("<i2").tobytes())


def _box_luma(video: Path, frame: int, w: int = 640) -> float:
    """Darkest luma inside where the test card draws its white box (x 20–220, y 240–340)."""
    raw = subprocess.run([ffmpeg.require("ffmpeg"), "-v", "error", "-i", str(video), "-vf",
                          f"select=eq(n\\,{frame}),scale={w}:-2,crop=180:80:30:250,format=gray",
                          "-frames:v", "1", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    return float(np.frombuffer(raw, np.uint8).min())


@needs_ffmpeg
def test_cards_are_drawn_into_the_preview_and_qc_knows_when_they_are_stale(tmp_path):
    ff = ffmpeg.require("ffmpeg")
    sr = 48000
    t = np.arange(10 * sr) / sr
    _write(tmp_path / "voice.wav", 0.3 * np.sin(2 * np.pi * 220 * t) * (t > 1) * (t < 2.5))
    subprocess.run([ff, "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30",
                    "-i", str(tmp_path / "voice.wav"), "-t", "10", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "pcm_s16le", str(tmp_path / "v.mov")], check=True)
    edit = tmp_path / ".edit"
    _write(edit / "music" / "M0-tone.wav", 0.2 * np.sin(2 * np.pi * 2000 * t))
    (edit / "media").mkdir(parents=True)
    (edit / "media" / "index.json").write_text(json.dumps({"version": 1, "media": [
        {"id": "v", "path": "v.mov", "kind": "video", "duration": 10.0, "fingerprint": "v",
         "audio": {"codec": "pcm_s16le", "channels": 2, "sample_rate": 48000}}]}))
    (edit / "analysis" / "v").mkdir(parents=True)
    (edit / "analysis" / "v" / "transcript.json").write_text(json.dumps({"segments": [{"words": [
        {"id": "w1", "start": 1.0, "end": 2.5, "text": "一"}]}]}))
    tl = {"version": 1, "revision": 2, "settings": {"width": 640, "height": 360, "fps": 30},
          "lock": {"picture": True, "captions": True}, "scenes": [{"id": "S01", "title": "x"}, {"id": "S02", "title": "y"}],
          "clips": [{"id": "c1", "scene": "S01", "media": "v", "in": 0, "out": 4},
                    {"id": "c2", "scene": "S02", "media": "v", "in": 4, "out": 10}],
          "music": [{"block": "M0", "source": "tone", "track": ".edit/music/M0-tone.wav", "at": 0, "in": 0,
                     "out": 10, "duck_under_voice": True}]}
    (edit / "timeline.json").write_text(json.dumps(tl))
    run = lambda script, *a: subprocess.run(  # noqa: E731
        [sys.executable, str(REPO / "skills/media" / script), "--root", str(tmp_path), *a],
        capture_output=True, text=True)
    assert run("audio-master/scripts/mix.py").returncode == 0

    # the director's plan: one card from 3.0 s to 5.0 s, crossing the cut at 4.0 s
    plan = {"version": 1, "cards": [{"id": "P1", "scene": "S01", "at": 3.0, "duration": 2.0,
                                     "title": "測試", "subtitle": "海拔 1120 m", "why": "test"}]}
    (edit / "plan").mkdir(parents=True)
    (edit / "plan" / "graphics.json").write_text(json.dumps(plan, ensure_ascii=False))
    r = run("video-motion-graphics/scripts/graphics.py", "check")
    assert r.returncode == 0 and "P1" in r.stdout and "00:03.0" in r.stdout, r.stdout
    r = run("video-render/scripts/render.py", "--preview")
    assert r.returncode == 1 and "not rendered yet" in r.stdout                  # cards planned, not made

    # stand-in for graphics.py render (HyperFrames needs Node): a 2 s white box with alpha
    card = edit / "graphics" / "P1-test.mov"
    card.parent.mkdir(parents=True)
    subprocess.run([ff, "-loglevel", "error", "-y", "-filter_complex",
                    "color=c=black@0.0:s=640x360:r=30:d=2,format=rgba[bg];color=c=white:s=200x100:r=30:d=2[box];"
                    "[bg][box]overlay=20:240,format=yuva444p10le", "-c:v", "prores_ks", "-profile:v", "4444",
                    str(card)], check=True)
    timeline = json.loads((edit / "timeline.json").read_text())
    timeline["overlays"] = [{"id": "P1", "scene": "S01", "template": "place",
                             "params": {"title": "測試", "subtitle": "海拔 1120 m"},
                             "at": 3.0, "duration": 2.0, "file": ".edit/graphics/P1-test.mov"}]
    (edit / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False))
    (edit / "graphics" / "placement.json").write_text(json.dumps(
        {"version": 1, "plan_key": overlays.plan_key(plan), "overlays_key": overlays.overlays_key(timeline)}))

    r = run("video-render/scripts/render.py", "--preview")
    assert r.returncode == 0 and "1 on-screen cards" in r.stdout, r.stdout + r.stderr
    pv = edit / "render" / "preview.mp4"
    assert _box_luma(pv, 89) < 200                                   # frame before the card
    for f in (90, 119, 120, 149):                                    # first frame, both sides of the cut, last
        assert _box_luma(pv, f) > 220, f
    assert _box_luma(pv, 150) < 200                                  # gone after 2 s
    run("video-qc/scripts/qc.py", str(pv))
    by = {c["id"]: c for c in json.loads((edit / "qc" / "preview.json").read_text())["checks"]}
    assert by["graphics_up_to_date"]["passed"], by["graphics_up_to_date"]

    # the user changes a card's text: render refuses, qc of the old preview says why
    plan["cards"][0]["title"] = "改過"
    (edit / "plan" / "graphics.json").write_text(json.dumps(plan, ensure_ascii=False))
    r = run("video-render/scripts/render.py", "--preview")
    assert r.returncode == 1 and "changed after the cards were rendered" in r.stdout
    run("video-qc/scripts/qc.py", str(pv))
    by = {c["id"]: c for c in json.loads((edit / "qc" / "preview.json").read_text())["checks"]}
    assert not by["graphics_up_to_date"]["passed"] and by["graphics_up_to_date"]["owner_skill"] == "video-motion-graphics"
    # graphics.py render needs the captions lock
    timeline["lock"]["captions"] = False
    (edit / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False))
    r = run("video-motion-graphics/scripts/graphics.py", "render")
    assert r.returncode == 1 and "captions" in r.stdout


def _node_ok() -> bool:
    node = shutil.which("node")
    if not node or not shutil.which("npx"):
        return False
    v = subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip().lstrip("v").split(".")
    return (int(v[0]), int(v[1])) >= (22, 19)


@needs_ffmpeg
@pytest.mark.skipif(not os.environ.get("EDITKIT_TEST_HYPERFRAMES") or not _node_ok(),
                    reason="set EDITKIT_TEST_HYPERFRAMES=1 (needs Node ≥ 22.19; downloads HyperFrames)")
def test_hyperframes_renders_a_place_card_with_alpha(tmp_path):
    import graphics
    card = {"title": "大屯山西峰", "text_subtitle": "海拔 985 m", "duration": 2.5}
    tmpl = cards.templates()["place"]
    graphics.compose(tmpl, card, 1280, 720, graphics.card_font(), tmp_path / "card")
    graphics.render_card(tmp_path / "card", 30000 / 1001, tmp_path / "card.mov")
    info = json.loads(subprocess.run([ffmpeg.require("ffprobe"), "-v", "error", "-show_streams", "-of", "json",
                                      str(tmp_path / "card.mov")], capture_output=True, text=True).stdout)["streams"][0]
    assert info["pix_fmt"].startswith("yuva") and (info["width"], info["height"]) == (1280, 720)
    assert info["r_frame_rate"] == "30000/1001" and abs(int(info["nb_frames"]) - 75) <= 1
    alpha = subprocess.run([ffmpeg.require("ffmpeg"), "-v", "error", "-ss", "1.2", "-i", str(tmp_path / "card.mov"),
                            "-vf", "alphaextract,format=gray", "-frames:v", "1", "-f", "rawvideo", "-"],
                           capture_output=True, check=True).stdout
    a = np.frombuffer(alpha, np.uint8).reshape(720, 1280)
    assert a[:360].max() == 0 and a[360:, :640].max() > 200          # drawn lower left, top half clear


def test_avoid_terms_never_go_on_screen(tmp_path, capsys):
    import argparse

    import graphics
    from editkit.paths import Workspace
    edit = tmp_path / ".edit"
    (edit / "plan").mkdir(parents=True)
    (edit / "assets").mkdir()
    (edit / "timeline.json").write_text(json.dumps({"version": 1, "revision": 1, "settings": {
        "width": 640, "height": 360, "fps": 30}, "lock": {"picture": True, "captions": True},
        "scenes": [{"id": "S01", "title": "a"}, {"id": "S02", "title": "b"}], "clips": [
        {"id": "c1", "scene": "S01", "media": "A", "in": 0, "out": 10},
        {"id": "c2", "scene": "S02", "media": "B", "in": 5, "out": 15}]}))
    (edit / "project.json").write_text(json.dumps({"version": 1, "brief": "x", "avoid_terms": [
        {"term": "某某旅行社", "aliases": ["某某"], "why": "不提公司名"}]}))
    (edit / "plan" / "graphics.json").write_text(json.dumps({"version": 1, "cards": [
        {"id": "P1", "scene": "S01", "at": 1, "title": "金閣寺", "subtitle": "第 1 天 · 午餐"},
        {"id": "P2", "scene": "S02", "at": 1, "title": "某某 集合點", "subtitle": "第 2 天"}]}))
    (edit / "assets" / "index.json").write_text(json.dumps({"version": 1, "assets": [
        {"id": "title-01", "path": ".edit/assets/title/title-01.mp4", "generator": "video-motion-graphics",
         "duration": 3, "fps": 30, "width": 640, "height": 360,
         "params": {"template": "title", "text": "跟著某某去旅行", "sub": "", "seconds": 3, "background": "#222222"}}]}))
    ws = Workspace(tmp_path)
    assert graphics.cmd_check(ws) == 1
    out = capsys.readouterr().out
    assert "ERROR: P2 title: contains 「某某旅行社」 (不提公司名)" in out and "title card title-01" in out
    assert "P1 title" not in out
    args = argparse.Namespace(id="title-02", template="title", text="能順利到嗎？", sub="某某旅行社 主辦",
                              duration=None, background=None)
    assert graphics.cmd_asset(args, ws) == 1 and "--sub: contains 「某某旅行社」" in capsys.readouterr().out


def _photo(path: Path, w: int, h: int, orientation: int | None = None) -> None:
    """A mostly white 'screenshot' with a few dark bars (flat, the worst case for freezedetect).
    With `orientation`, the pixels are stored turned and EXIF says how to stand them up."""
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (w, h), (245, 245, 245))
    d = ImageDraw.Draw(img)
    for i in range(1, 6):
        d.rectangle((w // 8, i * h // 7, w * 7 // 8, i * h // 7 + max(2, h // 40)), fill=(30, 30, 30))
    if orientation:
        img = img.rotate(90, expand=True)                    # stored on its side …
        exif = Image.Exif()
        exif[0x0112] = orientation                           # … 6: rotate 90° clockwise to view
        img.save(path, quality=92, exif=exif)
    else:
        img.save(path, quality=92)


def _gray_frames(video: Path, w: int, h: int) -> np.ndarray:
    raw = subprocess.run([ffmpeg.require("ffmpeg"), "-v", "error", "-i", str(video), "-f", "rawvideo",
                          "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(float)


@needs_ffmpeg
@pytest.mark.parametrize("shape", ["portrait", "landscape"])
def test_photo_asset_is_a_moving_full_frame_shot(tmp_path, capsys, shape):
    import argparse

    import graphics
    from editkit.paths import Workspace
    edit = tmp_path / ".edit"
    (edit / "assets").mkdir(parents=True)
    (edit / "timeline.json").write_text(json.dumps({"version": 1, "settings": {"width": 320, "height": 180,
                                                                              "fps": 30000 / 1001}, "clips": []}))
    (edit / "assets" / "index.json").write_text(json.dumps({"version": 1, "assets": [
        {"id": "title-01", "path": ".edit/assets/title/title-01.mp4", "generator": "video-motion-graphics",
         "duration": 3, "fps": 29.97, "width": 320, "height": 180,
         "params": {"template": "title", "text": "x", "sub": "", "seconds": 3, "background": "#222222"}},
        {"id": "route-01", "path": ".edit/assets/route/route-01.mp4", "generator": "video-route-map",
         "duration": 5, "fps": 29.97, "width": 320, "height": 180}]}))
    img = tmp_path / "IMG_4386.jpg"
    if shape == "portrait":
        _photo(img, 300, 600, orientation=6)                 # a phone screenshot, upright only via EXIF
    else:
        _photo(img, 600, 300)
    args = argparse.Namespace(id="end-01", template="photo", image=str(img), duration=4, motion=None,
                              text=None, sub="", background=None)
    ws = Workspace(tmp_path)
    assert graphics.cmd_asset(args, ws) == 0
    index = json.loads((edit / "assets" / "index.json").read_text())["assets"]
    a = next(x for x in index if x["id"] == "end-01")
    assert a["generator"] == "video-motion-graphics" and a["path"] == ".edit/assets/photo/end-01.mp4"
    assert (a["width"], a["height"], a["fps"], a["audio"]) == (320, 180, pytest.approx(29.97, abs=0.01), None)
    assert a["duration"] == pytest.approx(4.004, abs=0.04) and a["title"] == "照片：IMG_4386.jpg"
    assert a["params"]["image"] == "IMG_4386.jpg" and a["params"]["motion"] == "push"
    assert {x["id"] for x in index} >= {"title-01", "route-01"}  # the others' and own title kept
    out = tmp_path / a["path"]
    info = json.loads(subprocess.run([ffmpeg.require("ffprobe"), "-v", "error", "-show_streams", "-show_format",
                                      "-of", "json", str(out)], capture_output=True, text=True).stdout)
    v = info["streams"][0]
    assert [s["codec_type"] for s in info["streams"]] == ["video"] and v["codec_name"] == "h264"
    assert (v["width"], v["height"], v["r_frame_rate"]) == (320, 180, "30000/1001")
    assert float(info["format"]["duration"]) == pytest.approx(4.0, abs=0.05)

    f = _gray_frames(out, 320, 180)
    assert len(f) == 120 and f[0].mean() < 20 < f[30].mean()    # fades in from black
    diffs = np.abs(np.diff(f[20:], axis=0)).mean(axis=(1, 2))
    assert (diffs > 0).all()                                     # every frame moves: never frozen
    mid = f[60]
    left, centre = mid[40:140, 5:60].mean(), mid[40:140, 140:180].mean()
    if shape == "portrait":                                      # upright: narrow photo, blurred sides
        assert left < 0.75 * centre
    else:                                                        # wide photo reaches the sides
        assert left > 0.75 * centre
    # video-qc's own freeze and black checks find nothing
    qc = sys.modules.get("qc") or _load_qc()
    log = subprocess.run([ffmpeg.require("ffmpeg"), "-hide_banner", "-i", str(out), "-vf",
                          f"blackdetect=d={qc.BLACK_MIN}:pix_th={qc.BLACK_PIX}:pic_th={qc.BLACK_PIC},"
                          f"freezedetect=n={qc.FREEZE_NOISE}:d={qc.FREEZE_MIN}", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    assert qc.parse_events(log, 4.0) == ([], [])

    capsys.readouterr()
    before = out.stat().st_mtime_ns
    assert graphics.cmd_asset(args, ws) == 0 and "unchanged" in capsys.readouterr().out
    assert out.stat().st_mtime_ns == before                     # same photo, same params: nothing to do
    still = argparse.Namespace(**{**vars(args), "duration": 1.5, "motion": "none"})
    assert graphics.cmd_asset(still, ws) == 0 and out.stat().st_mtime_ns != before   # new params: re-made
    a = next(x for x in json.loads((edit / "assets" / "index.json").read_text())["assets"] if x["id"] == "end-01")
    assert a["duration"] == pytest.approx(1.5, abs=0.04) and a["params"]["motion"] == "none"


def _load_qc():
    import importlib.util
    spec = importlib.util.spec_from_file_location("qc", REPO / "skills/media/video-qc/scripts/qc.py")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(REPO / "skills/media/video-qc/scripts/_shared"))
    spec.loader.exec_module(mod)
    sys.modules["qc"] = mod
    return mod


def test_photo_asset_refuses_bad_input(tmp_path, capsys):
    import argparse

    import graphics
    from editkit.paths import Workspace
    (tmp_path / ".edit").mkdir()
    ws = Workspace(tmp_path)
    base = dict(id="end-01", template="photo", image=str(tmp_path / "nope.jpg"), duration=None, motion=None,
                text=None, sub="", background=None)
    assert graphics.cmd_asset(argparse.Namespace(**base), ws) == 1 and "no such file" in capsys.readouterr().out
    assert graphics.cmd_asset(argparse.Namespace(**{**base, "image": None}), ws) == 1
    assert "no --image" in capsys.readouterr().out
    _photo(tmp_path / "a.jpg", 40, 80)
    assert graphics.cmd_asset(argparse.Namespace(**{**base, "image": str(tmp_path / "a.jpg"), "duration": 60}), ws) == 1
    assert "--seconds 60" in capsys.readouterr().out
    assert "photo" in cards.templates("asset") and "photo" not in cards.templates()
