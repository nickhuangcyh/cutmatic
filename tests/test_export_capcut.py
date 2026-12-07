"""video-export-capcut: the draft (µs times, tracks, muting, one material per segment), its
read-back check, and the draft-folder handling (never touch a user's draft, recycle our own,
refuse an open one)."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "skills" / "media" / "video-export-capcut" / "scripts"
sys.path[:0] = [str(SCRIPTS)]
import capcut  # noqa: E402
import draft  # noqa: E402
from editkit import edl  # noqa: E402
from test_export_otio import RATE, fake_prober, make_real_files, make_ws, needs_ffmpeg  # noqa: E402


def built(tmp_path):
    e = edl.build(make_ws(tmp_path), "測試", prober=fake_prober)
    return e, draft.build(e, "測試", 1_700_000_000_000_000)


def test_microseconds_are_whole_frames():
    e = edl.Edit.__new__(edl.Edit)
    e.rate = RATE
    assert draft.us(e, 30) == 1_001_000 and draft.us(e, 1) == 33_367
    assert round(draft.us(e, 17982) * RATE / 1_000_000) == 17982
    assert draft.gain(0) == 1.0 and draft.gain(-6) == pytest.approx(0.501187, abs=1e-6)


def test_transitions_become_hard_cuts_at_the_start_of_the_overlap(tmp_path):
    e = edl.build(make_ws(tmp_path), "t", prober=fake_prober)
    v1 = e.tracks[0]
    cuts = draft.hard_cuts(v1)
    for a, b in zip(cuts, cuts[1:]):
        assert a.end == b.start
    assert cuts[0].start == 0 and cuts[-1].end == e.frames
    for tr in v1.transitions:
        k = next(n for n, i in enumerate(v1.items) if i.name == tr.clip)
        assert cuts[k].start == tr.start                          # the incoming clip starts with the overlap
        assert cuts[k].src == v1.items[k].src - tr.length // 2    # and shows the same source frame there
    assert [i.start for i in v1.items] != [i.start for i in cuts]  # the edit itself is untouched


def test_draft_tracks_muting_and_materials(tmp_path):
    e, parts = built(tmp_path)
    d = parts["draft"]
    tracks = d["tracks"]
    assert [t["type"] for t in tracks] == ["video"] * len(e.video()) + ["audio"] * len(e.audio())
    assert tracks[0]["flag"] == 0 and all(t["flag"] == draft.OVERLAY_FLAG for t in tracks[1:len(e.video())])
    audio = tracks[len(e.video()):]
    assert [t["name"] for t in audio] == ["Mix", "Voice 1", "Voice 2", "Ambience", "Music 1", "Music 2"]
    assert [t["attribute"] for t in audio] == [0, 1, 1, 1, 1, 1]
    assert all(s["volume"] == 0.0 for t in tracks[:len(e.video())] for s in t["segments"])
    amb = {s["material_id"]: s for s in audio[3]["segments"]}
    mats = {m["id"]: m for m in d["materials"]["audios"]}
    c4 = next(s for mid, s in amb.items() if mats[mid]["name"].startswith("c4"))
    assert c4["volume"] == draft.gain(-6)
    segs = [s for t in tracks for s in t["segments"]]
    assert len({s["material_id"] for s in segs}) == len(segs)      # one material per segment, like CapCut
    for kind in ("speeds", "canvases", "sound_channel_mappings", "placeholder_infos", "vocal_separations"):
        ids = [m["id"] for m in d["materials"][kind]]
        assert len(ids) == len(set(ids))
        assert all(sum(i in s["extra_material_refs"] for s in segs) == 1 for i in ids)
    assert d["duration"] == draft.us(e, e.frames) and d["fps"] == 29.97
    assert d["canvas_config"]["width"] == 1920 and d["canvas_config"]["height"] == 1080
    assert {m["path"] for m in d["materials"]["videos"]} >= {str(tmp_path / "A.mp4"), str(tmp_path / ".edit/graphics/P1.mov")}
    pool = next(g for g in parts["meta"]["draft_materials"] if g["type"] == 0)["value"]
    assert len(pool) == len(e.media)


def test_check_reads_the_draft_back(tmp_path):
    e, parts = built(tmp_path)
    assert capcut.check(e, parts) == []
    parts["draft"]["tracks"][1]["segments"][0]["source_timerange"]["start"] += draft.us(e, 1)
    assert capcut.check(e, parts)


def test_template_holds_nothing_from_the_machine_it_came_from():
    text = draft.TEMPLATE.read_text(encoding="utf-8")
    tpl = json.loads(text)
    plat = tpl["draft"]["platform"]
    assert not any(plat.get(k) for k in ("device_id", "hard_disk_id", "mac_address"))
    assert "/Users/" not in text and "C:\\\\Users" not in text


def write_draft(tmp_path, root):
    e, parts = built(tmp_path)
    folder = root / "測試"
    assert capcut.make_room(folder, root) is None
    draft.write(parts, folder, root)
    (folder / capcut.MARKER).write_text("{}")
    return folder, parts


def test_draft_folder_layout(tmp_path):
    root = tmp_path / "drafts"
    root.mkdir()
    (tmp_path / "ws").mkdir()
    folder, parts = write_draft(tmp_path / "ws", root)
    tid = parts["timeline_id"]
    for rel in ("draft_info.json", f"Timelines/{tid}/draft_info.json", "Timelines/project.json",
                "draft_meta_info.json", "timeline_layout.json", "draft_settings"):
        assert (folder / rel).is_file(), rel
    meta = json.loads((folder / "draft_meta_info.json").read_text())
    assert meta["draft_fold_path"] == str(folder) and meta["draft_root_path"] == str(root)
    assert json.loads((folder / "Timelines/project.json").read_text())["main_timeline_id"] == tid


def test_make_room_never_touches_a_users_draft_and_recycles_ours(tmp_path):
    root = tmp_path / "drafts"
    (root / "mine").mkdir(parents=True)
    (root / "mine" / "draft_info.json").write_text("{}")
    assert "not made by this skill" in capcut.make_room(root / "mine", root)
    assert (root / "mine" / "draft_info.json").exists()

    (tmp_path / "ws").mkdir()
    folder, _ = write_draft(tmp_path / "ws", root)
    (folder / ".locked").touch()
    assert "open in CapCut" in capcut.make_room(folder, root)
    (folder / ".locked").unlink()
    for _ in (1, 2):
        assert capcut.make_room(folder, root) is None and not folder.exists()
        folder.mkdir()
        (folder / capcut.MARKER).write_text("{}")
    assert sorted(p.name for p in (root / ".recycle_bin").iterdir()) == ["測試", "測試 (1)"]


def test_a_recycled_draft_is_listed_in_capcuts_trash(tmp_path):
    root = tmp_path / "drafts"
    (tmp_path / "ws").mkdir()
    root.mkdir()
    folder, _ = write_draft(tmp_path / "ws", root)
    entry = {"draft_name": "測試", "draft_id": "X", "draft_fold_path": str(folder),
             "draft_json_file": str(folder / "draft_info.json"), "draft_root_path": str(root), "tm_draft_removed": 0}
    (root / "root_meta_info.json").write_text(json.dumps({"all_draft_store": [entry], "draft_ids": 1,
                                                          "root_path": str(root)}))
    assert capcut.make_room(folder, root) is None
    trash = json.loads((root / ".recycle_bin" / "root_meta_info.json").read_text())
    (e,) = trash["all_draft_store"]
    moved = root / ".recycle_bin" / "測試"
    assert e["draft_fold_path"] == str(moved) and e["draft_json_file"] == str(moved / "draft_info.json")
    assert e["draft_root_path"] == str(root) and e["tm_draft_removed"] > 0 and e["draft_id"] == "X"


def test_safe_name():
    assert capcut.safe_name('台北/大縱走: "第二段"') == "台北_大縱走_ _第二段_"
    assert capcut.safe_name("..") == "edit"


@needs_ffmpeg
def test_capcut_end_to_end(tmp_path):
    ws, drafts = tmp_path / "七星山", tmp_path / "drafts"
    ws.mkdir()
    drafts.mkdir()
    make_real_files(ws)

    def run(*extra):
        return subprocess.run(["uv", "run", "--quiet", str(SCRIPTS / "capcut.py"), "--root", str(ws),
                               "--drafts", str(drafts), *extra], capture_output=True, text=True)

    r = run("--dry-run")
    assert r.returncode == 0, r.stdout + r.stderr
    assert not any(drafts.iterdir()) and not (ws / ".edit/export").exists()
    r = run()
    assert r.returncode == 0, r.stdout + r.stderr
    folder = drafts / "七星山（自動剪輯）"
    marker = json.loads((folder / capcut.MARKER).read_text())
    side = json.loads((ws / ".edit/export/capcut.json").read_text())
    assert side["draft"] == str(folder) and side["export_key"] == marker["export_key"] and side["mix"]
    assert side["timeline_revision"] == 3 and marker["footage"] == str(ws)
    assert [t["enabled"] for t in side["tracks"] if t["kind"] == "audio"] == [True] + [False] * 5
    assert any("hard cut in CapCut" in w for w in side["warnings"])
    assert "captions are not in the draft" in r.stdout and "(muted)" in r.stdout
    d = json.loads((folder / "draft_info.json").read_text())
    b = next(m for m in d["materials"]["videos"] if m["path"].endswith("B.mp4"))
    assert (b["width"], b["height"]) == (320, 180) and b["duration"] == 60_000_000
    r = run()                                                       # again: the first one goes to the bin
    assert r.returncode == 0, r.stdout + r.stderr
    assert (drafts / ".recycle_bin" / "七星山（自動剪輯）" / capcut.MARKER).exists() and folder.exists()
