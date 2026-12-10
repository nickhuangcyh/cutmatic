# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "google-api-python-client>=2.130", "google-auth-oauthlib>=1.2",
#                 "google-auth-httplib2>=0.2"]
# ///
"""Read a published vlog's YouTube Analytics and map it back to the edit.

    uv run scripts/analytics.py setup                    sign in (browser, read-only)
    uv run scripts/analytics.py fetch [VIDEO] [--start D --end D]
    uv run scripts/analytics.py map                      retention drops / rises → scene, clip, shot, words
    uv run scripts/analytics.py brief                    every number for the report → analytics/brief.md
    uv run scripts/analytics.py studio --impressions N --ctr 4.8   numbers the user read off Studio
    uv run scripts/analytics.py channel [--days 90]      the channel's countries, ages, sources
    uv run scripts/analytics.py compare                  this channel's videos side by side
    uv run scripts/analytics.py insight "TEXT"           add a lesson to the channel's insights.md
    uv run scripts/analytics.py signout

All take `--root DIR` (the footage folder; default: here). VIDEO is an id or URL; the default is
the one youtube-publish sent. Records go to `.edit/publish/analytics/<date>.json`, and a summary
of each video to the channel folder's `analytics/videos/`.
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
import an as A  # noqa: E402
from editkit import channel, publish, youtube_auth  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

RECORD = re.compile(r"^\d{4}-\d{2}-\d{2}\.json$")


def connect(interactive: bool = True):
    import api
    return api.YouTube(youtube_auth.credentials("analytics", interactive=interactive))


def adir(ws: Workspace) -> Path:
    return ws.publish_dir / "analytics"


def latest(ws: Workspace) -> Path | None:
    files = sorted(f for f in adir(ws).glob("*.json") if RECORD.match(f.name)) if adir(ws).exists() else []
    return files[-1] if files else None


def record_file(ws: Workspace, a) -> Path:
    f = adir(ws) / a.file if getattr(a, "file", None) else latest(ws)
    if not f or not f.exists():
        raise FileNotFoundError("no analytics fetched yet — analytics.py fetch")
    return f


def channel_videos(ws: Workspace) -> list[dict]:
    d = channel.linked_dir(ws)
    folder = d / "analytics" / "videos" if d else None
    if not folder or not folder.exists():
        return []
    import json
    return [json.loads(f.read_text(encoding="utf-8")) for f in sorted(folder.glob("*.json"))]


def save_summary(ws: Workspace, rec: dict, mapped: dict | None) -> Path | None:
    d = channel.linked_dir(ws)
    if not d or not rec.get("video_id"):
        return None
    return write_json(d / "analytics" / "videos" / f"{rec['video_id']}.json", A.summary(rec, mapped))


def cmd_setup(ws, a) -> int:
    me = connect().my_channel()
    print(f"signed in (read-only): {me['title']} ({me['id']}) — token in {youtube_auth.config_dir()}")
    return 0


def do_map(ws: Workspace, rec: dict) -> dict | None:
    if not ws.timeline.exists() or not rec.get("retention"):
        return None
    mapped = A.map_all(ws, rec)
    write_json(adir(ws) / "moments.json", mapped)
    return mapped


def cmd_fetch(ws, a) -> int:
    pub = read_json(ws.publish_dir / "publish.json") if (ws.publish_dir / "publish.json").exists() else {}
    vid = publish.video_id(a.video) if a.video else pub.get("video_id")
    if not vid:
        print("which video? give its id or URL (nothing was sent with youtube-publish from this folder)")
        return 1
    yt = connect()
    v = yt.video(vid)
    if v is None:
        print(f"video {vid} not found — wrong id, or signed in to another channel (analytics.py setup)")
        return 1
    today = datetime.now(UTC).date()
    pub_day = date.fromisoformat(v["published_at"][:10]) if v.get("published_at") else today - timedelta(days=28)
    start = a.start or pub_day.isoformat()
    end = a.end or today.isoformat()
    results = {}
    for name, spec in A.VIDEO_REPORTS.items():
        try:
            results[name] = yt.query(**A.query_params(name, spec, start, end, vid))
        except Exception as e:  # noqa: BLE001 — a report the channel can't get is noted, the rest go on
            results[name] = e
    meta = {"video_id": vid, "title": v["title"], "published_at": v.get("published_at"), "duration": v["duration"],
            "privacy": v.get("privacy"), "tags": v["tags"], "description": v["description"],
            "statistics": v["statistics"], "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "period": {"start": start, "end": end}, "days_since_publish": A.days_since(v.get("published_at"), date.fromisoformat(end))}
    rec = A.assemble(results, meta)
    f = write_json(adir(ws) / f"{end}.json", rec, "analytics")
    mapped = do_map(ws, rec)
    s = save_summary(ws, rec, mapped)
    ov = rec.get("overview") or {}
    print(f"{v['title']} ({vid}), {rec['days_since_publish']} days after publishing → {f.relative_to(ws.root)}")
    print(f"  views {ov.get('views', '—')}, average {ov.get('averageViewPercentage') or 0:.0f}% viewed"
          + (f", kept at 0:30 {mapped['hook']['kept']:.0%}" if mapped and mapped.get("hook") else ""))
    if (rec["days_since_publish"] or 0) < 3:
        print("warn  less than 3 days of data — YouTube's analytics lag about two days; fetch again later")
    if v.get("privacy") != "public":
        print(f"warn  the video is {v.get('privacy')} — few or no numbers until it is public")
    for k, why in rec["unavailable"].items():
        print(f"warn  {k}: not available ({why[:120]})")
    if s:
        print(f"  summary kept for comparisons: {s}")
    print("next: analytics.py brief, then write .edit/publish/analytics/report.md")
    return 0


def cmd_map(ws, a) -> int:
    rec = read_json(record_file(ws, a), "analytics")
    mapped = do_map(ws, rec)
    if mapped is None:
        print("no retention curve in the record, or no timeline here — nothing to map")
        return 1
    for w in mapped["warnings"]:
        print(f"warn  {w}")
    for m in mapped["drops"] + mapped["rises"]:
        print(A._moment_md(m))
    print(f"→ {(adir(ws) / 'moments.json').relative_to(ws.root)}")
    return 0


def cmd_brief(ws, a) -> int:
    f = record_file(ws, a)
    rec = read_json(f, "analytics")
    mapped = do_map(ws, rec)
    terms = A.search_match(rec.get("search_terms") or [], rec.get("title", ""), rec.get("tags") or [],
                           rec.get("description", ""))
    others = channel_videos(ws)
    text = A.brief(rec, mapped, terms, others, channel.insights(channel.linked_dir(ws)))
    out = adir(ws) / "brief.md"
    out.write_text(text, encoding="utf-8")
    print(text)
    print(f"→ {out.relative_to(ws.root)} — now write report.md from it (SKILL.md step 4)")
    return 0


def cmd_studio(ws, a) -> int:
    f = record_file(ws, a)
    rec = read_json(f, "analytics")
    rec["impressions"] = {"impressions": a.impressions, "ctr": round(a.ctr / 100, 5), "from": "studio"}
    write_json(f, rec, "analytics")
    save_summary(ws, rec, None if not (adir(ws) / "moments.json").exists() else read_json(adir(ws) / "moments.json"))
    print(f"recorded: {a.impressions} impressions, {a.ctr}% click-through (from Studio) in {f.name}")
    return 0


def cmd_channel(ws, a) -> int:
    d = channel.linked_dir(ws)
    if not d:
        print("no channel folder linked — youtube-metadata `channel use DIR` first")
        return 1
    yt = connect()
    end = datetime.now(UTC).date()
    start = end - timedelta(days=a.days)
    results = {}
    for name, spec in A.CHANNEL_REPORTS.items():
        try:
            results[name] = yt.query(**A.query_params(name, spec, start.isoformat(), end.isoformat(), None))
        except Exception as e:  # noqa: BLE001
            results[name] = e
    rec = A.assemble(results, {"video_id": None, "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
                               "period": {"start": start.isoformat(), "end": end.isoformat()}})
    f = write_json(d / "analytics" / f"channel-{end.isoformat()}.json", rec, "analytics")
    print(f"channel, last {a.days} days → {f}")
    if rec.get("geography"):
        print("  countries: " + ", ".join(f"{g['country']} {g['share']:.0%}" for g in rec["geography"][:8]))
    if rec.get("traffic"):
        print("  sources: " + ", ".join(f"{t['name']} {t['share']:.0%}" for t in rec["traffic"][:6]))
    for k, why in rec["unavailable"].items():
        print(f"warn  {k}: not available ({why[:120]})")
    return 0


def cmd_compare(ws, a) -> int:
    rows = channel_videos(ws)
    if not rows:
        print("no videos with analytics in the channel folder yet")
        return 0
    cur = None
    if latest(ws):
        cur = read_json(latest(ws)).get("video_id")
    print(A.compare_table(rows, cur))
    return 0


def cmd_insight(ws, a) -> int:
    d = channel.linked_dir(ws)
    if not d:
        print("no channel folder linked — youtube-metadata `channel use DIR` first")
        return 1
    title = ""
    if latest(ws):
        title = read_json(latest(ws)).get("title", "")
    f = d / channel.INSIGHTS_FILE
    text = f.read_text(encoding="utf-8") if f.exists() else "# What this channel has learned\n\n"
    if not text.endswith("\n"):
        text += "\n"
    line = f"- {datetime.now().date().isoformat()}" + (f" 《{title}》" if title else "") + f": {a.text.strip()}\n"
    f.write_text(text + line, encoding="utf-8")
    print(f"added to {f}: {line.strip()}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("setup")
    s = sub.add_parser("fetch")
    s.add_argument("video", nargs="?")
    s.add_argument("--start", help="YYYY-MM-DD (default: the publish day)")
    s.add_argument("--end", help="YYYY-MM-DD (default: today)")
    for name in ("map", "brief"):
        s = sub.add_parser(name)
        s.add_argument("--file", help="a record in .edit/publish/analytics (default: the latest)")
    s = sub.add_parser("studio")
    s.add_argument("--impressions", type=int, required=True)
    s.add_argument("--ctr", type=float, required=True, help="click-through rate in percent, as Studio shows it")
    s.add_argument("--file")
    s = sub.add_parser("channel")
    s.add_argument("--days", type=int, default=90)
    sub.add_parser("compare")
    s = sub.add_parser("insight")
    s.add_argument("text")
    sub.add_parser("signout")
    a = ap.parse_args()
    ws = Workspace(a.root) if a.root else Workspace()
    if a.cmd == "signout":
        print("signed out" if youtube_auth.sign_out("analytics") else "was not signed in")
        return 0
    cmds = {"setup": cmd_setup, "fetch": cmd_fetch, "map": cmd_map, "brief": cmd_brief, "studio": cmd_studio,
            "channel": cmd_channel, "compare": cmd_compare, "insight": cmd_insight}
    try:
        return cmds[a.cmd](ws, a)
    except (youtube_auth.AuthError, FileNotFoundError) as e:
        print(e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
