"""Shorts: write each Short's title, description, tags, languages, schedule and playlist onto the
Shorts the user uploaded in the YouTube app or Studio (logic only; the API is passed in, so it can
be faked).

The Shorts come from video-shorts' `.edit/shorts/shorts.json`: `defaults` (category, language,
playlist), `full_video`, and per Short `id`, `meta` {title, description, tags, localizations},
`youtube_id` (set by `attach`), `publish_at`, `cover`, `pinned_comment`. What was sent is written
back into each Short's `sent`, so a later plan holds only what changed."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pub as P
from editkit import avoid, publish
from editkit.jsonio import read_json, write_json
from editkit.paths import Workspace

COST = {"update": 1 + 50, "playlist": 1 + 50 + 1}
# videos.update with part=status resets every status field it is not given: these are sent back as they are.
STATUS_KEEP = ("privacyStatus", "publishAt", "embeddable", "license", "publicStatsViewable",
               "selfDeclaredMadeForKids", "containsSyntheticMedia")
SNIPPET_KEEP = ("title", "description", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage")
TITLE_MAX, DESCRIPTION_MAX_BYTES, TAGS_MAX = 100, 5000, 500


def path(ws: Workspace) -> Path:
    return ws.edit / "shorts" / "shorts.json"


def load(ws: Workspace) -> dict | None:
    p = path(ws)
    return read_json(p, "shorts") if p.exists() else None


def save(ws: Workspace, data: dict) -> None:
    write_json(path(ws), data, "shorts")


def attach(ws: Workspace, sid: str, text: str) -> str:
    """Store the YouTube id of Short `sid` (from youtube.com/shorts/ID, youtu.be/ID, watch?v=ID or a bare id)."""
    data = load(ws)
    if not data:
        raise ValueError("no .edit/shorts/shorts.json — video-shorts makes it")
    vid = publish.video_id(text or "")
    if not vid:
        raise ValueError(f"'{text}' is not a YouTube video id or link")
    s = next((x for x in data["shorts"] if x["id"] == sid), None)
    if s is None:
        raise ValueError(f"no Short {sid} in shorts.json ({', '.join(x['id'] for x in data['shorts'])})")
    rec = P.load_record(ws)
    if vid == rec.get("video_id") or vid == (data.get("full_video") or {}).get("youtube_id"):
        raise ValueError(f"{vid} is the full video, not a Short")
    other = next((x["id"] for x in data["shorts"] if x.get("youtube_id") == vid and x["id"] != sid), None)
    if other:
        raise ValueError(f"{vid} is already attached to {other}")
    s["youtube_id"] = vid
    save(ws, data)
    return vid


def match_uploads(ws: Workspace, shorts: list[dict], uploads: list[dict]) -> dict[str, list[dict]]:
    """The uploads that are each unattached Short: exactly as many bytes as the rendered file. Not the
    name or the length: every episode has an S1.mp4 of about 30 s, and YouTube often gives no exact length."""
    taken = {s.get("youtube_id") for s in shorts}
    out = {}
    for s in shorts:
        f = path(ws).parent / (s.get("file") or f"{s['id']}.mp4")
        if not s.get("youtube_id") and f.is_file():
            size = f.stat().st_size
            out[s["id"]] = [u for u in uploads if u["id"] not in taken and size and u["bytes"] == size]
    return out


def differences(s: dict, v: dict) -> list[str]:
    """What YouTube shows for a Short that is not what shorts.json says."""
    m, sn, st = s.get("meta") or {}, v.get("snippet") or {}, v.get("status") or {}
    out = []
    if m.get("title") and sn.get("title") != m["title"]:
        out.append(f"title is 「{sn.get('title', '')}」, not 「{m['title']}」")
    if m.get("description") and (sn.get("description") or "").strip() != m["description"].strip():
        out.append("description differs")
    gone = sorted(set(m.get("localizations") or {}) - set(v.get("localizations") or {}))
    if gone:
        out.append(f"no {', '.join(gone)} title/description")
    want = s.get("publish_at")
    if want and st.get("privacyStatus") != "public" and (
            not st.get("publishAt") or parse_time(st["publishAt"]) != parse_time(want)):
        out.append(f"publish time is {st.get('publishAt') or 'not set'}, not {want}")
    return out


# ------------------------------------------------------------------ checks

def text_problems(where: str, title: str, description: str) -> list[str]:
    out = []
    if not title.strip():
        out.append(f"{where}: the title is empty")
    if len(title) > TITLE_MAX:
        out.append(f"{where}: the title is {len(title)} characters — YouTube allows {TITLE_MAX}")
    if len(description.encode("utf-8")) > DESCRIPTION_MAX_BYTES:
        out.append(f"{where}: the description is {len(description.encode('utf-8'))} bytes — YouTube allows "
                   f"{DESCRIPTION_MAX_BYTES}")
    if any(ch in title + description for ch in "<>"):
        out.append(f"{where}: YouTube rejects < and > in titles and descriptions")
    return out


def tags_length(tags: list[str]) -> int:
    """YouTube counts a tag with a space as if quoted, plus a comma between tags."""
    return sum(len(t) + (2 if " " in t else 0) for t in tags) + max(len(tags) - 1, 0)


def parse_time(text: str) -> datetime:
    when = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if when.tzinfo is None:
        raise ValueError("needs a time zone, e.g. 2026-12-24T20:00:00+08:00")
    return when


def utc(when: datetime) -> str:
    return when.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


# ------------------------------------------------------------------ plan

def make_plan(ws: Workspace, ids: list[str] | None = None, privacy: str | None = None, force: bool = False) -> dict:
    errors, warnings, items = [], [], []
    plan = {"kind": "shorts", "ids": ids or [], "privacy": privacy, "items": items, "errors": errors,
            "warnings": warnings, "cost": 0}
    try:
        data = load(ws)
    except Exception as e:  # noqa: BLE001 — a broken file is reported, not raised
        errors.append(f"shorts.json does not match its schema: {e}")
        data = None
    if not data:
        if not errors:
            errors.append("no .edit/shorts/shorts.json — video-shorts makes the Shorts and their titles")
        plan["id"] = "none"
        return plan
    if privacy and privacy not in P.PRIVACY:
        errors.append(f"privacy must be one of {', '.join(P.PRIVACY)}")
    d = data.get("defaults") or {}
    m = (P.load_json(ws.metadata) or {}).get("compiled") or {}
    rec = P.load_record(ws)
    category = str(d.get("category") or m.get("category_id") or "")
    lang = d.get("language") or m.get("language")
    playlist = d.get("playlist") or ""
    if d.get("privacy") and d["privacy"] != "private" and not privacy:
        warnings.append(f"shorts.json defaults.privacy is {d['privacy']}, but privacy only changes with --privacy "
                        "(after the user chose it) — each Short keeps its privacy on YouTube")
    by_id = {s["id"]: s for s in data["shorts"]}
    errors += [f"no Short {i} in shorts.json" for i in ids or [] if i not in by_id]
    chosen = [by_id[i] for i in ids if i in by_id] if ids else data["shorts"]
    terms = avoid.load(ws.root)
    long_vid = rec.get("video_id") or (data.get("full_video") or {}).get("youtube_id")
    seen: dict[str, str] = {}
    now = datetime.now(UTC)

    for s in chosen:
        sid, vid = s["id"], s.get("youtube_id")
        if not vid:
            (errors if ids else warnings).append(
                f"{sid}: not on YouTube yet — the user uploads it (private) in the app or Studio, then "
                f"`publish.py shorts attach {sid} <link>`" + ("" if ids else "; left out"))
            continue
        if publish.video_id(vid) != vid:
            errors.append(f"{sid}: '{vid}' is not a YouTube video id")
            continue
        if vid == long_vid:
            errors.append(f"{sid}: {vid} is the full video, not a Short")
        if vid in seen:
            errors.append(f"{sid}: {vid} is also {seen[vid]}")
        seen[vid] = sid
        meta = s.get("meta") or {}
        if not meta.get("title"):
            errors.append(f"{sid}: no title (meta.title) — video-shorts writes it")
            continue
        snippet = {"title": meta["title"]}
        if meta.get("description") is not None:
            snippet["description"] = meta["description"]
        if meta.get("tags") is not None:
            snippet["tags"] = list(meta["tags"])
        if category:
            snippet["categoryId"] = category
        if lang:
            snippet["defaultLanguage"] = snippet["defaultAudioLanguage"] = lang
        locs = {k: {"title": v["title"], "description": v.get("description", "")}
                for k, v in (meta.get("localizations") or {}).items()}
        if locs and not lang:
            errors.append(f"{sid}: other-language titles need the main language (shorts.json defaults.language)")
        errors += text_problems(f"{sid} {lang or 'main'}", snippet["title"], snippet.get("description", ""))
        for k, v in locs.items():
            errors += text_problems(f"{sid} {k}", v["title"], v["description"])
        if tags_length(snippet.get("tags") or []) > TAGS_MAX:
            errors.append(f"{sid}: the tags add up to {tags_length(snippet['tags'])} characters — YouTube allows {TAGS_MAX}")
        texts = {f"{sid} title": snippet["title"], f"{sid} description": snippet.get("description", ""),
                 f"{sid} tags": " ".join(snippet.get("tags") or [])}
        for k, v in locs.items():
            texts[f"{sid} {k} title"], texts[f"{sid} {k} description"] = v["title"], v["description"]
        errors += avoid.describe(avoid.find(texts, terms))

        old = s.get("sent") or {}
        sent = old if not force and old.get("video_id") == vid else {}
        schedule, shown = None, ""
        if s.get("publish_at"):
            try:
                when = parse_time(s["publish_at"])
                at = utc(when)
                if when <= now and at == old.get("publish_at"):
                    pass      # sent earlier and the time has come: it is public now, nothing to schedule
                elif when <= now:
                    errors.append(f"{sid}: publish_at {s['publish_at']} is in the past — choose a later time")
                elif privacy and privacy != "private":
                    errors.append(f"{sid}: has publish_at, so it stays private until then — leave out --privacy {privacy} "
                                  "or remove its publish_at")
                else:
                    schedule = {"privacy": "private", "publish_at": at}
                    shown = f"private, goes public {s['publish_at']} ({at})"
            except ValueError as e:
                errors.append(f"{sid}: publish_at '{s['publish_at']}' {e}")
        elif privacy:
            schedule = {"privacy": privacy, "publish_at": None}
            shown = f"privacy → {privacy}" + (", any schedule removed" if privacy == "private" else "")
        digest = publish.sha({"snippet": snippet, "localizations": locs})
        steps = []
        sched_changed = schedule is not None and (sent.get("privacy"), sent.get("publish_at")) != (
            schedule["privacy"], schedule["publish_at"])
        if sent.get("meta") != digest or sched_changed:
            what = (f"「{snippet['title']}」, " + ("description, " if "description" in snippet else "")
                    + (f"{len(snippet['tags'])} tags, " if "tags" in snippet else "")
                    + (f"category {category}, " if category else "") + (f"{lang}" if lang else "language kept")
                    + (f" + {', '.join(locs)}" if locs else "") + " — "
                    + (shown or "privacy and schedule kept as they are on YouTube"))
            steps.append({"do": "update", "what": what, "cost": COST["update"]})
        if playlist and (sent.get("playlist") or {}).get("title") != playlist:
            how = "known playlist" if P.remembered_playlist(rec, playlist) else "made, private, if it doesn't exist"
            steps.append({"do": "playlist", "what": f"add to playlist '{playlist}' ({how})", "cost": COST["playlist"]})
        items.append({"id": sid, "video_id": vid, "steps": steps, "snippet": snippet, "localizations": locs,
                      "schedule": schedule, "digest": digest, "made_for_kids": bool(m.get("made_for_kids")),
                      "playlist": playlist})

    warnings += schedule_advice(data, chosen, rec)
    plan["cost"] = sum(st["cost"] for it in items for st in it["steps"])
    if plan["cost"] > 10_000:
        errors.append(f"{plan['cost']} quota units — more than a day's 10,000; send some Shorts tomorrow")
    plan["id"] = publish.sha({k: plan[k] for k in ("kind", "ids", "privacy", "items")})[:10]
    return plan


def schedule_advice(data: dict, chosen: list[dict], rec: dict) -> list[str]:
    """Warnings about the release order: a Short before its full video, or two Shorts on the same day."""
    out = []
    times = []
    for s in chosen:
        try:
            if s.get("publish_at"):
                times.append((parse_time(s["publish_at"]), s["id"]))
        except ValueError:
            pass
    times.sort()
    for (a, x), (b, y) in zip(times, times[1:], strict=False):
        if b - a < timedelta(hours=20):
            out.append(f"{x} and {y} go public {(b - a).total_seconds() / 3600:.0f} h apart — one a day gives each "
                       "Short its own day in the feed")
    sent = rec.get("sent") or {}
    full_at = sent.get("publish_at")
    if times and rec.get("video_id"):
        if full_at:
            early = [sid for t, sid in times if t < parse_time(full_at)]
            if early:
                out.append(f"{', '.join(early)} go public before the full video ({full_at}) — the related-video link "
                           "leads nowhere until it is public")
        elif sent.get("privacy") == "private":
            out.append("the full video is private with no publish time — Shorts that point to it should go public "
                       "on or after the day it does")
    return out


def show(plan: dict, say=print) -> None:
    say(f"Plan {plan['id']}: update {len(plan['items'])} Short(s) on YouTube")
    for it in plan["items"]:
        say(f"  {it['id']} {it['video_id']}:" + ("" if it["steps"] else " nothing changed since the last send"))
        for st in it["steps"]:
            say(f"    - {st['do']}: {st['what']}  ({st['cost']} units)")
    say(f"  quota: about {plan['cost']} of 10,000 units a day (+1 per Short to check it is on this channel)")
    for w in plan["warnings"]:
        say(f"warn  {w}")
    for e in plan["errors"]:
        say(f"ERROR {e}")


# ------------------------------------------------------------------ send

def video_body(it: dict, cur: dict) -> dict:
    """The videos.update body: our snippet over the current one, the status fields kept, the schedule applied."""
    snippet = {k: v for k, v in (cur.get("snippet") or {}).items() if k in SNIPPET_KEEP and v is not None}
    snippet.update(it["snippet"])
    status = {k: v for k, v in (cur.get("status") or {}).items() if k in STATUS_KEEP}
    status.setdefault("selfDeclaredMadeForKids", it.get("made_for_kids", False))
    sc = it.get("schedule")
    if sc:
        status["privacyStatus"] = sc["privacy"]
        if sc["publish_at"]:
            status["publishAt"] = sc["publish_at"]
        else:
            status.pop("publishAt", None)
    body = {"id": it["video_id"], "snippet": snippet, "status": status}
    if it.get("localizations"):
        body["localizations"] = it["localizations"]
    return body


def send(api, ws: Workspace, plan: dict, me: dict, say=print) -> bool:
    """Send every Short's steps in order; stops at the first failure. What was sent is kept in each
    Short's `sent` (shorts.json) and the playlist ids in publish.json, also when a step fails."""
    data = load(ws)
    by_id = {s["id"]: s for s in data["shorts"]}
    rec = P.load_record(ws)
    ok = True
    try:
        for it in plan["items"]:
            if not it["steps"]:
                continue
            s, vid = by_id[it["id"]], it["video_id"]
            sent = dict(s.get("sent") or {})
            if sent.get("video_id") != vid:
                sent = {"video_id": vid}
            hist = sent.setdefault("history", [])
            s["sent"] = sent
            try:
                cur = api.get_video(vid)
                if cur is None:
                    raise RuntimeError(f"video {vid} not found (wrong link, deleted, or on another channel)")
                channel = (cur.get("snippet") or {}).get("channelId")
                if channel and channel != me["id"]:
                    raise RuntimeError(f"video {vid} is on another channel, not {me['title']} — nothing changed")
                for st in it["steps"]:
                    if st["do"] == "update":
                        sc = it.get("schedule") or {}
                        if sc.get("publish_at"):
                            if (cur.get("status") or {}).get("privacyStatus") == "public":
                                raise RuntimeError(f"{it['id']} is already public — YouTube schedules only private "
                                                   "videos; nothing changed")
                            if parse_time(sc["publish_at"]) <= datetime.now(UTC):
                                raise RuntimeError(f"{it['id']}: the publish time {sc['publish_at']} has passed — "
                                                   "choose a later one and plan again")
                        body = video_body(it, cur)
                        api.update_video(body)
                        sent["meta"] = it["digest"]
                        if it.get("schedule"):
                            sent["privacy"], sent["publish_at"] = sc["privacy"], sc["publish_at"]
                        detail = body["status"].get("privacyStatus", "?") + (
                            f", public at {body['status']['publishAt']}" if body["status"].get("publishAt") else "")
                    else:
                        pid = P.playlist_add(api, rec, it["playlist"], vid, say)
                        sent["playlist"] = {"title": it["playlist"], "id": pid}
                        detail = it["playlist"]
                    sent["at"] = P.now()
                    hist.append({"at": sent["at"], "step": st["do"], "ok": True, "detail": detail})
                    say(f"  ok  {it['id']} {st['do']}: {st['what']}")
            except Exception as e:  # noqa: BLE001 — report any API failure, keep what was sent
                hist.append({"at": P.now(), "step": "send", "ok": False, "detail": str(e)[:500]})
                say(f"  FAILED {it['id']}: {e}")
                ok = False
                break
    finally:
        save(ws, data)
        if rec.get("playlists"):
            write_json(P.record_path(ws), rec, "publish")
    return ok


# ------------------------------------------------------------------ what only Studio / the app can do

def checklist(ws: Workspace, ids: list[str] | None = None) -> list[str]:
    """What the user still does by hand for each Short (the API has no field for these)."""
    data = load(ws) or {"shorts": []}
    rec = P.load_record(ws)
    full = data.get("full_video") or {}
    fid = full.get("youtube_id") or rec.get("video_id")
    target = full.get("url") or (f"https://youtu.be/{fid}" if fid else "the full video, once it is on YouTube")
    lines = ["Left for the user in YouTube Studio or the app (the API can't do these):"]
    for s in data["shorts"]:
        if not s.get("youtube_id") or (ids and s["id"] not in ids):
            continue
        lines.append(f"  {s['id']}  https://studio.youtube.com/video/{s['youtube_id']}/edit")
        lines.append(f"    [ ] Related video → {target}")
        if (s.get("cover") or {}).get("t") is not None:
            lines.append(f"    [ ] Cover: the frame at {s['cover']['t']:g} s")
        if s.get("pinned_comment"):
            lines.append(f"    [ ] Post and pin this comment: {s['pinned_comment']}")
    return lines if len(lines) > 1 else []
