"""video-localize: the review file round trip, per-language line rules, merged / dropped cues,
glossary consistency, and writing the localizations into metadata.json and the thumbnail plan."""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "skills" / "media" / "video-localize" / "scripts"
sys.path[:0] = [str(SCRIPTS), str(REPO / "shared" / "py")]
L = pytest.importorskip("loc")
from editkit.paths import Workspace  # noqa: E402

CUES = [
    {"id": "k0001", "start": 1.0, "end": 3.0, "text": "今天我們要去爬七星山", "words": ["w1"]},
    {"id": "k0002", "start": 3.2, "end": 4.0, "text": "從小油坑", "words": ["w2"]},
    {"id": "k0003", "start": 4.0, "end": 5.5, "text": "出發", "words": ["w3"]},
    {"id": "k0004", "start": 12.0, "end": 14.0, "text": "嗯", "words": ["w4"]},
    {"id": "k0005", "start": 30.0, "end": 33.0, "text": "終於到山頂了", "words": ["w5"]},
]


def W(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


@pytest.fixture
def ws(tmp_path):
    root = tmp_path / "trip"
    e = root / ".edit"
    W(e / "timeline.json", {"version": 1, "revision": 4, "settings": {"width": 1920, "height": 1080, "fps": 30},
                            "lock": {"picture": True, "captions": True},
                            "scenes": [{"id": "S01", "title": "出發"}, {"id": "S02", "title": "山頂"}],
                            "clips": [{"id": "c1", "scene": "S01", "media": "A", "in": 0, "out": 20},
                                      {"id": "c2", "scene": "S02", "media": "B", "in": 0, "out": 20}],
                            "overlays": [{"id": "P1", "scene": "S02", "template": "place", "at": 25, "duration": 4,
                                          "params": {"title": "七星山主峰"}}]})
    W(e / "captions" / "cues.json", {"version": 1, "timeline_revision": 4, "cues": CUES})
    W(e / "project.json", {"version": 1, "brief": "x", "glossary": [{"term": "小油坑"}]})
    W(e / "publish" / "metadata.json", {"version": 1, "language": "zh-TW", "title": "七星山小油坑登山",
                                        "description": {"hook": "台北最高峰其實很好爬", "body": "路線：小油坑 → 主峰"},
                                        "chapters": [{"scene": "S01", "title": "出發"}, {"scene": "S02", "title": "登頂"}]})
    W(e / "plan" / "thumbnails.json", {"version": 1, "variants": [
        {"id": "T1", "frame": "F01", "text": "一小時[登頂]", "subtext": "台北最高峰"},
        {"id": "T2", "frame": "F02", "template": "clean"}]})
    return Workspace(root)


def run(ws, *args):
    return subprocess.run([sys.executable, str(SCRIPTS / "localize.py"), "--root", str(ws.root), *args],
                          capture_output=True, text=True)


def fill(ws, lang, answers):
    p = ws.localize_dir / lang / "review.md"
    lines = []
    for ln in p.read_text().splitlines():
        m = re.match(r"^(k\d{4}) ", ln)
        if m and m.group(1) in answers:                       # lines end with "| " (nothing translated yet)
            ln = ln.rstrip() + " " + answers[m.group(1)]
        lines.append(ln)
    p.write_text("\n".join(lines) + "\n")


def test_rules_and_wrap():
    assert L.rule("en-GB") == (42, 2, 17) and L.rule("ja") == (16, 2, 4) and L.rule("xx") == L.DEFAULT_RULE
    assert L.count("七星山 です", "ja") == 5 and L.count("Mt. Qixing", "en") == 10
    long_ = "Today we are hiking up Mt. Qixing, the highest peak in Taipei"
    lines = L.wrap(long_, "en")
    assert len(lines) == 2 and all(len(x) <= 42 for x in lines) and " ".join(lines) == long_
    assert L.wrap("one / two", "en") == ["one", "two"]
    assert L.wrap("短い", "ja") == ["短い"]
    two = L.wrap("今日は台湾で一番高い七星山に登ります", "ja")
    assert len(two) == 2 and "".join(two) == "今日は台湾で一番高い七星山に登ります"


def test_build_merge_drop_and_checks():
    got = {"k0001": ("今天我們要去爬七星山", "Today we're climbing Mt. Qixing"),
           "k0002": ("從小油坑", "Starting from Xiaoyoukeng"), "k0003": ("出發", "^"),
           "k0004": ("嗯", "-"), "k0005": ("終於到山頂了", "Finally at the top")}
    gl = {"小油坑": {"en": "Xiaoyoukeng"}, "七星山": {"en": "Mt. Qixing"}}
    out, errors, warnings = L.build("en", CUES, got, gl)
    assert not errors
    assert [(c["id"], c["ids"], c["start"], c["end"]) for c in out] == [
        ("k0001", ["k0001"], 1.0, 3.0), ("k0002", ["k0002", "k0003"], 3.2, 5.5), ("k0005", ["k0005"], 30.0, 33.0)]
    assert out[1]["source"] == ["從小油坑", "出發"]
    srt = L.srt(out)
    assert srt.startswith("1\n00:00:01,000 --> 00:00:03,000\nToday we're climbing Mt. Qixing\n\n2\n00:00:03,200 --> 00:00:05,500")
    got["k0001"] = ("今天我們要去爬七星山", "Today we're hiking up Seven Star Mountain, which is the tallest one in all of Taipei city")
    got["k0005"] = ("終於到山頂了", "")
    got["k0003"] = ("出發!!", "Go")
    out, errors, warnings = L.build("en", CUES, got, gl)
    text = " | ".join(errors)
    assert "k0001: 3 lines" in text or "characters" in text
    assert "k0005: not translated" in text and "k0003: the Chinese line changed" in text
    assert any("Mt. Qixing" in w for w in warnings) and any("characters/s" in w for w in warnings)
    _, errors, _ = L.build("en", CUES, {**got, "k0001": ("今天我們要去爬七星山", "^")}, {})
    assert any("k0001: '^' needs" in e for e in errors)


def test_review_round_trip():
    text = L.review_text("en", CUES, {"k0002": "From Xiaoyoukeng"}, {c["id"]: "S01" for c in CUES}, {"S01": "出發"},
                         "cues abc")
    stamp, got = L.parse_review(text)
    assert stamp == "cues abc" and got["k0002"] == ("從小油坑", "From Xiaoyoukeng") and got["k0001"] == ("今天我們要去爬七星山", "")
    assert "## S01 出發" in text


def test_prepare_apply_end_to_end(ws):
    r = run(ws, "prepare", "zh-TW")
    assert r.returncode != 0 and "own language" in r.stderr
    r = run(ws, "prepare", "en")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "小油坑" in r.stdout and "七星山主峰" in r.stdout                             # glossary to fill
    gl = json.loads((ws.localize_dir / "glossary.json").read_text())
    assert gl["terms"]["小油坑"] == {"en": ""}
    gl["terms"]["小油坑"]["en"] = "Xiaoyoukeng"
    W(ws.localize_dir / "glossary.json", gl)
    text = json.loads((ws.localize_dir / "en" / "text.json").read_text())
    assert text["source"]["chapters"] == {"S01": "出發", "S02": "登頂"}
    assert text["thumbnails"] == {"T1": {"text": "", "subtext": ""}}
    r = run(ws, "apply", "en")
    assert r.returncode == 1 and "not translated" in r.stdout
    fill(ws, "en", {"k0001": "Today we're climbing Mt. Qixing", "k0002": "Starting from Xiaoyoukeng", "k0003": "^",
                    "k0004": "-", "k0005": "Finally at the top"})
    text.update({"title": "Mt. Qixing from Xiaoyoukeng | Taipei's highest peak", "hook": "Taipei's highest peak is easy",
                 "body": "Route: Xiaoyoukeng → summit", "chapters": {"S01": "Start", "S02": "Summit"},
                 "tags": ["Taipei hike", "Mt. Qixing"], "hashtags": ["#Taiwan"],
                 "thumbnails": {"T1": {"text": "Summit in [1 hour]", "subtext": "Taipei's highest"}}})
    (ws.localize_dir / "en" / "text.json").write_text(json.dumps(text, ensure_ascii=False))
    r = run(ws, "apply", "en")
    assert r.returncode == 0, r.stdout + r.stderr
    srt = (ws.localize_dir / "en" / "captions.en.srt").read_text()
    assert srt.count("-->") == 3 and "00:00:03,200 --> 00:00:05,500" in srt
    m = json.loads(ws.metadata.read_text())
    assert m["localizations"]["en"]["title"].startswith("Mt. Qixing") and m["localizations"]["en"]["chapters"]["S02"] == "Summit"
    plan = json.loads((ws.edit / "plan" / "thumbnails.json").read_text())
    assert plan["localized"]["en"]["T1"] == {"text": "Summit in [1 hour]", "subtext": "Taipei's highest"}
    assert "spot checks" in r.stdout and "metadata.py check" in r.stdout and "render --lang en" in r.stdout
    r = run(ws, "status")
    assert "en (English): 3 captions, metadata, thumbnail texts" in r.stdout
    # the captions are edited after the translation: unchanged lines are kept on prepare
    cues = json.loads((ws.captions_dir / "cues.json").read_text())
    cues["cues"][4]["text"] = "終於到山頂啦"
    W(ws.captions_dir / "cues.json", cues)
    assert "captions changed since" in run(ws, "status").stdout
    r = run(ws, "prepare", "en")
    assert "1 of 5 captions to translate (4 kept from before)" in r.stdout
    review = (ws.localize_dir / "en" / "review.md").read_text()
    assert "| 從小油坑 | Starting from Xiaoyoukeng" in review and re.search(r"k0005 .*\| 終於到山頂啦 \|\s*$", review, re.M)


def test_audience_records_the_choice(ws):
    r = run(ws, "audience")
    assert r.returncode == 0 and "no analytics yet" in r.stdout and "七星山主峰" in r.stdout
    assert run(ws, "audience", "--recommend", "en", "ja", "--note", "hikers").returncode == 0
    r = run(ws, "audience", "--choose", "en")
    assert "chosen by the user en" in r.stdout
    rec = json.loads((ws.localize_dir / "localize.json").read_text())
    assert rec["audience"] == {"recommended": ["en", "ja"], "notes": "hikers", "chosen": ["en"]}


def test_director_status_shows_the_languages(ws):
    status = REPO / "skills" / "media" / "vlog-director" / "scripts" / "status.py"
    W(ws.edit / "media" / "index.json", {"version": 1, "media": []})
    run(ws, "prepare", "en", "ja")
    rec = json.loads((ws.localize_dir / "localize.json").read_text())
    rec["languages"]["en"].update({"applied_at": "2026-12-10T00:00:00+00:00", "errors": 0})
    W(ws.localize_dir / "localize.json", rec)
    r = subprocess.run([sys.executable, str(status), "--root", str(ws.root)], capture_output=True, text=True)
    assert "24. other languages (video-localize, optional): en done, ja being translated" in r.stdout, r.stdout


def test_simplified_fixes():
    assert L.is_simplified("zh-Hans") and L.is_simplified("zh-CN") and L.is_simplified("zh-SG")
    assert not L.is_simplified("zh-TW") and not L.is_simplified("en")
    assert L.hans_fix("记得按赞订阅") == "记得点赞订阅" and L.hans_fix("帮我按个赞") == "帮我点个赞"
    assert L.hans_fix("路边有自动贩卖机") == "路边有自动售货机" and L.hans_fix("有贩卖机") == "有自动售货机"
    assert L.hans_fix("纪录一下") == "记录一下"
    assert L.hans_fix("这部纪录片打破纪录") == "这部纪录片打破纪录"                    # documentary, a record: right as is
    assert L.hans_fix("看影片") == "看视频"
    assert L.count("往冷水坑1.6K的方向走", "zh-Hans") == 10                       # like video-captions: ASCII ½


def test_simplified_prefill_keeps_edits(ws):
    pytest.importorskip("opencc")
    cues = json.loads((ws.captions_dir / "cues.json").read_text())
    cues["cues"].append({"id": "k0006", "start": 40.0, "end": 42.0, "text": "這邊有販賣機 記得按讚", "words": ["w6"]})
    W(ws.captions_dir / "cues.json", cues)
    m = json.loads(ws.metadata.read_text())
    m.update({"tags": ["台灣登山"], "hashtags": ["#台灣登山"]})
    W(ws.metadata, m)
    r = run(ws, "prepare", "zh-Hans")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "6 prefilled by OpenCC" in r.stdout
    p = ws.localize_dir / "zh-Hans" / "review.md"
    review = p.read_text()
    assert re.search(r"^k0001 00:01\.0 auto \| 今天我們要去爬七星山 \| 今天我们要去爬七星山$", review, re.M)
    assert "| 这边有自动售货机 记得点赞" in review
    text = json.loads((ws.localize_dir / "zh-Hans" / "text.json").read_text())
    assert text["title"] == "七星山小油坑登山" and text["hook"] == "台北最高峰其实很好爬"
    assert text["chapters"] == {"S01": "出发", "S02": "登顶"} and text["tags"] == ["台湾登山"]
    assert text["thumbnails"]["T1"] == {"text": "一小时[登顶]", "subtext": "台北最高峰"}
    assert "title" in text["prefilled"] and "chapters.S02" in text["prefilled"]
    # the agent reads and edits some lines; prepare again keeps them and their marks
    p.write_text(review.replace("k0001 00:01.0 auto | 今天我們要去爬七星山 | 今天我们要去爬七星山",
                                "k0001 00:01.0 | 今天我們要去爬七星山 | 今天我们去爬七星山"))
    text.update({"title": "台北最高峰七星山", "prefilled": []})
    (ws.localize_dir / "zh-Hans" / "text.json").write_text(json.dumps(text, ensure_ascii=False))
    r = run(ws, "prepare", "zh-Hans")
    assert "0 of 6 captions to translate (6 kept from before)" in r.stdout and "prefilled" not in r.stdout
    review = p.read_text()
    assert "k0001 00:01.0 | 今天我們要去爬七星山 | 今天我们去爬七星山" in review
    assert L.parse_auto(review) == {"k0002", "k0003", "k0004", "k0005", "k0006"}
    text = json.loads((ws.localize_dir / "zh-Hans" / "text.json").read_text())
    assert text["title"] == "台北最高峰七星山" and "prefilled" not in text
    # apply runs every check and reminds of the unread lines
    r = run(ws, "apply", "zh-Hans")
    assert "5 caption(s) still marked `auto`" in r.stdout


def test_notes_are_kept_and_printed(ws):
    run(ws, "prepare", "en")
    tj = ws.localize_dir / "en" / "text.json"
    text = json.loads(tj.read_text())
    assert text["notes"] == ""
    text["notes"] = "k0002: the user said to keep the spoken order"
    tj.write_text(json.dumps(text, ensure_ascii=False))
    run(ws, "prepare", "en")
    assert json.loads(tj.read_text())["notes"].startswith("k0002")


def test_avoid_terms_stop_a_translation(ws):
    proj = json.loads(ws.project.read_text())
    proj["avoid_terms"] = [{"term": "某某旅行社", "aliases": ["ACME Travel"], "why": "不提公司名"}]
    W(ws.project, proj)
    assert run(ws, "prepare", "en").returncode == 0
    fill(ws, "en", {"k0001": "Climbing Mt. Qixing with ACME travel", "k0002": "From Xiaoyoukeng", "k0003": "^",
                    "k0004": "-", "k0005": "At the top"})
    p = ws.localize_dir / "en" / "text.json"
    text = json.loads(p.read_text())
    text.update({"title": "Mt. Qixing", "hook": "Easy peak", "body": "Thanks to Acme  Travel",
                 "chapters": {"S01": "Start", "S02": "Summit"},
                 "thumbnails": {"T1": {"text": "Summit in [1 hour]", "subtext": "with ACME TRAVEL"}}})
    p.write_text(json.dumps(text, ensure_ascii=False))
    r = run(ws, "apply", "en")
    assert r.returncode == 1 and "not written" in r.stdout
    for where in ("k0001: contains 「某某旅行社」", "text.json body", "text.json thumbnails.T1.subtext"):
        assert where in r.stdout, r.stdout
    assert not (ws.localize_dir / "en" / "captions.en.srt").exists()
    assert "localizations" not in json.loads(ws.metadata.read_text())


def test_avoid_terms_catch_the_simplified_spelling(ws):
    pytest.importorskip("opencc")
    import localize
    proj = json.loads(ws.project.read_text())
    proj["avoid_terms"] = ["某某旅遊"]
    W(ws.project, proj)
    errs = localize.avoid_errors(ws, [{"id": "k0001", "text": "跟某某旅游去北陆"}], {"title": "京都五日"})
    assert errs and errs[0].startswith("k0001: contains 「某某旅遊」")


def test_fill_writes_numbered_translations_into_the_review_file():
    text = L.review_text("en", CUES, {}, {c["id"]: "S01" for c in CUES}, {"S01": "出發"}, "cues abc", auto={"k0002"})
    got, bad = L.parse_numbered("# notes\n2|From the trailhead\nk0005 | ^\n\nno number\n2|twice\n")
    assert got == {"k0002": "From the trailhead", "k0005": "^"} and bad == ["no number", "2|twice"]
    new, unknown = L.fill_review(text, {**got, "k0999": "x"})
    stamp, parsed = L.parse_review(new)
    assert unknown == ["k0999"] and stamp == "cues abc"
    assert parsed["k0002"][1] == "From the trailhead" and parsed["k0005"][1] == "^"
    assert {k: v[0] for k, v in parsed.items()} == {k: v[0] for k, v in L.parse_review(text)[1].items()}
    assert L.parse_auto(new) == set()
