"""vlog-director levels.py speech: loudness per talking item → suggested gain_db, and --apply into cut.json."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "media" / "vlog-director" / "scripts"))
levels = pytest.importorskip("levels")


def test_suggestion_math():
    assert levels.suggest_gain(-30.0) == 11                 # round(-19 - -30)
    assert levels.suggest_gain(-23.4) == 0                  # within 4.5 LU of the target: left alone
    assert levels.suggest_gain(-23.6) == 5
    assert levels.suggest_gain(-46.0) == 16                 # capped
    assert levels.suggest_gain(None) == 0                   # silent
    assert levels.suggest_gain(-30.0, target=-16, slack=2, max_gain=10) == 10


CUT = {"version": 1, "scenes": [{"id": "S01", "title": "t", "items": [
    {"id": "c001", "say": ["A:s0000"], "why": "quiet selfie"},
    {"id": "c002", "say": ["VO01:s0000"], "why": "voiceover"},
    {"id": "c003", "shot": "B:s001"},
    {"id": "c004", "say": ["A:s0001"], "gain_db": 4},
    {"id": "c005", "shot": "A:s002", "audio": "voice"},
]}], "last_ids": {"c": 5}}

TL = {"clips": [
    {"id": "c001", "media": "A", "in": 1.0, "out": 3.0},
    {"id": "c001-2", "media": "A", "in": 4.0, "out": 5.0},
    {"id": "c001-3", "media": "A", "in": 6.0, "out": 6.2},     # too short to measure
    {"id": "c002", "media": "VO01", "in": 0.0, "out": 5.0},
    {"id": "c003", "media": "B", "in": 0.0, "out": 3.0},
    {"id": "c004", "media": "A", "in": 10.0, "out": 12.0},
    {"id": "c005", "media": "A", "in": 20.0, "out": 23.0},
    {"id": "b001", "media": "B", "in": 0.0, "out": 2.0, "track": "overlay"},
]}

LOUD = {("A", 1.0): -34.0, ("A", 4.0): -28.0, ("VO01", 0.0): -18.0, ("A", 10.0): -32.0, ("A", 20.0): -22.0}


def fake_loud(path, a, b):
    return LOUD[(path.name, a)]


def test_measure_weights_clips_skips_pictures_and_respects_existing_gain():
    rows = {r["id"]: r for r in levels.measure(TL, CUT, lambda m: Path(m), loud=fake_loud)}
    assert set(rows) == {"c001", "c002", "c004", "c005"}           # c003 is a picture item, b001 B-roll
    assert rows["c001"]["lufs"] == pytest.approx(-32.0)            # (2 s × −34 + 1 s × −28) / 3
    assert rows["c001"]["suggest"] == 13
    assert rows["c002"]["suggest"] == 0                            # the voiceover is at the target
    assert rows["c004"]["gain_db"] == 4 and rows["c004"]["still_quiet"]   # −32 + 4 is still too quiet
    assert rows["c005"]["suggest"] == 0


def test_apply_writes_only_missing_gains_and_keeps_the_file_style(tmp_path):
    p = tmp_path / "cut.json"
    p.write_text(json.dumps(CUT, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    done = levels.apply_gains(p, {"c001": 13, "c004": 9, "c002": 0})
    assert done == ["c001"]
    text = p.read_text(encoding="utf-8")
    assert text.startswith('{\n "version": 1')                     # still indent=1, like build.py writes
    cut = json.loads(text)
    items = {it["id"]: it for it in cut["scenes"][0]["items"]}
    assert items["c001"]["gain_db"] == 13 and items["c004"]["gain_db"] == 4 and "gain_db" not in items["c002"]
    assert cut["last_ids"] == {"c": 5}


def test_after_the_first_cut_gains_go_to_the_timeline():
    tl = {"edited": True, "clips": [{"id": "c001-1"}, {"id": "c001-2", "audio": {"gain_db": 3}}, {"id": "c0011"}, {"id": "b001", "track": "overlay"}]}
    assert levels.on_timeline(tl) and not levels.on_timeline({"lock": {"picture": False}})
    assert levels.clip_gains(tl, {"c001": 9, "b001": 5}) == [{"op": "set_clip_audio", "clip": "c001-1", "gain_db": 9}]
    # --replace: the clip whose gain is still off is set again, up or down
    assert [(s["clip"], s["gain_db"]) for s in levels.clip_gains(tl, {"c001": -4}, {"c001"})] == [("c001-1", -4), ("c001-2", -4)]


def test_loud_items_are_turned_down_and_raises_keep_the_peak_under_minus_one():
    assert levels.suggest_gain(-15.0) == -4                 # 4 LU over −19: lowered
    assert levels.suggest_gain(-17.6) == 0                  # within 1.5 LU over: left alone
    assert levels.suggest_gain(-17.4) == -2
    assert levels.suggest_gain(-15.0, lower_over=None) == 0     # --no-lower: the old "only raises"
    assert levels.suggest_gain(-2.0) == -16                 # capped like a raise
    assert levels.suggest_gain(-30.0, peak=-6.0) == 5       # +11 would put the peak at +5 dBFS
    assert levels.suggest_gain(-30.0, peak=-12.0) == 11
    assert levels.suggest_gain(-30.0, peak=-0.5) == 0       # already at the ceiling
    assert levels.suggest_gain(-15.0, peak=-0.1) == -4      # lowering never needs the peak


TL2 = {"clips": [{"id": f"c06{k}", "media": f"M{k}", "in": 0.0, "out": 4.0} for k in range(5)]}
CUT2 = {"version": 1, "scenes": [{"id": "S01", "items": [
    {"id": "c060", "say": ["M0:s0"]},
    {"id": "c061", "say": ["M1:s0"]},
    {"id": "c062", "say": ["M2:s0"], "gain_db": 6},
    {"id": "c063", "say": ["M3:s0"], "gain_db": 3},
    {"id": "c064", "say": ["M4:s0"]},
]}]}
LP = {"M0": (-33.5, -18.0), "M1": (-30.0, -4.0), "M2": (-31.0, -12.0), "M3": (-15.0, -2.0), "M4": (-20.0, -8.0)}


def rows2(**kw):
    return {r["id"]: r for r in levels.measure(TL2, CUT2, lambda m: Path(m), loud=lambda p, a, b: LP[p.name], **kw)}


def test_measure_with_peaks_lowering_and_gains_still_off():
    rows = rows2()
    assert rows["c060"]["suggest"] == 14 and rows["c060"]["peak_db"] == -18.0 and not rows["c060"]["peak_limited"]
    assert rows["c061"]["suggest"] == 3 and rows["c061"]["peak_limited"]      # +11 wanted, the peak allows +3
    assert rows["c062"]["still_quiet"] and rows["c062"]["suggest"] == 11      # −31 + 6 is still too quiet
    assert rows["c062"]["peak_limited"]                                       # +12 wanted, peak −12 allows +11
    assert rows["c063"]["still_loud"] and rows["c063"]["suggest"] == -4       # −15 + 3 = −12: far too loud
    assert rows["c064"]["suggest"] == 0
    assert rows2(lower_over=None)["c063"]["suggest"] == 0


def test_spread_now_and_after_the_suggested_gains():
    rows = list(rows2().values())
    now = levels.spread(rows)
    assert now["db"] == pytest.approx(21.5) and now["loudest"] == "c063" and now["quietest"] == "c060"
    after = levels.spread(rows, {r["id"]: levels.planned_gain(r, replace=True) for r in rows})
    # c060 −19.5, c061 −27 (peak-limited), c062 −20, c063 −19, c064 −20
    assert after["db"] == pytest.approx(8.0) and after["quietest"] == "c061"
    kept = levels.spread(rows, {r["id"]: levels.planned_gain(r) for r in rows})   # without --replace
    assert kept["loudest"] == "c063" and kept["loudest_lufs"] == pytest.approx(-12.0)
    assert levels.spread(rows[:1]) is None


def test_apply_writes_negative_gains_and_replace_overwrites_gains_still_off(tmp_path):
    p = tmp_path / "cut.json"
    p.write_text(json.dumps(CUT2, indent=1) + "\n", encoding="utf-8")
    assert levels.apply_gains(p, {"c060": 14, "c063": -4, "c064": 0}) == ["c060"]     # c063 has a gain already
    assert levels.apply_gains(p, {"c062": 12, "c063": -4}, replace={"c062", "c063"}) == ["c062", "c063"]
    items = {it["id"]: it for it in json.loads(p.read_text(encoding="utf-8"))["scenes"][0]["items"]}
    assert items["c060"]["gain_db"] == 14 and items["c062"]["gain_db"] == 12 and items["c063"]["gain_db"] == -4
    assert "gain_db" not in items["c064"]


def _tone(exe, path, amp):
    subprocess.run([exe, "-v", "error", "-y", "-f", "lavfi", "-i", f"aevalsrc={amp}*sin(2*PI*1000*t):s=48000:d=4",
                    "-c:a", "pcm_s16le", str(path)], check=True)


def test_speech_end_to_end_with_ffmpeg(tmp_path):
    from editkit import ffmpeg

    exe = ffmpeg.find("ffmpeg")
    if not exe:
        pytest.skip("ffmpeg not installed")
    edit = tmp_path / ".edit"
    (edit / "plan").mkdir(parents=True)
    (edit / "media").mkdir()
    _tone(exe, tmp_path / "quiet.wav", 0.02)          # about −37 LUFS
    _tone(exe, tmp_path / "loud.wav", 0.3)            # about −13 LUFS
    lufs, peak = levels.loudness_peak(tmp_path / "loud.wav", 0.0, 4.0)
    assert -16 < lufs < -10 and -12 < peak < -9       # 0.3 of full scale ≈ −10.5 dBFS
    (edit / "media" / "index.json").write_text(json.dumps({"version": 1, "media": [
        {"id": "Q", "path": "quiet.wav"}, {"id": "L", "path": "loud.wav"}]}), encoding="utf-8")
    (edit / "timeline.json").write_text(json.dumps({"version": 1, "clips": [
        {"id": "c001", "media": "Q", "in": 0.0, "out": 3.0}, {"id": "c002", "media": "L", "in": 0.0, "out": 3.0}]}),
        encoding="utf-8")
    cut = {"version": 1, "scenes": [{"id": "S01", "items": [{"id": "c001", "say": ["Q:s0"]}, {"id": "c002", "say": ["L:s0"]}]}]}
    (edit / "plan" / "cut.json").write_text(json.dumps(cut, indent=1), encoding="utf-8")
    os.utime(edit / "timeline.json")
    script = Path(levels.__file__)
    r = subprocess.run([sys.executable, str(script), "speech", "--root", str(tmp_path), "--apply"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "spread now:" in r.stdout and "WARNING: over 6 dB" in r.stdout
    items = {it["id"]: it for it in json.loads((edit / "plan" / "cut.json").read_text(encoding="utf-8"))["scenes"][0]["items"]}
    assert items["c001"]["gain_db"] == 16 and items["c002"]["gain_db"] < -3
