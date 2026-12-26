"""A channel's series carried from one episode to the next: the thumbnail label, the release
slot, the playlist, the languages, the shared glossary and footers, and the episodes already out."""

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

REPO = Path(__file__).resolve().parent.parent
MEDIA = REPO / "skills" / "media"
sys.path[:0] = [str(REPO / "shared" / "py")]
from editkit import channel  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

SERIES = {"id": "tgt", "title": "台北大縱走", "label": "台北大縱走第{n_zh}段",
          "label_localized": {"en": "Taipei Grand Trail • Section {n}"}, "playlist": "一個人大縱走",
          "release": {"weekday": "thu", "time": "19:00", "timezone": "Asia/Taipei"},
          "episodes": [{"n": 4, "title": "第四段", "url": "https://youtu.be/_kelgtp9Pro"}]}


def W(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("CUTMATIC_CONFIG", str(tmp_path / "config"))
    chdir = tmp_path / "channel"
    W(chdir / "channel.json", {"version": 1, "name": "N", "language": "zh-TW", "series": [dict(SERIES)],
                               "description_footer": {"zh-TW": "播放清單", "en": "Playlist"},
                               "brand": {"label": {"fill": "#1B6E34"}}})
    W(chdir / "glossary.json", {"version": 1, "terms": {"台北大縱走": {"en": "Taipei Grand Trail", "ja": "台北大縦走"},
                                                       "七星山": {"en": "Mt. Qixing"}}})
    root = tmp_path / "ep6"
    e = root / ".edit"
    W(e / "project.json", {"version": 1, "brief": "x", "channel": str(chdir), "series": {"id": "tgt", "n": 6}})
    return Workspace(root), chdir


def test_labels_and_numbers():
    assert [channel.zh_number(n) for n in (1, 6, 10, 12, 20, 21)] == ["一", "六", "十", "十二", "二十", "二十一"]
    assert channel.series_label(SERIES, 6, "zh-TW") == "台北大縱走第六段"
    assert channel.series_label(SERIES, 6, "en") == "Taipei Grand Trail • Section 6"
    assert channel.series_label(SERIES, 6, "ja") == "台北大縱走第六段"          # no ja label: the original's
    assert channel.series_label(SERIES, None, "zh-TW") == ""


def test_next_release_slot():
    tz = ZoneInfo("Asia/Taipei")
    slot = SERIES["release"]
    # Friday 2026-12-18 → the Thursday after
    assert channel.next_release(slot, datetime(2026, 12, 18, 10, 0, tzinfo=tz)).isoformat() == "2026-12-24T19:00:00+08:00"
    # Thursday 18:00 is too close (2 h lead): next week
    assert channel.next_release(slot, datetime(2026, 12, 24, 18, 0, tzinfo=tz)).date().isoformat() == "2026-12-31"
    assert channel.next_release(slot, datetime(2026, 12, 24, 9, 0, tzinfo=tz)).date().isoformat() == "2026-12-24"
    with pytest.raises(channel.ChannelError):
        channel.next_release({"weekday": "xyz", "time": "19:00", "timezone": "UTC"})


def test_series_of_and_episodes(setup):
    ws, chdir = setup
    s, n = channel.series_of(ws)
    assert s["id"] == "tgt" and n == 6
    ch = json.loads((chdir / "channel.json").read_text())
    assert channel.add_episode(ch, "tgt", 6, "第六段", "https://youtu.be/Ab6j3tt1xfc", "2026-12-24T11:00:00Z")
    assert channel.add_episode(ch, "tgt", 6, "第六段 (new title)", "https://youtu.be/Ab6j3tt1xfc")
    eps = ch["series"][0]["episodes"]
    assert [e["n"] for e in eps] == [4, 6] and eps[1]["title"] == "第六段 (new title)"
    assert not channel.add_episode(ch, "nope", 1, "", "u")
    from editkit import schemas
    schemas.validate(ch, "channel")


def test_link_remembers_default_channel(setup, tmp_path):
    ws, chdir = setup
    fresh = Workspace(tmp_path / "ep7")
    with pytest.raises(channel.ChannelError, match=str(chdir)):
        channel.link(ws, chdir)                     # remembers it …
        channel.require(fresh)                      # … and a new folder is told where it is


def test_metadata_series_show_and_draft(setup):
    ws, _ = setup
    script = MEDIA / "youtube-metadata" / "scripts" / "metadata.py"
    r = subprocess.run([sys.executable, str(script), "--root", str(ws.root), "series"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "台北大縱走第六段" in r.stdout and "Taipei Grand Trail • Section 6" in r.stdout
    assert "https://youtu.be/_kelgtp9Pro" in r.stdout and "next:" in r.stdout


def test_publish_at_next(setup):
    ws, _ = setup
    sys.path[:0] = [str(MEDIA / "youtube-publish" / "scripts")]
    import publish
    iso = publish.resolve_publish_at(ws, "next")
    t = datetime.fromisoformat(iso)
    assert t.weekday() == 3 and (t.hour, t.minute) == (19, 0) and t.utcoffset().total_seconds() == 8 * 3600
    assert publish.resolve_publish_at(ws, "2026-12-24T19:00:00+08:00") == "2026-12-24T19:00:00+08:00"


def test_localize_reuses_channel(setup):
    ws, chdir = setup
    e = ws.root / ".edit"
    W(e / "timeline.json", {"version": 1, "revision": 1, "settings": {"width": 1920, "height": 1080, "fps": 30},
                            "lock": {"picture": True, "captions": True}, "scenes": [{"id": "S01", "title": "出發"}],
                            "clips": [{"id": "c1", "scene": "S01", "media": "A", "in": 0, "out": 20}]})
    W(e / "captions" / "cues.json", {"version": 1, "timeline_revision": 1, "cues": [
        {"id": "k0001", "start": 1.0, "end": 3.0, "text": "台北大縱走第六段出發", "words": ["w1"]}]})
    W(e / "publish" / "metadata.json", {"version": 1, "language": "zh-TW", "title": "台北大縱走第六段",
                                        "description": {"hook": "h", "body": "b"}, "chapters": []})
    ch = json.loads((chdir / "channel.json").read_text())
    ch["series"][0]["languages"] = ["en", "ja"]
    W(chdir / "channel.json", ch)
    script = MEDIA / "video-localize" / "scripts" / "localize.py"
    r = subprocess.run([sys.executable, str(script), "--root", str(ws.root), "prepare"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "en ja" in r.stdout
    gl = json.loads((e / "localize" / "glossary.json").read_text())
    assert gl["terms"]["台北大縱走"]["en"] == "Taipei Grand Trail"
    assert "七星山" not in gl["terms"]                       # not in this video: not copied
    assert json.loads((e / "localize" / "en" / "text.json").read_text())["footer"] == "Playlist"
    assert "footer" not in json.loads((e / "localize" / "ja" / "text.json").read_text())

    # a translated footer and a new name go back to the channel for the next episode
    tj = e / "localize" / "ja" / "text.json"
    t = json.loads(tj.read_text())
    t["footer"] = "再生リスト"
    tj.write_text(json.dumps(t, ensure_ascii=False))
    gl["terms"]["九五峯"] = {"en": "Jiuwu Peak", "ja": "九五峯"}
    (e / "localize" / "glossary.json").write_text(json.dumps(gl, ensure_ascii=False))
    r = subprocess.run([sys.executable, str(script), "--root", str(ws.root), "channel-save", "en", "ja"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    ch = json.loads((chdir / "channel.json").read_text())
    assert ch["description_footer"]["ja"] == "再生リスト" and ch["description_footer"]["en"] == "Playlist"
    assert ch["series"][0]["languages"] == ["en", "ja"]
    cg = json.loads((chdir / "glossary.json").read_text())
    assert cg["terms"]["九五峯"]["en"] == "Jiuwu Peak" and cg["terms"]["七星山"]["en"] == "Mt. Qixing"


def test_tag_budget_counts_every_language(setup):
    ws, _ = setup
    sys.path[:0] = [str(MEDIA / "video-localize" / "scripts")]
    import localize
    W(ws.metadata, {"version": 1, "language": "zh-TW", "title": "t", "tags": ["台北大縱走"] * 1 + ["x" * 200],
                    "localizations": {"en": {"tags": ["y" * 200]}, "ja": {"tags": ["z" * 150]}}})
    lines = localize.tag_budget(ws)
    assert lines[0].startswith("tags: ") and "/500" in lines[0]
    assert len(lines) == 2 and "over YouTube's limit" in lines[1]


def test_thumbnail_series_label_and_pill(setup):
    pytest.importorskip("PIL")
    sys.path[:0] = [str(MEDIA / "video-thumbnail" / "scripts")]
    import thumbs as T
    from PIL import Image
    frame = Image.new("RGB", (1920, 1080), (90, 120, 160))
    font = T.font_for("zh-TW", "", "台北大縱走第六段挑戰一天走兩段攻頂九五峯")
    v = {"template": "bold", "text": "挑戰一天 / [走兩段？]", "position": "left", "label": "台北大縱走第六段",
         "pill": "攻頂九五峯 375m"}
    img, lay = T.render(frame, v, font, {"label": {"fill": "#1B6E34"}})
    boxes = {name: box for name, box, _ in lay["boxes"]}
    assert {"text", "label", "pill"} <= boxes.keys()
    lx0, ly0, lx1, ly1 = boxes["label"]
    tx0, ty0, tx1, ty1 = boxes["text"]
    assert ly1 <= ty0, "the headline starts below the series label"
    px0, py0, px1, py1 = boxes["pill"]
    assert py1 <= T.BADGE_ZONE[1], "the pill stays above the length badge"
    assert not [w for w in T.checks(lay, v["text"], "zh-TW") if "bottom-right" in w]
