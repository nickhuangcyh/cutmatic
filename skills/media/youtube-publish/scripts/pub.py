"""What to send to YouTube and sending it (logic only; the API is passed in, so it can be faked).

Inputs come from the other skills' files: the approved metadata (youtube-metadata), the chosen
thumbnail (video-thumbnail), the captions and their translations (video-captions,
video-localize), the final render (video-render + video-qc). A plan lists each call with its
quota cost; only what changed since the last send is in it (publish.json remembers)."""

from __future__ import annotations

import hashlib
import json
import time
from datetime import UTC, datetime
from pathlib import Path

from editkit import avoid, publish
from editkit.jsonio import read_json
from editkit.paths import Workspace

COST = {"upload": 1600, "update": 50 + 1, "thumbnail": 50, "caption_new": 400, "caption_update": 450,
        "captions_list": 50, "playlist": 50 + 1 + 1}
PRIVACY = ("private", "unlisted", "public")


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def sha_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def video_id(text: str) -> str | None:
    return publish.video_id(text)


def load_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def record_path(ws: Workspace) -> Path:
    return ws.publish_dir / "publish.json"


def load_record(ws: Workspace) -> dict:
    p = record_path(ws)
    return read_json(p, "publish") if p.exists() else {"version": 1, "sent": {}, "history": []}


# ------------------------------------------------------------------ inputs

def gather(ws: Workspace) -> tuple[dict, list[str], list[str]]:
    """Everything that can go to YouTube, with errors (blocking) and warnings."""
    errors, warnings = [], []
    out: dict = {}
    m = load_json(ws.metadata)
    tl = load_json(ws.timeline)
    if not m or not m.get("compiled"):
        errors.append("no checked metadata — youtube-metadata: write it, `check`, and get the user's OK")
    else:
        c = m["compiled"]
        if (m.get("approved") or {}).get("hash") != c.get("hash"):
            errors.append("the metadata is not approved in its current form — show metadata.md, then "
                          "youtube-metadata `approve`")
        if tl and c.get("key") != publish.metadata_key(ws, tl):
            errors.append("the metadata is stale (the cut or the music changed) — youtube-metadata `check` + approve")
        out["metadata"] = c
        out["metadata_hash"] = c.get("hash")
        errors += avoid.describe(avoid.find(metadata_texts(c), avoid.load(ws.root)))
        out["playlist"] = m.get("playlist") or ""
        if m.get("paid_promotion"):
            warnings.append("paid promotion: tick 'Includes paid promotion' in YouTube Studio — the API has no field")

    th = load_json(ws.publish_dir / "thumbnails" / "thumbnails.json")
    if th and th.get("chosen"):
        first = th["chosen"][0]
        r = next((r for r in th.get("rendered", []) if r["id"] == first and not r.get("lang")), None)
        f = ws.root / r["file"] if r else None
        if f and f.exists():
            out["thumbnail"] = {"id": first, "file": f, "sha": sha_file(f), "ai": bool(r.get("ai"))}
            if len(th["chosen"]) > 1:
                warnings.append(f"thumbnails {', '.join(th['chosen'][1:])}: add them in Studio → Test & Compare "
                                "(the API sets one)")
        else:
            errors.append(f"the chosen thumbnail {first} has no file — video-thumbnail render")
    else:
        warnings.append("no thumbnail chosen (video-thumbnail `choose`) — YouTube will pick a frame")

    caps = []
    srt = ws.captions_dir / "captions.srt"
    if srt.exists():
        lang = (out.get("metadata") or {}).get("audio_language") or (out.get("metadata") or {}).get("language") or "zh-TW"
        if tl and not (tl.get("lock") or {}).get("captions"):
            warnings.append("the captions are not locked (gate 3) — sending them anyway")
        caps.append({"lang": lang, "file": srt, "sha": sha_file(srt)})
    lz = load_json(ws.localize_dir / "localize.json")
    for lang, e in ((lz or {}).get("languages") or {}).items():
        f = ws.root / e["srt"] if e.get("srt") else None
        if e.get("applied_at") and not e.get("errors") and f and f.exists():
            caps.append({"lang": lang, "file": f, "sha": sha_file(f)})
        elif e.get("prepared_at"):
            warnings.append(f"{lang} captions are not finished (video-localize apply) — left out")
    out["captions"] = caps

    fin = ws.render_dir / "final.json"
    side = load_json(fin)
    if side and (ws.root / side.get("file", ".edit/render/final.mp4")).exists():
        out["video"] = ws.root / side.get("file", ".edit/render/final.mp4")
        qc = load_json(ws.qc_dir / "final.json")
        if tl and side.get("timeline_revision") != tl.get("revision"):
            out["video_problem"] = "the final render is older than the timeline — render the final again"
        elif not qc or not qc.get("passed"):
            out["video_problem"] = "the final render has no passing video-qc report"
    return out, errors, warnings


def metadata_texts(c: dict) -> dict[str, str]:
    """Every piece of text the long video's metadata puts on YouTube, by where it goes."""
    out = {"title": c.get("title", ""), "description": c.get("description", ""), "tags": " ".join(c.get("tags") or [])}
    for lang, v in (c.get("localizations") or {}).items():
        out[f"{lang} title"] = v.get("title", "")
        out[f"{lang} description"] = v.get("description", "")
    return out


# ------------------------------------------------------------------ playlists

RETRY_WAITS = (2, 4, 8, 16)


def _wait(seconds: float) -> None:
    time.sleep(seconds)


def playlist_missing(e: Exception) -> bool:
    """A 404 playlistNotFound: a playlist made seconds ago often isn't visible to playlistItems yet."""
    text = f"{e} {getattr(e, 'error_details', '')}"
    return "playlistNotFound" in text or "playlist identified" in text


def remembered_playlist(rec: dict, title: str) -> str | None:
    """The id of a playlist this skill made or found before (publish.json), so it is never searched for
    by title again: a playlist made moments ago may not be listed yet, and searching would make a twin."""
    pid = (rec.get("playlists") or {}).get(title)
    old = (rec.get("sent") or {}).get("playlist") or {}
    return pid or (old.get("id") if old.get("title") == title else None)


def playlist_add(api, rec: dict, title: str, vid: str, say=print) -> str:
    """Put video `vid` in the playlist called `title` (made, private, if it doesn't exist). Remembers the
    playlist's id in `rec["playlists"]`; retries a fresh playlist's 404 with backoff 2/4/8/16 s."""
    pids = rec.setdefault("playlists", {})
    pid = remembered_playlist(rec, title)
    known = bool(pid)
    if not pid:
        pid = api.find_playlist(title)
    if not pid:
        pid = api.create_playlist(title, "private")
        say(f"  made playlist '{title}' (private)")
    pids[title] = pid
    for wait in (0, *RETRY_WAITS):
        if wait:
            say(f"  playlist not visible yet (new playlists take a moment) — trying again in {wait} s")
            _wait(wait)
        try:
            if not api.in_playlist(pid, vid):
                api.add_to_playlist(pid, vid)
            return pid
        except Exception as e:  # noqa: BLE001 — only playlistNotFound is retried
            if not playlist_missing(e):
                raise
            last = e
    if known:   # a remembered playlist that stays missing was deleted: forget it so the next send finds or makes one
        pids.pop(title, None)
        if ((rec.get("sent") or {}).get("playlist") or {}).get("id") == pid:
            rec["sent"].pop("playlist")
    raise RuntimeError(f"playlist '{title}' ({pid}) still not found after {sum(RETRY_WAITS)} s: {last}")


# ------------------------------------------------------------------ the request bodies

def video_body(c: dict, privacy: str | None, publish_at: str | None, current: dict | None) -> dict:
    snippet = {"title": c["title"], "description": c["description"], "tags": c.get("tags") or [],
               "categoryId": c["category_id"], "defaultLanguage": c["language"],
               "defaultAudioLanguage": c.get("audio_language") or c["language"]}
    status = dict((current or {}).get("status") or {})
    for k in ("uploadStatus", "failureReason", "rejectionReason", "madeForKids"):
        status.pop(k, None)
    if privacy:
        status["privacyStatus"] = privacy
    status.setdefault("privacyStatus", "private")
    status["selfDeclaredMadeForKids"] = bool(c.get("made_for_kids"))
    status["containsSyntheticMedia"] = bool(c.get("contains_synthetic_media"))
    if publish_at:
        status["privacyStatus"] = "private"
        status["publishAt"] = publish_at
    elif privacy and privacy != "private":
        status.pop("publishAt", None)
    body = {"snippet": snippet, "status": status}
    if c.get("localizations"):
        body["localizations"] = {k: {"title": v["title"], "description": v["description"]}
                                 for k, v in c["localizations"].items()}
    if c.get("recording_date"):
        body["recordingDetails"] = {"recordingDate": f"{c['recording_date']}T00:00:00Z"}
    return body


# ------------------------------------------------------------------ plan

def make_plan(inputs: dict, rec: dict, *, mode: str, vid: str | None, privacy: str | None,
              publish_at: str | None, force: bool = False) -> dict:
    steps, errors, warnings = [], [], []
    same_video = vid is not None and rec.get("video_id") == vid
    sent = rec.get("sent", {}) if same_video and not force else {}
    if mode == "upload":
        if not inputs.get("video"):
            errors.append("no final render to upload (video-render --final)")
        elif inputs.get("video_problem"):
            errors.append(inputs["video_problem"])
        if rec.get("video_id"):
            errors.append(f"this edit was already sent to video {rec['video_id']} — use attach {rec['video_id']} "
                          "to update it (uploading again makes a second video)")
        warnings.append("an API project that Google has not audited uploads videos LOCKED TO PRIVATE — the user "
                        "cannot make them public. Unless their project is audited, upload in YouTube Studio and use attach")
    elif not vid:
        errors.append("attach needs the video id or URL (upload the video in YouTube Studio first, as private)")
    if privacy and privacy not in PRIVACY:
        errors.append(f"privacy must be one of {', '.join(PRIVACY)}")
    if publish_at:
        try:
            when = datetime.fromisoformat(publish_at.replace("Z", "+00:00"))
            if when.tzinfo is None:
                errors.append("publish_at needs a time zone, e.g. 2026-12-20T20:00:00+08:00")
            elif when <= datetime.now(UTC):
                errors.append("publish_at is in the past")
            publish_at = when.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            errors.append(f"publish_at '{publish_at}' is not an ISO date-time")
    c = inputs.get("metadata")
    if c:
        changed = (sent.get("metadata_hash") != inputs["metadata_hash"] or (privacy and sent.get("privacy") != privacy)
                   or (publish_at and sent.get("publish_at") != publish_at))
        if mode == "upload":
            steps.append({"do": "upload", "what": f"{inputs.get('video', Path('?')).name} with title, description, "
                          f"tags, settings, {len(c.get('localizations') or {})} other language(s) — "
                          f"{privacy or 'private'}" + (f", goes public {publish_at}" if publish_at else ""),
                          "cost": COST["upload"]})
        elif changed:
            steps.append({"do": "update", "what": "title, description, tags, category, languages, settings"
                          + (f", privacy → {privacy}" if privacy else "") + (f", goes public {publish_at}" if publish_at else "")
                          + (f", {', '.join(c['localizations'])} title/description" if c.get("localizations") else ""),
                          "cost": COST["update"]})
    t = inputs.get("thumbnail")
    if t and (mode == "upload" or sent.get("thumbnail", {}).get("sha") != t["sha"]):
        steps.append({"do": "thumbnail", "what": f"{t['id']} ({t['file'].name})" + (" — AI-touched frame" if t["ai"] else ""),
                      "cost": COST["thumbnail"]})
    caps = [x for x in inputs.get("captions", []) if mode == "upload" or (sent.get("captions") or {}).get(x["lang"], {}).get("sha") != x["sha"]]
    if caps:
        known = (sent.get("captions") or {})
        steps.append({"do": "captions", "what": ", ".join(f"{x['lang']} ({'replace' if x['lang'] in known else 'new'})" for x in caps),
                      "langs": [x["lang"] for x in caps],
                      "cost": COST["captions_list"] + sum(COST["caption_update"] if x["lang"] in known else COST["caption_new"]
                                                          for x in caps)})
    pl = inputs.get("playlist")
    if pl and (mode == "upload" or (sent.get("playlist") or {}).get("title") != pl):
        how = "known playlist" if remembered_playlist(rec, pl) else "created, private, if it doesn't exist"
        steps.append({"do": "playlist", "what": f"add to playlist '{pl}' ({how})",
                      "cost": COST["playlist"]})
    total = sum(s["cost"] for s in steps)
    if total > 10_000:
        errors.append(f"{total} quota units — more than a day's 10,000; send captions on another day")
    plan = {"mode": mode, "video_id": vid, "privacy": privacy, "publish_at": publish_at, "steps": steps,
            "cost": total, "errors": errors, "warnings": warnings,
            "inputs": {"metadata_hash": inputs.get("metadata_hash"), "thumbnail": (t or {}).get("sha"),
                       "captions": {x["lang"]: x["sha"] for x in inputs.get("captions", [])}}}
    plan["id"] = publish.sha({k: plan[k] for k in ("mode", "video_id", "privacy", "publish_at", "steps", "inputs")})[:10]
    return plan


# ------------------------------------------------------------------ send

def send(api, ws: Workspace, inputs: dict, plan: dict, rec: dict, say=print) -> tuple[dict, bool]:
    """Run the plan's steps in order; stops at the first failure. Returns (record, all ok)."""
    hist = rec.setdefault("history", [])
    if rec.get("video_id") != plan["video_id"] and plan["mode"] == "attach":
        rec["sent"] = {}
    sent = rec.setdefault("sent", {})
    vid = plan["video_id"]
    c = inputs.get("metadata") or {}

    def log(step, ok, detail):
        hist.append({"at": now(), "video_id": vid, "step": step, "ok": ok, "detail": detail})

    for st in plan["steps"]:
        try:
            if st["do"] == "upload":
                body = video_body(c, plan["privacy"], plan["publish_at"], None)
                say(f"uploading {inputs['video'].name} …")
                resp = api.insert_video(inputs["video"], body, progress=lambda p: say(f"  {p:.0%}"))
                vid = resp["id"]
                rec["video_id"] = vid
                rec["url"] = f"https://youtu.be/{vid}"
                rec["mode"] = "upload"
                sent.update({"metadata_hash": inputs["metadata_hash"], "privacy": body["status"]["privacyStatus"],
                             "publish_at": plan["publish_at"]})
                log("upload", True, f"video {vid}, {body['status']['privacyStatus']}")
            elif st["do"] == "update":
                cur = api.get_video(vid)
                if cur is None:
                    raise RuntimeError(f"video {vid} not found on this channel")
                body = {"id": vid, **video_body(c, plan["privacy"], plan["publish_at"], cur)}
                api.update_video(body)
                rec.update({"video_id": vid, "url": f"https://youtu.be/{vid}", "mode": rec.get("mode") or "attach"})
                sent.update({"metadata_hash": inputs["metadata_hash"], "privacy": body["status"]["privacyStatus"],
                             "publish_at": plan["publish_at"]})
                log("update", True, f"metadata, {body['status']['privacyStatus']}")
            elif st["do"] == "thumbnail":
                api.set_thumbnail(vid, inputs["thumbnail"]["file"])
                sent["thumbnail"] = {"id": inputs["thumbnail"]["id"], "sha": inputs["thumbnail"]["sha"]}
                log("thumbnail", True, inputs["thumbnail"]["id"])
            elif st["do"] == "captions":
                tracks = api.list_captions(vid)
                want = {x["lang"]: x for x in inputs["captions"] if x["lang"] in st["langs"]}
                for lang, x in want.items():
                    have = next((t for t in tracks if t["language"] == lang and t["kind"] != "asr"), None)
                    if have:
                        api.update_caption(have["id"], x["file"])
                    else:
                        have = api.insert_caption(vid, lang, "", x["file"])
                    sent.setdefault("captions", {})[lang] = {"sha": x["sha"], "id": have["id"]}
                    log("captions", True, lang)
            elif st["do"] == "playlist":
                title = inputs["playlist"]
                pid = playlist_add(api, rec, title, vid, say)
                sent["playlist"] = {"title": title, "id": pid}
                log("playlist", True, title)
            say(f"  ok  {st['do']}: {st['what']}")
        except Exception as e:  # noqa: BLE001 — report any API failure, keep what was sent
            log(st["do"], False, str(e)[:500])
            say(f"  FAILED {st['do']}: {e}")
            rec["video_id"] = vid
            return rec, False
    rec["video_id"] = vid
    if vid:
        rec["url"] = f"https://youtu.be/{vid}"
    return rec, True
