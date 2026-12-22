"""youtube-metadata + editkit.digest / channel: the film's digest, chapters from the scenes,
the composed description and YouTube's limits — on a synthetic workspace (no ffmpeg)."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "media" / "youtube-metadata"
SCRIPTS = SKILL / "scripts"
sys.path[:0] = [str(SCRIPTS), str(REPO / "shared" / "py")]
meta = pytest.importorskip("meta")
from editkit import channel, digest, publish  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

GPX = """<?xml version="1.0"?>
<gpx xmlns="http://www.topografix.com/GPX/1/1" version="1.1">
  <wpt lat="25.1726" lon="121.5126"><ele>1120</ele><name>七星山主峰</name></wpt>
  <trk><trkseg>
    <trkpt lat="25.1700" lon="121.5100"><ele>800</ele></trkpt>
    <trkpt lat="25.1710" lon="121.5110"><ele>850</ele></trkpt>
    <trkpt lat="25.1705" lon="121.5115"><ele>830</ele></trkpt>
    <trkpt lat="25.1726" lon="121.5126"><ele>980</ele></trkpt>
  </trkseg></trk>
</gpx>"""


def W(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False) if not isinstance(data, str) else data, encoding="utf-8")


@pytest.fixture
def ws(tmp_path):
    """A finished 75 s film: S00 teaser (6 s), S01 (30 s), S02 (4 s), S03 (35 s)."""
    root = tmp_path / "trip"
    e = root / ".edit"
    clips = [
        {"id": "c001", "scene": "S00", "media": "A", "in": 0, "out": 6, "shot": "A:s001"},
        {"id": "c002", "scene": "S01", "media": "A", "in": 10, "out": 40, "shot": "A:s002"},
        {"id": "c003", "scene": "S02", "media": "B", "in": 0, "out": 4, "shot": "B:s001"},
        {"id": "c004", "scene": "S03", "media": "B", "in": 10, "out": 45, "shot": "B:s002"},
        {"id": "c005", "track": "overlay", "scene": "S01", "media": "B", "in": 0, "out": 3, "at": 12, "shot": "B:s001"},
    ]
    W(e / "timeline.json", {"version": 1, "revision": 3, "settings": {"width": 1920, "height": 1080, "fps": 30},
                            "lock": {"picture": True, "captions": True},
                            "scenes": [{"id": "S00", "title": "精彩預告"}, {"id": "S01", "title": "出發：小油坑"},
                                       {"id": "S02", "title": "過渡"}, {"id": "S03", "title": "七星山主峰"}],
                            "clips": clips,
                            "overlays": [{"id": "P1", "scene": "S03", "template": "place", "at": 41, "duration": 4,
                                          "params": {"title": "七星山主峰", "subtitle": "海拔 1120 m"}}],
                            "music": [{"block": "M1", "source": "quiet-hours-morning-trail", "at": 0}]})
    W(e / "captions" / "cues.json", {"version": 1, "timeline_revision": 3, "cues": [
        {"id": "k0001", "start": 1.0, "end": 3.0, "text": "今天我們要去爬七星山", "words": ["w1"]},
        {"id": "k0002", "start": 7.0, "end": 9.5, "text": "從小油坑出發", "words": ["w2"]},
        {"id": "k0003", "start": 50.0, "end": 52.0, "text": "終於到山頂了", "words": ["w3"]}]})
    W(e / "plan" / "outline.md", "# 七星山小旅行\n\n**長度：** 1 分鐘\n")
    W(e / "project.json", {"version": 1, "brief": "週末登山 vlog", "language": "zh",
                           "glossary": [{"term": "七星山"}, {"term": "小油坑"}]})
    W(e / "media" / "index.json", {"version": 1, "media": [
        {"id": "A", "path": "A.mp4", "kind": "video", "creation_time": "2026-11-28T09:00:00+08:00",
         "gps": {"lat": 25.17261, "lon": 121.51263}, "device": "DJI Osmo Pocket 3"},
        {"id": "B", "path": "B.mp4", "kind": "video", "creation_time": "2026-11-28T10:30:00+08:00"}]})
    W(e / "analysis" / "A" / "describe.json", {"version": 1, "media": "A", "shots": [
        {"shot": "A:s001", "summary": "自拍，笑著說要去爬山", "highlight": 0.7, "shot_type": "selfie"},
        {"shot": "A:s002", "summary": "小油坑冒著硫磺煙", "highlight": 0.9, "shot_type": "wide", "location": "小油坑"}]})
    W(e / "analysis" / "A" / "quality.json", {"version": 1, "media": "A", "shots": [
        {"shot": "A:s001", "score": 0.8, "usable": True, "faces": 1}]})
    W(e / "analysis" / "B" / "describe.json", {"version": 1, "media": "B", "shots": [
        {"shot": "B:s001", "summary": "步道階梯", "highlight": 0.3},
        {"shot": "B:s002", "summary": "七星山主峰的山頂標示", "highlight": 0.95, "shot_type": "medium"}]})
    W(e / "music" / "credits.txt", "Morning Trail by Quiet Hours\n")
    W(e / "render" / "final.json", {"version": 1, "mode": "final", "file": ".edit/render/final.mp4",
                                    "timeline_revision": 3, "duration": 75.0, "width": 3840, "height": 2160})
    W(root / "七星山.gpx", GPX)
    W(e / "plan" / "graphics.json", {"version": 1, "gpx": "七星山.gpx", "cards": []})
    return Workspace(root)


def run(ws, *args):
    return subprocess.run([sys.executable, str(SCRIPTS / "metadata.py"), "--root", str(ws.root), *args],
                          capture_output=True, text=True)


def test_digest_quotes_the_film(ws):
    d = digest.build(ws)
    assert d["title"] == "七星山小旅行" and d["duration"] == 75 and d["lines_from"] == "captions"
    s01 = next(s for s in d["scenes"] if s["id"] == "S01")
    assert s01["said"] == ["從小油坑出發"] and (s01["start"], s01["end"]) == (6, 36)
    assert s01["shots"][0]["summary"] == "小油坑冒著硫磺煙"              # strongest first
    assert next(s for s in d["scenes"] if s["id"] == "S03")["cards"][0]["title"] == "七星山主峰"
    assert d["dates"] == ["2026-11-28"] and d["gps"] == {"lat": 25.1726, "lon": 121.5126}
    assert d["route"]["max_ele"] == 980 and d["route"]["climb_m"] == 200     # 50 + 150, the dip is not climbing
    assert d["best"][0]["shot"] == "B:s002" and d["film"]["current"]
    md = digest.markdown(d)
    assert "### S01 出發：小油坑 (0:06–0:36, 30 s)" in md and "Morning Trail" in md
    assert "`B:s001` ★0.30: 步道階梯" in md and next(s for s in d["scenes"] if s["id"] == "S01")["shots"][1]["at"] == 12


def test_digest_falls_back_to_the_transcript_when_captions_are_stale(ws):
    cues = json.loads((ws.captions_dir / "cues.json").read_text())
    cues["timeline_revision"] = 2
    W(ws.captions_dir / "cues.json", cues)
    W(ws.analysis("A") / "transcript.json", {"version": 1, "media": "A", "segments": [
        {"id": "A:s0000", "start": 11, "end": 12, "text": "出發", "words": [
            {"id": "A:w0", "start": 11.0, "end": 11.4, "text": "出"}, {"id": "A:w1", "start": 11.5, "end": 12.0, "text": "發"}]}]})
    d = digest.build(ws)
    assert d["lines_from"] == "transcript"
    assert next(s for s in d["scenes"] if s["id"] == "S01")["said"] == ["出發"]


def test_chapters_join_short_scenes_and_start_at_zero(ws):
    tl = digest.timeline(ws)
    from editkit import timemap
    scenes = meta.scene_list(tl, timemap.scene_spans(tl))
    prop = meta.propose_chapters(scenes)
    assert [c["scenes"] for c in prop] == [["S00", "S01", "S02"], ["S03"]]      # teaser → next, S02 → previous
    assert prop[0]["start"] == 0.0
    got, errors = meta.chapter_times([{"scene": "S01", "title": "出發"}, {"scene": "S03", "title": "登頂"}], scenes)
    assert any("at least 3" in e for e in errors)
    got, errors = meta.chapter_times([{"scene": "S00", "title": "預告"}, {"scene": "S01", "title": "出發"},
                                      {"scene": "S03", "title": "登頂"}], scenes)
    assert any("預告" in e and "shorter" in e for e in errors)
    got, errors = meta.chapter_times([{"scene": "S01", "title": "出發"}, {"scene": "S02", "title": "過渡"},
                                      {"scene": "S03", "title": "登頂"}], scenes)
    assert [c["time"] for c in got] == ["0:00", "0:36", "0:40"]
    assert any("過渡" in e for e in errors)                                       # 4 s chapter


def test_chapters_order_and_unknown_scenes(ws):
    scenes = [{"id": f"S0{i}", "title": "", "start": i * 20.0, "end": i * 20.0 + 20} for i in range(4)]
    assert meta.chapter_times([{"scene": "S09", "title": "x"}], scenes)[1]
    assert "order" in meta.chapter_times([{"scene": "S02", "title": "a"}, {"scene": "S01", "title": "b"}], scenes)[1][0]
    got, errors = meta.chapter_times([{"scene": s["id"], "title": f"T{i}"} for i, s in enumerate(scenes)], scenes)
    assert not errors and [c["time"] for c in got] == ["0:00", "0:20", "0:40", "1:00"]


def test_limits():
    assert meta.tags_length(["七星山", "hiking taiwan"]) == 3 + 15 + 1
    e, w = meta.check_text("a" * 101, "ok")
    assert e and "100" in e[0]
    e, w = meta.check_text("七" * 40, "ok")
    assert not e and w                                                            # 80 columns
    assert meta.check_text("ok", "a <b>")[0]
    assert meta.check_text("ok", "字" * 1700)[0]                                   # 5100 bytes
    e, _ = meta.check_tags(["x" * 300, "y" * 300], [])
    assert e
    e, _ = meta.check_tags([], ["#a b"] + [f"#t{i}" for i in range(15)])
    assert len(e) == 2
    assert meta.norm_hashtag("七星山") == "#七星山"


def test_compose_order_and_headings():
    ch = [{"time": "0:00", "title": "出發"}, {"time": "0:36", "title": "登頂"}]
    text = meta.compose({"hook": "鉤子", "body": "內文"}, ch, "Song by X\n", "訂閱我", ["#a", "#b"], "zh-TW", {})
    assert text == "鉤子\n\n內文\n\n章節\n0:00 出發\n0:36 登頂\n\n配樂\nSong by X\n\n訂閱我\n\n#a #b\n"
    text = meta.compose({"hook": "Hook"}, ch, "(no credit needed)\n", "", [], "en", {"chapters": False})
    assert text == "Hook\n"


def test_channel_link_and_footer(ws, tmp_path):
    r = run(ws, "channel", "show")
    assert r.returncode == 1 and "channel use" in r.stdout
    r = run(ws, "channel", "use", str(tmp_path / "頻道"), "--name", "Nick 爬山")
    assert r.returncode == 0, r.stdout + r.stderr
    d, ch = channel.load(ws)
    assert d == (tmp_path / "頻道").resolve() and ch["name"] == "Nick 爬山"
    assert channel.footer({"description_footer": {"zh-TW": "中", "en": "EN"}, "language": "zh-TW"}, "en") == "EN"
    assert channel.footer({"description_footer": {"zh-TW": "中"}, "language": "zh-TW"}, "ja") == "中"


def test_channel_edit_sets_and_unsets_preferences(ws, tmp_path):
    r = run(ws, "channel", "edit", "--set", "mix.duck_db=22")
    assert r.returncode == 1 and "channel use" in r.stdout
    assert channel.edit_prefs(ws) == {}
    run(ws, "channel", "use", str(tmp_path / "ch"), "--name", "Nick")
    r = run(ws, "channel", "edit", "--set", "mix.duck_db=22", "--set", "never_mute_clips=true",
            "--set", 'music.genres=["country","acoustic"]', "--set", "music.notes=鄉村 吉他")
    assert r.returncode == 0, r.stdout
    assert channel.edit_prefs(ws) == {"mix": {"duck_db": 22}, "never_mute_clips": True,
                                      "music": {"genres": ["country", "acoustic"], "notes": "鄉村 吉他"}}
    r = run(ws, "channel", "edit", "--set", "mix.duck_db=loud")             # not a number: nothing saved
    assert r.returncode == 1 and "duck_db" in r.stdout
    r = run(ws, "channel", "edit", "--set", "cards.heights=sea")             # not in the enum
    assert r.returncode == 1 and channel.edit_prefs(ws)["mix"]["duck_db"] == 22
    r = run(ws, "channel", "edit", "--unset", "mix.duck_db", "--unset", "music.genres")
    assert r.returncode == 0
    assert channel.edit_prefs(ws) == {"never_mute_clips": True, "music": {"notes": "鄉村 吉他"}}
    r = run(ws, "channel", "show")
    assert "never_mute_clips = true" in r.stdout and "music.notes" in r.stdout


def test_draft_check_approve(ws, tmp_path):
    run(ws, "channel", "use", str(tmp_path / "ch"), "--name", "Nick")
    chf = tmp_path / "ch" / "channel.json"
    ch = json.loads(chf.read_text())
    ch.update({"description_footer": "IG: @nick", "default_tags": ["登山", "台灣登山"], "default_hashtags": ["#登山"]})
    W(chf, ch)
    r = run(ws, "draft")
    assert r.returncode == 0, r.stdout + r.stderr
    m = json.loads(ws.metadata.read_text())
    assert m["recording_date"] == "2026-11-28" and m["tags"] == ["登山", "台灣登山"] and m["category_id"] == "19"
    assert m["chapters"] == [] and m["description"]["chapters"] is False        # only 2 chapters possible
    r = run(ws, "check")
    assert r.returncode == 1 and "no title" in r.stdout
    m.update({"title": "七星山小油坑登山｜一小時攻頂", "title_candidates": [{"title": "a"}, {"title": "b"}, {"title": "c"}],
              "description": {"hook": "第一次爬七星山！", "body": "路線：小油坑 → 主峰", "chapters": False},
              "tags": ["登山", "七星山", "小油坑", "陽明山", "台北登山"], "hashtags": ["七星山", "#陽明山"]})
    W(ws.metadata, m)
    r = run(ws, "approve")
    assert r.returncode == 1 and "changed since" in r.stdout                      # never checked / shown
    r = run(ws, "check")
    assert r.returncode == 0, r.stdout
    desc = (ws.publish_dir / "description.txt").read_text()
    assert desc == "第一次爬七星山！\n\n路線：小油坑 → 主峰\n\n配樂\nMorning Trail by Quiet Hours\n\nIG: @nick\n\n#七星山 #陽明山\n"
    assert "exactly as it will appear" in (ws.publish_dir / "metadata.md").read_text()
    r = run(ws, "approve")
    assert r.returncode == 0, r.stdout
    m = json.loads(ws.metadata.read_text())
    assert m["approved"]["hash"] == m["compiled"]["hash"]
    assert m["compiled"]["key"] == publish.metadata_key(ws, json.loads(ws.timeline.read_text()))
    W(ws.music_dir / "credits.txt", "Another Song\n")                             # music swapped
    assert m["compiled"]["key"] != publish.metadata_key(ws, json.loads(ws.timeline.read_text()))


def test_localizations_are_composed_and_checked(ws, tmp_path):
    run(ws, "channel", "use", str(tmp_path / "ch"), "--name", "Nick")
    W(ws.metadata, {"version": 1, "language": "zh-TW", "title": "七星山", "description": {"hook": "嗨"},
                    "tags": ["a", "b", "c", "d", "e"],
                    "category_id": "19", "localizations": {"en": {"title": "Mt. Qixing", "hook": "Hi",
                                                                   "tags": ["Taiwan hiking"]},
                                                            "ja": {"title": "<七星山>"}}})
    r = run(ws, "check")
    assert r.returncode == 1 and "localizations.ja" in r.stdout
    m = json.loads(ws.metadata.read_text())
    assert m["compiled"]["localizations"]["en"]["description"].startswith("Hi\n\nMusic\nMorning Trail")
    assert "Taiwan hiking" in m["compiled"]["tags"]


def test_skill_files_are_valid():
    text = (SKILL / "SKILL.md").read_text()
    assert text.startswith("---\nname: youtube-metadata\n")
    for ref in ("references/metadata-format.md", "references/titles.md"):
        assert (SKILL / ref).exists()


def test_director_status_shows_the_metadata(ws, tmp_path):
    status = REPO / "skills" / "media" / "vlog-director" / "scripts" / "status.py"

    def line22():
        r = subprocess.run([sys.executable, str(status), "--root", str(ws.root)], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        return next((ln for ln in r.stdout.splitlines() if ln.startswith("22.")), None)

    assert line22() is None                                                      # not started: no line
    W(ws.metadata, {"version": 1, "title": "七星山", "description": {"hook": "嗨", "chapters": False},
                    "tags": ["a", "b", "c", "d", "e"], "category_id": "19", "language": "zh-TW",
                    "localizations": {"en": {"title": "Mt. Qixing", "hook": "Hi"}}})
    assert line22().endswith(": draft")
    assert run(ws, "check").returncode == 0
    assert "waiting for the user's OK; also in en" in line22()
    assert run(ws, "approve").returncode == 0
    assert "approved" in line22()
    W(ws.music_dir / "credits.txt", "Another Song\n")
    assert "stale" in line22()


def test_engage_rules():
    import engage
    cues = [{"id": "k0001", "start": 50.0, "end": 52.0, "text": "七星山是火山 所以叫七星山"}]
    q = {"question": "為什麼叫七星山？", "options": ["七個山頭", "七顆星", "七條路"], "answer": "七個山頭",
         "at": "0:51", "keywords": ["七星山"]}
    good = {"pinned_comment": "差點在山頂被吹走 😂\n👉 0:51 直接看山頂\n你爬過七星山嗎？🤔", "poll": {},
            "quiz": [q, {**q, "at": 50, "options": ["七顆星", "七個山頭", "七條路"]}]}
    assert engage.check(good, 75.0, cues) == ([], [])
    assert engage.parse_at("1:02:03") == 3723 and engage.parse_at("9:56") == 596 and engage.parse_at("x") is None

    def errs(**kw):
        return " | ".join(engage.check({**good, **kw}, 75.0, cues)[0])
    assert "end it with a question" in errs(pinned_comment="記得訂閱")
    assert "empty" in errs(pinned_comment="")
    assert "1 question(s)" in errs(quiz=[q])
    assert errs(quiz=[]) == ""                                                       # the quiz is optional
    assert "4 question(s)" in errs(quiz=[q] * 4)
    assert "exactly 3 options" in errs(quiz=[q, {**q, "options": ["a", "b"]}])
    assert "the same" in errs(quiz=[q, {**q, "options": ["a", "a", "b"], "answer": "b"}])
    assert "exactly one of the options" in errs(quiz=[q, {**q, "answer": "八個山頭"}])
    assert "outside the film" in errs(quiz=[q, {**q, "at": "1:30"}])
    assert "missing or unreadable" in errs(quiz=[q, {**q, "at": ""}])
    assert "poll: 1 option(s)" in errs(poll={"question": "下次去哪？", "options": ["大屯山"]})
    assert "poll: 5 option(s)" in errs(poll={"question": "下次去哪？", "options": list("abcde")})
    assert errs(poll={"question": "下次去哪？", "options": ["大屯山", "觀音山"]}) == ""
    _, warns = engage.check({**good, "quiz": [q, {**q, "at": "0:20"}]}, 75.0, cues)
    assert "said at 0:50" in warns[0]
    _, warns = engage.check({**good, "quiz": [q, {**q, "keywords": []}]}, 75.0, cues)
    assert "no keywords" in warns[0] and "every answer is option A" in warns[1]


def test_engage_prepare_and_check(ws):
    r = run(ws, "engage", "check")
    assert r.returncode == 1 and "engage prepare" in r.stdout
    r = run(ws, "engage", "prepare")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "1:15" in r.stdout and "出發：小油坑" in r.stdout
    p = ws.publish_dir / "engage.json"
    e = json.loads(p.read_text())
    assert len(e["quiz"]) == 3 and e["quiz"][0]["options"] == ["", "", ""]
    r = run(ws, "engage", "check")
    assert r.returncode == 1 and "pinned_comment" in r.stdout and "question(s)" not in r.stdout
    q = {"question": "從哪裡出發？", "options": ["小油坑", "冷水坑", "擎天崗"], "answer": "小油坑", "at": "0:08",
         "keywords": ["小油坑"], "explain": "從小油坑出發"}
    e.update({"pinned_comment": "👉 0:50 山頂到了！你最喜歡哪一段？", "quiz": [q, {**q, "question": "爬哪座山？", "options": ["七星山", "大屯山", "觀音山"],
                                                           "answer": "七星山", "at": "0:02", "keywords": ["七星山"]}],
              "poll": {"question": "下一集想看？", "options": ["大屯山", "觀音山"]}})
    W(p, e)
    r = run(ws, "engage", "check")
    assert r.returncode == 0, r.stdout
    md = (ws.publish_dir / "engage.md").read_text()
    assert "Q1. 從哪裡出發？" in md and "  B. 冷水坑" in md and "Q1: A. 小油坑 — 從小油坑出發 (0:08)" in md
    assert "Thursday or Friday" in md and "paste these" in md and "- 觀音山" in md
    assert json.loads(p.read_text())["checked"]["errors"] == 0


def test_pinned_comment_is_short_casual_with_one_question_and_a_time():
    import engage
    long_ = "這次" + "真的很好玩" * 40 + "你去過嗎？"
    _, w = engage.check({"pinned_comment": long_}, 75.0, [])
    assert any("characters" in x for x in w) and any("no time" in x for x in w)
    _, w = engage.check({"pinned_comment": "好冷！👉 1:02 看雪景。你怕冷嗎？還是怕熱？"}, 75.0, [])
    assert w == ["pinned_comment: more than one question — ask one that viewers can answer"]
    assert engage.TIME.search("👉 1:02:03 起") and not engage.TIME.search("比數 2026:1")


def test_avoid_terms_are_refused_everywhere_text_goes_to_youtube(ws, tmp_path):
    import engage
    proj = json.loads(ws.project.read_text())
    proj["avoid_terms"] = [{"term": "某某旅行社", "aliases": ["某某", "ACME"], "why": "不提公司名"}]
    W(ws.project, proj)
    assert run(ws, "channel", "use", str(tmp_path / "channel"), "--name", "山系").returncode == 0
    assert run(ws, "draft").returncode == 0
    m = json.loads(ws.metadata.read_text())
    m.update({"title": "七星山小油坑登山", "title_candidates": [{"title": "跟著某某爬七星山", "why": ""}],
              "description": {**m["description"], "hook": "台北最高峰", "body": "感謝某某旅行社安排"},
              "tags": ["七星山", "某某 旅行社"],
              "localizations": {"en": {"title": "Mt. Qixing with ACME", "hook": "Taipei's top", "body": "",
                                       "chapters": {c["scene"]: "x" for c in m["chapters"]}}}})
    W(ws.metadata, m)
    r = run(ws, "check")
    assert r.returncode == 1
    for where in ("ERROR title_candidates[1]: contains", "ERROR description: contains", "ERROR tag '某某 旅行社'",
                  "ERROR localizations.en.title"):
        assert where in r.stdout, r.stdout
    assert "不提公司名" in r.stdout and "ERROR title:" not in r.stdout
    e = {"pinned_comment": "感謝某某！👉 0:50 你去過嗎？", "quiz": [], "poll": {"question": "下次？", "options": ["某某", "海"]}}
    errors, _ = engage.check(e, 75.0, [], [{"term": "某某旅行社", "aliases": ["某某"], "why": ""}])
    assert {x.split(":")[0] for x in errors} == {"pinned_comment", "poll option"}
