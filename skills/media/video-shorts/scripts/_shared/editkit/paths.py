"""Locate the footage folder and the `.edit/` workspace inside it."""

from __future__ import annotations

import os
import re
from pathlib import Path

EDIT_DIR = ".edit"
VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".mkv", ".mts", ".m2ts", ".avi"}
AUDIO_EXTS = {".wav", ".m4a", ".mp3", ".aac", ".flac", ".aif", ".aiff"}
# Folders that hold the user's music library, not footage (handled by music-library).
MUSIC_DIRS = {"music", "bgm", "音樂", "配樂"}


def find_root(start: str | os.PathLike | None = None) -> Path:
    """Return the footage root.

    Order: $EDITKIT_ROOT, then the nearest ancestor of `start` (default: cwd)
    that already has a `.edit/` folder, else `start` itself.
    """
    env = os.environ.get("EDITKIT_ROOT")
    if env:
        return Path(env).expanduser().resolve()
    here = Path(start or os.getcwd()).resolve()
    for p in (here, *here.parents):
        if (p / EDIT_DIR).is_dir():
            return p
    return here


class Workspace:
    """Typed paths inside `<root>/.edit/`. Creating the object creates nothing on disk.

    With $EDITKIT_STATE set to a folder inside `.edit/`, what the user edits (timeline, captions,
    plans, project.json) is read and written there instead: video-studio exports from such a copy
    while the user goes on editing. Media, caches and results stay where they are."""

    def __init__(self, root: str | os.PathLike | None = None):
        self.root = find_root(root) if root is None else Path(root).resolve()
        self.edit = self.root / EDIT_DIR
        self.state = self.edit
        if env := os.environ.get("EDITKIT_STATE"):
            copy = Path(env).expanduser().resolve()
            if copy.is_relative_to(self.edit):              # never another project's
                self.state = copy

    # top-level files
    @property
    def project(self) -> Path:
        return self.state / "project.json"

    @property
    def media_index(self) -> Path:
        return self.edit / "media" / "index.json"

    @property
    def assets_dir(self) -> Path:
        """Generated media (route maps, title cards …) that the timeline can use like footage."""
        return self.edit / "assets"

    @property
    def assets_index(self) -> Path:
        return self.edit / "assets" / "index.json"

    @property
    def proxies(self) -> Path:
        return self.edit / "proxies"

    @property
    def outline(self) -> Path:
        return self.edit / "plan" / "outline.md"

    @property
    def timeline(self) -> Path:
        return self.state / "timeline.json"

    @property
    def render_dir(self) -> Path:
        return self.edit / "render"

    @property
    def qc_dir(self) -> Path:
        return self.edit / "qc"

    @property
    def captions_dir(self) -> Path:
        return self.state / "captions"

    @property
    def music_dir(self) -> Path:
        """Music fitted to this video's blocks (music-library place)."""
        return self.edit / "music"

    @property
    def music_plan(self) -> Path:
        return self.state / "plan" / "music.json"

    @property
    def graphics_dir(self) -> Path:
        """Rendered on-screen cards with alpha (video-motion-graphics)."""
        return self.edit / "graphics"

    @property
    def graphics_plan(self) -> Path:
        return self.state / "plan" / "graphics.json"

    @property
    def export_dir(self) -> Path:
        """The edit for other editors: .otio, .fcpxml, FCP7 .xml (video-export-otio)."""
        return self.edit / "export"

    @property
    def publish_dir(self) -> Path:
        """What goes to YouTube with the video: metadata, thumbnails, upload record (publishing skills)."""
        return self.edit / "publish"

    @property
    def metadata(self) -> Path:
        """Title, description, tags … for YouTube (youtube-metadata)."""
        return self.edit / "publish" / "metadata.json"

    @property
    def localize_dir(self) -> Path:
        """Other-language versions of the captions, metadata and thumbnail text (video-localize)."""
        return self.edit / "localize"

    def analysis(self, media_id: str) -> Path:
        return self.edit / "analysis" / media_id

    def ensure(self, *dirs: Path) -> None:
        for d in dirs:
            d.mkdir(parents=True, exist_ok=True)


def media_id_for(path: str | os.PathLike, taken: set[str] | None = None) -> str:
    """Stable, filesystem-safe id from a file name: `DJI_0012.MP4` -> `DJI_0012`.

    Collisions (same stem in different sub-folders) get a numeric suffix.
    """
    stem = Path(path).stem
    base = re.sub(r"[^A-Za-z0-9_.-]+", "_", stem).strip("._") or "clip"
    if taken is None:
        return base
    mid, n = base, 2
    while mid in taken:
        mid, n = f"{base}-{n}", n + 1
    return mid


def kind_of(path: str | os.PathLike) -> str | None:
    ext = Path(path).suffix.lower()
    return "video" if ext in VIDEO_EXTS else "audio" if ext in AUDIO_EXTS else None


def iter_footage(root: Path, kinds: tuple[str, ...] = ("video",)):
    """Yield footage files under root.

    Skips hidden folders (`.edit/`, `.claude/` where skills are installed, ...), the
    music-library folders in MUSIC_DIRS, and DJI `.LRF` preview sidecars (not in VIDEO_EXTS).
    """
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if any(part.startswith(".") for part in rel.parts):
            continue
        if any(part.lower() in MUSIC_DIRS for part in rel.parts[:-1]):
            continue
        if p.is_file() and kind_of(p) in kinds:
            yield p


def pick_media(media: list[dict], names: list[str] | None) -> list[dict]:
    """The clips a `--media` option names: by id, short id (DJI_0655) or file name; all when `names` is empty.

    A name that matches nothing (or several clips) stops the run. It used to be ignored: nine ids
    passed as one word by the shell gave "0 to do", which read as "already up to date"."""
    if not names:
        return media
    keys = [(m, {m["id"].lower(), Path(m.get("path", "")).name.lower(), Path(m.get("path", "")).stem.lower()})
            for m in media]
    want, bad = set(), []
    for n in names:
        key = Path(n).name.lower()
        hits = [m for m, k in keys if key in k] or [m for m, _ in keys if short_id(m["id"]).lower() == Path(key).stem]
        if len(hits) == 1:
            want.add(hits[0]["id"])
        else:
            bad.append(f"'{n}'" + (f" (matches {', '.join(m['id'] for m in hits[:4])})" if hits else ""))
    if bad:
        hint = " — give each clip as its own argument" if any(" " in n.strip() for n in names) else ""
        raise SystemExit(f"--media: no single clip for {', '.join(bad)}{hint}. Ids are in .edit/media/index.json.")
    return [m for m in media if m["id"] in want]


def short_id(media_id: str) -> str:
    """DJI_20261128114925_0655_D -> DJI_0655: camera file ids are long; labels need the counter."""
    parts = media_id.split("_")
    if len(parts) >= 3 and parts[0].isalpha() and len(parts[1]) >= 12 and parts[1].isdigit():
        return f"{parts[0]}_{parts[2]}"
    return media_id
