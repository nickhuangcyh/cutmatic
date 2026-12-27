"""video-shorts: picture-box geometry, frame snapping, the burned-in text (ASS) and its timing,
the plan checks (transitions, place cards, flashes at cuts, avoid_terms, glyphs, lengths), and an
end-to-end render of a two-segment Short from a synthetic 6 s film (needs ffmpeg with libass)."""

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "skills" / "media" / "video-shorts" / "scripts"
sys.path[:0] = [str(SCRIPTS), str(REPO / "shared" / "py")]
import shortskit as K  # noqa: E402
from editkit import avoid, ffmpeg  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

FPS = 30000 / 1001


# ------------------------------------------------------------------ geometry

def test_box_sizes_on_a_4k_film():
    g = K.box_geometry("4:3", 3840, 2160)
    assert (g["crop_w"], g["w"], g["h"]) == (2880, 1080, 810)
    assert g["y"] == K.BOX_CY - 405 and g["fill"]
    g = K.box_geometry("16:9", 3840, 2160)
    assert (g["crop_w"], g["w"], g["h"]) == (3840, 1080, 608)
    assert g["y"] == K.BOX_CY - 304
    g = K.box_geometry("full", 3840, 2160)
    assert (g["h"], g["y"], g["fill"]) == (1920, 0, False)
    assert K.box_geometry("4:3", 1920, 1080)["h"] == 810           # any 16:9 source gives the same box


def test_box_scales_with_a_small_canvas():
    g = K.box_geometry("4:3", 1920, 1080, canvas=(270, 480))
    assert g["w"] == 270 and g["h"] == 202 and 0 <= g["y"] <= 480 - g["h"]


def test_cx_keyframes_interpolate_and_hold():
    kf = [[10.0, 0.2], [12.0, 0.6]]
    assert K.cx_at(kf, 9.0) == 0.2
    assert K.cx_at(kf, 11.0) == pytest.approx(0.4)
    assert K.cx_at(kf, 20.0) == 0.6
    assert K.cx_at([], 3) == 0.5


def test_crop_stays_inside_the_frame():
    assert K.crop_x(0.0, 3840, 2880) == 0
    assert K.crop_x(1.0, 3840, 2880) == 960
    assert K.crop_x(0.5, 3840, 2880) == 480
    assert K.crop_x(0.9, 3840, 3840) == 0                           # 16:9 box: nothing to pan


def test_cx_expr_matches_python():
    """The ffmpeg expression evaluates like cx_at + crop_x (checked with a tiny evaluator)."""
    kf = [[10.0, 0.2], [11.0, 0.8], [12.0, 0.5]]
    e = K.cx_expr(kf, 10.0, 3840, 2880).replace("\\,", ",").replace("if(", "iff(")
    env = {"iff": lambda c, a, b: a if c else b, "lt": lambda a, b: a < b,
           "clip": lambda x, lo, hi: min(max(x, lo), hi)}

    def ev(t):
        return eval(e, {"__builtins__": {}}, {**env, "t": t})

    for t in (0.0, 0.5, 1.0, 1.7, 3.0):
        assert ev(t) == pytest.approx(K.crop_x(K.cx_at(kf, 10.0 + t), 3840, 2880), abs=1e-3)


# ------------------------------------------------------------------ frames

def test_snap_to_whole_frames_and_contiguous_joins():
    segs = [{"a": 1.0, "b": 2.51}, {"a": 2.52, "b": 4.0}, {"a": 10.0, "b": 11.0}]
    s = K.snap(segs, FPS)
    assert all(isinstance(x["n"], int) for x in s)
    assert s[1]["contig_prev"] and s[0]["contig_next"]              # 0.01 s apart: one piece of the film
    assert s[1]["fa"] == s[0]["fb"]                                  # no frame repeated or skipped
    assert not s[2]["contig_prev"] and not s[1]["contig_next"]
    assert s[2]["at"] == s[0]["n"] + s[1]["n"]
    assert K.total_frames(s) == sum(x["n"] for x in s)
    for x in s:
        assert x["a"] == pytest.approx(x["fa"] / FPS)


def test_snap_rejects_empty_segment():
    with pytest.raises(ValueError):
        K.snap([{"a": 5.0, "b": 5.0}], FPS)


def test_where_maps_short_time_to_film():
    s = K.snap([{"a": 100.0, "b": 102.0}, {"a": 200.0, "b": 203.0}], FPS)
    i, src = K.where(s, 2.5, FPS)
    assert i == 1 and src == pytest.approx(200.5, abs=1 / FPS)
    assert K.where(s, 99, FPS) is None
    assert K.parse_time("1:02.5") == 62.5 and K.parse_time("75") == 75.0


@pytest.mark.parametrize("fps", [FPS, 30.0, 25.0, 60000 / 1001])
def test_ass_time_lands_between_the_previous_frame_and_this_one(fps):
    """libass shows an event when start <= frame time (whole ms); the text must change exactly
    on its frame, never one late (the bug the user saw at cuts) or one early."""
    def ms(s):
        h, m, rest = s.split(":")
        sec, cs = rest.split(".")
        return ((int(h) * 60 + int(m)) * 60 + int(sec)) * 1000 + int(cs) * 10

    for k in range(1, 3000):
        t = ms(K.ass_time(k, fps))
        assert t <= int(k / fps * 1000)                          # shown on frame k
        assert t > int((k - 1) / fps * 1000)                     # not yet on frame k-1
    assert K.ass_time(0, fps) == "0:00:00.00"


# ------------------------------------------------------------------ text

def test_accent_markup():
    out = K.accent("竟然變{賞雪}")
    assert out == "竟然變{\\c&H0000C8FF&}賞雪{\\c&H00FFFFFF&}"
    assert K.plain("竟然變{賞雪}") == "竟然變賞雪"
    assert K.markup_problem("竟然{變賞雪") and not K.markup_problem("竟然變{賞雪}")
    assert K.hex_to_ass("#FFC800") == "&H0000C8FF&"
    assert "{" not in K.ass_safe("a{b}c")


def short(**kw):
    sh = {"id": "S1", "title_lines": ["去賞楓", "竟然變{賞雪}"], "end": "完整版 ↓",
          "segs": [{"a": 10.0, "b": 14.0, "label": "第 1 天"}, {"a": 14.0, "b": 16.0},
                   {"a": 30.0, "b": 32.0, "label": "第 2 天"}, {"a": 40.0, "b": 44.0}]}
    sh.update(kw)
    return sh


def test_events_labels_captions_title_end():
    sh = short()
    caps = [(13.0, 15.0, "跨過接點的一句"), (30.05, 30.1, "太短"), (41.0, 43.0, "最後一句")]
    s = K.snap(sh["segs"], FPS)
    ev = K.events(sh, s, caps, FPS)
    total = K.total_frames(s)
    labels = [e for e in ev if e["style"] == "Label"]
    assert labels[0]["f0"] == 0 and labels[0]["f1"] == round(K.LABEL_SECS * FPS)      # ≤ 3 s
    assert labels[1]["f0"] == s[2]["at"]
    capev = [e for e in ev if e["style"] == "Cap"]
    assert [c["text"] for c in capev] == ["跨過接點的一句", "最後一句"]                  # merged across the join
    assert capev[0]["f0"] == round(3 * FPS) and capev[0]["f1"] == s[1]["at"] + round(1 * FPS)
    title = next(e for e in ev if e["style"] == "Title")
    assert title["f0"] == 0 and title["f1"] == total and "\\N" in title["text"]
    end = next(e for e in ev if e["style"] == "End")
    assert end["f1"] == total and end["f0"] == total - round(K.END_SECS * FPS)


def test_label_never_runs_into_the_next_label_or_the_end():
    sh = short(segs=[{"a": 0, "b": 1.0, "label": "A"}, {"a": 5, "b": 9.0, "label": "B"}])
    s = K.snap(sh["segs"], FPS)
    ev = K.events(sh, s, [], FPS)
    a, b = [e for e in ev if e["style"] == "Label"]
    assert a["f1"] == s[1]["at"]
    end = next(e for e in ev if e["style"] == "End")
    assert b["f1"] <= end["f0"]


def test_caps_override_and_empty_override():
    seg = {"a": 10, "b": 12, "caps": [[10, 12, "改過的字"]]}
    assert K.segment_caps(seg, [(10, 12, "原本")]) == [(10.0, 12.0, "改過的字")]
    assert K.segment_caps({"a": 10, "b": 12, "caps": []}, [(10, 12, "原本")]) == []


def test_ass_document_has_styles_and_events():
    sh = short()
    s = K.snap(sh["segs"], FPS)
    doc = K.ass_document(K.events(sh, s, [], FPS), FPS, "Noto Sans TC Black", total=K.total_frames(s))
    assert "PlayResX: 1080" in doc and "PlayResY: 1920" in doc
    assert "Style: Title,Noto Sans TC Black,150" in doc
    assert doc.count("Dialogue:") == 4                     # title, 2 labels, end
    assert f",{K.CANVAS[1] - K.SAFE_BOTTOM},1" in doc      # captions sit above the Shorts UI


def test_missing_glyphs():
    cmap = {ord(c) for c in "完整版 ↓在YouTube"}
    assert K.missing_glyphs("完整版 ↓", cmap) == []
    assert K.missing_glyphs("完整版 👉", cmap) == ["👉"]


# ------------------------------------------------------------------ checks

def ctx(**kw):
    c = {"fps": FPS, "src_dur": 100.0, "transitions": [(20.0, 20.5, "xfade")], "cards": [(50.0, 54.0, "那谷寺")],
         "cuts": [16.2, 20.0, 20.5, 61.0], "film_caps": [], "measure": None, "cmap": None, "avoid": None,
         "vsrc": lambda n: None}
    c.update(kw)
    return c


def test_check_clean_plan():
    E, W = K.check_short(short(), ctx())
    assert E == [] and W == []


def test_check_transition_card_bounds_and_flashes():
    sh = short(segs=[{"a": 19.0, "b": 20.2}, {"a": 51.0, "b": 52.0}, {"a": 95.0, "b": 101.0},
                     {"a": 60.0, "b": 61.25}, {"a": 16.0, "b": 16.3}])
    E, W = K.check_short(sh, ctx())
    text = "\n".join(E + W)
    assert any("inside a transition" in e and "seg 1" in e for e in E)
    assert any("place card" in e and "seg 2" in e for e in E)
    assert any("outside the film" in e and "seg 3" in e for e in E)
    assert "flash of the next shot" in text and "seg 4" in text       # ends 0.25 s after a cut
    assert any("seg 5" in w and "flash" in w for w in W)                # 0.3 s long
    assert any("only 0.30 s" in w for w in W)


def test_check_segment_starting_right_after_a_transition_is_fine():
    E, _ = K.check_short(short(segs=[{"a": 20.5, "b": 23.0}]), ctx())
    assert not any("transition" in e for e in E)


def test_check_lengths_text_and_glyphs():
    long_segs = [{"a": float(i), "b": float(i) + 0.9} for i in range(0, 99, 1)][:70]
    E, W = K.check_short(short(segs=long_segs, title_lines=["一", "二", "三"]),
                         ctx(transitions=[], cards=[], cuts=[]))
    assert any("over 60 s" in w for w in W)
    assert any("3 title lines" in e for e in E)
    measure = lambda text, style: len(text) * K.STYLES[style][0]   # noqa: E731 - every glyph a full em
    cmap = {ord(c) for c in "去賞楓竟然變雪完整版↓ 第1天2"}
    E, W = K.check_short(short(title_lines=["去日本賞楓竟然變賞雪了"], end="完整版 👉"),
                         ctx(measure=measure, cmap=cmap))
    assert any("title line 1" in e and "wrap" in e for e in E)
    assert any("👉" in e for e in E)


def test_check_publish_at_needs_a_zone_and_meta_limits():
    E, _ = K.check_short(short(publish_at="2026-12-20T20:00:00"), ctx())
    assert any("publish_at" in e for e in E)
    E, _ = K.check_short(short(publish_at="2026-12-20T20:00:00+08:00"), ctx())
    assert not any("publish_at" in e for e in E)
    E, W = K.check_short(short(meta={"title": "字" * 101, "description": "#a #b #c #d"}), ctx())
    assert any("100" in e for e in E) and any("hashtags" in w for w in W)


def test_check_refuses_avoid_terms_in_burned_text_and_meta():
    terms = avoid.terms_of({"avoid_terms": [{"term": "某某科技", "aliases": ["某某"], "why": "不想公開"}]})
    av = lambda texts: avoid.describe(avoid.find(texts, terms))   # noqa: E731
    sh = short(segs=[{"a": 10.0, "b": 14.0, "label": "某某 出遊"}], meta={"title": "和某某科技去北海道"},
               variants={"ig": {"end": "某某 完整版"}})
    E, _ = K.check_short(sh, ctx(avoid=av, film_caps=[(11.0, 13.0, "這是某某科技的活動")]))
    where = " ".join(E)
    assert "label" in where and "meta.title" in where and "caption" in where and "ig end" in where


# ------------------------------------------------------------------ graph

def test_filter_graph_shape():
    s = K.snap([{"a": 1.0, "b": 2.0}, {"a": 2.0, "b": 3.0}, {"a": 4.0, "b": 5.0}], FPS)
    segs = [{**x, "ai": k, "vi": k, "src_w": 1920, "src_h": 1080, "box": box, "kf": [[x["a"], 0.5]]}
            for k, (x, box) in enumerate(zip(s, ["4:3", "16:9", "full"]))]
    g = K.filter_graph(segs, FPS, "30000/1001", (1080, 1920), "S1.ass", ".fonts", 0.5 / FPS)
    assert "concat=n=3:v=1:a=1" in g and "subtitles=filename=S1.ass:fontsdir=.fonts" in g
    assert g.count("gblur") == 2                                    # full needs no blurred fill
    assert f"trim=end_frame={s[0]['n']}" in g
    a0, a1, a2 = (line for line in g.split(";\n") if line.startswith("[") and ":a]" in line)
    assert "afade=t=in" in a0 and "afade=t=out" not in a0          # contiguous with the next
    assert "afade" not in a1.replace("afade=t=out", "") and "afade=t=out" in a1
    assert "afade=t=in" in a2 and "afade=t=out" in a2


# ------------------------------------------------------------------ end to end

needs_ffmpeg = pytest.mark.skipif(ffmpeg.find("ffmpeg") is None or bool(ffmpeg.missing_filters(["subtitles", "gblur"])),
                                  reason="ffmpeg with libass not installed")


def W_(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


@needs_ffmpeg
def test_render_a_two_segment_short(tmp_path):
    shorts = pytest.importorskip("shorts")
    font = shorts.find_font({})
    if font is None:
        pytest.skip("no CJK font")
    root = tmp_path / "trip"
    e = root / ".edit"
    (e / "render").mkdir(parents=True)
    subprocess.run([ffmpeg.require("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=30000/1001:duration=6",
                    "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=6",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
                    str(e / "render" / "final.mp4")], check=True)
    W_(e / "timeline.json", {"version": 1, "revision": 3, "settings": {"width": 1920, "height": 1080, "fps": 29.97},
                             "lock": {"picture": True, "captions": True}, "scenes": [{"id": "S01", "title": "出發"}],
                             "clips": [{"id": "c1", "scene": "S01", "media": "A", "in": 0, "out": 3},
                                       {"id": "c2", "scene": "S01", "media": "A", "in": 10, "out": 13}]})
    W_(e / "render" / "final.json", {"version": 1, "mode": "final", "file": ".edit/render/final.mp4",
                                     "timeline_revision": 3, "fps": 29.97})
    W_(e / "qc" / "final.json", {"version": 1, "timeline_revision": 3, "passed": True, "checks": []})
    W_(e / "captions" / "cues.json", {"version": 1, "timeline_revision": 3, "cues": [
        {"id": "k0001", "start": 0.5, "end": 1.8, "text": "我們出發吧", "words": []}]})
    W_(e / "shorts" / "shorts.json", {"version": 1, "revision": 3, "shorts": [
        {"id": "S1", "title_lines": ["測試", "{短片}"], "end": "完整版 ↓",
         "segs": [{"a": 0.4, "b": 2.0, "box": "4:3", "label": "第 1 天"},
                  {"a": 3.5, "b": 5.0, "box": "16:9", "cx": [[3.5, 0.2], [5.0, 0.8]]}]}]})
    ws = Workspace(root)
    args = argparse.Namespace(ids=["S1"], variant="ig", scale=0.25, force=False)
    assert shorts.cmd_render(ws, args) == 0
    out = e / "shorts" / "S1.mp4"
    assert out.exists() and (e / "shorts" / "S1-ig.mp4").exists() and (e / "shorts" / "S1.ass").exists()
    info = json.loads(subprocess.run([ffmpeg.require("ffprobe"), "-v", "error", "-print_format", "json",
                                      "-show_streams", "-show_format", str(out)],
                                     capture_output=True, text=True, check=True).stdout)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    assert any(s["codec_type"] == "audio" for s in info["streams"])
    assert v["width"] * 16 == v["height"] * 9                       # 9:16
    snapped = K.snap([{"a": 0.4, "b": 2.0}, {"a": 3.5, "b": 5.0}], FPS)
    want = K.total_frames(snapped) / FPS
    assert math.isclose(float(info["format"]["duration"]), want, abs_tol=1.5 / FPS)
    spec = json.loads((e / "shorts" / "shorts.json").read_text(encoding="utf-8"))
    sh = spec["shorts"][0]
    assert sh["file"] == "S1.mp4" and sh["duration"] == pytest.approx(want, abs=0.06)
    assert sh["variants"]["ig"]["end"] == K.IG_END and sh["variants"]["ig"]["file"] == "S1-ig.mp4"
    assert "&H0000C8FF&" in (e / "shorts" / "S1.ass").read_text(encoding="utf-8")
    # a second render with nothing changed is skipped
    assert shorts.cmd_render(ws, argparse.Namespace(ids=["S1"], variant=None, scale=0.25, force=False)) == 0
    assert json.loads((e / "shorts" / "shorts.json").read_text())["shorts"][0]["rendered"]["key"] == \
        sh["rendered"]["key"]
    # the cut changed after planning: render refuses
    t = json.loads((e / "timeline.json").read_text())
    t["revision"] = 4
    W_(e / "timeline.json", t)
    assert shorts.cmd_render(ws, args) == 1


def test_a_raw_clip_picture_has_no_place_card():
    seg = {"a": 51.0, "b": 52.0, "vsrc": "DJI_0001", "vin": 1.0}
    info = {"vsrc": lambda n: {"dur": 10.0}}
    E, _ = K.check_short(short(segs=[seg]), ctx(**info))
    assert not any("place card" in e for e in E)
    E, _ = K.check_short(short(segs=[{"a": 51.0, "b": 52.0}]), ctx(**info))
    assert any("place card" in e for e in E)


def test_a_label_can_end_with_its_segment():
    segs = [{"a": 0.0, "b": 1.0, "label": "第 4 隻"}, {"a": 5.0, "b": 15.0}]
    _, W = K.check_short(short(segs=segs), ctx())
    assert any("第 4 隻" in w and "label_hold" in w for w in W)

    def label_end(segs):
        return next(e["f1"] for e in K.events(short(segs=segs), K.snap(segs, FPS), [], FPS) if e["style"] == "Label")
    assert label_end(segs) == pytest.approx(3 * FPS, abs=1)
    segs[0]["label_hold"] = False
    assert label_end(segs) == K.snap(segs, FPS)[0]["n"]
    _, W = K.check_short(short(segs=segs), ctx())
    assert not any("label_hold" in w for w in W)
