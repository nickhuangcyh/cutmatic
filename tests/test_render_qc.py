"""video-render + video-qc: planning helpers, and one small end-to-end render."""

import json
import subprocess
import sys
import wave
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "skills" / "media" / "video-render" / "scripts"))
render = pytest.importorskip("render")
sys.path.insert(0, str(REPO / "skills" / "media" / "video-qc" / "scripts"))
qc = pytest.importorskip("qc")

from editkit import audio, ffmpeg, timemap  # noqa: E402


def test_output_size_and_frames():
    assert render.output_size({"width": 3840, "height": 2160}, "roughcut") == (1280, 720)
    assert render.output_size({"width": 1080, "height": 1920}, "roughcut") == (406, 720)
    spans = [{"start": 0.0, "end": 1.01}, {"start": 1.01, "end": 2.0}, {"start": 2.0, "end": 2.01}]
    fs = timemap.frame_spans(spans, 30)
    assert [s["frames"] for s in fs] == [30, 30]          # 2.0-2.01 rounds to zero frames: dropped
    assert sum(s["frames"] for s in fs) == 60
    assert render.fps_arg(29.97) == "30000/1001" and render.fps_arg(25) == "25"


def test_sound_fades_crossfade_on_transitions():
    tl = timemap.normalize({"settings": {}, "clips": [
        {"id": "a", "media": "A", "in": 0, "out": 4},
        {"id": "b", "media": "B", "in": 0, "out": 4, "transition_in": {"type": "xfade", "duration": 0.5}}]})
    f = render.sound_fades(tl)
    assert f["a"][1] == pytest.approx(0.5) and f["b"][0] == pytest.approx(0.5)
    assert f["a"][0] == audio.EDGE_FADE


def _segment_keys(tl, mode, burn_ok):
    fps = tl["settings"]["fps"]
    spans = timemap.frame_spans(timemap.picture_spans(tl), fps)
    return [render.segment_key(mode, s["media"], "fp", {**s, "f0_time": s["f0"] / fps}, 1920, 1080, fps, "", burn_ok,
                               None, []) for s in spans]


def test_a_longer_clip_re_renders_only_itself(monkeypatch):
    """12 clips, the second one made 30 frames longer: every later clip moves, none of them changes."""
    monkeypatch.setattr(render, "encoders", lambda: set())
    fps = 30000 / 1001

    def cut(extra):
        return timemap.normalize({"settings": {"fps": fps}, "clips": [
            {"id": f"c{i}", "media": f"M{i}", "in": 1.0, "out": 3.503 + (extra if i == 1 else 0)} for i in range(12)]})
    before, after = cut(0), cut(30 / fps)
    changed = lambda burn: len(set(_segment_keys(after, "final", burn)) - set(_segment_keys(before, "final", burn)))  # noqa: E731
    assert changed(False) == 1
    assert changed(True) == 11                              # a burned-in timecode does change with the position


def test_lanes_mix_places_and_sums(tmp_path):
    import numpy as np

    def wav(p, value, n):
        with wave.open(str(p), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(render.SR)
            w.writeframes(np.full((n, 2), value, dtype="<i2").tobytes())
    wav(tmp_path / "a.wav", 1000, 100)
    wav(tmp_path / "b.wav", 32000, 100)
    clipped = render.lanes_mix([(50, tmp_path / "a.wav"), (100, tmp_path / "b.wav")], 300, tmp_path / "m.wav", block=64)
    with wave.open(str(tmp_path / "m.wav")) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").reshape(-1, 2)[:, 0]
    assert len(x) == 300 and x[49] == 0 and x[50] == 1000 and x[120] == 32767 and x[160] == 32000 and x[250] == 0
    assert clipped == 2 * 50                               # 50 overlapping frames x 2 channels


def test_qc_parsing_and_allowed_ranges():
    log = ("[blackdetect @ 0x1] black_start:4.0 black_end:5.0 black_duration:1.0\n"
           "[freezedetect @ 0x2] lavfi.freezedetect.freeze_start: 1.5\n"
           "[freezedetect @ 0x2] lavfi.freezedetect.freeze_end: 4.0\n"
           "[freezedetect @ 0x2] lavfi.freezedetect.freeze_start: 9.0\n")
    blacks, freezes = qc.parse_events(log, 10.0)
    assert blacks == [(4.0, 5.0)] and freezes == [(1.5, 4.0), (9.0, 10.0)]
    assert qc.subtract((4.0, 5.0), [[3.9, 5.1]]) == 0
    assert qc.subtract((4.0, 5.0), [[4.0, 4.5]]) == pytest.approx(0.45)
    spans = [{"start": 0, "end": 4.2, "clip": "a"}, {"start": 4.2, "end": 6, "clip": "b"}]
    assert qc.clips_in(spans, 4.0, 5.0) == ["a", "b"]


needs_ffmpeg = pytest.mark.skipif(ffmpeg.find("ffmpeg") is None, reason="ffmpeg not installed")


def _clip(path: Path, video: str, freq: int, dur: float):
    subprocess.run([ffmpeg.require("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", video, "-f", "lavfi", "-i", f"sine=frequency={freq}:sample_rate=48000",
                    "-t", str(dur), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)],
                   check=True)


@needs_ffmpeg
def test_render_then_qc_end_to_end(tmp_path):
    _clip(tmp_path / "a.mp4", "testsrc2=s=640x360:r=30", 440, 4)
    # 2 s of moving picture, then 2 s of black
    _clip(tmp_path / "b.mp4", "testsrc2=s=640x360:r=30,drawbox=t=fill:c=black:enable='gte(t,2)'", 880, 4)
    media = [{"id": n, "path": f"{n}.mp4", "kind": "video", "duration": 4.0, "fingerprint": n,
              "audio": {"codec": "aac", "channels": 1, "sample_rate": 48000}} for n in ("a", "b")]
    edit = tmp_path / ".edit"
    (edit / "media").mkdir(parents=True)
    (edit / "media" / "index.json").write_text(json.dumps({"version": 1, "media": media}))
    tl = {"version": 1, "revision": 3, "settings": {"width": 1280, "height": 720, "fps": 30},
          "lock": {"picture": False, "captions": False}, "scenes": [{"id": "S01", "title": "Start"}],
          "clips": [{"id": "c1", "scene": "S01", "media": "a", "in": 0.5, "out": 3.0},
                    {"id": "c2", "scene": "S01", "media": "b", "in": 1.0, "out": 4.0, "audio": {"j_cut": 0.5}},
                    {"id": "o1", "scene": "S01", "media": "a", "in": 0, "out": 1, "track": "overlay", "at": 0.5}]}
    (edit / "timeline.json").write_text(json.dumps(tl))
    run = lambda script, *a: subprocess.run(  # noqa: E731
        [sys.executable, str(REPO / "skills/media" / script), "--root", str(tmp_path), *a],
        capture_output=True, text=True)
    r = run("video-render/scripts/render.py", "--roughcut", "--jobs", "2")
    assert r.returncode == 0, r.stdout + r.stderr
    side = json.loads((edit / "render" / "roughcut.json").read_text())
    assert side["frames"] == 165 and side["timeline_revision"] == 3          # (2.5 + 3.0) s x 30
    assert [s["clip"] for s in side["spans"]] == ["c1", "o1", "c1", "c2"]

    # the same clip twice is one segment, rendered once
    twice = {**tl, "clips": [{"id": i, "scene": "S01", "media": tl["clips"][0]["media"], "in": 0.0, "out": 1.0}
                             for i in ("t1", "t2")]}
    (edit / "timeline.json").write_text(json.dumps(twice))
    r = run("video-render/scripts/render.py", "--roughcut", "--no-burnin", "--out", str(tmp_path / "twice.mp4"))
    assert r.returncode == 0 and "rendering 1…" in r.stderr, r.stdout + r.stderr
    assert json.loads((tmp_path / "twice.json").read_text())["frames"] == 60
    (edit / "timeline.json").write_text(json.dumps(tl))

    r = run("video-qc/scripts/qc.py")
    report = json.loads((edit / "qc" / "roughcut.json").read_text())
    by = {c["id"]: c for c in report["checks"]}
    assert r.returncode == 1 and not report["passed"]
    assert by["duration"]["passed"] and by["audio_stream"]["passed"] and by["up_to_date"]["passed"]
    black = by["black_frames"]
    assert not black["passed"] and black["events"][0]["clips"] == ["c2"]
    assert 3.4 < black["events"][0]["start"] < 3.6                          # b's black starts at src 2.0 = out 3.5
    assert by["loudness"]["skipped"]


def test_source_timecode_scales_with_speed():
    tc = render.src_timecode(0.5, 1.5)
    assert "(t*1.5+0.500)" in tc and tc.count("%{eif:") == 3


def test_speech_cut_flags_words_in_cuts_and_crossfades():
    tl = timemap.normalize({"settings": {}, "clips": [
        {"id": "a", "media": "A", "in": 4.1, "out": 9.6},
        {"id": "b", "media": "B", "in": 0.0, "out": 3.0, "transition_in": {"type": "xfade", "duration": 0.5}},
        {"id": "c", "media": "A", "in": 12.2, "out": 14.0}]})
    words = {"A": [{"start": 4.14, "end": 4.5, "text": "今天"},      # starts after the in point: fine
                   {"start": 9.2, "end": 9.5, "text": "吧"},          # inside a's 0.5 s crossfade: flagged
                   {"start": 12.0, "end": 12.4, "text": "走"}]}       # clipped by c's in point: flagged
    ev = qc.speech_cuts(tl, words)
    assert [(e["clips"], e["word"], e["edge"]) for e in ev] == [(["a"], "吧", "end"), (["c"], "走", "start")]


def test_speech_cut_ignores_seamless_subshots():
    tl = timemap.normalize({"settings": {}, "clips": [
        {"id": "a", "media": "A", "in": 0.0, "out": 12.6}, {"id": "b", "media": "A", "in": 12.6, "out": 20.0}]})
    assert qc.speech_cuts(tl, {"A": [{"start": 12.4, "end": 12.8, "text": "要"}]}) == []


def test_qc_captions_fail_on_avoid_terms(tmp_path):
    from editkit.paths import Workspace
    edit = tmp_path / ".edit"
    (edit / "captions").mkdir(parents=True)
    timeline = {"version": 1, "revision": 2, "settings": {"width": 640, "height": 360, "fps": 30},
                "scenes": [{"id": "S01", "title": "a"}], "clips": [{"id": "c1", "scene": "S01", "media": "A",
                                                                     "in": 0, "out": 10}]}
    cues = [{"id": "k0001", "start": 1.0, "end": 2.5, "text": "今天跟某某旅行社出發", "words": ["w1"], "clips": ["c1"]},
            {"id": "k0002", "start": 3.0, "end": 4.5, "text": "下雪了", "words": ["w2"]}]
    (edit / "captions" / "cues.json").write_text(json.dumps({"version": 1, "timeline_revision": 2, "cues": cues}))
    (edit / "project.json").write_text(json.dumps({"version": 1, "brief": "x", "avoid_terms": [
        {"term": "某某旅行社", "why": "不提公司名"}]}))
    checks = {c["id"]: c for c in qc.caption_checks(Workspace(tmp_path), timeline,
                                                    timemap.normalize(json.loads(json.dumps(timeline))))}
    c = checks["caption_avoid_terms"]
    assert not c["passed"] and c["owner_skill"] == "video-captions" and c["value"] == 1
    assert c["events"][0]["cue"] == "k0001" and "不提公司名" in c["events"][0]["why"]
    (edit / "project.json").write_text(json.dumps({"version": 1, "brief": "x"}))
    checks = {c["id"]: c for c in qc.caption_checks(Workspace(tmp_path), timeline, timemap.normalize(timeline))}
    assert checks["caption_avoid_terms"]["passed"]


def test_disk_check_stops_a_final_that_does_not_fit(tmp_path, monkeypatch):
    import shutil as sh
    from collections import namedtuple

    from editkit.paths import Workspace
    ws = Workspace(tmp_path)
    gb = 1024 ** 3
    # a 23-min 4K final, nothing cached: ~7.8 GB joined + as much again in segments
    need = render.space_needed(23 * 60, 23 * 60, 2160, "final")
    assert 15 * gb < need < 20 * gb
    assert render.space_needed(0, 23 * 60, 2160, "final") < need / 1.9                 # all segments cached
    cache = tmp_path / ".edit" / "cache" / "render"
    for mode, name in (("preview", "v-a.mp4"), ("final", "v-old.mp4"), ("final", "v-new.mp4")):
        (cache / mode).mkdir(parents=True, exist_ok=True)
        (cache / mode / name).write_bytes(b"x" * 1000)
    ws.render_dir.mkdir(parents=True)
    for name in ("final.part.mp4", "preview.mp4"):
        (ws.render_dir / name).write_bytes(b"x" * 2000)
    Usage = namedtuple("Usage", "total used free")
    monkeypatch.setattr(sh, "disk_usage", lambda p: Usage(500 * gb, 487 * gb, 13 * gb))
    msg = render.disk_problem(ws, "final", need, {cache / "final" / "v-new.mp4"})
    assert msg.startswith("Not enough disk space for the final render") and "13.0 GB free" in msg
    for line in (".edit/cache/render/preview", "1 final segments the current cut no longer uses",
                 ".edit/render/final.part.mp4", "a half-written render", ".edit/render/preview.mp4  "):
        assert line in msg, msg
    assert "--force" in msg
    monkeypatch.setattr(sh, "disk_usage", lambda p: Usage(500 * gb, 400 * gb, 100 * gb))
    assert render.disk_problem(ws, "final", need, set()) is None
