from editkit.paths import Workspace, find_root, iter_footage, media_id_for


def test_find_root_walks_up_to_existing_edit(tmp_path, monkeypatch):
    monkeypatch.delenv("EDITKIT_ROOT", raising=False)
    (tmp_path / ".edit").mkdir()
    sub = tmp_path / "day1"
    sub.mkdir()
    assert find_root(sub) == tmp_path.resolve()


def test_media_id_collisions():
    taken = {"DJI_0012"}
    assert media_id_for("a/DJI_0012.MP4", taken) == "DJI_0012-2"
    assert media_id_for("IMG 3301 (1).MOV") == "IMG_3301_1"


def test_iter_footage_skips_hidden_and_sidecars(tmp_path):
    for rel in ["a.MP4", "b.LRF", ".edit/proxies/a.mp4", ".claude/x.mp4", "day2/c.mov", "notes.txt",
                "mic/voice.wav", "music/song.mp3", "BGM/x.wav"]:
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"")
    rels = lambda it: [p.relative_to(tmp_path).as_posix() for p in it]  # noqa: E731
    assert rels(iter_footage(tmp_path)) == ["a.MP4", "day2/c.mov"]
    assert rels(iter_footage(tmp_path, kinds=("video", "audio"))) == ["a.MP4", "day2/c.mov", "mic/voice.wav"]


def test_workspace_paths(tmp_path):
    ws = Workspace(tmp_path)
    assert ws.timeline == tmp_path.resolve() / ".edit" / "timeline.json"
    assert ws.analysis("A").name == "A"
