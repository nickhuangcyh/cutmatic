"""video-motion-graphics: card planning, GPX numbers, frame-exact placement, and cards drawn
into the preview (with a synthetic alpha card, so no Node.js is needed) checked by video-qc."""

import json
import os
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
