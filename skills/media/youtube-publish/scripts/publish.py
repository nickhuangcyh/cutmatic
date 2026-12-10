# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "google-api-python-client>=2.130", "google-auth-oauthlib>=1.2",
#                 "google-auth-httplib2>=0.2"]
# ///
"""Write a finished vlog's metadata, thumbnail, captions and other languages onto YouTube.

    uv run scripts/publish.py setup                       sign in (browser), show the channel
    uv run scripts/publish.py plan attach VIDEO [--privacy unlisted] [--publish-at 2026-12-20T20:00+08:00]
    uv run scripts/publish.py plan upload [--privacy private] [--publish-at …]
    uv run scripts/publish.py send --confirmed            run the plan the user agreed to
    uv run scripts/publish.py status                      what was sent, and the video's state on YouTube
    uv run scripts/publish.py signout

All take `--root DIR` (the footage folder; default: here). `plan` shows every call and its quota
cost and saves it; `send` refuses without `--confirmed` and when anything changed since the plan.
Only what changed since the last send is sent again. Every send is kept in
`.edit/publish/publish.json`.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
import pub as P  # noqa: E402
from editkit import channel, youtube_auth  # noqa: E402
from editkit.jsonio import write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402


def connect(interactive: bool = True):
    import api
    return api.YouTube(youtube_auth.credentials("publish", interactive=interactive))


def plan_file(ws: Workspace) -> Path:
    return ws.publish_dir / "publish-plan.json"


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


def cmd_plan(ws: Workspace, a) -> int:
    plan, _ = build_plan(ws, a.mode, a.video, a.privacy, a.publish_at, a.force)
    show(plan)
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
    return 0 if ok else 1


def cmd_status(ws: Workspace, a) -> int:
    rec = P.load_record(ws)
    if not rec.get("video_id"):
        print("nothing sent yet")
        return 0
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
    if a.online:
        v = connect(interactive=False).get_video(rec["video_id"])
        if v is None:
            print("  on YouTube: not found (deleted, or another channel)")
        else:
            st = v.get("status", {})
            pd = v.get("processingDetails", {})
            print(f"  on YouTube: {st.get('privacyStatus')}, upload {st.get('uploadStatus')}, "
                  f"processing {pd.get('processingStatus', '?')}" + (f", publishAt {st['publishAt']}" if st.get("publishAt") else ""))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("setup")
    s = sub.add_parser("plan")
    s.add_argument("mode", choices=["attach", "upload"])
    s.add_argument("video", nargs="?", help="attach: the video's id or URL (default: the one sent before)")
    s.add_argument("--privacy", choices=list(P.PRIVACY))
    s.add_argument("--publish-at", help="schedule: ISO date-time with zone; the video stays private until then")
    s.add_argument("--force", action="store_true", help="send everything again, not only what changed")
    s = sub.add_parser("send")
    s.add_argument("--confirmed", action="store_true", help="the user agreed to the plan")
    s = sub.add_parser("status")
    s.add_argument("--online", action="store_true", help="also ask YouTube for the video's state")
    sub.add_parser("signout")
    a = ap.parse_args()
    ws = Workspace(a.root) if a.root else Workspace()
    if a.cmd == "signout":
        print("signed out" if youtube_auth.sign_out("publish") else "was not signed in")
        return 0
    try:
        return {"setup": cmd_setup, "plan": cmd_plan, "send": cmd_send, "status": cmd_status}[a.cmd](ws, a)
    except youtube_auth.AuthError as e:
        print(e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
