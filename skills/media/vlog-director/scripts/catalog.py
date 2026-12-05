# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22"]
# ///
"""Build the director's compact view of the footage: days -> stretches -> shots -> sentences.

    uv run scripts/catalog.py [--root DIR] [--gap-min 20] [--gap-km 1.5] [--detail auto|all|summary]

Writes `.edit/plan/catalog.md` (read this instead of the raw analysis files) and
`catalog.json`. One line per usable shot: short id, clock, length, quality, highlight,
shot type, description; under it the sentences spoken in it with their ids. Groups
(G01, G02 …) break at shooting gaps and GPS jumps. With large folders (> 400 shots, or
`--detail summary`) catalog.md lists groups only and each group's detail goes to
`.edit/plan/catalog/G03.md`, so the director reads the overview first and one group at
a time.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
from editkit.jsonio import write_json  # noqa: E402
from footage import Footage, gps_km  # noqa: E402

TALK_RATIO = 0.40     # speech share above which the talk-driven strategy is suggested
BIG = 400             # shots; above this, catalog.md is a summary with per-group files


def fmt_dur(s: float) -> str:
    m, sec = divmod(int(round(s)), 60)
    return f"{m}:{sec:02d}" if m < 60 else f"{m // 60}h{m % 60:02d}m"


def flag_text(seg: dict, sid=lambda i: i) -> str:
    """Flags after a sentence. A later take in the same clip shows as `s0004`, one in another
    clip with its full short id (`DJI_0827:s0000`) so it can't be mistaken for itself."""
    fl = [f for f in seg.get("flags", []) if f != "low_confidence"]
    out = ""
    if "retake_candidate" in fl:
        later = seg.get("retake_of", "?")
        same_clip = later.rsplit(":", 1)[0] == seg.get("id", "").rsplit(":", 1)[0]
        out += " [retake: later take is " + (later.rsplit(":", 1)[-1] if same_clip else sid(later)) + "]"
        fl.remove("retake_candidate")
    if fl:
        out += " [" + ",".join(fl) + "]"
    if "low_confidence" in seg.get("flags", []):
        out += " [unclear]"
    return out


def build_groups(fx: Footage, gap_min: float, gap_km: float) -> tuple[list[dict], list[str]]:
    """Clips in shooting order, split into groups; clips without a trusted time go last."""
    timed, untimed = [], []
    for mid, m in fx.media.items():
        if m.get("kind") != "video":
            continue
        (timed if fx.clip_time(mid) else untimed).append(mid)
    timed.sort(key=lambda mid: fx.abs_time(mid))
    untimed.sort()
    groups, cur, prev = [], [], None
    for mid in timed:
        if prev is not None:
            gap = fx.abs_time(mid) - (fx.abs_time(prev) + (fx.media[prev].get("duration") or 0))
            km = gps_km(fx.media[prev].get("gps"), fx.media[mid].get("gps"))
            day_change = fx.clip_time(mid).astimezone(fx.tz).date() != fx.clip_time(prev).astimezone(fx.tz).date()
            if cur and (gap > gap_min * 60 or (km is not None and km > gap_km) or day_change):
                groups.append(cur)
                cur = []
        cur.append(mid)
        prev = mid
    if cur:
        groups.append(cur)
    groups = [sub for g in groups for sub in refine(fx, g)]
    if untimed:
        groups.append(untimed)
    out = []
    for n, mids in enumerate(groups, 1):
        out.append({"id": f"G{n:02d}", "media": mids, "timed": bool(fx.clip_time(mids[0]))})
    return out, untimed


def clip_location(fx: Footage, mid: str) -> str | None:
    for s in fx.scenes.get(mid, {}).get("shots", []):
        loc = (fx.describe.get(s["id"]) or {}).get("location")
        if loc:
            return loc
    return None


def refine(fx: Footage, mids: list[str], min_clips: int = 3, max_clips: int = 30) -> list[list[str]]:
    """Split a continuous stretch (a hike has no long pauses) where the place changes.

    A new place starts a group when it holds for at least two clips; groups that are
    still long are halved at their largest shooting gap.
    """
    labels, last = [], None
    for mid in mids:                         # carry the last known place forward
        last = clip_location(fx, mid) or last
        labels.append(last)
    subs, cur = [], []
    for i, mid in enumerate(mids):
        if (cur and labels[i] and labels[i] != labels[i - 1] and len(cur) >= min_clips
                and i + 1 < len(mids) and labels[i + 1] == labels[i]):
            subs.append(cur)
            cur = []
        cur.append(mid)
    if cur:
        subs.append(cur)

    def halve(g: list[str]) -> list[list[str]]:
        if len(g) <= max_clips:
            return [g]
        gaps = [(fx.abs_time(b) - fx.abs_time(a) - (fx.media[a].get("duration") or 0), k + 1)
                for k, (a, b) in enumerate(zip(g, g[1:])) if min_clips <= k + 1 <= len(g) - min_clips]
        if not gaps:
            return [g]
        k = max(gaps)[1]
        return halve(g[:k]) + halve(g[k:])
    return [h for sub in subs for h in halve(sub)]


def shot_lines(fx: Footage, mid: str, stats: dict) -> list[str]:
    lines = []
    shots = fx.scenes.get(mid, {}).get("shots", [])
    if not shots:  # no video-scenes output: treat the clip as one shot
        dur = fx.media[mid].get("duration") or 0
        shots = [{"id": f"{mid}:s001", "start": 0.0, "end": dur}]
        stats["no_scenes"].append(mid)
    for s in shots:
        length = s["end"] - s["start"]
        stats["shots"] += 1
        if not fx.usable(s["id"]):
            stats["rejected"] += 1
            continue
        stats["usable_s"] += length
        q = fx.quality.get(s["id"], {})
        d = fx.describe.get(s["id"], {})
        if not d:
            stats["undescribed"] += 1
        hl = f" h{d['highlight']:.2f}" if "highlight" in d else ""
        qs = f" q{q['score']:.2f}" if "score" in q else ""
        best = q.get("best_range")
        best_s = f" best {max(best[0], 0.0) + 0.0:.1f}-{best[1]:.1f}" if best and length > 6 else ""
        kind = f" {d['shot_type']}" if d.get("shot_type") else ""
        loc = f" @{d['location']}" if d.get("location") else ""
        summary = d.get("summary", "(not described)")
        lines.append(f"- `{fx.sid(s['id'])}` {fx.clock(mid, s['start'])} {s['start']:.1f}-{s['end']:.1f} "
                     f"({length:.1f}s){qs}{hl}{kind}{best_s} | {summary}{loc}")
        for seg in fx.sentences_in(mid, s["start"], s["end"]):
            stats["sentences"] += 1
            lines.append(f"    - `{fx.sid(seg['id'])}` {seg['start']:.1f}-{seg['end']:.1f} "
                         f"{seg['text'].strip()}{flag_text(seg, fx.sid)}")
    return lines


def group_summary(fx: Footage, g: dict) -> dict:
    mids = g["media"]
    dur = sum(fx.media[m].get("duration") or 0 for m in mids)
    speech = sum(s["end"] - s["start"] for m in mids for s in fx.transcript.get(m, {}).get("segments", []))
    locs: dict[str, int] = {}
    tops = []
    for m in mids:
        for s in fx.scenes.get(m, {}).get("shots", []):
            d = fx.describe.get(s["id"])
            if not d:
                continue
            if d.get("location"):
                locs[d["location"]] = locs.get(d["location"], 0) + 1
            tops.append((d.get("highlight", 0), fx.sid(s["id"]), d.get("summary", "")))
    tops.sort(reverse=True)
    first = fx.clip_time(mids[0])
    last_m = mids[-1]
    return {
        "id": g["id"], "clips": len(mids), "duration": round(dur, 1), "speech": round(speech, 1),
        "day": first.astimezone(fx.tz).strftime("%Y-%m-%d (%a)") if first else None,
        "from": fx.clock(mids[0]) if first else None,
        "to": fx.clock(last_m, fx.media[last_m].get("duration") or 0) if first else None,
        "locations": [k for k, _ in sorted(locs.items(), key=lambda kv: -kv[1])[:3]],
        "top": [{"shot": t[1], "highlight": t[0], "summary": t[2]} for t in tops[:3]],
    }


def header_line(s: dict) -> str:
    when = f"{s['from']}–{s['to']}" if s["from"] else "no shooting time"
    loc = " · " + ", ".join(s["locations"]) if s["locations"] else ""
    return (f"### {s['id']} {when} · {s['clips']} clips · {fmt_dur(s['duration'])} · "
            f"speech {fmt_dur(s['speech'])}{loc}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root")
    ap.add_argument("--gap-min", type=float, default=20.0, help="new group after this many minutes without shooting")
    ap.add_argument("--gap-km", type=float, default=1.5, help="new group after a GPS jump this large")
    ap.add_argument("--detail", choices=["auto", "all", "summary"], default="auto")
    args = ap.parse_args()

    fx = Footage(args.root)
    groups, untimed = build_groups(fx, args.gap_min, args.gap_km)
    stats = {"shots": 0, "rejected": 0, "usable_s": 0.0, "undescribed": 0, "sentences": 0, "no_scenes": []}
    detail = {g["id"]: [ln for m in g["media"] for ln in shot_lines(fx, m, stats)] for g in groups}
    summaries = [group_summary(fx, g) for g in groups]
    speech = fx.speech_seconds()
    ratio = speech / stats["usable_s"] if stats["usable_s"] else 0.0
    suggest = "talk" if ratio > TALK_RATIO else "visual"
    split = args.detail == "summary" or (args.detail == "auto" and stats["shots"] > BIG)

    plan = fx.ws.edit / "plan"
    plan.mkdir(parents=True, exist_ok=True)
    head = [
        f"# Footage catalog — {len(fx.media)} clips, {stats['shots']} shots "
        f"({stats['shots'] - stats['rejected']} usable), usable {fmt_dur(stats['usable_s'])}, "
        f"speech {fmt_dur(speech)} ({ratio:.0%})",
        "",
        f"Brief: {fx.project.get('brief') or '(none)'}",
        f"Strategy hint: **{suggest}** (speech {ratio:.0%} of usable footage; talk above {TALK_RATIO:.0%}). "
        f"project.json strategy: {fx.project.get('strategy', 'auto')}.",
        "",
        "Line format: `shot` clock in-out (length) q=quality h=highlight type [best range] | description @location;",
        "indented: `sentence` in-out text [retake/filler/stutter/unclear]. Times are seconds in the clip.",
        "",
    ]
    if stats["rejected"]:
        head.append(f"{stats['rejected']} shots rejected by video-quality are not listed.")
    if stats["undescribed"]:
        head.append(f"{stats['undescribed']} usable shots have no description yet (run video-describe).")
    if stats["no_scenes"]:
        head.append(f"{len(stats['no_scenes'])} clips have no shot list (video-scenes) and are shown whole.")
    if untimed:
        head.append(f"{len(untimed)} clips have no trusted shooting time; they are grouped last.")
    body = []
    day = None
    for s in summaries:
        if s["day"] != day:
            day = s["day"]
            body += ["", f"## {day or 'Unknown day'}", ""]
        body.append(header_line(s))
        if split:
            body.append("  top: " + "; ".join(f"`{t['shot']}` h{t['highlight']:.2f} {t['summary']}" for t in s["top"]))
            body.append(f"  detail: .edit/plan/catalog/{s['id']}.md")
            gdir = plan / "catalog"
            gdir.mkdir(exist_ok=True)
            (gdir / f"{s['id']}.md").write_text("\n".join([header_line(s), "", *detail[s["id"]], ""]), encoding="utf-8")
        else:
            body += detail[s["id"]]
        body.append("")
    (plan / "catalog.md").write_text("\n".join(head + body), encoding="utf-8")
    write_json(plan / "catalog.json", {
        "version": 1, "built_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "strategy_hint": suggest, "speech_ratio": round(ratio, 3), "usable_seconds": round(stats["usable_s"], 1),
        "speech_seconds": round(speech, 1), "groups": [{**s, "media": g["media"]} for s, g in zip(summaries, groups)],
        "short_ids": fx.short,
    })
    words = sum(len(x) for x in head + body)
    print(f"{len(groups)} groups, {stats['shots'] - stats['rejected']} usable shots, {stats['sentences']} sentences, "
          f"speech {ratio:.0%} → strategy hint: {suggest}")
    print(f".edit/plan/catalog.md ({words // 1000}k characters"
          f"{', overview only — group details in .edit/plan/catalog/' if split else ''})")
    for w in head[9:]:
        if w:
            print(w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
