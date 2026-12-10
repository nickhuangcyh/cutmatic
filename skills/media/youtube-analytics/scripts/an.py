"""youtube-analytics logic (no network): which reports to ask for, turning the answers into one
record, finding where viewers leave or rewatch, mapping those moments back to the edit (scene,
clip, shot, what was said, cards), search terms against the title, and the cross-video table."""

from __future__ import annotations

import statistics
from datetime import UTC, date, datetime

from editkit import digest, timemap
from editkit.paths import Workspace

HOOK = 30.0             # seconds: the opening YouTube's own "intro" retention uses
DROP_MIN = 0.02         # a step must lose at least 2 points of the audience …
DROP_FACTOR = 3.0       # … and three times the film's typical step, to count as a drop
RISE_MIN = 0.02         # a rewatch / skip-to bump
TOP = 6

# name → (dimensions, metrics, extra filter, sort, max results)
VIDEO_REPORTS = {
    "overview": ("", "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,"
                     "subscribersGained,subscribersLost,likes,comments,shares", "", "", None),
    "daily": ("day", "views,estimatedMinutesWatched", "", "day", None),
    "retention": ("elapsedVideoTimeRatio", "audienceWatchRatio,relativeRetentionPerformance", "", "", None),
    "traffic": ("insightTrafficSourceType", "views,estimatedMinutesWatched", "", "-views", None),
    "search_terms": ("insightTrafficSourceDetail", "views", "insightTrafficSourceType==YT_SEARCH", "-views", 25),
    "geography": ("country", "views,estimatedMinutesWatched", "", "-views", 25),
    "demographics": ("ageGroup,gender", "viewerPercentage", "", "", None),
    "devices": ("deviceType", "views,estimatedMinutesWatched", "", "-views", None),
    "subscribed": ("subscribedStatus", "views,averageViewDuration,averageViewPercentage", "", "", None),
    "impressions": ("", "videoThumbnailImpressions,videoThumbnailImpressionsClickRate", "", "", None),
}
CHANNEL_REPORTS = {k: VIDEO_REPORTS[k] for k in ("overview", "traffic", "geography", "demographics", "devices",
                                                  "subscribed")}
TRAFFIC_NAMES = {"YT_SEARCH": "YouTube search", "RELATED_VIDEO": "suggested videos", "SUBSCRIBER": "subscriptions feed",
                 "BROWSE": "home / browse", "EXT_URL": "external sites", "NO_LINK_OTHER": "direct / unknown",
                 "PLAYLIST": "playlists", "NOTIFICATION": "notifications", "YT_CHANNEL": "channel pages",
                 "SHORTS": "Shorts feed", "END_SCREEN": "end screens", "ANNOTATION": "cards",
                 "YT_OTHER_PAGE": "other YouTube pages", "HASHTAGS": "hashtags", "SOUND_PAGE": "sound pages",
                 "ADVERTISING": "ads", "CAMPAIGN_CARD": "campaign cards", "LIVE_REDIRECT": "live redirects",
                 "PRODUCT_PAGE": "product pages", "VIDEO_REMIXES": "remixes", "IMMERSIVE_LIVE": "live",
                 "YT_PLAYLIST_PAGE": "playlist pages"}


def query_params(name: str, spec: tuple, start: str, end: str, vid: str | None) -> dict:
    dims, metrics, extra, sort, mx = spec
    filters = ";".join(f for f in (f"video=={vid}" if vid else "", extra) if f)
    p = {"startDate": start, "endDate": end, "metrics": metrics}
    if dims:
        p["dimensions"] = dims
    if filters:
        p["filters"] = filters
    if sort:
        p["sort"] = sort
    if mx:
        p["maxResults"] = mx
    return p


def table(res: dict) -> list[dict]:
    return [dict(zip(res["columns"], row, strict=False)) for row in res.get("rows") or []]


def with_share(rows: list[dict], metric: str = "views") -> list[dict]:
    total = sum(r.get(metric) or 0 for r in rows)
    return [{**r, "share": round((r.get(metric) or 0) / total, 4) if total else 0.0} for r in rows]


def assemble(results: dict[str, dict | Exception], meta: dict) -> dict:
    """The reports' answers → one record (missing reports are listed under `unavailable`)."""
    out = {"version": 1, **meta, "unavailable": {}}
    rows = {}
    for name, r in results.items():
        if isinstance(r, Exception):
            out["unavailable"][name] = str(r)[:300]
        else:
            rows[name] = table(r)
    ov = (rows.get("overview") or [{}])[0] if "overview" in rows else None
    if ov is not None:
        out["overview"] = {k: ov.get(k) for k in ("views", "estimatedMinutesWatched", "averageViewDuration",
                                                  "averageViewPercentage", "subscribersGained", "subscribersLost",
                                                  "likes", "comments", "shares")}
    if "daily" in rows:
        out["daily"] = [{"day": r["day"], "views": r.get("views", 0), "minutes": r.get("estimatedMinutesWatched", 0)}
                        for r in rows["daily"]]
    if "retention" in rows:
        out["retention"] = [{"ratio": round(r["elapsedVideoTimeRatio"], 4), "watch": r.get("audienceWatchRatio"),
                             "relative": r.get("relativeRetentionPerformance")} for r in rows["retention"]]
    if "traffic" in rows:
        out["traffic"] = [{"source": r["insightTrafficSourceType"],
                           "name": TRAFFIC_NAMES.get(r["insightTrafficSourceType"], r["insightTrafficSourceType"]),
                           "views": r.get("views", 0), "minutes": r.get("estimatedMinutesWatched", 0),
                           "share": r["share"]} for r in with_share(rows["traffic"])]
    if "search_terms" in rows:
        out["search_terms"] = [{"term": r["insightTrafficSourceDetail"], "views": r.get("views", 0)}
                               for r in rows["search_terms"]]
    if "geography" in rows:
        out["geography"] = [{"country": r["country"], "views": r.get("views", 0), "share": r["share"]}
                            for r in with_share(rows["geography"])]
    if "demographics" in rows:
        out["demographics"] = [{"age": r["ageGroup"].replace("age", ""), "gender": r["gender"],
                                "share": round((r.get("viewerPercentage") or 0) / 100, 4)} for r in rows["demographics"]]
    if "devices" in rows:
        out["devices"] = [{"device": r["deviceType"], "views": r.get("views", 0), "share": r["share"]}
                          for r in with_share(rows["devices"])]
    if "subscribed" in rows:
        out["subscribed"] = [{"status": r["subscribedStatus"], "views": r.get("views", 0),
                              "average_view_duration": r.get("averageViewDuration"),
                              "average_view_percentage": r.get("averageViewPercentage")} for r in rows["subscribed"]]
    if "impressions" in rows and rows["impressions"]:
        r = rows["impressions"][0]
        imp, ctr = r.get("videoThumbnailImpressions"), r.get("videoThumbnailImpressionsClickRate")
        # The API reports the rate in percent, like averageViewPercentage (Studio shows the same number).
        out["impressions"] = {"impressions": imp, "ctr": round(ctr / 100, 5) if ctr is not None else None,
                              "from": "api"}
    return out


def days_since(published_at: str | None, today: date | None = None) -> int | None:
    if not published_at:
        return None
    d = datetime.fromisoformat(published_at.replace("Z", "+00:00")).date()
    return ((today or datetime.now(UTC).date()) - d).days


# ------------------------------------------------------------------ retention

def retention_at(curve: list[dict], ratio: float) -> float | None:
    pts = [(p["ratio"], p["watch"]) for p in curve if p.get("watch") is not None]
    if not pts:
        return None
    if ratio <= pts[0][0]:
        return pts[0][1]
    for (r0, w0), (r1, w1) in zip(pts, pts[1:], strict=False):
        if r0 <= ratio <= r1:
            return w0 + (w1 - w0) * (ratio - r0) / (r1 - r0 or 1)
    return pts[-1][1]


def moments(curve: list[dict], duration: float) -> dict:
    """Where the audience falls away faster than usual (drops) and where it climbs (rewatches /
    skips to), as output-time ranges, plus the opening hook. `watch` is the share of views still
    watching at that point of the video (above 1 when parts are rewatched)."""
    pts = [p for p in curve if p.get("watch") is not None]
    hook = None
    if pts and duration:
        hr = min(HOOK / duration, 1.0)
        hook = {"seconds": round(min(HOOK, duration), 1), "kept": round(retention_at(pts, hr), 4)}
    if len(pts) < 3 or not duration:
        return {"hook": hook, "drops": [], "rises": [], "end_kept": pts[-1]["watch"] if pts else None}
    steps = [(pts[i - 1], pts[i], pts[i - 1]["watch"] - pts[i]["watch"]) for i in range(1, len(pts))]
    typical = statistics.median(max(s[2], 0) for s in steps)
    thresh = max(DROP_MIN, DROP_FACTOR * typical)

    def runs(flag):
        out, cur = [], None
        for a, b, d in steps:
            if flag(a, b, d):
                cur = [a, b] if cur is None else [cur[0], b]
            elif cur:
                out.append(cur)
                cur = None
        if cur:
            out.append(cur)
        return out

    def item(a, b, kind):
        start, end = a["ratio"] * duration, b["ratio"] * duration
        lost = a["watch"] - b["watch"]
        return {"kind": kind, "start": round(start, 2), "end": round(end, 2), "from": round(a["watch"], 4),
                "to": round(b["watch"], 4), "change": round(-lost, 4),
                "share_of_watching": round(lost / a["watch"], 4) if a["watch"] else 0.0,
                "relative": b.get("relative")}

    hook_end = HOOK / duration
    drops = [item(a, b, "drop") for a, b in runs(lambda a, b, d: d >= thresh and a["ratio"] >= hook_end - 1e-9)]
    rises = [item(a, b, "rise") for a, b in runs(lambda a, b, d: -d >= RISE_MIN)]
    drops.sort(key=lambda m: m["change"])
    rises.sort(key=lambda m: -m["change"])
    return {"hook": hook, "drops": drops[:TOP], "rises": rises[:TOP], "end_kept": round(pts[-1]["watch"], 4),
            "typical_step": round(typical, 4)}


def map_moment(ws: Workspace, tl: dict, m: dict, cues: list[dict], shots: list[dict], titles: dict) -> dict:
    """What the viewer saw and heard during a moment: scene, main-track clips, described shots,
    captions (or 'no speech'), cards."""
    a, b = m["start"], max(m["end"], m["start"] + 0.5)
    spans = timemap.scene_spans(tl)
    mid = (a + b) / 2
    scene = next((s for s, (x, y) in spans.items() if x - 1e-6 <= mid < y), None)
    clips = []
    for c in tl.get("clips", []):
        if c.get("track", "main") != "main":
            continue
        ca, cb = c["at"], c["at"] + timemap.clip_duration(c)
        if ca < b and cb > a:
            clips.append({"clip": c["id"], "media": c["media"], "scene": c.get("scene"), "at": round(ca, 2),
                          "end": round(cb, 2)})
    said = [x["text"] for x in cues if x["start"] < b and x["end"] > a]
    seen = [{"clip": s["clip"], "summary": s["summary"], "shot_type": s["shot_type"]}
            for s in shots if s["track"] == "main" and s["at"] < b and s["end"] > a]
    cards = [{"at": o["at"], **(o.get("params") or {})} for o in tl.get("overlays") or [] if a - 1 <= o["at"] < b]
    return {**m, "time": f"{digest.fmt_time(a)}–{digest.fmt_time(b)}", "scene": scene,
            "scene_title": titles.get(scene, ""), "clips": clips, "shots": seen, "said": said,
            "speech": bool(said), "cards": cards}


def map_all(ws: Workspace, record: dict) -> dict:
    tl = digest.timeline(ws)
    dur = tl["settings"]["duration"]
    found = moments(record.get("retention") or [], dur)
    cues_doc = digest._load(ws.captions_dir / "cues.json") or {}
    cues = cues_doc.get("cues") or []
    shots = digest.clip_shots(ws, tl)
    titles = {s["id"]: s.get("title", "") for s in tl.get("scenes", [])}
    warnings = []
    yt_dur = record.get("duration")
    if yt_dur and abs(yt_dur - dur) > 1.5:
        warnings.append(f"the video on YouTube is {yt_dur:.0f} s but the timeline is {dur:.0f} s — the cut changed "
                        "after upload, or this is another video; the times below may not match the edit")
    side = digest._load(ws.render_dir / "final.json") or {}
    if side.get("timeline_revision") not in (None, tl.get("revision")):
        warnings.append("the timeline changed after the final render — mapping uses the current timeline")
    if cues_doc and cues_doc.get("timeline_revision") != tl.get("revision"):
        cues = []
        warnings.append("the captions are older than the timeline — 'said' left empty")
    out = {"version": 1, "video_id": record.get("video_id"), "from": record.get("fetched_at"),
           "timeline_revision": tl.get("revision"), "duration": dur, "hook": found["hook"],
           "end_kept": found.get("end_kept"), "typical_step": found.get("typical_step"),
           "drops": [map_moment(ws, tl, m, cues, shots, titles) for m in found["drops"]],
           "rises": [map_moment(ws, tl, m, cues, shots, titles) for m in found["rises"]],
           "warnings": warnings}
    s0 = next((s for s in tl.get("scenes", []) if s["id"] == "S00"), None)
    if s0 and record.get("retention"):
        spans = timemap.scene_spans(tl)
        if "S00" in spans:
            end = spans["S00"][1]
            out["teaser"] = {"end": round(end, 2), "kept": round(retention_at(record["retention"], end / dur), 4)}
    return out


# ------------------------------------------------------------------ search terms, summaries, comparison

def _norm(s: str) -> str:
    return "".join(s.lower().split())


def search_match(terms: list[dict], title: str, tags: list[str], description: str) -> list[dict]:
    t, d, g = _norm(title), _norm(description), [_norm(x) for x in tags]
    out = []
    for x in terms:
        n = _norm(x["term"])
        where = [w for w, ok in (("title", n in t), ("tags", any(n in y or y in n for y in g if y)),
                                 ("description", n in d)) if ok]
        out.append({**x, "in": where})
    return out


def summary(record: dict, mapped: dict | None = None) -> dict:
    ov = record.get("overview") or {}
    imp = record.get("impressions") or {}
    hook = (mapped or {}).get("hook") or (moments(record.get("retention") or [], record.get("duration") or 0)["hook"]
                                          if record.get("duration") else None)
    top = (record.get("traffic") or [{}])[0]
    return {"video_id": record.get("video_id"), "title": record.get("title"), "published_at": record.get("published_at"),
            "fetched_at": record.get("fetched_at"), "days": record.get("days_since_publish"),
            "duration": record.get("duration"), "views": ov.get("views"),
            "average_view_percentage": ov.get("averageViewPercentage"),
            "average_view_duration": ov.get("averageViewDuration"),
            "kept_at_30s": (hook or {}).get("kept"), "impressions": imp.get("impressions"), "ctr": imp.get("ctr"),
            "subscribers": (ov.get("subscribersGained") or 0) - (ov.get("subscribersLost") or 0) if ov else None,
            "top_source": top.get("name"),
            "search_terms": [x["term"] for x in (record.get("search_terms") or [])[:5]]}


def _pct(x, digits=0):
    return "—" if x is None else f"{x * 100:.{digits}f}%"


def compare_table(rows: list[dict], current: str | None = None) -> str:
    if not rows:
        return ""
    head = "| video | days | length | views | avg % viewed | kept at 0:30 | CTR | subs | top source |\n|---|---|---|---|---|---|---|---|---|\n"
    lines = []
    for r in sorted(rows, key=lambda r: r.get("published_at") or ""):
        mark = " ◀ this one" if r["video_id"] == current else ""
        avp = r.get("average_view_percentage")
        lines.append(f"| {r.get('title') or r['video_id']}{mark} | {r.get('days', '—')} | "
                     f"{digest.fmt_time(r['duration']) if r.get('duration') else '—'} | {r.get('views', '—')} | "
                     f"{'—' if avp is None else f'{avp:.0f}%'} | {_pct(r.get('kept_at_30s'))} | "
                     f"{_pct(r.get('ctr'), 1)} | {r.get('subscribers', '—')} | {r.get('top_source') or '—'} |")
    return head + "\n".join(lines) + "\n"


def _moment_md(m: dict) -> str:
    sign = "lost" if m["kind"] == "drop" else "gained"
    head = (f"- **{m['time']}** {m.get('scene') or '?'} {m.get('scene_title', '')} — {sign} "
            f"{abs(m['change']) * 100:.0f} points ({m['from'] * 100:.0f}% → {m['to'] * 100:.0f}%")
    if m["kind"] == "drop":
        head += f", {m['share_of_watching'] * 100:.0f}% of those still watching"
    head += ")"
    if m.get("relative") is not None:
        head += f"; vs similar videos {m['relative']:.2f}"
    parts = [head]
    if m["clips"]:
        parts.append("  clips: " + ", ".join(f"{c['clip']} ({c['media']})" for c in m["clips"]))
    for s in m["shots"][:3]:
        parts.append(f"  shot {s['clip']}: {s['summary']}" + (f" [{s['shot_type']}]" if s["shot_type"] else ""))
    parts.append("  said: " + (" / ".join(m["said"][:4]) if m["said"] else "(no speech)"))
    for c in m["cards"]:
        parts.append(f"  card at {digest.fmt_time(c['at'])}: {c.get('title', '')} {c.get('subtitle', '')}".rstrip())
    return "\n".join(parts)


def brief(record: dict, mapped: dict | None, terms: list[dict], others: list[dict], insights: str) -> str:
    """The facts for the agent to write report.md from (numbers only; the reading is the agent's)."""
    ov = record.get("overview") or {}
    L = [f"# Analytics brief: {record.get('title')} ({record.get('video_id')})", ""]
    L.append(f"Period {record['period']['start']} → {record['period']['end']} "
             f"({record.get('days_since_publish', '?')} days after publishing); fetched {record.get('fetched_at')}. "
             "YouTube's analytics lag about two days.")
    if record.get("unavailable"):
        L.append("Not available: " + "; ".join(f"{k} ({v[:80]})" for k, v in record["unavailable"].items()))
    L += ["", "## Overview"]
    if ov:
        avd = ov.get("averageViewDuration")
        L.append(f"views {ov.get('views')}, watch time {ov.get('estimatedMinutesWatched')} min, average view "
                 f"{digest.fmt_time(avd) if avd is not None else '—'} ({ov.get('averageViewPercentage') or 0:.0f}% of "
                 f"{digest.fmt_time(record.get('duration') or 0)}), subscribers +{ov.get('subscribersGained')} "
                 f"−{ov.get('subscribersLost')}, likes {ov.get('likes')}, comments {ov.get('comments')}, shares {ov.get('shares')}")
    imp = record.get("impressions")
    if imp:
        L.append(f"impressions {imp.get('impressions')}, click-through {_pct(imp.get('ctr'), 1)} ({imp.get('from')})")
    else:
        L.append("impressions / click-through: not fetched — ask the user for Studio's numbers "
                 "(Analytics → Reach), then `analytics.py studio --impressions N --ctr P`")
    if mapped:
        L += ["", "## Retention mapped to the edit"]
        L += mapped["warnings"]
        h = mapped.get("hook")
        if h:
            L.append(f"kept at {h['seconds']:.0f} s: {_pct(h['kept'])}")
        if mapped.get("teaser"):
            L.append(f"kept at the end of the teaser S00 ({digest.fmt_time(mapped['teaser']['end'])}): "
                     f"{_pct(mapped['teaser']['kept'])}")
        if mapped.get("end_kept") is not None:
            L.append(f"still watching at the end: {_pct(mapped['end_kept'])}")
        L.append("\n### Drops (faster than the film's usual decline)")
        L += [_moment_md(m) for m in mapped["drops"]] or ["none stood out"]
        L.append("\n### Rises (rewatched, or skipped to)")
        L += [_moment_md(m) for m in mapped["rises"]] or ["none"]
    for key, label, fmt in (("traffic", "Traffic sources", lambda r: f"{r['name']} {_pct(r['share'])} ({r['views']} views)"),
                            ("geography", "Countries", lambda r: f"{r['country']} {_pct(r['share'])}"),
                            ("devices", "Devices", lambda r: f"{r['device']} {_pct(r['share'])}"),
                            ("demographics", "Age / gender (signed-in viewers)",
                             lambda r: f"{r['age']} {r['gender']} {_pct(r['share'])}"),
                            ("subscribed", "Subscribed or not",
                             lambda r: f"{r['status']}: {r['views']} views, average {r.get('average_view_percentage') or 0:.0f}% viewed")):
        if record.get(key):
            L += ["", f"## {label}", ", ".join(fmt(r) for r in record[key][:10])]
    if terms:
        L += ["", "## YouTube search terms (and where they appear in the title, tags, description)"]
        L += [f"- {t['term']} — {t['views']} views — {', '.join(t['in']) or 'NOT in title/tags/description'}" for t in terms]
    if others:
        L += ["", "## Other videos of this channel", compare_table(others, record.get("video_id"))]
    if insights.strip():
        L += ["", "## The channel's earlier lessons (insights.md)", insights.strip()]
    return "\n".join(L) + "\n"
