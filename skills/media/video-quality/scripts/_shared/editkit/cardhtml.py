"""On-screen cards as HTML: the font and the fields of a video-motion-graphics template.

video-motion-graphics renders the page to a video with alpha; video-studio shows the same page
over the picture while the user edits, so changing a card's text needs no render.
"""

from __future__ import annotations

import os
from pathlib import Path

FALLBACK_FAMILIES = '"Noto Sans TC", "PingFang TC", "Microsoft JhengHei", "Noto Sans CJK TC", sans-serif'
FONT_DIRS = ["~/Library/Fonts", "/Library/Fonts", "~/.local/share/fonts", "~/.fonts", "/usr/share/fonts",
             "/usr/local/share/fonts", "C:/Windows/Fonts", "~/AppData/Local/Microsoft/Windows/Fonts"]
WEIGHTS = [("thin", 100), ("extralight", 200), ("light", 300), ("regular", 400), ("medium", 500),
           ("semibold", 600), ("extrabold", 800), ("bold", 700), ("black", 900)]


def card_font() -> list[tuple[Path, str]]:
    """Noto Sans TC files to embed: [(path, css weight)]. A variable font covers every weight;
    otherwise the Medium and Bold cuts. Empty: no file found, the system font is used."""
    env = os.environ.get("EDITKIT_CARD_FONT")
    if env and Path(env).is_file():
        return [(Path(env), "100 900")]
    found = []
    for d in FONT_DIRS:
        root = Path(d).expanduser()
        if root.is_dir():
            found += [p for p in root.rglob("NotoSansTC*") if p.suffix.lower() in (".ttf", ".otf")]
    var = [p for p in found if "wght" in p.name or "variable" in p.name.lower() or "-vf" in p.name.lower()]
    if var:
        return [(sorted(var)[0], "100 900")]
    by_weight = {}
    for p in found:
        low = p.stem.lower().replace("-", "").replace("_", "")
        w = next((v for k, v in WEIGHTS if low.endswith(k)), None)
        if w:
            by_weight.setdefault(w, p)
    pick = [(by_weight[w], str(w)) for w in (500, 700) if w in by_weight]
    return pick or ([(by_weight[400], "400")] if 400 in by_weight else [])


def fill(tmpl: dict, duration: float, w: int, h: int, fonts: list[tuple[str, str]], extra: dict | None = None) -> str:
    """The template's index.html for this size and length. `fonts`: (url, css weight) of the files to
    embed; `extra` adds __NAME__ substitutions."""
    faces = [f'@font-face {{ font-family: "CardFont"; src: url("{url}"); font-weight: {wt}; }}' for url, wt in fonts]
    family = ('"CardFont", ' if faces else "") + FALLBACK_FAMILIES
    fade = float(tmpl.get("fade_out", 0.5))
    subs = {"__FONT_FACE__": "\n  ".join(faces), "__FONT_FAMILY__": family, "__W__": str(w), "__H__": str(h),
            "__STAGE_H__": f"{1920 * h / w:.2f}", "__SCALE__": f"{w / 1920:.6f}", "__DURATION__": f"{duration:g}",
            "__FADE__": f"{fade:g}", "__OUT_AT__": f"{max(0.0, duration - fade):g}", **(extra or {})}
    html = (tmpl["dir"] / "index.html").read_text(encoding="utf-8")
    for k, v in subs.items():
        html = html.replace(k, v)
    return html
