"""video-thumbnail: frame picking (ranges clear of cards and transitions), the templates, the
legibility checks, render / localized render / choose on a synthetic workspace. Grabbing frames
from a render needs ffmpeg; that part is skipped without it."""

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "media" / "video-thumbnail"
SCRIPTS = SKILL / "scripts"
sys.path[:0] = [str(SCRIPTS), str(REPO / "shared" / "py")]
PIL = pytest.importorskip("PIL")
from PIL import Image  # noqa: E402

T = pytest.importorskip("thumbs")
thumbnail = pytest.importorskip("thumbnail")
from editkit import ffmpeg, timemap  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

needs_ffmpeg = pytest.mark.skipif(ffmpeg.find("ffmpeg") is None, reason="ffmpeg not installed")
needs_font = pytest.mark.skipif(T.font_for("zh") is None, reason="no CJK font on this machine")


def W(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def picture(w=1920, h=1080, seed=0):
    """A frame with a busy left half (texture) and a calm right half (sky)."""
    rng = np.random.default_rng(seed)
    a = np.zeros((h, w, 3), dtype=np.uint8)
    a[:, : w // 2] = rng.integers(0, 255, (h, w // 2, 3), dtype=np.uint8)
    a[:, w // 2:] = (60, 120, 200)
    return Image.fromarray(a)


@pytest.fixture
def ws(tmp_path):
    root = tmp_path / "trip"
    e = root / ".edit"
    W(e / "timeline.json", {"version": 1, "revision": 2, "settings": {"width": 1920, "height": 1080, "fps": 30},
                            "lock": {"picture": True, "captions": True},
                            "scenes": [{"id": "S01", "title": "出發"}, {"id": "S02", "title": "山頂"}],
                            "clips": [
                                {"id": "c1", "scene": "S01", "media": "A", "in": 0, "out": 10, "shot": "A:s1"},
                                {"id": "c2", "scene": "S02", "media": "B", "in": 0, "out": 10, "shot": "B:s1",
                                 "transition_in": {"type": "xfade", "duration": 1.0}},
                                {"id": "c3", "track": "overlay", "scene": "S01", "media": "B", "in": 20, "out": 23,
                                 "at": 2, "shot": "B:s2"}],
                            "overlays": [{"id": "P1", "scene": "S02", "template": "place", "at": 11, "duration": 4,
                                          "params": {"title": "七星山主峰"}}]})
    W(e / "analysis" / "A" / "describe.json", {"version": 1, "media": "A", "shots": [
        {"shot": "A:s1", "summary": "出發自拍", "highlight": 0.6, "shot_type": "selfie"}]})
    W(e / "analysis" / "A" / "quality.json", {"version": 1, "media": "A", "shots": [
        {"shot": "A:s1", "score": 0.9, "usable": True, "faces": 1}]})
    W(e / "analysis" / "B" / "describe.json", {"version": 1, "media": "B", "shots": [
        {"shot": "B:s1", "summary": "山頂標示", "highlight": 0.9, "shot_type": "medium"},
        {"shot": "B:s2", "summary": "步道", "highlight": 0.2}]})
    W(e / "publish" / "metadata.json", {"version": 1, "title": "七星山小油坑登山｜一小時攻頂",
                                        "localizations": {"en": {"title": "Mt. Qixing in one hour"}}})
    return Workspace(root)


def add_candidates(ws, n=2):
    rev = json.loads(ws.timeline.read_text()).get("revision")
    rec = {"version": 1, "timeline_revision": rev, "candidates": [], "rendered": [], "chosen": []}
    for i in range(1, n + 1):
        f = ws.publish_dir / "thumbnails" / "candidates" / f"F0{i}.jpg"
        f.parent.mkdir(parents=True, exist_ok=True)
        picture(seed=i).save(f)
        rec["candidates"].append({"id": f"F0{i}", "origin": "film", "at": float(i), "file": str(f.relative_to(ws.root)),
                                  "faces": 1 if i == 1 else 0, "timeline_revision": rev})
    W(ws.publish_dir / "thumbnails" / "thumbnails.json", rec)


def run(ws, *args):
    return subprocess.run([sys.executable, str(SCRIPTS / "thumbnail.py"), "--root", str(ws.root), *args],
                          capture_output=True, text=True)


def test_frames_avoid_cards_and_transitions(ws):
    tl = timemap.normalize(json.loads(ws.timeline.read_text()))
    holes = thumbnail.blocked(tl)
    assert (10.7, 15.3) in [(round(a, 2), round(b, 2)) for a, b in holes]          # the card + margin
    assert any(abs(a - 8.95) < 1e-6 and abs(b - 10.05) < 1e-6 for a, b in holes)    # c2's xfade (starts at 9)
    items = thumbnail.pool(ws, tl)
    assert [x["shot"] for x in items] == ["B:s1", "A:s1", "B:s2"]                    # 0.95, 0.75 (face), 0.2
    b1 = items[0]
    assert all(b <= 8.95 + 1e-6 or a >= 10.05 - 1e-6 for a, b in b1["ranges"])
    assert all(not (a < 15.3 and b > 10.7) for a, b in b1["ranges"])
    a1 = items[1]                                                                    # B:s2 covers A from 2 to 5
    assert all(not (a < 5 and b > 2) for a, b in a1["ranges"])
    for t in thumbnail.sample_times(b1["ranges"], 6):
        assert any(a + thumbnail.EDGE - 1e-6 <= t <= b - thumbnail.EDGE + 1e-6 for a, b in b1["ranges"])


def test_subtract_and_sampling():
    assert thumbnail.subtract([(0, 10)], [(2, 3), (5, 6)]) == [(0, 2), (3, 5), (6, 10)]
    assert thumbnail.subtract([(0, 1)], [(-1, 2)]) == []
    assert thumbnail.sample_times([(0, 10)], 2) == [2.6, 7.4]


def test_crop_and_side():
    img = picture()
    out = T.crop16x9(img.crop((0, 0, 1000, 1000)), {"x": 0.5, "y": 0.5})
    assert out.size == (T.W, T.H)
    assert T.busy_side(T.crop16x9(img)) == "left"
    assert T.sharpness(picture()) > T.sharpness(Image.new("RGB", (640, 360), (90, 90, 90)))


def test_text_helpers():
    assert T.runs("一小時[登頂]") == [("一小時", False), ("登頂", True)]
    assert T.plain("a [b] c") == "a b c"
    assert T.split_lines("一小時 / 登頂") == ["一小時", "登頂"]
    assert T.wrap_two("我低估了[七星山]") in (["我低估了", "[七星山]"], ["我低估", "了[七星山]"])
    assert T.wrap_two("Taipei's highest peak") == ["Taipei's", "highest peak"]
    assert T.luminance(T.hex_rgb("#FFD400")) > 0.55 > T.luminance(T.hex_rgb("#2E7D32"))


@needs_font
def test_templates_and_checks():
    font = T.font_for("zh")
    for v in ({"template": "bold", "text": "一小時[登頂]", "subtext": "台北最高峰"},
              {"template": "band", "text": "七星山最短路線", "subtext": "1120m"},
              {"template": "badge", "badge": "1120m", "text": "我低估了[七星山]"},
              {"template": "bold", "text": "一小時登頂", "position": "center"},
              {"template": "clean"}):
        img, layout = T.render(picture(), v, font, {"colors": ["#2E7D32"]})
        assert img.size == (1280, 720) and img.mode == "RGB"
        assert T.checks(layout, v.get("text", ""), "zh") == [], v
        assert len(T.jpeg_under(img)) <= T.MAX_BYTES
    _, layout = T.render(picture(), {"template": "bold", "text": "這是一個非常非常長而且根本讀不完的縮圖標題文字"}, font)
    warns = T.checks(layout, "這是一個非常非常長而且根本讀不完的縮圖標題文字", "zh")
    assert any("characters of text" in w for w in warns) and any("sidebar" in w for w in warns)
    _, layout = T.render(picture(), {"template": "bold", "text": "一小時", "position": "auto"}, font)
    assert layout["position"] == "right"                                              # away from the busy side


@needs_font
def test_cutout_puts_the_subject_in_front():
    font = T.font_for("zh")
    frame = Image.new("RGB", (1920, 1080), (200, 30, 30))
    mask = Image.new("L", (1920, 1080), 0)
    mask.paste(255, (0, 0, 960, 1080))                                                # left half is "the person"
    v = {"template": "bold", "text": "登頂登頂", "position": "left", "cutout": True, "enhance": 0}
    with_cut, _ = T.render(frame, v, font, {}, mask)
    without, _ = T.render(frame, {**v, "cutout": False}, font, {})
    a, b = np.asarray(with_cut, dtype=int), np.asarray(without, dtype=int)
    assert np.abs(a[:, :600] - [200, 30, 30]).max() <= 2                              # text hidden behind the subject
    assert np.abs(b[:, :600] - [200, 30, 30]).max() > 100


@needs_font
def test_render_localized_and_choose(ws):
    add_candidates(ws)
    plan = {"version": 1, "variants": [
        {"id": "T1", "frame": "F01", "template": "bold", "text": "一小時[登頂]", "why": "payoff"},
        {"id": "T2", "frame": "F02", "template": "band", "text": "七星山最短路線"}],
        "localized": {"en": {"T1": {"text": "Summit in [1 hour]"}}}}
    W(ws.edit / "plan" / "thumbnails.json", plan)
    r = run(ws, "render")
    assert r.returncode == 0, r.stdout + r.stderr
    out = ws.publish_dir / "thumbnails"
    assert Image.open(out / "T1.jpg").size == (1280, 720) and (out / "preview.jpg").exists()
    rec = json.loads((out / "thumbnails.json").read_text())
    keys = {x["id"]: x["key"] for x in rec["rendered"]}
    mtime = (out / "T1.jpg").stat().st_mtime_ns
    assert run(ws, "render").returncode == 0
    assert (out / "T1.jpg").stat().st_mtime_ns == mtime                              # unchanged: not redrawn
    r = run(ws, "render", "--lang", "en")
    assert r.returncode == 1 and "T2: no en text" in r.stdout
    plan["localized"]["en"]["T2"] = {"text": "Shortest route"}
    W(ws.edit / "plan" / "thumbnails.json", plan)
    r = run(ws, "render", "--lang", "en")
    assert r.returncode == 0, r.stdout
    assert (out / "T1.en.jpg").exists() and (out / "preview.en.jpg").exists()
    rec = json.loads((out / "thumbnails.json").read_text())
    assert {(x["id"], x["lang"]) for x in rec["rendered"]} == {("T1", None), ("T2", None), ("T1", "en"), ("T2", "en")}
    assert {x["id"]: x["key"] for x in rec["rendered"] if not x["lang"]} == keys
    assert run(ws, "choose", "T9").returncode == 1
    r = run(ws, "choose", "T2", "T1")
    assert r.returncode == 0 and json.loads((out / "thumbnails.json").read_text())["chosen"] == ["T2", "T1"]


def test_plan_errors(ws):
    add_candidates(ws, 1)
    W(ws.edit / "plan" / "thumbnails.json", {"version": 1, "variants": [
        {"id": "T1", "frame": "F09", "text": "x"}, {"id": "T2", "frame": "F01", "template": "fancy", "text": "x"},
        {"id": "T3", "frame": "F01"}, {"id": "T4", "frame": "F01", "cutout": True, "text": "x"},
        *({"id": f"T{i}", "frame": "F01", "text": "x"} for i in range(5, 8))]})
    r = run(ws, "render")
    assert r.returncode == 1
    for bit in ("T1: frame F09", "no template 'fancy'", "T3: no text", "7 variants — draw at most 6"):
        assert bit in r.stdout, r.stdout


@needs_font
def test_photo_candidate(ws, tmp_path):
    picture().save(tmp_path / "me.jpg")
    r = run(ws, "frame", "--image", str(tmp_path / "me.jpg"))
    assert r.returncode == 0, r.stdout + r.stderr
    rec = json.loads((ws.publish_dir / "thumbnails" / "thumbnails.json").read_text())
    assert rec["candidates"][0]["id"] == "P01" and rec["candidates"][0]["origin"] == "image"
    assert (ws.publish_dir / "thumbnails" / "candidates.jpg").exists()


def test_ai_needs_the_users_ok(ws, monkeypatch):
    add_candidates(ws, 1)
    env = {"OPENAI_API_KEY": "sk-test", "PATH": "/usr/bin:/bin"}
    r = subprocess.run([sys.executable, str(SCRIPTS / "ai.py"), "F01", "--provider", "openai", "--prompt", "brighter sky",
                        "--root", str(ws.root)], capture_output=True, text=True, env=env)
    assert r.returncode == 2 and "would send" in r.stdout and "Do not add or remove" in r.stdout


@needs_ffmpeg
def test_candidates_from_a_render(ws):
    tl = json.loads(ws.timeline.read_text())
    video = ws.render_dir / "final.mp4"
    video.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg.run(["-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30:duration=20", "-pix_fmt", "yuv420p", str(video)])
    W(ws.render_dir / "final.json", {"version": 1, "mode": "final", "file": ".edit/render/final.mp4",
                                     "timeline_revision": tl["revision"]})
    r = run(ws, "candidates", "--count", "2")
    assert r.returncode == 0, r.stdout + r.stderr
    rec = json.loads((ws.publish_dir / "thumbnails" / "thumbnails.json").read_text())
    assert [c["shot"] for c in rec["candidates"]] == ["B:s1", "A:s1"]
    assert all(not (10.7 < c["at"] < 15.3) for c in rec["candidates"])
    assert (ws.publish_dir / "thumbnails" / "candidates.jpg").exists()


@needs_font
def test_director_status_shows_the_thumbnails(ws):
    status = REPO / "skills" / "media" / "vlog-director" / "scripts" / "status.py"
    W(ws.edit / "media" / "index.json", {"version": 1, "media": []})
    add_candidates(ws)
    W(ws.edit / "plan" / "thumbnails.json", {"version": 1, "variants": [
        {"id": "T1", "frame": "F01", "text": "登頂"}, {"id": "T2", "frame": "F02", "template": "clean"}]})
    assert run(ws, "render").returncode == 0
    assert run(ws, "choose", "T2").returncode == 0

    def line23():
        r = subprocess.run([sys.executable, str(status), "--root", str(ws.root)], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        return next(ln for ln in r.stdout.splitlines() if ln.startswith("23."))

    assert line23().endswith("2 rendered (T1, T2), chosen T2")
    tl = json.loads(ws.timeline.read_text())
    tl["revision"] = 3
    W(ws.timeline, tl)
    assert "frames are from revision 2, the cut is now 3" in line23()


# ------------------------------------------------------------------ review fixes (PR #22)

@needs_font
def test_every_template_draws_what_the_plan_check_allows():
    font = T.font_for("zh")
    _, layout = T.render(picture(), {"template": "badge", "badge": "1120m"}, font)
    assert [b[0] for b in layout["boxes"]] == ["badge"]                               # a badge alone is drawn
    _, layout = T.render(picture(), {"template": "badge", "badge": " ", "text": "x / "}, font)
    assert [b[0] for b in layout["boxes"]] == ["text"]                                # blank badge: no crash
    assert T.has_text(" / ") == "" and T.has_text("[ ]") == "" and T.has_text(" 登頂 ") == "登頂"
    with pytest.raises(ValueError):
        T.fit(" / ", font, 500, 200)
    for pos in ("top", "bottom"):                                                     # bold has no top/bottom layout
        _, layout = T.render(picture(), {"template": "bold", "text": "一小時[登頂]", "position": pos}, font)
        assert layout["position"] in ("left", "right")
        assert T.checks(layout, "一小時登頂", "zh") == []


def test_plan_check_matches_the_templates(ws):
    add_candidates(ws, 1)
    W(ws.edit / "plan" / "thumbnails.json", {"version": 1, "variants": [
        {"id": "T1", "frame": "F01", "template": "bold", "subtext": "台北最高峰"},
        {"id": "T2", "frame": "F01", "template": "bold", "text": "x", "position": "top"},
        {"id": "T3", "frame": "F01", "template": "band", "text": "x", "accent": "notacolour"}]})
    r = run(ws, "render")
    assert r.returncode == 1
    for bit in ("T1: no text — template 'bold' draws a headline (a subtext alone isn't drawn)",
                "T2: template 'bold' has no 'top' position", "T3: accent 'notacolour' is not a colour"):
        assert bit in r.stdout, r.stdout
    r = run(ws, "render", "--only", "T9")                                             # --only checks only those
    assert "T1:" not in r.stdout and "no variant T9" in r.stdout
    assert T.hex_rgb("red") == (255, 0, 0) and T.hex_rgb("#fd0") == (255, 221, 0)


@needs_font
def test_only_renders_despite_other_variants_problems(ws):
    add_candidates(ws, 1)
    W(ws.edit / "plan" / "thumbnails.json", {"version": 1, "variants": [
        {"id": "T1", "frame": "F01", "text": "登頂"}, {"id": "T3", "frame": "F07", "text": "x"}]})
    r = run(ws, "render", "--only", "T1")
    assert r.returncode == 0, r.stdout
    assert (ws.publish_dir / "thumbnails" / "T1.jpg").exists()


@needs_font
def test_bad_brand_colour_is_named(ws):
    add_candidates(ws, 1)
    chan = ws.root.parent / "頻道"
    W(chan / "channel.json", {"version": 1, "name": "x", "brand": {"colors": ["rgb(1,2"]}})
    W(ws.edit / "project.json", {"version": 1, "channel": str(chan)})
    W(ws.edit / "plan" / "thumbnails.json", {"version": 1, "variants": [{"id": "T1", "frame": "F01", "text": "登頂"}]})
    r = run(ws, "render")
    assert r.returncode == 1 and "brand.colors: 'rgb(1,2' is not a colour" in r.stdout


def test_long_text_off_the_picture_is_flagged():
    layout = {"boxes": [("text", (-40, 100, 1250, 300), 60)]}
    assert any("runs off the picture" in w for w in T.checks(layout, "x", "en"))


@needs_font
def test_localized_render_leaves_out_untranslated_text(ws):
    add_candidates(ws, 1)
    W(ws.edit / "plan" / "thumbnails.json", {"version": 1, "variants": [
        {"id": "T1", "frame": "F01", "template": "bold", "text": "一小時[登頂]", "subtext": "台北最高峰"}],
        "localized": {"en": {"T1": {"text": "Summit in [1 hour]"}}}})
    r = run(ws, "render", "--lang", "en")
    assert r.returncode == 0, r.stdout
    assert "T1: no en subtext in localized.en — left out" in r.stdout
    rec = json.loads((ws.publish_dir / "thumbnails" / "thumbnails.json").read_text())
    en = next(x for x in rec["rendered"] if x["lang"] == "en")
    assert en["text"] == "Summit in [1 hour]" and en["subtext"] == ""


def test_fonts_must_have_the_scripts_glyphs(monkeypatch):
    latin = T.find_font(["Helvetica", "DejaVuSans", "Arial"])
    if latin is None:
        pytest.skip("no Latin font here")
    assert T.covers(latin, "Ag") and not T.covers(latin, "國")
    assert T.missing_glyphs(latin, "Hi 國") == "國" and T.missing_glyphs(latin, "Summit / [1 hour]") == ""
    assert T.missing_glyphs(None, "abc ก") == "ก"
    cjk = T.font_for("zh")
    if cjk is not None and not T.covers(cjk, "ภ"):
        assert T.font_for("th") != cjk                                                # never a CJK font for Thai


@needs_font
def test_render_refuses_text_the_font_cannot_draw(ws, monkeypatch):
    latin = T.find_font(["Helvetica", "DejaVuSans", "Arial"])
    if latin is None:
        pytest.skip("no Latin font here")
    add_candidates(ws, 1)
    W(ws.edit / "plan" / "thumbnails.json", {"version": 1, "variants": [{"id": "T1", "frame": "F01", "text": "登頂"}]})
    r = subprocess.run([sys.executable, str(SCRIPTS / "thumbnail.py"), "--root", str(ws.root), "render"],
                       capture_output=True, text=True, env={**os.environ, "EDITKIT_THUMB_FONT": str(latin)})
    assert r.returncode == 1 and "has no glyphs for '登頂'" in r.stdout


def test_ids_are_never_reused_and_picked_frames_survive(ws):
    import thumbnail as TH
    rec = {"version": 1, "candidates": [], "rendered": [], "chosen": []}
    assert [TH.next_id(rec, "F") for _ in range(2)] == ["F01", "F02"]
    rec["candidates"] = []                                                            # the frames were replaced
    assert TH.next_id(rec, "F") == "F03"


@needs_ffmpeg
def test_candidates_again_keeps_picked_frames_and_drops_old_masks(ws):
    tl = json.loads(ws.timeline.read_text())
    video = ws.render_dir / "final.mp4"
    video.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg.run(["-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30:duration=20", "-pix_fmt", "yuv420p", str(video)])
    W(ws.render_dir / "final.json", {"version": 1, "mode": "final", "file": ".edit/render/final.mp4",
                                     "timeline_revision": tl["revision"]})
    assert run(ws, "candidates", "--count", "2").returncode == 0
    assert run(ws, "frame", "--at", "3", "--note", "mine").returncode == 0
    mask = ws.publish_dir / "thumbnails" / "masks" / "F01.png"
    W(mask, "png")
    r = run(ws, "candidates", "--count", "2")
    assert r.returncode == 0, r.stdout + r.stderr
    rec = json.loads((ws.publish_dir / "thumbnails" / "thumbnails.json").read_text())
    ids = [c["id"] for c in rec["candidates"]]
    assert "F03" in ids and "F01" not in ids and {"F04", "F05"} <= set(ids)          # picked kept, fresh ids
    assert not mask.exists()


@needs_font
def test_director_status_keeps_the_old_frames_warning_after_a_render(ws):
    status = REPO / "skills" / "media" / "vlog-director" / "scripts" / "status.py"
    W(ws.edit / "media" / "index.json", {"version": 1, "media": []})
    add_candidates(ws)
    W(ws.edit / "plan" / "thumbnails.json", {"version": 1, "variants": [{"id": "T1", "frame": "F01", "text": "登頂"}]})
    tl = json.loads(ws.timeline.read_text())
    old = tl["revision"]
    tl["revision"] = old + 1
    W(ws.timeline, tl)
    assert run(ws, "render").returncode == 0                                          # re-render, same old frames
    r = subprocess.run([sys.executable, str(status), "--root", str(ws.root)], capture_output=True, text=True)
    line = next(ln for ln in r.stdout.splitlines() if ln.startswith("23."))
    assert f"frames are from revision {old}, the cut is now {old + 1}" in line


def test_choose_counts_distinct_ids(ws):
    add_candidates(ws, 1)
    out = ws.publish_dir / "thumbnails"
    rec = json.loads((out / "thumbnails.json").read_text())
    for i in ("T1", "T2", "T3"):
        W(out / f"{i}.jpg", "x")
        rec["rendered"].append({"id": i, "lang": None, "file": f".edit/publish/thumbnails/{i}.jpg", "frame": "F01",
                                "key": "k"})
    W(out / "thumbnails.json", rec)
    r = run(ws, "choose", "T1", "T1", "T2", "T3")
    assert r.returncode == 0, r.stdout
    assert json.loads((out / "thumbnails.json").read_text())["chosen"] == ["T1", "T2", "T3"]


# ------------------------------------------------------------------ any clip: frame --clip, burst

def clip_with_a_blur(ws, name="K.mp4", blur=(1.0, 2.0)):
    """A 3 s clip that is blurred between `blur` seconds, registered in the media index (no proxy)."""
    ffmpeg.run(["-f", "lavfi", "-i", "testsrc2=size=480x270:rate=30:duration=3",
                "-vf", f"boxblur=12:enable='between(t,{blur[0]},{blur[1]})'", "-pix_fmt", "yuv420p",
                str(ws.root / name)])
    W(ws.edit / "media" / "index.json", {"version": 1, "media": [
        {"id": "K", "path": name, "kind": "video", "duration": 3.0, "width": 480, "height": 270, "rotation": 0,
         "color": {"guess": "rec709", "confidence": 0.9}, "proxy": None}]})


@needs_ffmpeg
def test_burst_ranks_sharp_frames_first_and_picks_from_the_clip(ws):
    clip_with_a_blur(ws)
    r = run(ws, "burst", "--clip", "K", "--from", "0.5", "--to", "2.5", "--fps", "6", "--face")
    assert r.returncode == 0, r.stdout + r.stderr
    out = ws.publish_dir / "thumbnails"
    grid = out / "burst-K-0.5-2.5.jpg"
    assert grid.exists() and Image.open(grid).width > 1000
    rows = [ln.split() for ln in r.stdout.splitlines() if ln.startswith("  ") and ln.split()[0].isdigit()]
    times = [float(x[1]) for x in rows]
    assert len(times) == 13 and sorted(times)[0] == 0.5                              # every 1/6 s, labelled
    sharp, blurred = [t for t in times if t < 0.95 or t > 2.05], [t for t in times if 1.05 < t < 1.95]
    assert max(map(times.index, sharp)) < min(map(times.index, blurred))              # sharp frames rank first
    assert not (out / "candidates").exists()                                          # nothing added without --pick
    r = run(ws, "burst", "--clip", "K.mp4", "--from", "0.5", "--to", "1", "--pick", "0.6", "--note", "gesture")
    assert r.returncode == 0, r.stdout + r.stderr
    rec = json.loads((out / "thumbnails.json").read_text())
    c = rec["candidates"][0]
    assert (c["id"], c["origin"], c["clip"], c["clip_at"], c["summary"]) == ("C01", "clip", "K", 0.6, "gesture")
    assert (c["width"], c["height"]) == (480, 270)                                    # the original, full size
    assert run(ws, "burst", "--clip", "nope", "--from", "0", "--to", "1").returncode != 0


@needs_ffmpeg
def test_clip_frames_survive_candidates_and_keep_fresh_ids(ws):
    clip_with_a_blur(ws)
    tl = json.loads(ws.timeline.read_text())
    video = ws.render_dir / "final.mp4"
    video.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg.run(["-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30:duration=20", "-pix_fmt", "yuv420p", str(video)])
    W(ws.render_dir / "final.json", {"version": 1, "mode": "final", "file": ".edit/render/final.mp4",
                                     "timeline_revision": tl["revision"]})
    r = run(ws, "frame", "--clip", "K", "--at", "0.4")                               # K is not in the cut
    assert r.returncode == 0 and "added C01" in r.stdout, r.stdout + r.stderr
    assert run(ws, "candidates", "--count", "2").returncode == 0
    assert run(ws, "frame", "--clip", "K.mp4", "--at", "2.5").returncode == 0
    rec = json.loads((ws.publish_dir / "thumbnails" / "thumbnails.json").read_text())
    ids = [c["id"] for c in rec["candidates"]]
    assert {"C01", "C02", "F01", "F02"} <= set(ids)
    assert run(ws, "candidates", "--count", "2").returncode == 0
    rec = json.loads((ws.publish_dir / "thumbnails" / "thumbnails.json").read_text())
    assert [c["id"] for c in rec["candidates"] if c["origin"] == "clip"] == ["C01", "C02"]
    assert all((ws.root / c["file"]).exists() for c in rec["candidates"])
    r = run(ws, "frame", "--clip", "K", "--at", "9")
    assert r.returncode != 0 and "outside" in r.stdout + r.stderr


def test_clip_colour_notes():
    import thumbnail as TH
    assert TH.color_notes({"id": "K", "color": {"guess": "rec709"}}) == []
    assert "log" in TH.color_notes({"id": "K", "color": {"guess": "dlogm"}})[0]
    assert "HDR" in TH.color_notes({"id": "K", "color": {"guess": "hlg"}})[0]


def test_language_fonts_prefer_heavy_faces(monkeypatch):
    import unicodedata
    nfd = Path("/fonts") / unicodedata.normalize("NFD", "ヒラギノ角ゴシック W9.ttc")      # how macOS names it
    monkeypatch.setattr(T.fonts, "_font_files", lambda: [Path("/fonts/NotoSansCJK-Regular.ttc"), nfd])
    assert T.find_font(T.FALLBACK["ja"]) == nfd
    sd = Path("/System/Library/Fonts/AppleSDGothicNeo.ttc")
    if sd.exists():
        assert T.load_font(sd, 20).getname()[1] == "Heavy"


# Fonts by language: a fake font folder and fake glyph coverage, so the choice is tested on any machine.
FAKE = {"NotoSansTC-Black.otf": "國語這枫車ABCabc", "SourceHanSans-Heavy.otf": "國語這国语这赏枫变车ABCabc",
        "PingFang.ttc": "國語這国语这ABCabc", "NotoSansJP-Black.otf": "あ字國ABCabc"}


@pytest.fixture
def fake_fonts(monkeypatch):
    monkeypatch.delenv("EDITKIT_THUMB_FONT", raising=False)
    files = [Path("/f") / n for n in FAKE]
    monkeypatch.setattr(T.fonts, "_font_files", lambda: files)
    monkeypatch.setattr(T.fonts, "missing", lambda p, text: "" if p is None and text.isascii() else "".join(
        sorted({ch for ch in text if not ch.isspace() and ch not in (FAKE.get(p.name, "") if p else "")})))
    return files


def test_simplified_and_traditional_chinese_get_their_own_fonts(fake_fonts):
    F = T.fonts
    assert [F.script(x) for x in ("zh-Hans", "zh-CN", "zh_SG", "zh-hans-cn", "zh-TW", "zh-HK", "zh-Hant", "zh",
                                  "ja-JP", "ko")] == ["zh-Hans"] * 4 + ["zh-Hant"] * 4 + ["ja", "ko"]
    assert T.font_for("zh-TW").name == "NotoSansTC-Black.otf"
    # Simplified text: Noto Sans TC lacks 赏 and 变 (what lost glyphs on a real thumbnail); the Pan-CJK font has them
    assert T.font_for("zh-Hans", text="赏枫变[赏雪]").name == "SourceHanSans-Heavy.otf"
    assert T.font_for("zh-CN").name == "SourceHanSans-Heavy.otf"                     # the SC sample, no text needed
    assert T.font_for("ja").name == "NotoSansJP-Black.otf"
    # nothing has 雪: the best font for the language comes back, and missing_glyphs names the gap
    f = T.font_for("zh-Hans", text="赏雪")
    assert f.name == "SourceHanSans-Heavy.otf" and T.missing_glyphs(f, "[赏雪]") == "雪"
    # a brand font is used when it covers the text, skipped when it doesn't
    assert T.font_for("zh-TW", "PingFang", "國語").name == "PingFang.ttc"
    assert T.font_for("zh-Hans", "NotoSansTC", "赏枫变").name == "SourceHanSans-Heavy.otf"


def test_thumbnail_font_override(fake_fonts, monkeypatch, tmp_path):
    own = tmp_path / "Mine.otf"
    own.write_bytes(b"x")
    monkeypatch.setenv("EDITKIT_THUMB_FONT", str(own))
    assert T.font_for("zh-Hans", text="赏") == own


def test_text_over_a_face_is_a_warning():
    layout = {"boxes": [("text", (56, 200, 700, 420), 120), ("subtext", (56, 440, 400, 520), 60)]}
    assert T.face_overlaps(layout, [(900, 150, 200, 200)]) == []                     # face on the other side
    w = T.face_overlaps(layout, [(600, 250, 200, 200)])                               # the text grew into it
    assert len(w) == 1 and w[0].startswith("text covers a face (42% of it)")
    assert T.face_overlaps(layout, [(690, 410, 100, 100)]) == []                     # a corner touch is fine


@needs_font
def test_render_refuses_avoid_terms_in_any_language(ws):
    W(ws.edit / "project.json", {"version": 1, "brief": "x", "avoid_terms": [{"term": "某某旅行社", "aliases": ["ACME"]}]})
    add_candidates(ws, 1)
    plan = {"version": 1, "variants": [{"id": "T1", "frame": "F01", "text": "一小時[登頂]"}],
            "localized": {"en": {"T1": {"text": "With [ACME]"}}}}
    W(ws.edit / "plan" / "thumbnails.json", plan)
    r = run(ws, "render")
    assert r.returncode == 1 and "localized.en.T1 text: contains 「某某旅行社」" in r.stdout
    plan["localized"]["en"]["T1"]["text"] = "Summit in [1 hour]"
    plan["variants"][0]["subtext"] = "某某 旅行社 包團"
    W(ws.edit / "plan" / "thumbnails.json", plan)
    r = run(ws, "render")
    assert r.returncode == 1 and "T1 subtext: contains 「某某旅行社」" in r.stdout


# ------------------------------------------------------------------ a person from another frame

def person_and_mask():
    src = Image.new("RGB", (1920, 1080), (200, 30, 30))
    mask = Image.new("L", src.size)
    mask.paste(255, (800, 200, 1200, 1080))
    mask.paste(255, (1300, 200, 1400, 300))                 # a lantern the cut-out kept
    return src, mask


def test_person_from_another_frame_stands_on_the_picture():
    src, mask = person_and_mask()
    base = Image.new("RGBA", (1280, 720), (0, 0, 200, 255))
    erase = [[[1250 / 1920, 0.1], [1450 / 1920, 0.1], [1450 / 1920, 0.4], [1250 / 1920, 0.4]]]
    area = T.place_person(base, src, mask, {"frame": "C01", "x": 0.75, "height": 0.8, "erase": erase}, amount=0)
    assert area.getbbox()[3] == 720 and area.getbbox()[1] == pytest.approx(144, abs=2)
    x0, _, x1, _ = area.getbbox()
    assert (x0 + x1) / 2 == pytest.approx(960, abs=3)        # centred without the lantern
    assert base.getpixel((960, 500))[0] > 150 and base.getpixel((200, 500))[2] == 200
    assert min(base.getpixel((x0 - 3, 500))[:3]) > 245                                # the white edge
    assert T.room_beside(area, "left", 200, 720) == pytest.approx(x0, abs=2)
    with pytest.raises(ValueError, match="mask is empty"):
        T.place_person(base, src, Image.new("L", src.size), {"frame": "C01"})


@needs_font
def test_headline_on_top_stays_clear_of_the_person_and_the_lower_half():
    font = T.font_for("zh")
    v = {"template": "bold", "text": "山上[沒有人？]", "position": "left", "valign": "top", "shade": False,
         "pill": "爬完 800 階", "pill_position": "center", "person": {"frame": "C01", "x": 0.8, "height": 0.8}}
    _, layout = T.render(picture(), v, font, person=person_and_mask())
    boxes = {n: b for n, b, _ in layout["boxes"]}
    assert boxes["text"][3] <= 360 and boxes["text"][2] < 0.8 * 1280 - 150
    assert abs(sum(boxes["pill"][::2]) / 2 - 640) <= 1


@needs_font
def test_small_text_is_not_thickened_and_is_centred_in_its_pill():
    font = T.font_for("zh")
    assert T.fit("台北大縱走", font, 700, 64, start=52, floor=26, stroke_ratio=0.0).stroke == 0
    img = Image.new("RGBA", (1280, 720), (0, 0, 0, 255))
    (x0, y0, x1, y1), _ = T.draw_label(img, "步道第七段", font, {"fill": "#000080", "border": "", "color": "#FFFFFF"})
    ink = img.convert("RGB").getchannel("R").point(lambda p: 255 if p > 128 else 0).getbbox()
    assert (ink[1] + ink[3]) / 2 == pytest.approx((y0 + y1) / 2, abs=1.5)


def test_person_must_be_a_candidate():
    rec = {"candidates": [{"id": "F01"}]}
    plan = {"variants": [{"id": "T1", "frame": "F01", "template": "clean", "person": {"frame": "C09"}}]}
    assert any("person.frame C09" in e for e in thumbnail.check_plan(plan, rec, None)[1])
