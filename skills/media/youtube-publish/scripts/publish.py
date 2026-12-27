# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "google-api-python-client>=2.130", "google-auth-oauthlib>=1.2",
#                 "google-auth-httplib2>=0.2"]
# ///
"""Write a finished vlog's metadata, thumbnail, captions and other languages onto YouTube.

    uv run scripts/publish.py setup                       sign in (browser), show the channel
    uv run scripts/publish.py plan attach VIDEO [--privacy unlisted] [--publish-at 2026-12-20T20:00+08:00]
    uv run scripts/publish.py plan attach VIDEO --publish-at next   the series' (or channel's) next release slot
    uv run scripts/publish.py plan upload [--privacy private] [--publish-at …]
    uv run scripts/publish.py send --confirmed            run the plan the user agreed to
    uv run scripts/publish.py shorts attach S1 https://youtube.com/shorts/ID   which YouTube video is Short S1
    uv run scripts/publish.py shorts plan [S1 S2 …] [--privacy unlisted]   titles, languages, schedule, playlist
    uv run scripts/publish.py shorts send --confirmed [S1 S2 …]
    uv run scripts/publish.py playlist --privacy public [--title 旅遊] [--confirmed]
    uv run scripts/publish.py status [--online]           what was sent (video and Shorts), and their state on YouTube
    uv run scripts/publish.py signout

All take `--root DIR` (the footage folder; default: here). `plan` shows every call and its quota
cost and saves it; `send` refuses without `--confirmed` and when anything changed since the plan.
Only what changed since the last send is sent again. Every send is kept in
`.edit/publish/publish.json` (the Shorts' in each Short's `sent` in `.edit/shorts/shorts.json`).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
import pub as P  # noqa: E402
import pub_shorts as PS  # noqa: E402
from editkit import channel, youtube_auth  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402


def connect(interactive: bool = True):
    import api
    return api.YouTube(youtube_auth.credentials("publish", interactive=interactive))


def plan_file(ws: Workspace) -> Path:
    return ws.publish_dir / "publish-plan.json"


def shorts_plan_file(ws: Workspace) -> Path:
    return ws.publish_dir / "shorts-plan.json"


STUDIO_VIDEO = """Left for the user in YouTube Studio (the API can't do these):
  [ ] End screen in the last 5–20 s: the next video or a playlist, plus subscribe
  [ ] Info cards: none, or one — only where the video mentions a related video or playlist
  [ ] Post and pin a comment (a question to answer, or the link the description points to)"""


def remember_channel(ws: Workspace, me: dict) -> None:
    d, ch = channel.load(ws)
    if d and ch is not None and ch.get("channel_id") != me["id"]:
        ch["channel_id"] = me["id"]
        write_json(d / channel.CHANNEL_FILE, ch, "channel")


def cmd_setup(ws: Workspace, a) -> int:
    yt = connect()
    me = yt.my_channel()
    remember_channel(ws, me)
    print(f"signed in: {me['title']} ({me['id']}) — token in {youtube_auth.config_dir()}")
    return 0


def show(plan: dict) -> None:
    head = ("upload a new video" if plan["mode"] == "upload" else f"update video {plan['video_id']}")
    print(f"Plan {plan['id']}: {head}")
    if not plan["steps"]:
        print("  nothing changed since the last send")
    for i, s in enumerate(plan["steps"], 1):
        print(f"  {i}. {s['do']}: {s['what']}  ({s['cost']} units)")
    print(f"  quota: {plan['cost']} of 10,000 units a day")
    for w in plan["warnings"]:
        print(f"warn  {w}")
    for e in plan["errors"]:
        print(f"ERROR {e}")


def build_plan(ws: Workspace, mode: str, target: str | None, privacy, publish_at, force) -> tuple[dict, dict]:
    inputs, errors, warnings = P.gather(ws)
    rec = P.load_record(ws)
    vid = None
    if mode == "attach":
        vid = P.video_id(target or "") if target else rec.get("video_id")
        if target and not vid:
            errors.append(f"'{target}' is not a YouTube video id or URL")
    plan = P.make_plan(inputs, rec, mode=mode, vid=vid, privacy=privacy, publish_at=publish_at, force=force)
    plan["errors"] = errors + plan["errors"]
    plan["warnings"] = warnings + plan["warnings"]
    return plan, inputs


def resolve_publish_at(ws: Workspace, value: str | None) -> str | None:
    """`next` → the next release slot of the video's series (else the channel's), as ISO with its zone."""
    if (value or "").lower() != "next":
        return value
    _, ch = channel.load(ws)
    s, _ = channel.series_of(ws)
    slot = channel.release_slot(s, ch)
    if not slot:
        raise channel.ChannelError("--publish-at next needs a release slot: channel.json → series[].release or "
                                   "release {weekday, time, timezone} — ask the user when they publish, save it, "
                                   "or give the time itself")
    return channel.next_release(slot).isoformat()


def record_episode(ws: Workspace, rec: dict) -> None:
    """Add the sent video to its series' episodes in channel.json (the next episode's description and end
    screen link to it)."""
    d, ch = channel.load(ws)
    s, n = channel.series_of(ws)
    if not (d and ch and s and rec.get("url")):
        return
    title = (P.load_json(ws.metadata) or {}).get("title", "")
    when = (rec.get("sent") or {}).get("publish_at") or ""
    if channel.add_episode(ch, s["id"], n, title, rec["url"], when):
        write_json(d / channel.CHANNEL_FILE, ch, "channel")
        print(f"recorded in channel.json: {s['id']} episode {n if n is not None else '?'} → {rec['url']}")


def cmd_plan(ws: Workspace, a) -> int:
    try:
        a.publish_at = resolve_publish_at(ws, a.publish_at)
    except channel.ChannelError as e:
        print(f"ERROR {e}")
        return 1
    plan, _ = build_plan(ws, a.mode, a.video, a.privacy, a.publish_at, a.force)
    show(plan)
    if a.publish_at:
        print(f"goes public at {a.publish_at} (tell the user this time in their zone, not the UTC one above)")
    if plan["errors"]:
        plan_file(ws).unlink(missing_ok=True)
        return 1
    ws.publish_dir.mkdir(parents=True, exist_ok=True)
    plan_file(ws).write_text(json.dumps({"id": plan["id"], "args": {"mode": a.mode, "video": a.video, "privacy": a.privacy,
                                                                    "publish_at": a.publish_at, "force": a.force}},
                                        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if plan["steps"]:
        print("\nShow this plan to the user. Only after they agree: publish.py send --confirmed")
    return 0


def cmd_send(ws: Workspace, a) -> int:
    if not plan_file(ws).exists():
        print("no plan — run publish.py plan first and show it to the user")
        return 1
    saved = json.loads(plan_file(ws).read_text(encoding="utf-8"))
    args = saved["args"]
    plan, inputs = build_plan(ws, args["mode"], args["video"], args["privacy"], args["publish_at"], args["force"])
    if plan["id"] != saved["id"]:
        print("the plan changed since it was shown (files or the last send changed) — run plan again and show it")
        show(plan)
        return 1
    if plan["errors"]:
        show(plan)
        return 1
    if not a.confirmed:
        show(plan)
        print("\nnot sent: add --confirmed once the user has agreed to this plan")
        return 2
    if not plan["steps"]:
        print("nothing to send")
        return 0
    yt = connect()
    me = yt.my_channel()
    remember_channel(ws, me)
    rec = P.load_record(ws)
    rec["channel"] = me
    print(f"sending to {me['title']} …")
    rec, ok = P.send(yt, ws, inputs, plan, rec)
    write_json(P.record_path(ws), rec, "publish")
    plan_file(ws).unlink(missing_ok=True)
    if rec.get("video_id"):
        print(f"\n{'done' if ok else 'stopped — the steps above it were sent'}: {rec.get('url')}  "
              f"(Studio: https://studio.youtube.com/video/{rec['video_id']}/edit)")
    if ok:
        record_episode(ws, rec)
        print("\n" + STUDIO_VIDEO)
    return 0 if ok else 1


# ------------------------------------------------------------------ Shorts

def find_shorts(ws: Workspace) -> int:
    """Attach the Shorts the user uploaded without links, by the size of the file."""
    data = PS.load(ws)
    if not data:
        print("no .edit/shorts/shorts.json — video-shorts makes it")
        return 1
    todo = [s["id"] for s in data["shorts"] if not s.get("youtube_id")]
    if not todo:
        print("every Short is attached already")
        return 0
    yt = connect(interactive=False)
    uploads = yt.recent_uploads()
    found = PS.match_uploads(ws, data["shorts"], uploads)
    missing = 0
    for sid in todo:
        hits = found.get(sid, [])
        if len(hits) == 1:
            PS.attach(ws, sid, hits[0]["id"])
            u = hits[0]
            print(f"{sid} → {u['id']}: {u['file']}, uploaded {u['uploaded']}, {u['privacy']}, "
                  f"now titled 「{u['title']}」")
            continue
        missing += 1
        print(f"{sid}: " + ("no upload is this file (not uploaded yet, or rendered again since)" if not hits else
                            f"{len(hits)} uploads fit ({', '.join(u['id'] for u in hits)}) — ask which one, then shorts attach"))
    if missing:
        print("newest uploads: " + "; ".join(f"{u['id']} {u['file'] or '?'} 「{u['title']}」"
                                             for u in uploads[:8]))
    print("next: publish.py shorts plan" if missing < len(todo) else "ask the user for the links, then shorts attach")
    return 1 if missing else 0


def cmd_shorts(ws: Workspace, a) -> int:
    if a.action == "attach":
        if len(a.args) != 2:
            print("usage: publish.py shorts attach S1 <link or id>")
            return 1
        try:
            vid = PS.attach(ws, a.args[0], a.args[1])
        except ValueError as e:
            print(e)
            return 1
        print(f"{a.args[0]} → {vid} (https://youtube.com/shorts/{vid}); next: publish.py shorts plan")
        return 0
    if a.action == "find":
        return find_shorts(ws)
    if a.action == "plan":
        plan = PS.make_plan(ws, a.args, a.privacy, a.force)
        PS.show(plan)
        if plan["errors"]:
            shorts_plan_file(ws).unlink(missing_ok=True)
            return 1
        ws.publish_dir.mkdir(parents=True, exist_ok=True)
        shorts_plan_file(ws).write_text(json.dumps({"id": plan["id"], "args": {"ids": a.args, "privacy": a.privacy,
                                                                               "force": a.force}},
                                                   ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if any(it["steps"] for it in plan["items"]):
            print("\nShow this plan to the user. Only after they agree: publish.py shorts send --confirmed")
        return 0
    # send
    if not shorts_plan_file(ws).exists():
        print("no Shorts plan — run publish.py shorts plan first and show it to the user")
        return 1
    args = json.loads(shorts_plan_file(ws).read_text(encoding="utf-8"))
    saved = args["args"]
    if a.args and a.args != saved["ids"]:
        print(f"the plan shown was for {' '.join(saved['ids']) or 'every attached Short'} — run shorts plan "
              f"{' '.join(a.args)} and show it")
        return 1
    plan = PS.make_plan(ws, saved["ids"], saved["privacy"], saved["force"])
    if plan["id"] != args["id"] or plan["errors"]:
        if plan["id"] != args["id"]:
            print("the plan changed since it was shown (shorts.json or the last send changed) — run shorts plan "
                  "again and show it")
        PS.show(plan)
        return 1
    if not a.confirmed:
        PS.show(plan)
        print("\nnot sent: add --confirmed once the user has agreed to this plan")
        return 2
    if not any(it["steps"] for it in plan["items"]):
        print("nothing to send")
        return 0
    yt = connect()
    me = yt.my_channel()
    remember_channel(ws, me)
    print(f"sending to {me['title']} …")
    ok = PS.send(yt, ws, plan, me)
    shorts_plan_file(ws).unlink(missing_ok=True)
    print("\ndone" if ok else "\nstopped — what is above it was sent; fix it, then shorts plan and send again")
    if ok:
        print("\n".join(PS.checklist(ws, [it["id"] for it in plan["items"]])))
    return 0 if ok else 1


# ------------------------------------------------------------------ playlist privacy

def cmd_playlist(ws: Workspace, a) -> int:
    rec = P.load_record(ws)
    shorts = PS.load(ws) if PS.path(ws).exists() else None
    title = (a.title or (P.load_json(ws.metadata) or {}).get("playlist")
             or ((shorts or {}).get("defaults") or {}).get("playlist") or "")
    if not title:
        print("which playlist? add --title (the metadata and shorts.json name none)")
        return 1
    pid = P.remembered_playlist(rec, title)
    print(f"Plan: playlist '{title}'{f' ({pid})' if pid else ''} → {a.privacy}  "
          f"({'' if pid else 'playlists.list by title 1 + '}playlists.list 1 + playlists.update 50 units)")
    if a.privacy == "public":
        print("warn  a public playlist lists only the videos that are public; private and scheduled ones show "
              "up when they go public")
    if not a.confirmed:
        print("\nShow this to the user. Only after they agree: add --confirmed")
        return 2
    yt = connect()
    pid = pid or yt.find_playlist(title)
    if not pid:
        print(f"no playlist called '{title}' on this channel")
        return 1
    cur = yt.get_playlist(pid)
    if cur is None:
        print(f"playlist {pid} not found (deleted, or another channel)")
        return 1
    sn = cur.get("snippet") or {}
    snippet = {k: sn[k] for k in ("title", "description", "defaultLanguage") if sn.get(k) is not None}
    snippet["title"] = sn.get("title") or title          # playlists.update needs the title, or it fails
    hist = rec.setdefault("history", [])
    try:
        yt.update_playlist(pid, snippet, a.privacy)
    except Exception as e:  # noqa: BLE001 — report any API failure
        hist.append({"at": P.now(), "video_id": None, "step": "playlist privacy", "ok": False, "detail": str(e)[:500]})
        write_json(P.record_path(ws), rec, "publish")
        print(f"FAILED: {e}")
        return 1
    rec.setdefault("playlists", {})[title] = pid
    hist.append({"at": P.now(), "video_id": None, "step": "playlist privacy", "ok": True, "detail": f"{title} → {a.privacy}"})
    write_json(P.record_path(ws), rec, "publish")
    print(f"ok  playlist '{title}' is {a.privacy}: https://www.youtube.com/playlist?list={pid}")
    return 0


def cmd_status(ws: Workspace, a) -> int:
    rec = P.load_record(ws)
    yt = connect(interactive=False) if a.online else None
    if not rec.get("video_id"):
        print("full video: nothing sent yet")
    else:
        status_video(ws, rec, yt)
    status_shorts(ws, yt)
    return 0


def status_shorts(ws: Workspace, yt) -> None:
    if not PS.path(ws).exists():
        return
    try:
        data = read_json(PS.path(ws), "shorts")
    except Exception as e:  # noqa: BLE001
        print(f"Shorts: shorts.json does not match its schema: {e}")
        return
    plan = PS.make_plan(ws)
    behind = {it["id"]: [st["do"] for st in it["steps"]] for it in plan["items"]}
    print("Shorts:")
    for s in data["shorts"]:
        vid = s.get("youtube_id")
        sent = s.get("sent") or {}
        line = f"  {s['id']} " + (vid or "not attached yet")
        if vid:
            line += (f"; sent {sent['at']}" if sent.get("at") and sent.get("video_id") == vid else "; not sent yet")
            if behind.get(s["id"]):
                line += f"; changed since: {', '.join(behind[s['id']])}"
            if s.get("publish_at"):
                line += f"; publish_at {s['publish_at']}"
            fails = [h for h in sent.get("history") or [] if not h.get("ok")]
            if fails and fails[-1] is (sent.get("history") or [])[-1]:
                line += f"; last send FAILED: {fails[-1]['detail'][:120]}"
        print(line)
        if vid and yt is not None:
            v = yt.get_video(vid)
            if v is None:
                print("      on YouTube: not found (deleted, or another channel)")
            else:
                st, pd = v.get("status", {}), v.get("processingDetails", {})
                print(f"      on YouTube: {st.get('privacyStatus')}, processing {pd.get('processingStatus', '?')}"
                      + (f", publishAt {st['publishAt']}" if st.get("publishAt") else "")
                      + f" — {(v.get('snippet') or {}).get('title', '')}")
                for d in PS.differences(s, v) if sent.get("video_id") == vid else []:
                    print(f"      NOT as planned: {d}")


def status_video(ws: Workspace, rec: dict, yt) -> None:
    s = rec.get("sent", {})
    print(f"video {rec['video_id']}  {rec.get('url', '')}  ({rec.get('mode')})")
    print(f"  metadata: {'sent' if s.get('metadata_hash') else '—'}; privacy {s.get('privacy', '?')}"
          + (f", goes public {s['publish_at']}" if s.get("publish_at") else ""))
    print(f"  thumbnail: {(s.get('thumbnail') or {}).get('id', '—')}; captions: {', '.join(s.get('captions') or {}) or '—'}; "
          f"playlist: {(s.get('playlist') or {}).get('title', '—')}")
    inputs, _, _ = P.gather(ws)
    stale = []
    if inputs.get("metadata_hash") and inputs["metadata_hash"] != s.get("metadata_hash"):
        stale.append("metadata")
    if inputs.get("thumbnail") and inputs["thumbnail"]["sha"] != (s.get("thumbnail") or {}).get("sha"):
        stale.append("thumbnail")
    stale += [f"captions {x['lang']}" for x in inputs.get("captions", [])
              if x["sha"] != ((s.get("captions") or {}).get(x["lang"]) or {}).get("sha")]
    print(f"  changed since the last send: {', '.join(stale)}" if stale else "  everything sent is current")
    if yt is not None:
        v = yt.get_video(rec["video_id"])
        if v is None:
            print("  on YouTube: not found (deleted, or another channel)")
        else:
            st = v.get("status", {})
            pd = v.get("processingDetails", {})
            print(f"  on YouTube: {st.get('privacyStatus')}, upload {st.get('uploadStatus')}, "
                  f"processing {pd.get('processingStatus', '?')}" + (f", publishAt {st['publishAt']}" if st.get("publishAt") else ""))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("setup")
    s = sub.add_parser("plan")
    s.add_argument("mode", choices=["attach", "upload"])
    s.add_argument("video", nargs="?", help="attach: the video's id or URL (default: the one sent before)")
    s.add_argument("--privacy", choices=list(P.PRIVACY))
    s.add_argument("--publish-at", help="schedule: ISO date-time with zone, or `next` for the series' release slot; the video stays "
                        "private until then")
    s.add_argument("--force", action="store_true", help="send everything again, not only what changed")
    s = sub.add_parser("send")
    s.add_argument("--confirmed", action="store_true", help="the user agreed to the plan")
    s = sub.add_parser("shorts", help="the Shorts in .edit/shorts/shorts.json")
    s.add_argument("action", choices=["find", "attach", "plan", "send"])
    s.add_argument("args", nargs="*", help="find: attach what was uploaded, no links needed; attach: S1 <link>; plan / send: which Shorts (default: every attached one)")
    s.add_argument("--privacy", choices=list(P.PRIVACY), help="plan: set this privacy (only if the user chose it)")
    s.add_argument("--force", action="store_true", help="plan: send everything again, not only what changed")
    s.add_argument("--confirmed", action="store_true", help="send: the user agreed to the plan")
    s = sub.add_parser("playlist", help="change the playlist's privacy")
    s.add_argument("--privacy", choices=list(P.PRIVACY), required=True)
    s.add_argument("--title", help="the playlist's title (default: the one in the metadata or shorts.json)")
    s.add_argument("--confirmed", action="store_true", help="the user agreed")
    s = sub.add_parser("status")
    s.add_argument("--online", action="store_true", help="also ask YouTube for the video's and the Shorts' state")
    sub.add_parser("signout")
    a = ap.parse_args()
    ws = Workspace(a.root) if a.root else Workspace()
    if a.cmd == "signout":
        print("signed out" if youtube_auth.sign_out("publish") else "was not signed in")
        return 0
    try:
        return {"setup": cmd_setup, "plan": cmd_plan, "send": cmd_send, "status": cmd_status, "shorts": cmd_shorts,
                "playlist": cmd_playlist}[a.cmd](ws, a)
    except youtube_auth.AuthError as e:
        print(e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
