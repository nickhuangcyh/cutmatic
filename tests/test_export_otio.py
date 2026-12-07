"""video-export-otio: the neutral edit (frames, tracks, transitions, sound windows), the three
writers read back frame for frame, the picture against the renderer's, and one export of
real (synthetic) files with source timecode."""

import copy
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "skills" / "media" / "video-export-otio" / "scripts"
sys.path[:0] = [str(SCRIPTS), str(SCRIPTS / "_shared")]
pytest.importorskip("opentimelineio")
import readback  # noqa: E402
import to_fcpxml  # noqa: E402
import to_otio  # noqa: E402
import to_xmeml  # noqa: E402
from editkit import audio, edl, ffmpeg, timemap  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

needs_ffmpeg = pytest.mark.skipif(ffmpeg.find("ffmpeg") is None, reason="ffmpeg not installed")
RATE = Fraction(30000, 1001)


def test_drop_frame_timecode_round_trips():
    for tc in ("00:00:00;00", "00:00:59;29", "00:01:00;02", "00:10:00;00", "23:13:24;18", "01:00:00;00"):
        n, drop = edl.tc_to_frames(tc, RATE)
        assert drop and edl.frames_to_tc(n, RATE, True) == tc
    assert edl.tc_to_frames("00:01:00;02", RATE)[0] == 1800          # ;00 and ;01 do not exist at minute 1
    assert edl.tc_to_frames("00:10:00;00", RATE)[0] == 17982
    assert edl.tc_to_frames("01:00:00:00", Fraction(25)) == (90000, False)
    assert edl.rate_of(29.97) == RATE and edl.rate_of(25) == 25 and edl.rate_of(59.94) == Fraction(60000, 1001)


def test_stack_puts_later_overlaps_on_top():
    It = edl.Item
    a, b, c = It("a", "m", 0, 30, 0), It("b", "m", 20, 30, 0), It("c", "m", 60, 10, 0)
    assert [[i.name for i in lane] for lane in edl.stack([a, b, c], on_top=True)] == [["a", "c"], ["b"]]
    d = It("d", "m", 25, 2, 0)                                       # overlaps b (lane 1) -> lane 2
    assert [[i.name for i in lane] for lane in edl.stack([a, b, d], on_top=True)] == [["a"], ["b"], ["d"]]
    assert [[i.name for i in lane] for lane in edl.stack([a, b, d], on_top=False)] == [["a"], ["b"], ["d"]]


# ------------------------------------------------------------------ a workspace with stand-in media

TIMELINE = {
    "version": 1, "revision": 3,
    "settings": {"width": 1920, "height": 1080, "fps": 29.97},
    "lock": {"picture": True, "captions": True},
    "scenes": [{"id": "S01", "title": "出發"}, {"id": "S02", "title": "山頂"}],
    "clips": [
        {"id": "c1", "scene": "S01", "media": "A", "in": 1.0, "out": 5.0},
        {"id": "c2", "scene": "S01", "media": "B", "in": 10.0, "out": 14.0,
         "audio": {"role": "voice", "j_cut": 0.5}},
        {"id": "c3", "scene": "S02", "media": "A", "in": 20.0, "out": 26.0,
         "transition_in": {"type": "xfade", "duration": 0.5}, "audio": {"role": "voice", "l_cut": 0.3}},
        {"id": "c4", "scene": "S02", "media": "B", "in": 30.0, "out": 33.0, "transition_in": {"type": "dip_black",
                                                                                           "duration": 0.4},
         "audio": {"role": "ambience", "gain_db": -6}},
        {"id": "b1", "track": "overlay", "media": "B", "in": 2.0, "out": 4.0, "at": 1.0, "audio": {"role": "mute"}},
        {"id": "b2", "track": "overlay", "media": "A", "in": 40.0, "out": 41.0, "at": 2.5,
         "audio": {"role": "ambience"}},
        {"id": "b3", "track": "overlay", "media": "B", "in": 50.0, "out": 52.0, "at": 9.0}],
    "music": [{"block": "M0", "track": ".edit/music/M0.wav", "at": 0.0, "in": 2.0, "out": 8.0, "gain_db": -3},
              {"block": "M1", "track": ".edit/music/M1.wav", "at": 5.0, "in": 0.0, "out": 9.0}],
    "overlays": [{"id": "P1", "scene": "S02", "template": "place", "params": {"title": "七星山"},
                  "at": 8.5, "duration": 4.0, "file": ".edit/graphics/P1.mov"}],
    "markers": [{"at": 12.0, "chapter": "山頂到了"}],
}

FAKE = {  # id -> (rate, seconds, timecode frames, channels, alpha)
    "A": (RATE, 120, 0, 2, False), "B": (RATE, 120, 1801, 2, False), "mix": (None, 20, 0, 2, False),
    "music-M0": (None, 60, 0, 2, False), "music-M1": (None, 60, 0, 2, False), "card-P1": (RATE, 4, 0, 0, True)}


def fake_prober(mid, path):
    rate, secs, tc, ch, alpha = FAKE[mid]
    return edl.Media(id=mid, path=path, rate=rate, seconds=Fraction(secs), tc_frames=tc, tc_drop=bool(rate),
                     width=1920 if rate else 0, height=1080 if rate else 0, channels=ch, alpha=alpha)


def make_ws(root: Path, timeline=None, mix=True) -> Workspace:
    ws = Workspace(root)
    tl = copy.deepcopy(timeline or TIMELINE)
    for rel in ("A.mp4", "B.mp4", ".edit/music/M0.wav", ".edit/music/M1.wav", ".edit/graphics/P1.mov",
                ".edit/audio/mix.wav"):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).touch()
    (root / ".edit/media").mkdir(parents=True, exist_ok=True)
    (root / ".edit/media/index.json").write_text(json.dumps({"version": 1, "media": [
        {"id": "A", "path": "A.mp4", "kind": "video"}, {"id": "B", "path": "B.mp4", "kind": "video"}]}))
    (root / ".edit/timeline.json").write_text(json.dumps(tl, ensure_ascii=False))
    if mix:
        norm = timemap.normalize(copy.deepcopy(tl))
        (root / ".edit/audio/mix.json").write_text(json.dumps({
            "version": 1, "file": ".edit/audio/mix.wav", "timeline_revision": tl["revision"],
            "audio_key": audio.audio_key(norm), "measured": {}}))
    return ws


def test_main_track_is_cut_to_cut_with_transitions_on_the_cuts(tmp_path):
    e = edl.build(make_ws(tmp_path), "t", prober=fake_prober)
    v1 = e.tracks[0]
    assert [i.name for i in v1.items] == ["c1", "c2", "c3", "c4"]
    for a, b in zip(v1.items, v1.items[1:]):
        assert a.end == b.start                                     # no gaps, no overlaps
    assert [(t.was, t.length) for t in v1.transitions] == [("xfade", 14), ("dip_black", 12)]
    for t in v1.transitions:
        inc = next(i for i in v1.items if i.name == t.clip)
        assert t.cut == inc.start and t.start == t.cut - t.length // 2
    c3 = v1.items[2]
    # c3 starts 0.5 s before c2 ends; the cut is in the middle, so c3 begins 7 frames into its source
    assert c3.src == round(20 * RATE) + 7
    assert e.frames == round(Fraction("16.1") * RATE)               # 4 + 4 + 6 + 3 - 0.5 - 0.4 s
    assert any("dip_black" in w and "cross dissolve" in w for w in e.warnings)


def test_picture_matches_the_renderer_frame_for_frame(tmp_path):
    ws = make_ws(tmp_path)
    e = edl.build(ws, "t", prober=fake_prober)
    tl = timemap.normalize(json.loads(ws.timeline.read_text()))
    trans = [(t.start, t.start + t.length) for t in e.tracks[0].transitions]

    def ours(f):
        hit = None
        for t in e.video():
            if t.role == "cards":
                continue
            for it in t.items:
                if it.start <= f < it.end:
                    hit = (it.media, it.src + f - it.start)
        return hit

    checked = 0
    for s in timemap.picture_spans(tl):
        for f in range(round(Fraction(str(s["start"])) * RATE), round(Fraction(str(s["end"])) * RATE)):
            if any(a <= f < b for a, b in trans):                   # the render cuts where we dissolve
                continue
            want = None if s["clip"] is None else (s["media"], round(Fraction(str(s["src_in"])) * RATE) +
                                                   f - round(Fraction(str(s["start"])) * RATE))
            assert ours(f) == want, f"frame {f}"
            checked += 1
    assert checked > 400


def test_sound_tracks_mix_plays_stems_muted(tmp_path):
    e = edl.build(make_ws(tmp_path), "t", prober=fake_prober)
    by = {t.name: t for t in e.audio()}
    assert list(by) == ["Mix", "Voice 1", "Voice 2", "Ambience", "Music 1", "Music 2"]
    assert by["Mix"].enabled and not any(t.enabled for n, t in by.items() if n != "Mix")
    voice = {i.name: i for t in e.audio() if t.role == "voice" for i in t.items}
    c2 = e.tracks[0].items[1]
    assert voice["c2"].start == c2.start - 15 and voice["c2"].src == round(10 * RATE) - 15   # J cut 0.5 s
    assert [i.name for i in by["Voice 1"].items] == ["c1", "c3"]       # c2's J cut overlaps c1
    assert [i.name for i in by["Voice 2"].items] == ["c2"]
    amb = {i.name: i for i in by["Ambience"].items}
    assert set(amb) == {"c4", "b2"} and amb["c4"].gain_db == -6
    m0 = by["Music 1"].items[0]
    assert (m0.name, m0.start, m0.src, m0.length, m0.gain_db) == ("M0", 0, 60, 180, -3)
    assert [i.name for i in by["Music 2"].items] == ["M1"]
    assert all(i.end <= e.frames for t in e.tracks for i in t.items)
    assert e.mix and e.markers[0].name == "S01 出發" and e.markers[-1].name == "山頂到了"
    cards = [t for t in e.video() if t.role == "cards"]
    assert len(cards) == 1 and cards[0].items[0].media == "card-P1"


def test_without_a_current_mix_the_stems_play(tmp_path):
    ws = make_ws(tmp_path)
    side = json.loads((tmp_path / ".edit/audio/mix.json").read_text())
    side["audio_key"] = "stale"
    (tmp_path / ".edit/audio/mix.json").write_text(json.dumps(side))
    e = edl.build(ws, "t", prober=fake_prober)
    assert not e.mix and "Mix" not in [t.name for t in e.audio()]
    assert all(t.enabled for t in e.audio())
    assert any("out of date" in w for w in e.warnings)


@pytest.mark.parametrize("kind,writer", [("otio", to_otio), ("fcpxml", to_fcpxml), ("xml", to_xmeml)])
def test_each_file_reads_back_as_the_edit(tmp_path, kind, writer):
    e = edl.build(make_ws(tmp_path), "測試 vlog", prober=fake_prober)
    path = writer.write(e, tmp_path / f"t.{kind}")
    assert readback.check(e, kind, path) == []
    # and a wrong file is caught
    e.tracks[1].items[0].src += 1
    assert readback.check(e, kind, path)


def test_fcpxml_structure(tmp_path):
    e = edl.build(make_ws(tmp_path), "測試", prober=fake_prober)
    root = ET.parse(to_fcpxml.write(e, tmp_path / "t.fcpxml")).getroot()
    assert root.get("version") == "1.10"
    seq = root.find("./event/project/sequence")
    assert seq.get("tcFormat") == "DF" and seq.get("duration") == to_fcpxml.t(e.seconds(e.frames))
    spine = seq.find("spine")
    kids = [k.tag for k in spine]
    assert kids.count("transition") == 2 and kids[0] == "asset-clip"
    assert all(c.get("srcEnable") == "video" for c in spine.findall("asset-clip"))
    b = next(a for a in root.iter("asset") if a.get("name") == "B.mp4")
    assert b.get("start") == to_fcpxml.t(Fraction(1801) / RATE)        # source timecode
    effect = root.find("./resources/effect")
    assert effect.get("uid") == to_fcpxml.CROSS_DISSOLVE
    muted = [c for c in root.iter("asset-clip") if c.get("enabled") == "0"]
    assert muted and all(int(c.get("lane")) < 0 for c in muted)
    assert {c.get("audioRole") for c in root.iter("asset-clip") if c.get("audioRole")} == set(to_fcpxml.ROLES.values())
    for clip in spine.findall("asset-clip"):                           # markers after connected clips
        tags = [k.tag for k in clip]
        if "marker" in tags:
            assert "asset-clip" not in tags[tags.index("marker"):]


def test_xmeml_structure(tmp_path):
    e = edl.build(make_ws(tmp_path), "測試", prober=fake_prober)
    root = ET.parse(to_xmeml.write(e, tmp_path / "t.xml")).getroot()
    vt = root.findall("./sequence/media/video/track")
    at = root.findall("./sequence/media/audio/track")
    assert len(vt) == len(e.video()) and len(at) == len(e.audio())
    assert [t.findtext("enabled") for t in at] == ["TRUE"] + ["FALSE"] * (len(at) - 1)
    assert len(vt[0].findall("transitionitem")) == 2
    assert root.find(".//file/pathurl").text.startswith("file://localhost/")
    levels = [float(v.text) for v in root.iter("value")]
    assert any(abs(v - 10 ** (-6 / 20)) < 1e-5 for v in levels)
    assert root.findtext("./sequence/timecode/displayformat") == "DF"
    assert len(root.findall("./sequence/marker")) == len(e.markers)
    assert not [x for x in root.iter("effectid") if x.text == "basic"]  # every clip already fills the frame


def test_xmeml_fits_smaller_and_upright_clips(tmp_path):
    e = edl.build(make_ws(tmp_path), "測試", prober=fake_prober)
    e.media["A"].width, e.media["A"].height = 1280, 720                 # 720p -> 150 %
    e.media["B"].width, e.media["B"].height = 1080, 1920                # upright phone -> 56.25 %
    assert to_xmeml.fit_scale(e, e.media["A"]) == 150 and to_xmeml.fit_scale(e, e.media["B"]) == 56.25
    root = ET.parse(to_xmeml.write(e, tmp_path / "t.xml")).getroot()
    scales = {ci.findtext("name"): ci.findtext("filter/effect/parameter/value")
              for ci in root.find("./sequence/media/video/track").findall("clipitem")}
    assert scales == {"c1": "150", "c2": "56.25", "c3": "150", "c4": "56.25"}
    assert readback.check(e, "xml", tmp_path / "t.xml") == []


# ------------------------------------------------------------------ real files

def make_real_files(tmp_path):
    """make_ws with real (tiny) media: two clips with timecode, music, a mix, a card with alpha, captions."""
    ff = ffmpeg.require("ffmpeg")
    make_ws(tmp_path)
    for name, tc in (("A.mp4", "00:00:00;00"), ("B.mp4", "00:01:00;02")):
        subprocess.run([ff, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30000/1001:d=60",
                        "-f", "lavfi", "-i", "sine=f=440:d=60", "-shortest", "-c:v", "libx264", "-c:a", "aac",
                        "-timecode", tc, str(tmp_path / name)], check=True)
    for rel, secs in ((".edit/music/M0.wav", 20), (".edit/music/M1.wav", 20), (".edit/audio/mix.wav", 19)):
        subprocess.run([ff, "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=f=220:d={secs}", "-ac", "2",
                        str(tmp_path / rel)], check=True)
    subprocess.run([ff, "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black@0.5:s=320x180:r=30000/1001:d=4",
                    "-vf", "format=yuva444p10le", "-c:v", "prores_ks", "-profile:v", "4444",
                    str(tmp_path / ".edit/graphics/P1.mov")], check=True)
    (tmp_path / ".edit/captions").mkdir(parents=True)
    (tmp_path / ".edit/captions/captions.srt").write_text("1\n00:00:01,000 --> 00:00:02,000\n出發\n")


@needs_ffmpeg
def test_export_end_to_end(tmp_path):
    make_real_files(tmp_path)
    r = subprocess.run(["uv", "run", "--quiet", str(SCRIPTS / "export.py"), "--root", str(tmp_path),
                        "--name", "七星山 vlog"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    out = tmp_path / ".edit/export"
    for ext in ("otio", "fcpxml", "xml", "srt"):
        assert (out / f"七星山 vlog.{ext}").exists(), ext
    side = json.loads((out / "export.json").read_text())
    assert side["mix"] and side["fps"] == "30000/1001" and side["timeline_revision"] == 3
    assert [t["name"] for t in side["tracks"] if t["kind"] == "video"] == ["V1 Main", "V2 B-roll 1", "V3 B-roll 2", "V4 Cards"]
    root = ET.parse(out / "七星山 vlog.fcpxml").getroot()
    b = next(a for a in root.iter("asset") if a.get("name") == "B.mp4")
    assert b.get("start") == to_fcpxml.t(Fraction(1800) / RATE)        # 00:01:00;02 is frame 1800
    assert "V4 Cards" in r.stdout and "(muted)" in r.stdout


@pytest.mark.skipif(not os.environ.get("EDITKIT_FCPXML_DTD"), reason="set EDITKIT_FCPXML_DTD to Apple's FCPXML 1.10 DTD")
def test_fcpxml_is_valid_against_apples_dtd(tmp_path):
    e = edl.build(make_ws(tmp_path), "測試", prober=fake_prober)
    path = to_fcpxml.write(e, tmp_path / "t.fcpxml")
    r = subprocess.run(["xmllint", "--noout", "--dtdvalid", os.environ["EDITKIT_FCPXML_DTD"], str(path)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


@needs_ffmpeg
def test_probe_reads_upright_phone_clips_as_tall(tmp_path):
    ff = ffmpeg.require("ffmpeg")
    subprocess.run([ff, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=1", "-c:v", "libx264",
                    str(tmp_path / "flat.mp4")], check=True)
    r = subprocess.run([ff, "-v", "error", "-y", "-display_rotation:v:0", "90", "-i", str(tmp_path / "flat.mp4"),
                        "-c", "copy", str(tmp_path / "upright.mp4")], capture_output=True, text=True)
    if r.returncode:
        pytest.skip("this ffmpeg cannot tag a rotation (-display_rotation)")
    assert (edl.probe_media("f", tmp_path / "flat.mp4").width, edl.probe_media("f", tmp_path / "flat.mp4").height) == (320, 180)
    m = edl.probe_media("u", tmp_path / "upright.mp4")
    assert (m.width, m.height) == (180, 320)
