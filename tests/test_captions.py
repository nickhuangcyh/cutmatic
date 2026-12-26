"""video-captions: line breaking, punctuation, corrections that survive re-cuts, timing, review round trip."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "skills" / "media" / "video-captions" / "scripts"
sys.path[:0] = [str(SCRIPTS), str(SCRIPTS / "_shared")]
captions = pytest.importorskip("captions")
pytest.importorskip("jieba")
from editkit import captioning as sg  # noqa: E402
from editkit import cues as cuefiles  # noqa: E402


def words(spec, media="A", t0=0.0, clip="c001"):
    """spec: list of (text, duration[, pause_after]) -> mapped words, ~0.2 s per CJK char."""
    out, t = [], t0
    for k, item in enumerate(spec):
        text, dur = item[0], item[1]
        out.append({"id": f"{media}:w{k:05d}", "text": text, "out_start": round(t, 3),
                    "out_end": round(t + dur, 3), "clip": clip, "prob": 0.9})
        t += dur + (item[2] if len(item) > 2 else 0.0)
    return out


def chars(text, per=0.2, pause_after=None):
    """Each CJK character as its own word (as Whisper often does)."""
    pause_after = pause_after or {}
    return [(ch, per, pause_after.get(i, 0.0)) for i, ch in enumerate(text)]


def texts(cues):
    return [c["text"] for c in cues]


def test_width_counts_cjk_as_one_and_latin_as_half():
    assert sg.width("台北大縱走") == 5
    assert sg.width("0.2K") == 2
    assert sg.width("Yeah, 走") == 4.0


def test_lines_fit_and_never_split_a_word_or_a_glossary_term():
    text = "然後這裡其實也是台北大縱走第一段的終點"          # 19 chars: needs two lines
    ws = words(chars(text))
    cues, _ = sg.make_cues(ws, [], [], {}, terms=("台北大縱走",))
    assert all(sg.width(t) <= 16 for t in texts(cues))
    assert "".join(texts(cues)).replace(" ", "") == text
    assert not any(t.endswith("台北") for t in texts(cues))   # the term stays whole


def test_pause_becomes_a_space_and_long_pause_a_new_caption():
    ws = words([("今天", 0.4, 0.4), ("是", 0.2), ("選舉日", 0.6, 1.2), ("大家", 0.4), ("好", 0.2)])
    cues, _ = sg.make_cues(ws, [], [], {})
    assert texts(cues) == ["今天 是選舉日", "大家好"]


def test_punctuation_modes_question_and_english_commas():
    ws = words([("大家", 0.3), ("有", 0.2), ("看到", 0.3), ("嗎", 0.2, 0.4), ("就是", 0.3), ("這座", 0.4)])
    assert texts(sg.make_cues(ws, [], [], {})[0])[0] == "大家有看到嗎？"          # question + pause: a break
    full = sg.make_cues(words([("好", 0.3, 0.4), ("我們", 0.4), ("走吧", 0.4)]), [], [], {"punctuation": "full"})[0]
    assert texts(full) == ["好，我們走吧"]
    en = sg.make_cues(words([("Yeah,", 0.3), ("let's", 0.3), ("go", 0.3)]), [], [], {})[0]
    assert texts(en) == ["Yeah, let's go"]


def test_transcript_marks_digits_and_units():
    ws = words([("目前", 0.3), ("到", 0.2), ("0.", 0.2, 0.3), ("4", 0.2), ("K", 0.2), ("了", 0.2)])
    assert texts(sg.make_cues(ws, [], [], {})[0]) == ["目前到0.4K了"]
    ws = words([("搭", 0.2), ("10", 0.2), ("8", 0.2), ("的", 0.2), ("公車", 0.4)])
    assert texts(sg.make_cues(ws, [], [], {})[0]) == ["搭108的公車"]
    ws = words([("地方、", 0.4), ("冒煙", 0.4), ("的", 0.2), ("地方，", 0.4), ("那邊", 0.4)])
    assert texts(sg.make_cues(ws, [], [], {})[0]) == ["地方 冒煙的地方 那邊"]


def test_hesitations_go_but_sentence_particles_stay():
    ws = words([("嗯", 0.3), ("這邊", 0.3), ("超", 0.2), ("陡", 0.2), ("啊", 0.2, 0.0)])
    ws[4]["filler"] = True                                      # video-transcribe flags 啊 too
    assert texts(sg.make_cues(ws, [], [], {})[0]) == ["這邊超陡啊"]


def test_a_new_source_clip_starts_a_new_caption():
    a = words([("不愧是", 0.6), ("最難的", 0.6), ("一段", 0.4)], media="A")
    b = words([("靠！", 0.3), ("看到", 0.3), ("蛇", 0.3)], media="B", t0=1.65)
    cues, _ = sg.make_cues(a + b, [], [], {})
    assert texts(cues) == ["不愧是最難的一段", "靠！看到蛇"]


def test_timing_lingers_never_overlaps_and_closes_flicker_gaps():
    ws = words([("第一句", 0.6, 0.2), ("話", 0.2, 1.0), ("第二句", 0.6)])
    cues, _ = sg.make_cues(ws, [], [], {}, duration=30)
    assert len(cues) == 2
    assert cues[0]["end"] <= cues[1]["start"] - sg.FRAME + 1e-9
    assert cues[1]["end"] == pytest.approx(cues[1]["start"] + max(0.6 + sg.LINGER, sg.MIN_DUR), abs=0.01)


def test_corrections_apply_by_word_ids_split_remove_and_survive_a_recut():
    ws = words(chars("行使自己的公平權利"))
    ids = [w["id"] for w in ws]
    fix = {"id": "x0001", "words": ids, "orig": "行使自己的公平權利", "text": "行使自己的公民權利", "by": "user",
           "at": "2026-12-06T00:00:00"}
    cues, unmatched = sg.make_cues(ws, [fix], [], {})
    assert texts(cues) == ["行使自己的公民權利"] and cues[0]["correction"] == "x0001" and not unmatched
    # re-cut: the same words later in the film, with other words around them
    moved = words(chars("大家好"), media="B") + [dict(w, out_start=w["out_start"] + 5, out_end=w["out_end"] + 5)
                                                for w in ws]
    cues, _ = sg.make_cues(moved, [fix], [], {})
    assert texts(cues)[-1] == "行使自己的公民權利"
    # split with " / " and remove with ""
    split = dict(fix, text="行使自己的 / 公民權利")
    cues, _ = sg.make_cues(ws, [split], [], {})
    assert texts(cues) == ["行使自己的", "公民權利"] and cues[0]["end"] <= cues[1]["start"]
    assert sg.make_cues(ws, [dict(fix, text="")], [], {})[0] == []
    # words cut out of the film: reported, not applied
    _, unmatched = sg.make_cues(ws[:4], [fix], [], {})
    assert [u["id"] for u in unmatched] == ["x0001"]


def test_a_corrected_caption_is_not_merged_with_its_neighbours():
    ws = words(chars("這邊真的是好") + chars("陡根本看不出來是路"))
    ids = [w["id"] for w in ws]
    fixes = [{"id": "x0001", "words": ids[:6], "orig": "這邊真的是好", "text": "這邊真的是好陡", "by": "agent"},
             {"id": "x0002", "words": ids[6:], "orig": "陡根本看不出來是路", "text": "根本看不出來是路", "by": "agent"}]
    assert texts(sg.make_cues(ws, fixes, [], {})[0]) == ["這邊真的是好陡", "根本看不出來是路"]


def test_ids_stay_put_when_a_caption_is_removed_or_split():
    ws = (words(chars("第一句話"), media="A") + words(chars("路人講話"), media="B", t0=2)
          + words(chars("第三句話很長的一句"), media="C", t0=4))
    first, _ = sg.make_cues(ws, [], [], {})
    assert [c["id"] for c in first] == ["k0001", "k0002", "k0003"]
    b = [w["id"] for w in ws if w["id"].startswith("B:")]
    c = [w["id"] for w in ws if w["id"].startswith("C:")]
    fixes = [{"id": "x0001", "words": b, "orig": "路人講話", "text": "", "by": "user"},
             {"id": "x0002", "words": c, "orig": "第三句話很長的一句", "text": "第三句話 / 很長的一句", "by": "user"}]
    second, _ = sg.make_cues(ws, fixes, [], {})
    sg.keep_ids(second, first)
    assert [(c["id"], c["text"]) for c in second] == [("k0001", "第一句話"), ("k0003", "第三句話"),
                                                    ("k0004", "很長的一句")]
    # the same words heard twice (teaser + body) keep their own ids
    twice = words(chars("最難的一段")) + words(chars("最難的一段"), t0=30, clip="c050")
    twice[5:] = [dict(w, id=v["id"]) for w, v in zip(twice[5:], twice[:5])]
    a, _ = sg.make_cues(twice, [], [], {})
    b2, _ = sg.make_cues(twice, [], [], {})
    sg.keep_ids(b2, list(reversed(a)))
    assert [c["id"] for c in b2] == ["k0001", "k0002"]


def test_the_same_words_heard_twice_get_the_fix_twice():
    ws = words(chars("最難的一段"))
    twice = ws + [dict(w, out_start=w["out_start"] + 10, out_end=w["out_end"] + 10, clip="c050") for w in ws]
    fix = {"id": "x0001", "words": [w["id"] for w in ws], "orig": "最難的一段", "text": "最難的一段！", "by": "agent"}
    cues, _ = sg.make_cues(twice, [fix], [], {})
    assert texts(cues) == ["最難的一段！", "最難的一段！"]


def test_review_parse_and_term_changes():
    line = "k0010 00:22.0 ?| 然後 行使自己的公平權利"
    m = cuefiles.LINE.match(line)
    assert m and m.group(1) == "k0010" and m.group(4) == "然後 行使自己的公平權利"
    assert cuefiles.LINE.match("k0003 00:08.4 ✎| ")
    ch = captions.term_changes([{"orig": "大屯山竹峰", "text": "大屯山主峰", "by": "user"},
                                {"orig": "不愧是台北大縱", "text": "不愧是台北大縱走", "by": "agent"}])
    assert ("竹峰", "主峰", "user") in ch or ("竹", "主", "user") not in ch


def test_build_refuses_without_picture_lock(tmp_path):
    edit = tmp_path / ".edit"
    edit.mkdir()
    (edit / "timeline.json").write_text(json.dumps({
        "version": 1, "settings": {"width": 1280, "height": 720, "fps": 30},
        "lock": {"picture": False, "captions": False},
        "clips": [{"id": "c001", "media": "A", "in": 0, "out": 2}]}), encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPTS / "captions.py"), "--root", str(tmp_path), "build"],
                       capture_output=True, text=True)
    assert r.returncode != 0 and "lock.picture" in (r.stdout + r.stderr)


def _project(tmp_path):
    edit = tmp_path / ".edit"
    (edit / "analysis" / "A").mkdir(parents=True)
    ws = [{"id": f"A:w{k:05d}", "start": 0.5 + 0.25 * k, "end": 0.5 + 0.25 * k + 0.22, "text": ch, "prob": 0.9}
          for k, ch in enumerate("大家好今天要去大屯山竹峰")]
    (edit / "analysis" / "A" / "transcript.json").write_text(json.dumps({
        "version": 1, "media": "A", "language": "zh", "backend": "test",
        "segments": [{"id": "A:s0000", "start": 0.5, "end": ws[-1]["end"], "text": "大家好今天要去大屯山竹峰",
                      "words": ws}]}, ensure_ascii=False), encoding="utf-8")
    (edit / "project.json").write_text(json.dumps({"version": 1, "brief": "t", "language": "zh",
                                                   "glossary": [{"term": "大屯山"}]}), encoding="utf-8")
    (edit / "timeline.json").write_text(json.dumps({
        "version": 1, "revision": 1, "settings": {"width": 1280, "height": 720, "fps": 30},
        "lock": {"picture": True, "captions": False},
        "scenes": [{"id": "S01", "title": "開場"}],
        "clips": [{"id": "c001", "scene": "S01", "media": "A", "in": 0.0, "out": 4.0}]}), encoding="utf-8")
    return edit


def _run(script, *args, root):
    return subprocess.run([sys.executable, str(script), "--root", str(root), *args], capture_output=True, text=True)


def test_gate3_build_qc_user_fix_and_lock(tmp_path):
    edit = _project(tmp_path)
    media = SCRIPTS.parent.parent
    qc, lock = media / "video-qc" / "scripts" / "qc.py", media / "vlog-director" / "scripts" / "lock.py"
    r = _run(SCRIPTS / "captions.py", "build", root=tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    review = edit / "captions" / "review.md"
    body = review.read_text(encoding="utf-8")
    assert "## S01 開場" in body and "| 大家好今天要去大屯山竹峰" in body
    assert (edit / "captions" / "captions.srt").read_text(encoding="utf-8").startswith("1\n00:00:00,500 --> ")
    # locking before qc is refused
    assert _run(lock, "captions", root=tmp_path).returncode == 1
    # the user fixes a word
    review.write_text(body.replace("大屯山竹峰", "大屯山主峰"), encoding="utf-8")
    r = _run(SCRIPTS / "captions.py", "apply", "--by", "user", root=tmp_path)
    assert r.returncode == 0 and "1 caption(s) changed by user" in r.stdout, r.stdout + r.stderr
    corr = json.loads((edit / "captions" / "corrections.json").read_text(encoding="utf-8"))["items"]
    assert corr[0]["orig"].endswith("竹峰") and corr[0]["text"].endswith("主峰") and corr[0]["by"] == "user"
    assert "大屯山主峰" in (edit / "captions" / "captions.srt").read_text(encoding="utf-8")
    # an old review.md can no longer be applied
    review.write_text(body, encoding="utf-8")
    assert _run(SCRIPTS / "captions.py", "apply", root=tmp_path).returncode != 0
    r = _run(qc, "--captions", root=tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    rep = json.loads((edit / "qc" / "captions.json").read_text(encoding="utf-8"))
    cer = next(c for c in rep["checks"] if c["id"] == "caption_corrections")
    assert cer["value"] > 0.02 and cer["warning"] and rep["passed"]      # a warning, never a failure
    r = _run(lock, "captions", root=tmp_path)
    assert r.returncode == 0, r.stdout
    assert json.loads((edit / "timeline.json").read_text(encoding="utf-8"))["lock"]["captions"] is True


def test_removing_the_teaser_line_keeps_the_same_words_in_the_body(tmp_path):
    edit = _project(tmp_path)
    tl = json.loads((edit / "timeline.json").read_text(encoding="utf-8"))
    tl["scenes"].insert(0, {"id": "S00", "title": "預告"})
    tl["clips"] = [{"id": "c001", "scene": "S00", "media": "A", "in": 0.0, "out": 4.0},
                   {"id": "c002", "scene": "S01", "media": "A", "in": 0.0, "out": 4.0}]
    (edit / "timeline.json").write_text(json.dumps(tl), encoding="utf-8")
    review = edit / "captions" / "review.md"
    srt = edit / "captions" / "captions.srt"
    assert _run(SCRIPTS / "captions.py", "build", root=tmp_path).returncode == 0
    # a spelling fix in one place is a fix wherever those words are heard
    review.write_text(review.read_text(encoding="utf-8").replace("竹峰", "主峰", 1), encoding="utf-8")
    assert _run(SCRIPTS / "captions.py", "apply", "--by", "agent", root=tmp_path).returncode == 0
    assert srt.read_text(encoding="utf-8").count("大屯山主峰") == 2
    # removing the teaser line removes it there only, and the body line keeps its id
    lines = review.read_text(encoding="utf-8").splitlines()
    ids = [ln.split()[0] for ln in lines if ln.startswith("k")]
    lines = [ln.split("|")[0] + "|" if ln.startswith(ids[0]) else ln for ln in lines]
    review.write_text("\n".join(lines), encoding="utf-8")
    r = _run(SCRIPTS / "captions.py", "apply", "--by", "user", root=tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    assert srt.read_text(encoding="utf-8").count("大屯山主峰") == 1
    body = review.read_text(encoding="utf-8")
    assert ids[0] not in body and f"{ids[1]} " in body and "大屯山主峰" in body
    # fixing the body's line again later doesn't bring the teaser's back
    review.write_text(body.replace("大屯山主峰", "大屯山主峰！"), encoding="utf-8")
    assert _run(SCRIPTS / "captions.py", "apply", "--by", "user", root=tmp_path).returncode == 0
    assert srt.read_text(encoding="utf-8").count("大屯山主峰") == 1 and "主峰！" in srt.read_text(encoding="utf-8")


def test_build_makes_a_captioned_preview_of_the_current_rough_cut(tmp_path):
    from editkit import ffmpeg
    exe = ffmpeg.find("ffmpeg")
    if not exe:
        pytest.skip("ffmpeg not installed")
    edit = _project(tmp_path)
    render = edit / "render"
    render.mkdir()
    subprocess.run([exe, "-v", "error", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=30:duration=4",
                    "-f", "lavfi", "-i", "sine=duration=4", "-shortest", "-pix_fmt", "yuv420p",
                    str(render / "roughcut.mp4")], check=True)
    meta = {"version": 1, "mode": "roughcut", "file": ".edit/render/roughcut.mp4", "timeline_revision": 1}
    (render / "roughcut.json").write_text(json.dumps(meta), encoding="utf-8")
    r = _run(SCRIPTS / "captions.py", "build", root=tmp_path)
    assert r.returncode == 0 and "roughcut_captions.mp4" in r.stdout, r.stdout + r.stderr
    out = render / "roughcut_captions.mp4"
    subs = subprocess.run([exe, "-v", "error", "-i", str(out), "-map", "0:s:0", "-f", "srt", "-"],
                          capture_output=True, text=True).stdout
    assert "大家好今天要去大屯山竹峰" in subs
    # a rough cut from an older timeline revision gets no preview (and a stale one is removed)
    (render / "roughcut.json").write_text(json.dumps(dict(meta, timeline_revision=0)), encoding="utf-8")
    r = _run(SCRIPTS / "captions.py", "build", root=tmp_path)
    assert r.returncode == 0 and "no captioned preview" in r.stdout and not out.exists()


def test_fixing_one_half_of_a_split_line_keeps_the_other_half():
    ws = words(chars("行使自己的公平權利"))
    heard = {w["id"]: w["text"] for w in ws}
    split = {"id": "x0001", "words": list(heard), "orig": "行使自己的公平權利", "text": "行使您的 / 公平權利", "by": "agent",
             "at": "2026-12-06T00:00:00"}
    corr = {"version": 1, "items": [split]}
    lines, _ = sg.make_cues(ws, corr["items"], [], {})
    assert cuefiles.set_text(corr, lines, lines[1]["id"], "公民權利", heard, "user")
    again, unmatched = sg.make_cues(ws, corr["items"], [], {})
    assert texts(again) == ["行使您的", "公民權利"] and not unmatched
    assert "".join(i["orig"] for i in corr["items"]) == "行使自己的公平權利"
    assert [i["by"] for i in corr["items"]] == ["agent", "user"]
    # the same with one half removed, and the same text again is no change
    assert cuefiles.set_text(corr, again, again[0]["id"], "", heard, "user")
    left, _ = sg.make_cues(ws, corr["items"], [], {})
    assert texts(left) == ["公民權利"]
    assert not cuefiles.set_text(corr, left, left[0]["id"], " 公民權利 ", heard, "user")


def test_review_line_shows_clip_ids_and_old_lines_still_parse():
    m = cuefiles.LINE.match("k0006 00:12.0 [c006] ✎| 達成 九五峯")
    assert m and m.group(1) == "k0006" and m.group(3) == "✎" and m.group(4) == "達成 九五峯"
    m = cuefiles.LINE.match("k0007 00:14.2 [c006-2,c007] | 山當裡的農民")
    assert m and m.group(4) == "山當裡的農民"
    assert cuefiles.LINE.match("k0008 00:16.0 ?| 舊格式")                 # review.md from before clip ids
    assert cuefiles.clip_label({"clips": ["c006", "c006", "c007"]}) == " [c006,c007]"
    assert cuefiles.clip_label({"clips": []}) == ""


def test_single_character_captions_are_stubs():
    assert sg.is_stub("峰") and sg.is_stub("…") and sg.is_stub("？") and sg.is_stub("")
    assert not sg.is_stub("九五峯") and not sg.is_stub("OK")


def test_show_changes_lists_new_changed_and_removed_captions(capsys):
    before = [{"id": "k0001", "start": 1.0, "text": "馬城 秋五", "clips": ["c006"]},
              {"id": "k0002", "start": 3.0, "text": "走吧", "clips": ["c007"]}]
    after = [{"id": "k0001", "start": 1.0, "text": "達成 九五峯", "clips": ["c006"]},
             {"id": "k0117", "start": 2.5, "text": "峰", "clips": ["c006"]}]
    captions.show_changes(before, after)
    out = capsys.readouterr().out
    assert "1 new, 1 changed, 1 removed" in out
    assert "~ k0001 00:01.0 [c006] | 馬城 秋五 → 達成 九五峯" in out
    assert "+ k0117 00:02.5 [c006] | 峰" in out and "single-character" in out
    assert "- k0002 00:03.0 [c007] | 走吧" in out
    captions.show_changes([], after)                                        # first build: nothing to compare
    assert capsys.readouterr().out == ""


def test_apply_prints_every_new_caption_and_flags_a_leftover(tmp_path):
    edit = _project(tmp_path)
    assert _run(SCRIPTS / "captions.py", "build", root=tmp_path).returncode == 0
    review = edit / "captions" / "review.md"
    body = review.read_text(encoding="utf-8")
    assert "k0001 00:00.5 [c001] | 大家好今天要去大屯山竹峰" in body      # the rough cut's clip id
    # a fix that leaves one word on its own line
    review.write_text(body.replace("大屯山竹峰", "大屯山主 / 峰"), encoding="utf-8")
    r = _run(SCRIPTS / "captions.py", "apply", root=tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "~ k0001 00:00.5 [c001] | 大家好今天要去大屯山竹峰 → 大家好今天要去大屯山主" in r.stdout
    assert "+ k0002" in r.stdout and "| 峰" in r.stdout and "single-character" in r.stdout
    assert "WARNING k0002" in r.stdout
    body = review.read_text(encoding="utf-8")
    assert "只有一個字" in body and "「峰」" in body
    # the flagged list is not parsed as caption lines: clearing the leftover removes it
    import re
    review.write_text(re.sub(r"^(k0002 .*\|) 峰$", r"\1", body, flags=re.M), encoding="utf-8")
    r = _run(SCRIPTS / "captions.py", "apply", root=tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "- k0002" in r.stdout and "WARNING" not in r.stdout
    assert "~ k0001" not in r.stdout                  # clearing one piece of a split fix keeps the rest of it
    srt = (edit / "captions" / "captions.srt").read_text(encoding="utf-8")
    assert "大家好今天要去大屯山主" in srt and "峰" not in srt
    corr = json.loads((edit / "captions" / "corrections.json").read_text(encoding="utf-8"))["items"]
    # each half has a fix of its own now, and the leftover is recorded as removed
    assert corr[0]["text"] == "大家好今天要去大屯山主" and corr[-1]["text"] == "" and corr[-1]["orig"] == "峰"


def test_changing_one_piece_when_another_is_cut_out_keeps_the_rest_of_the_fix():
    ws = words(chars("行使自己的公平權利"))
    heard = {w["id"]: w["text"] for w in ws}
    fix = {"id": "x0001", "words": list(heard), "orig": "行使自己的公平權利", "text": "行使您的 / 公平權利", "by": "agent"}
    corr = {"version": 1, "items": [fix]}
    lines, _ = sg.make_cues(ws, corr["items"], [], {})
    assert cuefiles.set_text(corr, lines[1:], lines[1]["id"], "公民權利", heard, "user")     # only the second half is on screen
    assert [(i["text"], len(i["history"])) for i in corr["items"]] == [("行使您的 / 公民權利", 1)]


def test_replace_piece_of_a_split_fix():
    assert cuefiles.replace_piece("大屯山主 / 峰", "峰", "") == "大屯山主"
    assert cuefiles.replace_piece("大屯山主 / 峰", "大屯山主", "大屯山主峰") == "大屯山主峰 / 峰"
    assert cuefiles.replace_piece("很長的一句話 後面還有", "後面還有", "") == "很長的一句話"


def test_jieba_syntax_warnings_are_silenced(tmp_path):
    fake = tmp_path / "fake"
    (fake / "jieba").mkdir(parents=True)
    (fake / "jieba" / "__init__.py").write_text(
        're_x = "\\d+\\.\\d"\n'                         # an invalid escape, as in jieba's source
        "def setLogLevel(n):\n    pass\n"
        "def lcut(t):\n    return list(t)\n", encoding="utf-8")
    code = (f"import sys; sys.path[:0] = [{str(fake)!r}, {str(SCRIPTS / '_shared')!r}]\n"
            "from editkit import captioning; print(sorted(captioning.word_boundaries('台北')))")
    r = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip() == "[0, 1, 2]", r.stderr
    assert "Warning" not in r.stderr, r.stderr
    plain = subprocess.run([sys.executable, "-B", "-c", f"import sys; sys.path[:0] = [{str(fake)!r}]; import jieba"],
                           capture_output=True, text=True)
    if sys.version_info >= (3, 12):
        assert "SyntaxWarning" in plain.stderr                    # the fake really warns without the guard
