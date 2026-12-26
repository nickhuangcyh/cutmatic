"""Generated media: a registry beside the footage index.

video-ingest owns `.edit/media/index.json` (camera files). Skills that *make* media — a
route animation, a title card — put the files under `.edit/assets/<kind>/` and register
them in `.edit/assets/index.json`, so the director can cut them in and video-render can
play them exactly like footage. Ids must not clash with footage ids.
"""

from __future__ import annotations

from .jsonio import read_json, write_json
from .paths import Workspace


def load_assets(ws: Workspace) -> list[dict]:
    return read_json(ws.assets_index, schema="assets")["assets"] if ws.assets_index.exists() else []


def load_media(ws: Workspace) -> dict[str, dict]:
    """Footage and generated assets by id (what a timeline clip's `media` may name)."""
    media = {m["id"]: m for m in read_json(ws.media_index)["media"]} if ws.media_index.exists() else {}
    for a in load_assets(ws):
        media.setdefault(a["id"], a)
    return media


def register(ws: Workspace, generator: str, entries: list[dict]) -> None:
    """Replace this generator's entries with `entries` (others' are kept)."""
    keep = [a for a in load_assets(ws) if a.get("generator") != generator]
    clash = {e["id"] for e in entries} & ({a["id"] for a in keep} | set(load_footage_ids(ws)))
    if clash:
        raise ValueError(f"asset ids already used: {', '.join(sorted(clash))}")
    for e in entries:
        e.setdefault("kind", "generated")
        e["generator"] = generator
    ws.ensure(ws.assets_dir)
    write_json(ws.assets_index, {"version": 1, "assets": keep + entries}, schema="assets")


def load_footage_ids(ws: Workspace) -> list[str]:
    return [m["id"] for m in read_json(ws.media_index)["media"]] if ws.media_index.exists() else []


def picture_entry(ws: Workspace, entry: dict) -> dict:
    """The media entry whose files hold the picture to show. `redacted`: {"path", "proxy"} is a copy
    with faces / plates pixelated (same length and frame rate): it replaces the original's picture
    everywhere, while the sound still comes from the original."""
    e = dict(entry)
    red = e.get("redacted") or {}
    if red.get("path") and (ws.root / red["path"]).exists():
        e["path"] = red["path"]
        e["proxy"] = red.get("proxy") if red.get("proxy") and (ws.root / red["proxy"]).exists() else None
    return e
