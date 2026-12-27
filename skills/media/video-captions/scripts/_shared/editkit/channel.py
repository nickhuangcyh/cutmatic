"""The user's YouTube channel: one folder shared by every video, like the music library.

The folder holds `channel.json` (who the channel is for, its voice, brand, the fixed
description footer, default tags and category — asked once, reused for every video) and
`insights.md` (what earlier videos taught, appended by youtube-analytics and read before
writing the next title, thumbnail or outline). `channel.json` → `edit` holds the editing
preferences of the series (music levels, title card, card heights …) that carry to the
next episode. `series` holds what every episode of a series shares: the thumbnail
label ("台北大縱走第{n}段"), the playlist, the release slot (Thursday 19:00), the
languages it is translated into and the episodes already out. A footage folder finds the
channel through `.edit/project.json` → `channel`, and its series and episode number
through `.edit/project.json` → `series` ({"id", "n"}). The folder linked last is
remembered in `~/.config/cutmatic/defaults.json`, so a new footage folder can be linked
without asking where the channel lives again.

OAuth tokens never go in this folder (it is often synced to a cloud drive); see
`youtube_auth`.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from .jsonio import read_json, write_json
from .paths import Workspace

CHANNEL_FILE = "channel.json"
INSIGHTS_FILE = "insights.md"
GLOSSARY_FILE = "glossary.json"
DEFAULTS = "~/.config/cutmatic/defaults.json"   # $CUTMATIC_CONFIG overrides the folder
FOLDER_DEFAULTS = ("channel", "music_library")
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
ZH_NUM = "零一二三四五六七八九十"


class ChannelError(RuntimeError):
    pass


def linked_dir(ws: Workspace) -> Path | None:
    """The channel folder this project is linked to, or None."""
    if not ws.project.exists():
        return None
    d = read_json(ws.project).get("channel")
    return Path(d).expanduser() if d else None


def load(ws: Workspace) -> tuple[Path | None, dict | None]:
    """(channel folder, channel.json) — either may be None when not set up yet."""
    d = linked_dir(ws)
    if d is None:
        return None, None
    f = d / CHANNEL_FILE
    return d, (read_json(f, "channel") if f.exists() else None)


def require(ws: Workspace) -> tuple[Path, dict]:
    d, ch = load(ws)
    if d is None:
        last = defaults().get("channel")
        hint = (f"the channel used last is {last} — confirm with the user, then: metadata.py channel use \"{last}\""
                if last else "ask the user where their channel folder is (or should be), then: "
                "metadata.py channel use <folder>")
        raise ChannelError(f"this project is not linked to a channel folder — {hint}")
    if ch is None:
        raise ChannelError(f"{d / CHANNEL_FILE} does not exist — run: metadata.py channel init \"{d}\"")
    return d, ch


def link(ws: Workspace, folder: Path) -> None:
    """Point `.edit/project.json` at the channel folder (creates project.json if needed)."""
    proj = read_json(ws.project) if ws.project.exists() else {"version": 1, "brief": ""}
    proj["channel"] = str(folder.expanduser().resolve())
    write_json(ws.project, proj, "project")
    remember("channel", proj["channel"])


# ------------------------------------------------------------------ user-level defaults

def defaults_path() -> Path:
    env = os.environ.get("CUTMATIC_CONFIG")
    return (Path(env).expanduser() / "defaults.json") if env else Path(DEFAULTS).expanduser()


def defaults() -> dict:
    """What the user linked last ({"channel": folder, "music_library": folder}); {} when nothing yet.
    Only a hint for a new footage folder: the agent confirms it with the user before linking.
    A folder that no longer exists is left out: it can't be linked, so it is no hint."""
    return {k: v for k, v in _saved_defaults().items()
            if k not in FOLDER_DEFAULTS or Path(str(v)).expanduser().is_dir()}


def _saved_defaults() -> dict:
    try:
        d = json.loads(defaults_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def remember(key: str, value: str) -> None:
    """Record `key` (channel, music_library) as the user's default; never fails the caller."""
    try:
        f = defaults_path()
        d = _saved_defaults()          # an unplugged drive's folder stays recorded
        d[key] = value
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except OSError:
        pass


def template(name: str = "") -> dict:
    """A channel.json to fill in with the user (every field but the name is optional)."""
    return {
        "version": 1,
        "name": name,
        "url": "",
        "language": "zh-TW",
        "niche": "",
        "audience": "",
        "voice": "",
        "brand": {"colors": [], "font": ""},
        "description_footer": "",
        "default_tags": [],
        "default_hashtags": [],
        "category_id": "19",
        "made_for_kids": False,
    }


def insights(folder: Path | None) -> str:
    """The channel's accumulated lessons (empty when none yet)."""
    if folder is None:
        return ""
    f = folder / INSIGHTS_FILE
    return f.read_text(encoding="utf-8") if f.exists() else ""


def footer(ch: dict, lang: str | None = None) -> str:
    """The description footer, in `lang` when the channel has one for it."""
    f = ch.get("description_footer") or ""
    if isinstance(f, dict):
        return f.get(lang or "", "") or f.get(ch.get("language", ""), "") or next(iter(f.values()), "")
    return f


def edit_prefs(ws: Workspace) -> dict:
    """The linked channel's `edit` preferences ({} when no channel is linked or none are saved)."""
    _, ch = load(ws)
    return dict((ch or {}).get("edit") or {})


def set_edit(ch: dict, key: str, value) -> None:
    """Set `edit.<key>` (dotted, e.g. "mix.duck_db"), creating the objects on the way."""
    node = ch.setdefault("edit", {})
    *parents, last = key.split(".")
    for p in parents:
        if not isinstance(node.get(p), dict):
            node[p] = {}
        node = node[p]
    node[last] = value


def unset_edit(ch: dict, key: str) -> bool:
    """Remove `edit.<key>`; drops objects left empty. False when it was not set."""
    path = ["edit", *key.split(".")]
    trail = [ch]
    for p in path[:-1]:
        nxt = trail[-1].get(p)
        if not isinstance(nxt, dict):
            return False
        trail.append(nxt)
    if path[-1] not in trail[-1]:
        return False
    del trail[-1][path[-1]]
    for parent, p in zip(reversed(trail[:-1]), reversed(path[:-1]), strict=True):
        if parent[p]:
            break
        del parent[p]
    return True


# ------------------------------------------------------------------ series

def series_list(ch: dict | None) -> list[dict]:
    return list((ch or {}).get("series") or [])


def project_series(ws: Workspace) -> dict:
    """`.edit/project.json` → `series` ({"id", "n"}), or {}."""
    return dict((read_json(ws.project).get("series") if ws.project.exists() else None) or {})


def series_of(ws: Workspace) -> tuple[dict | None, int | None]:
    """(the series this video belongs to, its episode number) — (None, None) when not set.
    A channel with a single series is assumed for a project that names none, without a number."""
    _, ch = load(ws)
    ps = project_series(ws)
    lst = series_list(ch)
    s = next((x for x in lst if x.get("id") == ps.get("id")), None) if ps.get("id") else None
    if s is None and not ps.get("id") and len(lst) == 1:
        s = lst[0]
    return s, ps.get("n")


def set_project_series(ws: Workspace, sid: str, n: int | None) -> None:
    proj = read_json(ws.project) if ws.project.exists() else {"version": 1, "brief": ""}
    proj["series"] = {"id": sid, **({"n": n} if n is not None else {})}
    write_json(ws.project, proj, "project")


def zh_number(n: int) -> str:
    """6 → 六, 10 → 十, 12 → 十二, 21 → 二十一 (the way episode numbers are written in Chinese)."""
    if n < 0 or n >= 100:
        return str(n)
    if n <= 10:
        return ZH_NUM[n]
    t, u = divmod(n, 10)
    return (ZH_NUM[t] if t > 1 else "") + "十" + (ZH_NUM[u] if u else "")


def series_label(s: dict | None, n: int | None, lang: str | None = None) -> str:
    """The series label for episode `n` in `lang`: `label_localized[lang]` or `label`, with {n} (6)
    and {n_zh} (六) filled in. '' when the series has no label or the number is unknown."""
    if not s:
        return ""
    tmpl = ((s.get("label_localized") or {}).get(lang) if lang else "") or s.get("label") or ""
    if not tmpl:
        return ""
    if n is None and ("{n" in tmpl):
        return ""
    return tmpl.replace("{n_zh}", zh_number(int(n)) if n is not None else "").replace("{n}", str(n))


def release_slot(s: dict | None, ch: dict | None) -> dict:
    """The series' release slot ({"weekday": "thu", "time": "19:00", "timezone": "Asia/Taipei"}), else the
    channel's, else {}."""
    return dict((s or {}).get("release") or (ch or {}).get("release") or {})


def next_release(slot: dict, after: datetime | None = None, lead_hours: float = 2.0) -> datetime:
    """The first time matching `slot` at least `lead_hours` after `after` (default now), in the slot's zone.
    The lead leaves time to finish captions and the thumbnail before it goes public."""
    tz = ZoneInfo(slot.get("timezone") or "UTC")
    day = (slot.get("weekday") or "").lower()[:3]
    if day not in WEEKDAYS:
        raise ChannelError(f"release weekday {slot.get('weekday')!r} — use mon … sun")
    hh, mm = (int(x) for x in (slot.get("time") or "19:00").split(":"))
    start = (after or datetime.now(tz)).astimezone(tz) + timedelta(hours=lead_hours)
    t = start.replace(hour=hh, minute=mm, second=0, microsecond=0)
    t += timedelta(days=(WEEKDAYS.index(day) - t.weekday()) % 7)
    if t < start:
        t += timedelta(days=7)
    return t


def add_episode(ch: dict, sid: str, n: int | None, title: str, url: str, published: str = "") -> bool:
    """Record an episode of series `sid` (replaces the one with the same number or url). False when the
    channel has no such series."""
    s = next((x for x in series_list(ch) if x.get("id") == sid), None)
    if s is None:
        return False
    eps = [e for e in s.get("episodes") or [] if not ((n is not None and e.get("n") == n) or e.get("url") == url)]
    ep = {**({"n": n} if n is not None else {}), "title": title, "url": url, **({"published": published} if published else {})}
    eps.append(ep)
    eps.sort(key=lambda e: (e.get("n") is None, e.get("n") or 0))
    s["episodes"] = eps
    return True


# ------------------------------------------------------------------ channel glossary and languages

def glossary(folder: Path | None) -> dict:
    """The channel's glossary ({"version": 1, "terms": {term: {lang: name}}}): names every episode
    shares (the series, recurring places), filled once and reused by video-localize."""
    f = (folder / GLOSSARY_FILE) if folder else None
    if f and f.exists():
        return read_json(f)
    return {"version": 1, "terms": {}}


def save_glossary(folder: Path, gl: dict) -> Path:
    f = folder / GLOSSARY_FILE
    write_json(f, gl)
    return f


def languages(ch: dict | None, s: dict | None = None) -> list[str]:
    """The languages this series (else the channel) is translated into, [] when not saved."""
    return list((s or {}).get("languages") or ((ch or {}).get("localize") or {}).get("languages") or [])
