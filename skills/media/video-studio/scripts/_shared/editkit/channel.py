"""The user's YouTube channel: one folder shared by every video, like the music library.

The folder holds `channel.json` (who the channel is for, its voice, brand, the fixed
description footer, default tags and category — asked once, reused for every video) and
`insights.md` (what earlier videos taught, appended by youtube-analytics and read before
writing the next title, thumbnail or outline). `channel.json` → `edit` holds the editing
preferences of the series (music levels, title card, card heights …) that carry to the
next episode. A footage folder finds it through
`.edit/project.json` → `channel`.

OAuth tokens never go in this folder (it is often synced to a cloud drive); see
`youtube_auth`.
"""

from __future__ import annotations

from pathlib import Path

from .jsonio import read_json, write_json
from .paths import Workspace

CHANNEL_FILE = "channel.json"
INSIGHTS_FILE = "insights.md"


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
        raise ChannelError("this project is not linked to a channel folder — ask the user where their channel "
                           "folder is (or should be), then: metadata.py channel use <folder>")
    if ch is None:
        raise ChannelError(f"{d / CHANNEL_FILE} does not exist — run: metadata.py channel init \"{d}\"")
    return d, ch


def link(ws: Workspace, folder: Path) -> None:
    """Point `.edit/project.json` at the channel folder (creates project.json if needed)."""
    proj = read_json(ws.project) if ws.project.exists() else {"version": 1, "brief": ""}
    proj["channel"] = str(folder.expanduser().resolve())
    write_json(ws.project, proj, "project")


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
