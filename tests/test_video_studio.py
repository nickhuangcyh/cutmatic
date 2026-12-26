"""video-studio: what the player is told matches what the render and the mix do, and who may ask."""

import json
import subprocess
import sys
import wave
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "media" / "video-studio"
sys.path.insert(0, str(SKILL / "scripts"))
pytest.importorskip("starlette")
pytest.importorskip("httpx")
np = pytest.importorskip("numpy")

import media as M  # noqa: E402
import server as S  # noqa: E402
import view as V  # noqa: E402
from editkit import ducking, ffmpeg, timemap  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

needs_ffmpeg = pytest.mark.skipif(ffmpeg.find("ffmpeg") is None, reason="ffmpeg not installed")
KEY = "k" * 32
AUTH = {"Authorization": f"Bearer {KEY}", "Host": "127.0.0.1:4750"}


def project(root: Path, **extra) -> Workspace:
    """Two clips with sound, a silent B-roll, captions, a card: enough for every part of the view."""
    ws = Workspace(root)
    for mid, freq in (("A", 300), ("B", 500)):
        with wave.open(str(root / f"{mid}.wav"), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(48000)
            t = np.arange(48000 * 6) / 48000
            w.writeframes((np.repeat(np.sin(2 * np.pi * freq * t)[:, None], 2, 1) * 6000).astype("<i2").tobytes())
    sound = {"codec": "pcm", "channels": 2, "sample_rate": 48000}
    entries = [{"id": m, "path": f"{m}.wav", "kind": "video", "duration": 6.0, "audio": sound, "fps": 30} for m in "AB"]
    entries.append({"id": "C", "path": "C.mp4", "kind": "video", "duration": 4.0, "audio": None, "fps": 30})
    timeline = {
        "version": 1, "revision": 4, "settings": {"width": 1920, "height": 1080, "fps": 30},
        "lock": {"picture": True, "captions": False}, "scenes": [{"id": "S01", "title": "出發"}],
        "clips": [{"id": "c001", "scene": "S01", "media": "A", "in": 1.0, "out": 4.0, "audio": {"role": "voice", "gain_db": 6}},
                  {"id": "c002", "scene": "S01", "media": "B", "in": 0.5, "out": 3.0,
                   "audio": {"role": "ambience", "gain_db": -6, "j_cut": 1.0}},
                  {"id": "b001", "scene": "S01", "media": "C", "in": 0, "out": 1.0, "track": "overlay", "at": 1.0,
                   "audio": {"role": "mute"}}],
        "overlays": [{"id": "P1", "template": "place", "params": {"title": "</script><b>七星山"}, "at": 0.5, "duration": 3}],
        **extra}
    words = [{"id": "A:w0", "start": 1.5, "end": 2.0, "text": "走"}]
    for p, d in ((ws.media_index, {"version": 1, "media": entries}), (ws.timeline, timeline),
                 (ws.analysis("A") / "transcript.json", {"segments": [{"id": "A:s0", "words": words}]}),
                 (ws.captions_dir / "cues.json", {"timeline_revision": 4, "cues": [
                     {"id": "k0001", "start": 0.5, "end": 1.0, "text": "走", "words": ["A:w0"]}]})):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return ws


def test_view_has_the_renders_spans_and_the_mixs_sound(tmp_path):
    ws = project(tmp_path)
    v = V.build(ws)
    assert [(s["clip"], s["f0"], s["frames"]) for s in v["spans"]] == [("c001", 0, 30), ("b001", 30, 30), ("c001", 60, 30),
                                                                       ("c002", 90, 75)]
    assert v["spans"][2]["src_in"] == 3.0 and v["frames"] == 165
    a, b = v["sounds"]
    assert a["sound"] == "A~voice~1~6" and a["gain_db"] == 0          # its gain is in the cleaned copy
    assert b["sound"] == "B~ambience~1~0" and b["gain_db"] == -6
    # the J cut reaches 0.5 s further back than the file: it starts later, from its first sample
    assert b["offset"] == 0 and b["at"] == pytest.approx(2.5) and b["length"] == pytest.approx(3.0)
    assert v["clips"][0]["text"] == "走" and v["scenes"] == [{"id": "S01", "title": "出發", "start": 0.0, "end": 5.5}]
    assert v["warnings"] == [] and v["cues"][0]["text"] == "走"


def test_duck_corners_are_the_mixs_curve(tmp_path):
    ws = project(tmp_path)
    tl = timemap.normalize(json.loads(ws.timeline.read_text()))
    words = V.load_words(ws, {"A"})
    pts = np.array(V.duck_curve(tl, words))
    full = ducking.duck_amount(ducking.speech_ranges(tl, words), tl["settings"]["duration"])
    got = np.interp(np.arange(len(full)) / ducking.RATE, pts[:, 0], pts[:, 1])
    assert np.abs(got - full).max() < 1e-3 and len(pts) < 20


def test_stale_captions_are_said_to_be_stale(tmp_path):
    ws = project(tmp_path, revision=5)
    assert any("captions" in w for w in V.build(ws)["warnings"])


def test_card_page_cannot_be_broken_out_of(tmp_path):
    html = V.card_page(project(tmp_path), "P1", [])
    assert "\\u003c/script>" in html and "</script><b>" not in html and "seekCard" in html
    assert V.card_page(project(tmp_path), "nope", []) is None


@pytest.fixture
def client(tmp_path):
    from starlette.testclient import TestClient
    app = S.make_app(project(tmp_path), KEY, 4750)
    return TestClient(app, base_url="http://127.0.0.1:4750", raise_server_exceptions=False)   # not entered: no watchers


def test_only_the_key_on_this_host_gets_in(client):
    assert client.get("/api/view").status_code == 401
    assert client.get("/api/view", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert client.get("/api/view", headers=AUTH).status_code == 200
    assert client.get("/api/view", headers={**AUTH, "Host": "evil.example"}).status_code == 403          # DNS rebinding
    assert client.get("/api/view", headers={**AUTH, "Origin": "https://evil.example"}).status_code == 403
    r = client.get(f"/?key={KEY}", follow_redirects=False)
    cookie = r.headers["set-cookie"].lower()
    assert r.status_code == 303 and "httponly" in cookie and "samesite=strict" in cookie and r.headers["location"] == "/"
    assert client.get("/api/view").status_code == 200                                                    # by cookie now


def test_edits_from_the_page(client, tmp_path):
    post = lambda path, body, **h: client.post(path, json=body, headers={**AUTH, **h})  # noqa: E731
    assert client.post("/api/ops", json={"ops": []}).status_code == 401
    assert client.post("/api/ops", content='{"ops": []}', headers={**AUTH, "Content-Type": "text/plain"}).status_code == 415
    assert post("/api/ops", {"ops": [{"op": "set_mix", "duck_db": 22}]}, Origin="https://evil.example").status_code == 403
    r = post("/api/ops", {"ops": [{"op": "set_mix", "duck_db": 22}]})
    assert r.status_code == 200 and r.json()["step"]["by"] == "user"
    v = client.get("/api/view", headers=AUTH).json()
    assert v["mix"]["duck"] == 22 and v["history"]["undo"]["n"] == 1 and v["history"]["redo"] is None
    bad = post("/api/ops", {"ops": [{"op": "set_clip_audio", "clip": "c9", "gain_db": 1}]})
    assert bad.status_code == 409 and "no clip c9" in bad.json()["error"]
    assert post("/api/ops", {}).status_code == 400
    assert post("/api/undo", {}).status_code == 200 and post("/api/undo", {}).status_code == 409
    assert client.get("/api/view", headers=AUTH).json()["mix"]["duck"] == 18
    # what the user points at reaches the agent
    assert post("/api/context", {"frame": 45, "picked": {"kind": "clip", "id": "c001"}}).status_code == 200
    import context
    got = context.get(Workspace(tmp_path))
    assert got["user"]["selected"]["id"] == "c001" and got["user"]["playhead"]["clips"][0]["id"] == "c001"
    assert context.find(Workspace(tmp_path), "走")["captions"][0]["id"] == "k0001"
    assert context.find(Workspace(tmp_path), "0:04")["clips"][0]["id"] == "c002"


def test_mcp_tools_make_the_same_edits(tmp_path, monkeypatch):
    pytest.importorskip("mcp")
    import mcp_server as T
    project(tmp_path)
    monkeypatch.setattr(T, "ROOT", str(tmp_path))
    assert "set_caption" in T.commands() and "' / ' splits" in T.commands()
    got = T.apply_ops([{"op": "set_mix", "duck_db": 24}, {"op": "set_clip_audio", "clip": "c002", "gain_db": -9}], "小聲")
    assert got["step"]["by"] == "agent" and got["step"]["label"] == "小聲"
    assert T.get_context()["last_steps"][-1]["n"] == got["step"]["n"]
    with pytest.raises(T.ToolError, match="maximum"):
        T.apply_ops([{"op": "set_mix", "duck_db": 999}], "x")
    assert T.undo()["undone"]["n"] == got["step"]["n"] and T.get_context()["levels_db_below_voice"]["duck_db"] == 18
    with pytest.raises(T.ToolError, match="nothing to undo"):
        T.undo()


def test_media_only_by_id(client):
    for path in ("/media/sound/..%2F..%2Fsecret~voice~1~0", "/media/sound/A~shell~1~0", "/media/sound/A~voice~1~nan",
                 "/media/sound/music~9", "/media/sound/A", "/media/picture/nope", "/card/nope"):
        assert client.get(path, headers=AUTH).status_code == 404, path


@needs_ffmpeg
def test_sound_is_raw_samples_in_ranges_and_levels_match_the_mix(client, tmp_path):
    r = client.get("/media/sound/A~ambience~1~0", headers={**AUTH, "Range": "bytes=48000-51999"})
    assert r.status_code == 206 and len(r.content) == 4000
    x = np.frombuffer(r.content, "<i2").reshape(-1, 2)
    assert 5000 < np.abs(x).max() < 6500
    m, v = M.Media(Workspace(tmp_path)), V.build(Workspace(tmp_path))
    assert len(m.peaks("A~ambience~1~0")) == 300
    lv = m.levels(v)
    assert -30 < lv["voice_db"] < 30 and lv["key"] == m.levels(v)["key"]
    # the natural sound sits `ambience` dB under the voice, by the same measure
    stem = {w["role"]: m._lufs(np.concatenate([np.zeros((round(w["at"] * 48000), 2), np.float32), m.window(w)])) for w in v["sounds"]}
    assert stem["voice"] + lv["voice_db"] - (stem["ambience"] + lv["ambience_db"] - v["mix"]["ambience"]) == pytest.approx(v["mix"]["ambience"], abs=0.6)


@needs_ffmpeg
def test_picture_prefers_the_redacted_proxy(tmp_path):
    ws = project(tmp_path)
    idx = json.loads(ws.media_index.read_text())
    for name in ("p.mp4", "r.mp4", "r.proxy.mp4"):
        (tmp_path / name).write_bytes(b"x")
    idx["media"][0].update(proxy="p.mp4", redacted={"path": "r.mp4", "proxy": "r.proxy.mp4"})
    ws.media_index.write_text(json.dumps(idx))
    assert M.Media(ws).picture("A").name == "r.proxy.mp4"                 # never the faces the user asked to hide


def test_open_and_stop(tmp_path):
    ws = project(tmp_path)
    run = lambda *a: subprocess.run([sys.executable, str(SKILL / "scripts" / "studio.py"), *a, "--root", str(tmp_path)],  # noqa: E731
                                    capture_output=True, text=True, timeout=60)
    r = run("open", "--no-browser")
    try:
        assert r.returncode == 0 and "http://127.0.0.1:" in r.stdout, r.stdout + r.stderr
        state = ws.edit / "studio" / "server.json"
        assert state.stat().st_mode & 0o077 == 0                          # the key is the user's alone
        assert run("open", "--no-browser").stdout == r.stdout             # found, not started twice
        assert "stopped" in run("stop").stdout and not state.exists()
        again = run("open", "--no-browser")                               # at once: a new one, not the one going down
        assert again.returncode == 0 and again.stdout != r.stdout
    finally:
        assert "stopped" in run("stop").stdout


def test_studios_opened_at_once_get_their_own_ports(tmp_path):
    cmd = [sys.executable, str(SKILL / "scripts" / "studio.py")]
    roots = [tmp_path / n for n in "abcd"]
    for r in roots:
        r.mkdir()
        project(r)
    try:
        started = [subprocess.Popen([*cmd, "open", "--no-browser", "--root", str(r)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for r in roots]
        said = [p.communicate(timeout=60)[0] for p in started]
        assert all(p.returncode == 0 for p in started), said
        assert len({json.loads((r / ".edit" / "studio" / "server.json").read_text())["port"] for r in roots}) == 4
    finally:
        for r in roots:
            subprocess.run([*cmd, "stop", "--root", str(r)], capture_output=True, timeout=60)


def test_stops_are_between_words_and_only_by_id(client):
    got = client.get("/api/stops/A", headers=AUTH).json()
    assert got["words"] == [[1.5, 2.0]] and got["in"] == [0.0, 1.4] and got["out"] == [2.18, 6.0]
    assert client.get("/api/stops/nope", headers=AUTH).status_code == 404


def test_the_agent_sees_what_is_said_just_outside_a_clip(tmp_path):
    import context

    ws = project(tmp_path)
    words = [{"id": f"A:w{i}", "start": s, "end": s + 0.3, "text": x} for i, (s, x) in enumerate([(0.2, "先"), (1.5, "走"), (4.4, "再"), (4.7, "見"), (5.5, "好")])]
    (ws.analysis("A") / "transcript.json").write_text(json.dumps({"segments": [{"id": "A:s0", "words": words}]}), encoding="utf-8")
    c = context.find(ws, "c001")["clips"][0]
    assert c["source_length"] == 6 and [x["said"] for x in c["source_after"]] == ["再見", "好"] and c["source_before"][0]["said"] == "先"
    assert c["source_after"][0]["out"] == pytest.approx(5.18)
    assert "source_after" not in context.find(ws, "走")["clips"][0]


def test_music_is_fitted_again_once_after_the_cut_changed(tmp_path, monkeypatch):
    import asyncio

    import refit

    ws = project(tmp_path, music=[{"block": "M1", "track": "A.wav", "at": 0, "in": 0, "out": 5.5, "fitted": 6.0}],
                 lock={"picture": True, "captions": True})
    monkeypatch.setattr(refit, "QUIET", 0.01)
    monkeypatch.setattr(refit.shutil, "which", lambda _x: "uv")
    assert refit.loose(ws) is None                                       # no plan, no library: nothing to run
    ws.music_plan.parent.mkdir(parents=True, exist_ok=True)
    ws.music_plan.write_text("{}")
    ws.project.write_text('{"music": {"library": "/x"}}')
    assert refit.loose(ws) is not None
    ran = []

    async def fails(_ws):
        ran.append(1)
        return "no such library"
    monkeypatch.setattr(refit, "fit", fails)

    async def go():
        studio = S.Studio(ws)
        task = asyncio.create_task(studio.refit_on_change())
        await asyncio.sleep(0.3)
        for _ in range(3):
            await studio.bump()
            await asyncio.sleep(0.05)
        task.cancel()
        return studio.view()
    v = asyncio.run(go())
    assert ran == [1] and v["warnings"][-1] == "music: no such library" and v["fitting"] is False
