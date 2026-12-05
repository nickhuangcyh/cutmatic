import json
import sys
from argparse import Namespace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "media" / "video-describe" / "scripts"))
describe = pytest.importorskip("describe")


def test_short_media():
    assert describe.short_media("DJI_20261128114925_0655_D") == "DJI_0655"
    assert describe.short_media("talk_zh") == "talk_zh"


def test_speech_is_split_by_word_midpoint():
    tr = {"segments": [{"start": 0, "end": 4, "text": "一二三四", "words": [
        {"start": 0, "end": 1, "text": "一"}, {"start": 1, "end": 2, "text": "二"},
        {"start": 2, "end": 3, "text": "三"}, {"start": 3, "end": 4, "text": "四"}]}]}
    assert describe.speech_for(tr, 0, 2) == "一二"
    assert describe.speech_for(tr, 2, 4) == "三四"
    assert describe.speech_for(None, 0, 2) == ""


def test_batches_split_on_size_and_long_gaps():
    c = [{"abs": float(i)} for i in range(25)]
    assert [len(b) for b in describe.make_batches(c, 20)] == [20, 5]
    gap = [{"abs": float(i)} for i in range(10)] + [{"abs": 5000.0 + i} for i in range(5)]
    assert [len(b) for b in describe.make_batches(gap, 20)] == [10, 5]
    small_gap = [{"abs": float(i)} for i in range(3)] + [{"abs": 5000.0}]
    assert [len(b) for b in describe.make_batches(small_gap, 20)] == [4]   # too small to split


def test_check_entry():
    ok, err = describe.check_entry({"shot": "a:s001", "summary": "步道", "highlight": "0.55",
                                    "shot_type": "POV", "tags": "trail, Forest"}, {"a:s001"})
    assert err is None and ok["highlight"] == 0.55 and ok["shot_type"] == "pov" and ok["tags"] == ["forest", "trail"]
    assert describe.check_entry({"shot": "b:s001", "summary": "x", "highlight": 0.5}, {"a:s001"})[1]
    assert describe.check_entry({"shot": "a:s001", "summary": "", "highlight": 0.5}, {"a:s001"})[1]
    assert describe.check_entry({"shot": "a:s001", "summary": "x", "highlight": 1.5}, {"a:s001"})[1]
    assert describe.check_entry({"shot": "a:s001", "summary": "x", "highlight": 0.5, "shot_type": "drone"}, {"a:s001"})[1]


def _workspace(root: Path):
    from PIL import Image

    edit = root / ".edit"
    media = []
    for mid, t in (("clip_b", "2026-01-01T03:00:00+00:00"), ("clip_a", "2026-01-01T02:00:00+00:00")):
        a = edit / "analysis" / mid
        (a / "frames").mkdir(parents=True)
        shots = []
        for n in (1, 2):
            kf = []
            for k in range(3):
                p = a / "frames" / f"s{n:03d}_{k}.jpg"
                Image.new("RGB", (320, 180), (40 * n, 80, 120)).save(p)
                kf.append({"t": n + k * 0.3, "path": p.relative_to(root).as_posix()})
            shots.append({"id": f"{mid}:s{n:03d}", "start": (n - 1) * 3.0, "end": n * 3.0, "keyframes": kf})
        (a / "scenes.json").write_text(json.dumps({"version": 1, "media": mid, "shots": shots}))
        (a / "quality.json").write_text(json.dumps({"version": 1, "media": mid, "shots": [
            {"shot": f"{mid}:s001", "score": 0.9, "usable": True},
            {"shot": f"{mid}:s002", "score": 0.1, "usable": mid != "clip_b"}]}))
        media.append({"id": mid, "kind": "video", "path": f"{mid}.mp4", "creation_time": t,
                      "creation_time_source": "metadata"})
    (edit / "media").mkdir(parents=True)
    (edit / "media" / "index.json").write_text(json.dumps({"version": 1, "media": media}))


def test_prepare_then_merge(tmp_path, capsys):
    pytest.importorskip("PIL")
    _workspace(tmp_path)
    args = Namespace(root=str(tmp_path), media=None, batch_size=20, include_rejects=False, redo=False)
    assert describe.cmd_prepare(args) == 0
    man = json.loads((tmp_path / ".edit/describe/manifest.json").read_text())
    assert len(man["batches"]) == 1
    # shooting order (clip_a first), clip_b:s002 rejected by quality
    assert man["batches"][0]["shots"] == ["clip_a:s001", "clip_a:s002", "clip_b:s001"]
    task = (tmp_path / man["batches"][0]["task"]).read_text()
    assert "clip_a:s001" in task and "highlight scale" in task
    assert (tmp_path / man["batches"][0]["sheet"]).exists()

    res = tmp_path / man["batches"][0]["result"]
    res.write_text(json.dumps({"shots": [
        {"shot": "clip_a:s001", "summary": "步道入口", "highlight": 0.6, "shot_type": "establishing"},
        {"shot": "clip_a:s002", "summary": "走路", "highlight": 0.3}]}))
    assert describe.cmd_merge(Namespace(root=str(tmp_path))) == 1      # clip_b:s001 missing
    assert "clip_b:s001" in capsys.readouterr().out
    d = json.loads((tmp_path / ".edit/analysis/clip_a/describe.json").read_text())
    assert [s["shot"] for s in d["shots"]] == ["clip_a:s001", "clip_a:s002"]

    res.write_text(json.dumps({"shots": [{"shot": "clip_b:s001", "summary": "山景", "highlight": 0.8}]}))
    assert describe.cmd_merge(Namespace(root=str(tmp_path))) == 1      # the a-shots now "missing" from this result…
    d = json.loads((tmp_path / ".edit/analysis/clip_a/describe.json").read_text())
    assert len(d["shots"]) == 2                                          # …but earlier merges are kept

    # a second prepare only offers what is still undescribed
    assert describe.cmd_prepare(args) == 0
    assert not json.loads((tmp_path / ".edit/describe/manifest.json").read_text())["batches"]
