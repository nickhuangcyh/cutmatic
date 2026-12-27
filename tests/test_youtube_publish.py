"""youtube-publish: what is gathered and blocked, the plan (only changes, quota, schedule), the
request bodies, sending against a fake YouTube (no network), the confirmation gate and the record."""

import json
import sys
from argparse import Namespace
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "skills" / "media" / "youtube-publish" / "scripts"
sys.path[:0] = [str(SCRIPTS), str(REPO / "shared" / "py")]
P = pytest.importorskip("pub")
PS = pytest.importorskip("pub_shorts")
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
        self.others = {}                 # more videos by id (the Shorts)
        self.missing_playlist = 0        # how many playlist calls answer 404 playlistNotFound first
        self.playlist = {"id": "PL1", "snippet": {"title": "台北近郊登山", "description": "hikes"},
                         "status": {"privacyStatus": "private"}}

    def _hit(self, name, *a):
        self.calls.append((name, *a))
        if self.fail == name:
            raise RuntimeError(f"{name} failed (forbidden)")

    def my_channel(self):
        return {"id": "UC123", "title": "Nick 走走"}

    def get_video(self, vid):
        self._hit("get_video", vid)
        return self.video if vid == self.video["id"] else self.others.get(vid)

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
        if self.missing_playlist:
            self.missing_playlist -= 1
            raise RuntimeError("<HttpError 404 returned \"Playlist not found\". Details: \"[{'reason': 'playlistNotFound'}]\">")
        return False

    def add_to_playlist(self, pid, vid):
        self._hit("add_to_playlist", pid, vid)

    def get_playlist(self, pid):
        self._hit("get_playlist", pid)
        return self.playlist if pid == self.playlist["id"] else None

    def update_playlist(self, pid, snippet, privacy):
        self._hit("update_playlist", pid, snippet, privacy)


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


def test_avoid_terms_block_the_long_video(ws):
    W(ws.project, {"version": 1, "avoid_terms": [{"term": "Qixing", "why": "test"}]})
    _, errors, _ = P.gather(ws)
    assert any("en title: contains 「Qixing」" in e for e in errors)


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


# ------------------------------------------------------------------ Shorts

def short_video(vid, privacy="private", channel="UC123", **status):
    return {"id": vid, "snippet": {"title": vid, "channelId": channel, "categoryId": "22", "description": "old"},
            "status": {"privacyStatus": privacy, "uploadStatus": "processed", "embeddable": False, "license": "creativeCommon",
                       "publicStatsViewable": False, "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True,
                       "madeForKids": False, **status}}


def later(days):
    """20:00 in UTC+8 (12:00 UTC), `days` from now."""
    t = (datetime.now(UTC) + timedelta(days=days)).replace(hour=12, minute=0, second=0, microsecond=0)
    return t.astimezone(timezone(timedelta(hours=8))).isoformat()


@pytest.fixture
def shorts_ws(ws):
    W(ws.edit / "shorts" / "shorts.json", {
        "version": 1, "source": ".edit/render/final.mp4", "revision": 5,
        "full_video": {"youtube_id": "abcdefghijk", "url": "https://youtu.be/abcdefghijk"},
        "defaults": {"category": "19", "language": "zh-TW", "playlist": "台北近郊登山"},
        "shorts": [
            {"id": "S1", "meta": {"title": "七星山的芒草 🌾", "description": "完整版 👇 相關影片", "tags": ["七星山", "登山"],
                                  "localizations": {"en": {"title": "Silver grass on Mt. Qixing", "description": "Full video 👇"}}},
             "cover": {"t": 3.2}, "pinned_comment": "完整版在這 👉", "publish_at": later(2)},
            {"id": "S2", "meta": {"title": "山頂的風", "tags": ["七星山"]}, "publish_at": later(3)},
            {"id": "S3", "meta": {"title": "還沒上傳"}},
        ]})
    return ws


def shorts_cli(ws, action, *args, **kw):
    return publish_cli.cmd_shorts(ws, Namespace(**{"action": action, "args": list(args), "privacy": None,
                                                   "force": False, "confirmed": False, **kw}))


def test_shorts_attach_takes_any_link(shorts_ws, capsys):
    for link in ["https://youtube.com/shorts/aaaaaaaaaa1?feature=share", "https://youtu.be/aaaaaaaaaa1",
                 "https://www.youtube.com/watch?v=aaaaaaaaaa1", "aaaaaaaaaa1"]:
        assert shorts_cli(shorts_ws, "attach", "S1", link) == 0, link
    assert PS.load(shorts_ws)["shorts"][0]["youtube_id"] == "aaaaaaaaaa1"
    assert shorts_cli(shorts_ws, "attach", "S2", "aaaaaaaaaa1") == 1 and "already attached to S1" in capsys.readouterr().out
    assert shorts_cli(shorts_ws, "attach", "S2", "https://youtu.be/abcdefghijk") == 1      # the full video
    assert shorts_cli(shorts_ws, "attach", "S9", "bbbbbbbbbb2") == 1
    assert shorts_cli(shorts_ws, "attach", "S2", "not a link") == 1


def test_shorts_plan_checks(shorts_ws):
    PS.attach(shorts_ws, "S1", "aaaaaaaaaa1")
    PS.attach(shorts_ws, "S2", "bbbbbbbbbb2")
    plan = PS.make_plan(shorts_ws)
    assert not plan["errors"] and [it["id"] for it in plan["items"]] == ["S1", "S2"]
    assert any("S3: not on YouTube yet" in w for w in plan["warnings"])                # left out, not an error
    s1 = plan["items"][0]
    assert [st["do"] for st in s1["steps"]] == ["update", "playlist"] and plan["cost"] == 2 * (51 + 52)
    assert s1["schedule"]["privacy"] == "private" and s1["schedule"]["publish_at"].endswith("12:00:00Z")   # 20:00 +08:00
    assert s1["snippet"]["categoryId"] == "19" and s1["snippet"]["defaultAudioLanguage"] == "zh-TW"
    assert "description" not in plan["items"][1]["snippet"]                            # none given: YouTube's is kept
    assert not any("apart" in w for w in plan["warnings"])                            # a day apart: fine
    assert PS.make_plan(shorts_ws, ["S3"])["errors"]                                   # asked for, but not uploaded
    assert any("--privacy public" in e for e in PS.make_plan(shorts_ws, ["S1"], "public")["errors"])

    data = PS.load(shorts_ws)
    s1, s2 = data["shorts"][0], data["shorts"][1]
    s1["meta"]["title"] = "長" * 101                                                   # the schema caps it too
    W(PS.path(shorts_ws), data)
    assert any("shorts/0/meta/title" in e for e in PS.make_plan(shorts_ws)["errors"])
    s1["meta"]["title"] = "七星山"
    s1["meta"]["localizations"]["en"] = {"title": "L" * 101, "description": "雪" * 1667}   # 5001 bytes
    s2["publish_at"] = "2020-01-01T20:00:00+08:00"
    s2["meta"]["tags"] = ["某某 科技"]
    PS.save(shorts_ws, data)
    W(shorts_ws.project, {"version": 1, "avoid_terms": [{"term": "某某科技", "why": "不提公司名"}]})
    errors = PS.make_plan(shorts_ws)["errors"]
    assert any("S1 en: the title is 101 characters" in e for e in errors)
    assert any("S1 en: the description is 5001 bytes" in e for e in errors)
    assert any("S2: publish_at 2020-01-01T20:00:00+08:00 is in the past" in e for e in errors)
    assert any("S2 tags: contains 「某某科技」" in e for e in errors)
    s2["publish_at"] = "2027-01-01T20:00:00"
    PS.save(shorts_ws, data)
    assert any("needs a time zone" in e for e in PS.make_plan(shorts_ws, ["S2"])["errors"])


def test_shorts_schedule_advice(shorts_ws):
    PS.attach(shorts_ws, "S1", "aaaaaaaaaa1")
    PS.attach(shorts_ws, "S2", "bbbbbbbbbb2")
    data = PS.load(shorts_ws)
    data["shorts"][1]["publish_at"] = data["shorts"][0]["publish_at"].replace("T20:", "T23:")
    PS.save(shorts_ws, data)
    W(shorts_ws.publish_dir / "publish.json", {"version": 1, "video_id": "abcdefghijk", "history": [],
                                               "sent": {"privacy": "private", "publish_at": None}})
    w = PS.make_plan(shorts_ws)["warnings"]
    assert any("S1 and S2 go public 3 h apart" in x for x in w)
    assert any("full video is private with no publish time" in x for x in w)


def test_shorts_send_gate_record_and_checklist(shorts_ws, monkeypatch, capsys):
    fake = FakeYouTube()
    fake.others = {"aaaaaaaaaa1": short_video("aaaaaaaaaa1"), "bbbbbbbbbb2": short_video("bbbbbbbbbb2")}
    monkeypatch.setattr(publish_cli, "connect", lambda interactive=True: fake)
    assert shorts_cli(shorts_ws, "send") == 1                                         # no plan yet
    PS.attach(shorts_ws, "S1", "https://youtube.com/shorts/aaaaaaaaaa1")
    PS.attach(shorts_ws, "S2", "bbbbbbbbbb2")
    assert shorts_cli(shorts_ws, "plan") == 0 and "Show this plan to the user" in capsys.readouterr().out
    assert shorts_cli(shorts_ws, "send") == 2 and fake.calls == []                    # not confirmed: nothing sent
    assert shorts_cli(shorts_ws, "send", "S1", confirmed=True) == 1 and fake.calls == []   # not the plan shown
    assert shorts_cli(shorts_ws, "send", confirmed=True) == 0
    names = [c[0] for c in fake.calls]
    assert names == ["get_video", "update_video", "find_playlist", "create_playlist", "add_to_playlist",
                     "get_video", "update_video", "add_to_playlist"]                 # the new playlist is reused, not searched
    body = fake.calls[1][1]
    assert body["status"] == {"privacyStatus": "private", "publishAt": body["status"]["publishAt"], "embeddable": False,
                              "license": "creativeCommon", "publicStatsViewable": False,
                              "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}
    assert body["status"]["publishAt"].endswith("Z") and body["localizations"]["en"]["title"].startswith("Silver")
    assert body["snippet"]["categoryId"] == "19" and body["snippet"]["tags"] == ["七星山", "登山"]
    assert fake.calls[6][1]["snippet"]["description"] == "old"                         # S2 has no description: kept
    out = capsys.readouterr().out
    assert "Related video → https://youtu.be/abcdefghijk" in out and "the frame at 3.2 s" in out
    assert "完整版在這 👉" in out
    data = PS.load(shorts_ws)
    s1 = data["shorts"][0]["sent"]
    assert s1["video_id"] == "aaaaaaaaaa1" and s1["playlist"] == {"title": "台北近郊登山", "id": "PL1"} and s1["at"]
    assert [h["step"] for h in s1["history"]] == ["update", "playlist"]
    assert json.loads((shorts_ws.publish_dir / "publish.json").read_text())["playlists"] == {"台北近郊登山": "PL1"}
    # nothing changed: nothing planned; a new title for S2 sends only S2's update
    plan = PS.make_plan(shorts_ws)
    assert plan["cost"] == 0
    data["shorts"][1]["meta"]["title"] = "山頂的大風"
    PS.save(shorts_ws, data)
    fake.calls.clear()
    assert shorts_cli(shorts_ws, "plan") == 0 and shorts_cli(shorts_ws, "send", confirmed=True) == 0
    assert [c[0] for c in fake.calls] == ["get_video", "update_video"]


def test_shorts_refuses_other_channel_and_public_schedule(shorts_ws, monkeypatch, capsys):
    fake = FakeYouTube()
    fake.others = {"aaaaaaaaaa1": short_video("aaaaaaaaaa1", channel="UCother"),
                   "bbbbbbbbbb2": short_video("bbbbbbbbbb2", privacy="public")}
    monkeypatch.setattr(publish_cli, "connect", lambda interactive=True: fake)
    PS.attach(shorts_ws, "S1", "aaaaaaaaaa1")
    PS.attach(shorts_ws, "S2", "bbbbbbbbbb2")
    assert shorts_cli(shorts_ws, "plan") == 0 and shorts_cli(shorts_ws, "send", confirmed=True) == 1
    assert [c[0] for c in fake.calls] == ["get_video"] and "another channel" in capsys.readouterr().out
    assert PS.load(shorts_ws)["shorts"][0]["sent"]["history"][-1]["ok"] is False
    fake.calls.clear()
    assert shorts_cli(shorts_ws, "plan", "S2") == 0 and shorts_cli(shorts_ws, "send", confirmed=True) == 1
    assert [c[0] for c in fake.calls] == ["get_video"] and "already public" in capsys.readouterr().out


def test_playlist_404_right_after_creation_is_retried(ws, monkeypatch):
    waits = []
    monkeypatch.setattr(P, "_wait", waits.append)
    fake = FakeYouTube()
    fake.missing_playlist = 2
    rec = {"sent": {}}
    assert P.playlist_add(fake, rec, "台北近郊登山", "abcdefghijk", say=lambda *_: None) == "PL1"
    assert waits == [2, 4] and rec["playlists"] == {"台北近郊登山": "PL1"}
    fake.calls.clear()
    fake.missing_playlist = 9                                                          # deleted since: give up, forget it
    with pytest.raises(RuntimeError, match="still not found"):
        P.playlist_add(fake, rec, "台北近郊登山", "abcdefghijk", say=lambda *_: None)
    assert waits[2:] == [2, 4, 8, 16] and "find_playlist" not in [c[0] for c in fake.calls]
    assert rec["playlists"] == {}
    # the long video's playlist sent before (older records) is reused, not searched for
    rec = {"sent": {"playlist": {"title": "台北近郊登山", "id": "PL1"}}}
    fake.calls.clear()
    fake.missing_playlist = 0
    P.playlist_add(fake, rec, "台北近郊登山", "abcdefghijk", say=lambda *_: None)
    assert [c[0] for c in fake.calls] == ["add_to_playlist"]


def test_playlist_privacy_needs_ok_and_keeps_the_title(ws, monkeypatch, capsys):
    fake = FakeYouTube()
    monkeypatch.setattr(publish_cli, "connect", lambda interactive=True: fake)
    W(ws.publish_dir / "publish.json", {"version": 1, "sent": {}, "history": [], "playlists": {"台北近郊登山": "PL1"}})
    run = lambda **kw: publish_cli.cmd_playlist(ws, Namespace(**{"privacy": "public", "title": None,  # noqa: E731
                                                                 "confirmed": False, **kw}))
    assert run() == 2 and fake.calls == []
    assert "lists only the videos that are public" in capsys.readouterr().out
    assert run(confirmed=True) == 0
    assert fake.calls[-1] == ("update_playlist", "PL1", {"title": "台北近郊登山", "description": "hikes"}, "public")
    rec = json.loads((ws.publish_dir / "publish.json").read_text())
    assert rec["history"][-1]["detail"] == "台北近郊登山 → public" and rec["history"][-1]["ok"]


def test_status_lists_the_shorts(shorts_ws, monkeypatch, capsys):
    fake = FakeYouTube()
    fake.others = {"aaaaaaaaaa1": short_video("aaaaaaaaaa1", publishAt="2027-01-01T12:00:00Z")}
    monkeypatch.setattr(publish_cli, "connect", lambda interactive=True: fake)
    PS.attach(shorts_ws, "S1", "aaaaaaaaaa1")
    assert cli(shorts_ws, "status", online=True) == 0
    out = capsys.readouterr().out
    assert "full video: nothing sent yet" in out and "S1 aaaaaaaaaa1; not sent yet; changed since: update, playlist" in out
    assert "on YouTube: private, processing ?, publishAt 2027-01-01T12:00:00Z" in out and "S3 not attached yet" in out


def test_shorts_find_matches_the_rendered_file(shorts_ws, monkeypatch, capsys):
    for sid, n in (("S1", 1000), ("S2", 2000), ("S3", 3000)):
        (shorts_ws.edit / "shorts" / f"{sid}.mp4").write_bytes(b"0" * n)
    up = lambda i, f, n: {"id": i, "title": Path(f).stem, "uploaded": "2026-01-02T00:00:00Z", "privacy": "private",  # noqa: E731
                          "file": f, "bytes": n}
    fake = FakeYouTube()
    fake.recent_uploads = lambda n=25: [up("otherepiso1", "S1.mp4", 1001), up("aaaaaaaaaa1", "S1.mp4", 1000),
                                        up("bbbbbbbbbb2", "renamed.mp4", 2000), up("ccccccccc31", "S3.mp4", 3000),
                                        up("ccccccccc32", "S3.mp4", 3000), up("nosizeyet01", "S2.mp4", 0)]
    monkeypatch.setattr(publish_cli, "connect", lambda interactive=True: fake)
    assert shorts_cli(shorts_ws, "find") == 1                                       # S3 was uploaded twice: ask
    assert "S3: 2 uploads fit" in capsys.readouterr().out
    assert [s.get("youtube_id") for s in PS.load(shorts_ws)["shorts"]] == ["aaaaaaaaaa1", "bbbbbbbbbb2", None]
    assert fake.calls == []                                                         # nothing changed on YouTube


def test_what_youtube_shows_is_compared_with_the_plan():
    s = {"id": "S1", "meta": {"title": "新標題", "description": "說明", "localizations": {"en": {"title": "x"}, "ja": {"title": "y"}}},
         "publish_at": "2026-03-01T20:00:00+08:00"}
    v = {"snippet": {"title": "新標題", "description": "說明\n"}, "status": {"privacyStatus": "private",
         "publishAt": "2026-03-01T12:00:00Z"}, "localizations": {"en": {}, "ja": {}}}
    assert PS.differences(s, v) == []
    v = {"snippet": {"title": "S1", "description": "說明"}, "status": {"privacyStatus": "private"}, "localizations": {"en": {}}}
    out = "\n".join(PS.differences(s, v))
    assert "「S1」" in out and "no ja" in out and "publish time is not set" in out
