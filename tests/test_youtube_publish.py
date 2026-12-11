"""youtube-publish: what is gathered and blocked, the plan (only changes, quota, schedule), the
request bodies, sending against a fake YouTube (no network), the confirmation gate and the record."""

import json
import sys
from argparse import Namespace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "skills" / "media" / "youtube-publish" / "scripts"
sys.path[:0] = [str(SCRIPTS), str(REPO / "shared" / "py")]
P = pytest.importorskip("pub")
publish_cli = pytest.importorskip("publish")
from editkit import publish, youtube_auth  # noqa: E402
from editkit.paths import Workspace  # noqa: E402


def W(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False) if not isinstance(data, (str, bytes)) else data, encoding="utf-8")


class FakeYouTube:
    def __init__(self, fail=None):
        self.calls, self.fail = [], fail
        self.video = {"id": "abcdefghijk", "snippet": {"title": "old"},
                      "status": {"privacyStatus": "private", "uploadStatus": "processed", "embeddable": True,
                                 "license": "youtube"}}
        self.tracks = [{"id": "asr1", "language": "zh-TW", "name": "", "kind": "asr"}]

    def _hit(self, name, *a):
        self.calls.append((name, *a))
        if self.fail == name:
            raise RuntimeError(f"{name} failed (forbidden)")

    def my_channel(self):
        return {"id": "UC123", "title": "Nick 走走"}

    def get_video(self, vid):
        self._hit("get_video", vid)
        return self.video if vid == self.video["id"] else None

    def update_video(self, body):
        self._hit("update_video", body)
        return body

    def insert_video(self, file, body, progress=None):
        self._hit("insert_video", file.name, body)
        return {"id": "newvideo123"}

    def set_thumbnail(self, vid, file):
        self._hit("set_thumbnail", vid, file.name)

    def list_captions(self, vid):
        self._hit("list_captions", vid)
        return list(self.tracks)

    def insert_caption(self, vid, lang, name, file):
        self._hit("insert_caption", vid, lang, file.name)
        t = {"id": f"cap-{lang}", "language": lang, "name": name, "kind": "standard"}
        self.tracks.append(t)
        return t

    def update_caption(self, cid, file):
        self._hit("update_caption", cid, file.name)
        return {"id": cid}

    def find_playlist(self, title):
        self._hit("find_playlist", title)
        return None

    def create_playlist(self, title, privacy):
        self._hit("create_playlist", title, privacy)
        return "PL1"

    def in_playlist(self, pid, vid):
        return False

    def add_to_playlist(self, pid, vid):
        self._hit("add_to_playlist", pid, vid)


@pytest.fixture
def ws(tmp_path, monkeypatch):
    monkeypatch.setenv("EDITKIT_YOUTUBE_DIR", str(tmp_path / "cfg"))
    root = tmp_path / "trip"
    e = root / ".edit"
    tl = {"version": 1, "revision": 5, "settings": {"width": 1920, "height": 1080, "fps": 30},
          "lock": {"picture": True, "captions": True}, "scenes": [{"id": "S01", "title": "x"}],
          "clips": [{"id": "c1", "scene": "S01", "media": "A", "in": 0, "out": 30}]}
    W(e / "timeline.json", tl)
    ws = Workspace(root)
    compiled = {"key": publish.metadata_key(ws, tl), "title": "七星山", "description": "desc\n", "tags": ["七星山"],
                "category_id": "19", "language": "zh-TW", "audio_language": "zh-TW", "made_for_kids": False,
                "recording_date": "2026-11-28", "contains_synthetic_media": False, "chapters": [],
                "localizations": {"en": {"title": "Mt. Qixing", "description": "Hi\n"}}, "hash": "h1"}
    W(ws.metadata, {"version": 1, "title": "七星山", "playlist": "台北近郊登山", "compiled": compiled,
                    "approved": {"at": "2026-12-10T00:00:00+00:00", "hash": "h1"}})
    W(ws.publish_dir / "thumbnails" / "T1.jpg", "jpeg-bytes")
    W(ws.publish_dir / "thumbnails" / "thumbnails.json", {"version": 1, "candidates": [], "chosen": ["T1", "T2"],
                                                          "rendered": [{"id": "T1", "lang": None, "file": ".edit/publish/thumbnails/T1.jpg",
                                                                        "frame": "F01", "key": "k"}]})
    W(ws.captions_dir / "captions.srt", "1\n00:00:01,000 --> 00:00:02,000\n嗨\n")
    W(ws.localize_dir / "en" / "captions.en.srt", "1\n00:00:01,000 --> 00:00:02,000\nHi\n")
    W(ws.localize_dir / "localize.json", {"version": 1, "languages": {
        "en": {"applied_at": "x", "errors": 0, "srt": ".edit/localize/en/captions.en.srt"},
        "ja": {"prepared_at": "x"}}})
    W(ws.render_dir / "final.mp4", "video")
    W(ws.render_dir / "final.json", {"version": 1, "mode": "final", "file": ".edit/render/final.mp4", "timeline_revision": 5})
    W(ws.qc_dir / "final.json", {"passed": True})
    return ws


def test_video_ids():
    for s in ("abcdefghijk", "https://youtu.be/abcdefghijk", "https://www.youtube.com/watch?v=abcdefghijk&t=3",
              "https://studio.youtube.com/video/abcdefghijk/edit"):
        assert P.video_id(s) == "abcdefghijk", s
    assert P.video_id("not a video") is None


def test_gather_and_blocks(ws):
    inputs, errors, warnings = P.gather(ws)
    assert not errors
    assert inputs["thumbnail"]["id"] == "T1" and [c["lang"] for c in inputs["captions"]] == ["zh-TW", "en"]
    assert any("T2" in w and "Test & Compare" in w for w in warnings)
    assert any("ja captions are not finished" in w for w in warnings)
    m = json.loads(ws.metadata.read_text())
    m["approved"]["hash"] = "old"
    W(ws.metadata, m)
    _, errors, _ = P.gather(ws)
    assert any("not approved" in e for e in errors)
    tl = json.loads(ws.timeline.read_text())
    tl["clips"][0]["out"] = 40
    tl["revision"] = 6
    W(ws.timeline, tl)
    inputs, errors, _ = P.gather(ws)
    assert any("stale" in e for e in errors) and "older than the timeline" in inputs["video_problem"]


def test_plan_attach_changes_only(ws):
    inputs, _, _ = P.gather(ws)
    plan = P.make_plan(inputs, {"sent": {}}, mode="attach", vid="abcdefghijk", privacy=None, publish_at=None)
    assert [s["do"] for s in plan["steps"]] == ["update", "thumbnail", "captions", "playlist"]
    assert plan["cost"] == 51 + 50 + (50 + 400 + 400) + 52 and not plan["errors"]
    rec = {"video_id": "abcdefghijk", "sent": {"metadata_hash": "h1", "thumbnail": {"sha": inputs["thumbnail"]["sha"]},
                                              "captions": {"zh-TW": {"sha": inputs["captions"][0]["sha"]},
                                                           "en": {"sha": "old"}},
                                              "playlist": {"title": "台北近郊登山"}}}
    plan2 = P.make_plan(inputs, rec, mode="attach", vid="abcdefghijk", privacy=None, publish_at=None)
    assert [s["do"] for s in plan2["steps"]] == ["captions"] and plan2["steps"][0]["langs"] == ["en"]
    assert plan2["cost"] == 50 + 450 and plan2["id"] != plan["id"]
    plan3 = P.make_plan(inputs, rec, mode="attach", vid="abcdefghijk", privacy="public", publish_at=None)
    assert plan3["steps"][0]["do"] == "update" and "privacy → public" in plan3["steps"][0]["what"]
    assert P.make_plan(inputs, rec, mode="attach", vid="abcdefghijk", privacy=None, publish_at=None, force=True)["cost"] == plan["cost"]


def test_plan_upload_and_schedule(ws):
    inputs, _, _ = P.gather(ws)
    plan = P.make_plan(inputs, {"sent": {}}, mode="upload", vid=None, privacy=None, publish_at=None)
    assert plan["steps"][0]["do"] == "upload" and plan["steps"][0]["cost"] == 1600
    assert any("LOCKED TO PRIVATE" in w for w in plan["warnings"])
    plan = P.make_plan(inputs, {"video_id": "abcdefghijk", "sent": {}}, mode="upload", vid=None, privacy=None, publish_at=None)
    assert any("already sent" in e for e in plan["errors"])
    assert P.make_plan(inputs, {}, mode="attach", vid=None, privacy=None, publish_at=None)["errors"]
    past = P.make_plan(inputs, {}, mode="attach", vid="abcdefghijk", privacy=None, publish_at="2020-01-01T00:00:00+08:00")
    assert any("past" in e for e in past["errors"])
    soon = (datetime.now(UTC) + timedelta(days=3)).replace(microsecond=0)
    plan = P.make_plan(inputs, {}, mode="attach", vid="abcdefghijk", privacy="public",
                       publish_at=soon.astimezone().isoformat())
    assert plan["publish_at"] == soon.strftime("%Y-%m-%dT%H:%M:%SZ") and not plan["errors"]


def test_video_body_keeps_studio_settings(ws):
    inputs, _, _ = P.gather(ws)
    cur = FakeYouTube().video
    body = P.video_body(inputs["metadata"], None, None, cur)
    assert body["snippet"]["categoryId"] == "19" and body["snippet"]["defaultAudioLanguage"] == "zh-TW"
    assert body["status"] == {"privacyStatus": "private", "embeddable": True, "license": "youtube",
                              "selfDeclaredMadeForKids": False, "containsSyntheticMedia": False}
    assert body["localizations"]["en"]["title"] == "Mt. Qixing"
    assert body["recordingDetails"] == {"recordingDate": "2026-11-28T00:00:00Z"}
    body = P.video_body(inputs["metadata"], "public", "2026-12-20T12:00:00Z", cur)
    assert body["status"]["privacyStatus"] == "private" and body["status"]["publishAt"] == "2026-12-20T12:00:00Z"


def cli(ws, cmd, **kw):
    defaults = {"plan": {"mode": "attach", "video": None, "privacy": None, "publish_at": None, "force": False},
                "send": {"confirmed": False}, "status": {"online": False}}[cmd]
    return getattr(publish_cli, f"cmd_{cmd}")(ws, Namespace(**{**defaults, **kw}))


def test_plan_send_gate_and_record(ws, monkeypatch, capsys):
    fake = FakeYouTube()
    monkeypatch.setattr(publish_cli, "connect", lambda interactive=True: fake)
    assert cli(ws, "send") == 1                                                       # no plan yet
    assert cli(ws, "plan", video="https://youtu.be/abcdefghijk") == 0
    assert "Show this plan to the user" in capsys.readouterr().out
    assert cli(ws, "send") == 2 and fake.calls == []                                  # not confirmed: nothing sent
    W(ws.captions_dir / "captions.srt", "1\n00:00:01,000 --> 00:00:02,000\n嗨嗨\n")   # changed after the plan
    assert cli(ws, "send", confirmed=True) == 1 and fake.calls == []
    assert "plan changed" in capsys.readouterr().out
    assert cli(ws, "plan", video="abcdefghijk") == 0
    assert cli(ws, "send", confirmed=True) == 0
    names = [c[0] for c in fake.calls]
    assert names == ["get_video", "update_video", "set_thumbnail", "list_captions", "insert_caption", "insert_caption",
                     "find_playlist", "create_playlist", "add_to_playlist"]                # the asr track is not replaced
    rec = json.loads((ws.publish_dir / "publish.json").read_text())
    assert rec["video_id"] == "abcdefghijk" and rec["channel"]["id"] == "UC123"
    assert set(rec["sent"]["captions"]) == {"zh-TW", "en"} and rec["sent"]["playlist"]["id"] == "PL1"
    assert all(h["ok"] for h in rec["history"])
    assert not (ws.publish_dir / "publish-plan.json").exists()
    # nothing changed: the next plan is empty; a new translation is sent alone, replacing its track
    assert cli(ws, "plan") == 0 and "nothing changed" in capsys.readouterr().out
    W(ws.localize_dir / "en" / "captions.en.srt", "1\n00:00:01,000 --> 00:00:02,500\nHello\n")
    fake.calls.clear()
    assert cli(ws, "plan") == 0 and cli(ws, "send", confirmed=True) == 0
    assert [c[0] for c in fake.calls] == ["list_captions", "update_caption"]
    assert cli(ws, "status") == 0 and "everything sent is current" in capsys.readouterr().out


def test_a_failure_stops_and_keeps_what_was_sent(ws, monkeypatch, capsys):
    fake = FakeYouTube(fail="set_thumbnail")
    monkeypatch.setattr(publish_cli, "connect", lambda interactive=True: fake)
    assert cli(ws, "plan", video="abcdefghijk") == 0
    assert cli(ws, "send", confirmed=True) == 1
    rec = json.loads((ws.publish_dir / "publish.json").read_text())
    assert rec["sent"]["metadata_hash"] == "h1" and "thumbnail" not in rec["sent"]
    assert rec["history"][-1] == {**rec["history"][-1], "step": "thumbnail", "ok": False}
    fake.fail = None
    fake.calls.clear()
    assert cli(ws, "plan") == 0 and cli(ws, "send", confirmed=True) == 0
    assert [c[0] for c in fake.calls][0] == "set_thumbnail"                           # continues where it stopped


def test_token_lives_outside_the_project(ws, tmp_path):
    assert youtube_auth.config_dir() == tmp_path / "cfg"
    assert not youtube_auth.has_token("publish")
    with pytest.raises(youtube_auth.AuthError) if _google_libs() else pytest.raises(ImportError):
        youtube_auth.credentials("publish", interactive=False)
    youtube_auth._save(youtube_auth.token_path("publish"), "{}")
    assert oct(youtube_auth.token_path("publish").stat().st_mode & 0o777) == "0o600"


def _google_libs():
    try:
        import google.oauth2.credentials  # noqa: F401
        return True
    except ImportError:
        return False


def test_director_status_shows_the_video(ws, monkeypatch):
    import subprocess
    status = REPO / "skills" / "media" / "vlog-director" / "scripts" / "status.py"
    W(ws.edit / "media" / "index.json", {"version": 1, "media": []})
    fake = FakeYouTube(fail="set_thumbnail")
    monkeypatch.setattr(publish_cli, "connect", lambda interactive=True: fake)
    assert cli(ws, "plan", video="abcdefghijk") == 0
    cli(ws, "send", confirmed=True)
    r = subprocess.run([sys.executable, str(status), "--root", str(ws.root)], capture_output=True, text=True)
    line = next(ln for ln in r.stdout.splitlines() if ln.startswith("25."))
    assert "video abcdefghijk (private)" in line and "not sent yet: thumbnail, en captions" in line
    assert "last send failed at thumbnail" in line


def test_config_dir_keeps_using_the_pre_rename_folder(monkeypatch, tmp_path):
    """Signed in before the rename to cutmatic? Keep using that folder until the new one exists."""
    monkeypatch.delenv("EDITKIT_YOUTUBE_DIR", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    new, legacy = tmp_path / ".config/cutmatic/youtube", tmp_path / ".config/nickhuangcyh-skills/youtube"
    assert youtube_auth.config_dir() == new                                            # fresh install
    legacy.mkdir(parents=True)
    assert youtube_auth.config_dir() == legacy                                         # old sign-in still works
    new.mkdir(parents=True)
    assert youtube_auth.config_dir() == new                                            # the new folder wins
