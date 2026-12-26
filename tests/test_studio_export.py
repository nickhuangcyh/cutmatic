"""One export from the Studio: a copy of the edit, the other skills in turn, nothing made twice, and the user asked first."""

import json
import os
import shutil
import signal
import sys
import time
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "skills" / "media" / "video-studio" / "scripts")]
pytest.importorskip("starlette")
pytest.importorskip("jieba")
import exporting as X  # noqa: E402
import refit  # noqa: E402
import server as S  # noqa: E402
from editkit import audio, filelock, lock, ops, timemap  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402
from test_video_studio import AUTH, KEY, REPO, project  # noqa: E402

pytestmark = pytest.mark.skipif(not shutil.which("uv"), reason="needs uv")
LOUDER = [{"op": "set_mix", "duck_db": 22}]

# what each skill's program does to the files, without doing the work
FAKE = '''
import json, os, pathlib, sys, time
state, root = pathlib.Path(os.environ["EDITKIT_STATE"]), pathlib.Path(os.environ["EDITKIT_ROOT"])
tl = json.loads((state / "timeline.json").read_text())
with open(root / "ran.txt", "a") as f:
    f.write(json.dumps([pathlib.Path(__file__).stem, sys.argv[1:], tl.get("mix")]) + "\\n")
def report(name, ok=True):
    p = root / ".edit/qc" / (name + ".json"); p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps({"passed": ok, "checks": [{"id": "true_peak", "passed": ok, "details": "too loud", "events": [{"start": 1.25}]}]}))
'''
BODY = {
    "video-qc/scripts/qc.py": 'report("captions" if "--captions" in sys.argv else pathlib.Path(sys.argv[1]).stem, not (root / "bad").exists())\n',
    "audio-master/scripts/mix.py": '(root / ".edit/audio").mkdir(exist_ok=True)\n',
    "video-render/scripts/render.py": 'print("rendered 1/2"); print("  warning: odd colour")\n'
                                      'time.sleep(60 if (root / "slow").exists() else 0)\n'
                                      'p = root / ".edit/render/final.mp4"; p.parent.mkdir(exist_ok=True); p.write_text("video")\n',
    "video-motion-graphics/scripts/graphics.py": 'plan = json.loads((state / "plan/graphics.json").read_text())\n'
                                                 'for o, c in zip(tl["overlays"], plan["cards"], strict=True):\n'
                                                 '    o["file"] = c["id"] + ".mov"; (root / o["file"]).touch()\n'
                                                 '(state / "timeline.json").write_text(json.dumps(tl))\n',
    "music-library/scripts/library.py": 'tl["music"][0].pop("fitted"); tl["music"][0]["how"] = "fitted"\n'
                                        '(state / "timeline.json").write_text(json.dumps(tl))\n',
}


@pytest.fixture
def ws(tmp_path, monkeypatch):
    monkeypatch.delenv("EDITKIT_STATE", raising=False)
    media = tmp_path / "skills"
    for name, body in BODY.items():
        p = media / name
        p.parent.mkdir(parents=True)
        p.write_text(FAKE + body)
    monkeypatch.setattr(X, "MEDIA", media)
    root = tmp_path / "trip"
    root.mkdir()
    return project(root, lock={"picture": True, "captions": True, "captions_locked_at": "2026-01-01T00:00:00+00:00"})


def started(ws, monkeypatch, confirmed=False) -> str:
    """Start, but do the work in this process."""
    monkeypatch.setattr(X.subprocess, "Popen", lambda *_a, **_k: None)
    st = X.start(ws, "final", confirmed, by="user")
    monkeypatch.undo()
    monkeypatch.setattr(X, "MEDIA", ws.root.parent / "skills")
    return st["id"]


def ran(ws) -> list:
    return [json.loads(x) for x in (ws.root / "ran.txt").read_text().splitlines()]


def test_the_tools_read_the_copy(ws, tmp_path, monkeypatch):
    to = ws.edit / "studio" / "export"
    monkeypatch.setenv("EDITKIT_STATE", str(to))
    copy = Workspace(ws.root)
    assert (copy.timeline, copy.captions_dir, copy.music_plan) == (to / "timeline.json", to / "captions", to / "plan" / "music.json")
    assert (copy.media_index, copy.render_dir) == (ws.media_index, ws.render_dir)
    assert Workspace(tmp_path / "other").timeline == tmp_path / "other" / ".edit" / "timeline.json"      # another project's copy is ignored


def test_an_export_uses_the_moment_it_was_asked_for(ws, monkeypatch):
    ident = started(ws, monkeypatch)
    assert X.status(ws)["state"] == "running"
    with pytest.raises(ops.OpError, match="running already"):
        X.start(ws, "final", False, by="user")
    ops.apply(ws, LOUDER, by="user")                       # the user goes on editing
    assert X.run(ws, ident) == 0
    st = X.status(ws)
    assert (st["state"], st["file"], st["report"]["passed"], st["warnings"]) == ("done", ".edit/render/final.mp4", True, ["odd colour"])
    assert [s["state"] for s in st["steps"]] == ["done", "skip", "done", "done", "done", "done"]
    assert [r[0] for r in ran(ws)] == ["qc", "graphics", "mix", "render", "qc"] and all(r[2] is None for r in ran(ws))
    now = read_json(ws.timeline)
    assert now["mix"]["duck_db"] == 22 and now["overlays"][0]["file"] == "P1.mov"       # a card without a plan is drawn, not dropped
    assert [x["n"] for x in ops.since_approval(ws, read_json(ws.timeline))] == [1]


def test_the_user_sees_what_changed_since_they_approved(ws, monkeypatch):
    ops.approve(ws, lock.KINDS, by="user")
    assert ops.since_approval(ws, read_json(ws.timeline)) == []
    ops.apply(ws, LOUDER, by="agent", label="小聲")
    with pytest.raises(X.NotConfirmed) as no:
        X.start(ws, "final", False, by="agent")
    assert [c["label"] for c in no.value.changed] == ["小聲"] and X.status(ws) is None
    assert X.run(ws, started(ws, monkeypatch, confirmed=True)) == 0
    assert ops.since_approval(ws, read_json(ws.timeline)) == []         # confirmed is approved
    ops.undo(ws, by="user")
    assert [(c["n"], c["undone"]) for c in ops.since_approval(ws, read_json(ws.timeline))] == [(2, True)]
    ops.redo(ws, by="user")
    assert ops.since_approval(ws, read_json(ws.timeline)) == []


def test_nothing_starts_before_the_gates(ws):
    write_json(ws.timeline, {**read_json(ws.timeline), "lock": {"picture": True, "captions": False}})
    with pytest.raises(ops.OpError, match="approved the captions"):
        X.start(ws, "final", True, by="user")


def test_a_mix_that_fits_is_kept_and_fitted_music_comes_back(ws, monkeypatch):
    tl = read_json(ws.timeline)
    (ws.root / "m.wav").write_text("x")
    tl["music"] = [{"block": "M1", "track": "m.wav", "at": 0, "in": 0, "out": 5.5, "gain_db": 0, "fitted": 4.0}]
    write_json(ws.timeline, tl)
    assert X.run(ws, started(ws, monkeypatch)) == 0
    now = read_json(ws.timeline)
    assert "fitted" not in now["music"][0] and now["music"][0]["how"] == "fitted"
    key = audio.audio_key(timemap.normalize(json.loads(json.dumps(now))))
    write_json(ws.edit / "audio" / "mix.json", {"timeline_revision": 4, "audio_key": key, "file": "m.wav"})
    (ws.root / "ran.txt").unlink()
    assert X.run(ws, started(ws, monkeypatch)) == 0
    assert [r[0] for r in ran(ws)] == ["qc", "render", "qc"]


def test_failed_checks_are_told_with_their_times(ws, monkeypatch):
    (ws.root / "bad").touch()
    assert X.run(ws, started(ws, monkeypatch)) == 1
    st = X.status(ws)
    assert st["state"] == "failed" and "captions" in st["error"] and st["report"]["failed"][0]["at"] == [1.25]
    assert [r[0] for r in ran(ws)] == ["qc"]


@pytest.mark.skipif(os.name == "nt", reason="process groups")
def test_cancel_stops_everything_it_started(ws, monkeypatch):
    import subprocess
    (ws.root / "slow").touch()
    ident = started(ws, monkeypatch)
    code = (f"import sys; sys.path[:0] = [{str(REPO / 'skills/media/video-studio/scripts')!r}, {str(REPO / 'shared/py')!r}]\n"
            f"import exporting as X, pathlib; X.MEDIA = pathlib.Path({str(X.MEDIA)!r})\n"
            f"X.run(X.Workspace({str(ws.root)!r}), {ident!r})")
    p = subprocess.Popen([sys.executable, "-c", code], start_new_session=True)
    try:
        for _ in range(200):
            if (ws.root / "ran.txt").exists() and ran(ws)[-1][0] == "render":
                break
            time.sleep(0.05)
        assert X.cancel(ws) and p.wait(10) == -signal.SIGTERM
        assert X.status(ws)["state"] == "cancelled" and not X.running(ws)
        assert subprocess.run(["pgrep", "-f", str(X.MEDIA)], capture_output=True).returncode == 1
    finally:
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGKILL)


def test_music_is_not_fitted_while_an_export_reads_it(ws):
    assert not refit.held(ws)
    with filelock.editing(ws, 0, X.MUSIC):
        assert refit.held(ws)
        with filelock.editing(ws, 0):                      # editing goes on
            pass


def test_the_page_approves_and_asks(ws):
    from starlette.testclient import TestClient
    write_json(ws.timeline, {**read_json(ws.timeline), "lock": {"picture": False, "captions": False}})
    page = TestClient(S.make_app(ws, KEY, 4750), base_url="http://127.0.0.1:4750", headers=AUTH)
    post = lambda path, body: page.post(path, json=body)  # noqa: E731
    assert post("/api/export", {"kind": "final"}).status_code == 409
    assert post("/api/approve", {"kinds": ["picture"], "revision": 3}).status_code == 409           # not the cut they looked at
    assert post("/api/approve", {"kinds": ["captions"], "revision": 4}).status_code == 409          # not before the picture
    assert post("/api/approve", {"kinds": ["picture"], "revision": 4}).status_code == 200
    assert read_json(ws.timeline)["lock"]["picture"] is True
    assert page.get("/export").status_code == 404


def test_an_agent_must_ask_first(ws, monkeypatch):
    pytest.importorskip("mcp")
    import mcp_server as T
    monkeypatch.setattr(T, "ROOT", str(ws.root))
    assert T.export_status() == {"export": "none yet"}
    T.apply_ops(LOUDER, "小聲")
    got = T.export()
    assert "export" not in got and [c["label"] for c in got["changed_since_approval"]] == ["小聲"]
    with pytest.raises(T.ToolError, match="preview or final"):
        T.export("4k", True)
    monkeypatch.setattr(X.subprocess, "Popen", lambda *_a, **_k: None)
    assert T.export(confirmed=True)["state"] == "running"
