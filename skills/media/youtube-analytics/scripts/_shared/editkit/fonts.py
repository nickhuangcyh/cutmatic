"""Find a font that can draw Chinese/Japanese text (burn-ins, captions), and a heavy font per
language that has every character of a given text (thumbnails)."""

from __future__ import annotations

import os
import subprocess
import unicodedata
from functools import cache
from pathlib import Path

# Checked in order; the first that exists wins. $EDITKIT_FONT overrides.
CANDIDATES = [
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/google-noto-cjk/NotoSansCJK-Regular.ttc",
    "C:/Windows/Fonts/msjh.ttc",
    "C:/Windows/Fonts/msyh.ttc",
]
LATIN = ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/System/Library/Fonts/Helvetica.ttc",
         "C:/Windows/Fonts/arial.ttf"]


@cache
def cjk_font() -> str | None:
    env = os.environ.get("EDITKIT_FONT")
    if env and Path(env).is_file():
        return env
    for p in CANDIDATES:
        if Path(p).is_file():
            return p
    try:  # fontconfig, if present
        out = subprocess.run(["fc-match", "-f", "%{file}", ":lang=zh-tw"], capture_output=True, text=True, timeout=5)
        if out.returncode == 0 and out.stdout and Path(out.stdout).is_file():
            return out.stdout
    except (OSError, subprocess.SubprocessError):
        pass
    return None


@cache
def any_font() -> str | None:
    """A CJK font if there is one, else any Latin font (ASCII-only text)."""
    return cjk_font() or next((p for p in LATIN if Path(p).is_file()), None)


# ------------------------------------------------------------------ a font per language (thumbnails, cards)
#
# Text in another language needs a font made for it. Simplified Chinese drawn with a
# Traditional-only font (Noto Sans TC) loses characters such as 枫 and 车, so zh-Hans and
# zh-Hant have their own lists, and `font_for` takes the first font that really has every
# character of the text, not only a sample of the script.

FONT_DIRS = ["~/Library/Fonts", "/Library/Fonts", "/System/Library/Fonts", "/System/Library/Fonts/Supplemental",
             "~/.local/share/fonts", "~/.fonts", "/usr/share/fonts", "/usr/local/share/fonts", "C:/Windows/Fonts",
             "~/AppData/Local/Microsoft/Windows/Fonts"]
HEAVY = ("black", "heavy", "extrabold", "bold", "semibold", "medium")
# File-name fragments, most wanted first. "SourceHanSans" alone also matches the Pan-CJK
# files (SourceHanSans-Heavy.otf), which write every CJK language.
NAMES = {
    "zh-Hant": ["NotoSansTC", "SourceHanSansTC", "SourceHanSansHK", "NotoSansCJKtc", "NotoSansHK", "SourceHanSans",
                "NotoSansCJK", "PingFang", "STHeiti", "Hiragino Sans GB", "msjh"],
    "zh-Hans": ["NotoSansSC", "SourceHanSansSC", "SourceHanSansCN", "NotoSansCJKsc", "SourceHanSans", "NotoSansCJK",
                "PingFang", "Hiragino Sans GB", "STHeiti", "msyh"],
    # macOS's heavy Japanese and Korean faces first: a Chinese font draws kanji the Chinese way
    "ja": ["ヒラギノ角ゴシック W9", "ヒラギノ角ゴシック W8", "Hiragino Sans W9", "Hiragino Sans W8", "NotoSansJP",
           "SourceHanSansJP", "NotoSansCJKjp", "SourceHanSans", "NotoSansCJK", "Hiragino Kaku", "YuGothic",
           "Hiragino Sans", "PingFang"],
    "ko": ["AppleSDGothicNeo", "NotoSansKR", "SourceHanSansKR", "NotoSansCJKkr", "SourceHanSans", "NotoSansCJK",
           "AppleGothic", "malgun"],
    "th": ["NotoSansThai", "Thonburi", "Ayuthaya", "Sukhumvit", "Tahoma"],
    "hi": ["NotoSansDevanagari", "KohinoorDevanagari", "DevanagariMT", "Mangal"],
    "ar": ["NotoSansArabic", "NotoKufiArabic", "GeezaPro", "Tahoma", "Arial"],
    "he": ["NotoSansHebrew", "ArialHB", "Arial"],
    "latin": ["Montserrat", "Inter", "Roboto", "Helvetica", "Arial", "DejaVuSans"],
}
# characters a font must have to write the language at all (others: Latin)
SAMPLE = {"zh-Hant": "國語這", "zh-Hans": "国语这", "ja": "あ字", "ko": "한글", "th": "ภาษา", "hi": "हिन्दी",
          "ar": "عربي", "he": "עברית", "ru": "Жя", "uk": "Їє", "bg": "Жя", "el": "Ωλ", "vi": "ếư"}
HANS = {"cn", "sg", "my", "hans"}


def script(lang: str) -> str:
    """The writing a language code needs: zh-Hans (zh-CN, zh-SG), zh-Hant (zh, zh-TW, zh-HK),
    or the base language (ja, ko, en …)."""
    parts = (lang or "zh").replace("_", "-").lower().split("-")
    if parts[0] != "zh":
        return parts[0]
    return "zh-Hans" if HANS & set(parts[1:]) else "zh-Hant"


@cache
def _font_files() -> list[Path]:
    out = []
    for d in FONT_DIRS:
        root = Path(d).expanduser()
        if root.is_dir():
            out += [p for p in root.rglob("*") if p.suffix.lower() in (".ttf", ".otf", ".ttc")]
    return out


def _weight_rank(p: Path) -> int:
    low = p.stem.lower().replace("-", "").replace("_", "").replace(" ", "")
    return next((i for i, w in enumerate(HEAVY) if w in low), len(HEAVY))


def _key(name: str) -> str:
    # macOS stores some font file names decomposed (NFD): ヒラギノ must match ヒラギノ
    return unicodedata.normalize("NFC", name).lower().replace(" ", "").replace("-", "").replace("_", "")


def find_fonts(name: str) -> list[Path]:
    """Installed fonts whose file name contains `name`, heaviest first."""
    key = _key(name)
    return sorted((p for p in _font_files() if key in _key(p.stem)), key=lambda p: (_weight_rank(p), len(p.name)))


def find_font(names: list[str]) -> Path | None:
    """The heaviest installed font whose file name contains one of `names` (in order of preference)."""
    for n in names:
        hits = find_fonts(n)
        if hits:
            return hits[0]
    return None


@cache
def face_index(path: Path) -> int:
    """The face to use in a font collection (.ttc): the heaviest of its family, e.g. Apple SD Gothic
    Neo Heavy is face 16 of AppleSDGothicNeo.ttc. 0 for a single font."""
    if path.suffix.lower() != ".ttc":
        return 0
    from PIL import ImageFont

    best, rank = 0, len(HEAVY) + 1
    for i in range(64):
        try:
            family, style = ImageFont.truetype(str(path), 12, index=i).getname()
        except OSError:
            break
        if (family or "").startswith("."):                # hidden system UI faces
            continue
        r = next((k for k, w in enumerate(HEAVY) if w in _key(style or "")), len(HEAVY))
        if r < rank:
            best, rank = i, r
    return best


def missing(path: Path | None, text: str) -> str:
    """The characters of `text` the font can't draw ('' when it draws them all; with no font,
    everything beyond ASCII)."""
    chars = sorted({ch for ch in text if not ch.isspace() and ch.isprintable()})
    if path is None:
        return "".join(ch for ch in chars if ord(ch) > 0x7E)
    from PIL import ImageFont

    try:
        f = ImageFont.truetype(str(path), 40, index=face_index(path))
    except OSError:
        return "".join(chars)
    box = f.getmask("\U0010FFFD")                         # what it draws for a character it lacks
    blank = (box.size, bytes(box))
    out = []
    for ch in chars:
        m = f.getmask(ch)
        if (m.size, bytes(m)) == blank or m.size[0] == 0:
            out.append(ch)
    return "".join(out)


def covers(path: Path, text: str) -> bool:
    """Whether the font has real glyphs for `text` (not the empty box it draws for missing ones)."""
    return not missing(path, text)


def font_for(lang: str, brand_font: str = "", text: str = "") -> Path | None:
    """A heavy font for `lang` that draws every character of `text`: the brand font first, then the
    language's own fonts, then any CJK font, then Latin. A font that writes the language but lacks
    some of `text` is the fallback (the caller reports what is missing). None when nothing installed
    writes the language: a Latin-only font would draw empty boxes. $EDITKIT_THUMB_FONT overrides."""
    env = os.environ.get("EDITKIT_THUMB_FONT")
    if env and Path(env).is_file():
        return Path(env)
    sc = script(lang)
    cjk = NAMES["zh-Hans"] if sc == "zh-Hans" else NAMES["zh-Hant"]
    names = list(dict.fromkeys(([brand_font] if brand_font else []) + NAMES.get(sc, []) + cjk + NAMES["latin"]))
    sample = SAMPLE.get(sc, "Ag")
    fallback, seen = None, set()
    for n in names:
        for f in find_fonts(n):
            if f in seen:
                continue
            seen.add(f)
            if not covers(f, sample):
                continue
            if not text or not missing(f, text):
                return f
            fallback = fallback or f
    return fallback
