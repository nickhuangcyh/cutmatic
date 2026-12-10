"""The user's YouTube channel: one folder shared by every video, like the music library.

The folder holds `channel.json` (who the channel is for, its voice, brand, the fixed
description footer, default tags and category — asked once, reused for every video) and
`insights.md` (what earlier videos taught, appended by youtube-analytics and read before
writing the next title, thumbnail or outline). A footage folder finds it through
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
