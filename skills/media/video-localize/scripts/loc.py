"""Other-language captions (pure): the review file the agent translates, line breaking and
reading-speed rules per language, merged cues, glossary consistency, the SRT and the
Simplified Chinese prefill (OpenCC). No I/O."""

from __future__ import annotations

import re
import unicodedata

# max characters per line, lines per caption, reading speed (characters per second, warning only)
RULES = {
    "en": (42, 2, 17), "es": (42, 2, 17), "fr": (42, 2, 17), "de": (42, 2, 17), "it": (42, 2, 17),
    "pt": (42, 2, 17), "id": (42, 2, 17), "ms": (42, 2, 17), "vi": (42, 2, 17), "nl": (42, 2, 17),
    "th": (35, 2, 15), "ja": (16, 2, 4), "ko": (16, 2, 12), "zh": (16, 1, 9),
}
DEFAULT_RULE = (42, 2, 17)
LINE = re.compile(r"^(?P<id>k\d{4})\s+(?P<tc>\S+)(?P<auto>\s+auto)?\s*\|\s?(?P<src>.*?)\s*\|\s?(?P<tr>.*)$")
MERGE, DROP = "^", "-"
AUTO = "auto"                        # marks a line prefilled by the script, not yet read by the agent

# Simplified Chinese: OpenCC tw2sp converts the characters and most Taiwan vocabulary
# (影片→视频, 計程車→出租车); these fix common Taiwan usage it leaves as is. Applied in order.
SIMPLIFIED = ("zh-hans", "zh-cn", "zh-sg")
HANS_FIXES = [
    (r"按个?赞", lambda m: m.group(0).replace("按", "点")),          # 按讚 → 点赞, 按個讚 → 点个赞
    (r"自动贩卖机|贩卖机", "自动售货机"),
    (r"(?<![破新界创])纪录(?!片)", "记录"),                           # 紀錄 → 记录; 纪录片, 打破纪录 stay
    (r"影片", "视频"),
]


def rule(lang: str) -> tuple[int, int, float]:
    return RULES.get(lang.split("-")[0].lower(), DEFAULT_RULE)


def wide(ch: str) -> bool:
    return unicodedata.east_asian_width(ch) in "WF"


def count(text: str, lang: str) -> float:
    """Characters as subtitle guidelines count them: CJK scripts without spaces, others with.
    Chinese counts like the original captions (video-captions): full-width 1, anything else ½."""
    base = lang.split("-")[0].lower()
    if base == "zh":
        return sum(1.0 if wide(ch) else 0.5 for ch in text)
    if base in ("ja", "ko"):
        return sum(1 for ch in text if not ch.isspace())
    return len(text)


def tc(t: float) -> str:
    m, s = divmod(max(t, 0.0), 60)
    return f"{int(m):02d}:{s:04.1f}"


def srt_time(t: float) -> str:
    ms = int(round(max(t, 0.0) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def is_simplified(lang: str) -> bool:
    return lang.lower() in SIMPLIFIED


def hans_fix(text: str) -> str:
    """Mainland usage OpenCC tw2sp misses, on already-converted text."""
    for pat, rep in HANS_FIXES:
        text = re.sub(pat, rep, text)
    return text


def simplifier():
    """Traditional (Taiwan) → Simplified (Mainland usage): OpenCC tw2sp + HANS_FIXES, or None without OpenCC."""
    try:
        from opencc import OpenCC
    except ImportError:
        return None
    cc = OpenCC("tw2sp")
    return lambda text: hans_fix(cc.convert(text))


def review_text(lang: str, cues: list[dict], done: dict[str, str], scene_of: dict[str, str], titles: dict[str, str],
                stamp: str, auto: set[str] | frozenset = frozenset()) -> str:
    """The file the agent translates: `k0012 00:29.2 | 原文 | translation` (`auto` after the time: prefilled)."""
    maxc, lines, cps = rule(lang)
    out = [f"# Captions → {lang} ({stamp})", "",
           f"Translate after the second `|`. One caption per line; ` / ` breaks it into two lines "
           f"(at most {lines} line(s) of {maxc} characters; reading speed ≤ {cps:g} characters/s — condense, "
           f"subtitles are not word for word). `{MERGE}` = this caption's time joins the line above "
           f"(when the translation reads better as one); `{DROP}` = no caption here.", ""]
    if auto:
        out += [f"`{AUTO}` after the time = converted by OpenCC, not read yet. Read each one, fix the wording, "
                f"then delete `{AUTO}`.", ""]
    scene = object()
    for c in cues:
        sc = scene_of.get(c["id"])
        if sc != scene:
            scene = sc
            out += ["", f"## {sc or ''} {titles.get(sc, '')}".rstrip()]
        mark = f" {AUTO}" if c["id"] in auto else ""
        out.append(f"{c['id']} {tc(c['start'])}{mark} | {c['text']} | {done.get(c['id'], '')}".rstrip())
    return "\n".join(out) + "\n"


def parse_review(text: str) -> tuple[str | None, dict[str, tuple[str, str]]]:
    """(stamp, {cue id: (source text, translation)})."""
    stamp, got = None, {}
    for line in text.splitlines():
        m = re.search(r"\((cues [^)]+)\)", line)
        if m and stamp is None and line.startswith("#"):
            stamp = m.group(1)
        m = LINE.match(line.rstrip())
        if m:
            got[m["id"]] = (m["src"].strip(), m["tr"].strip())
    return stamp, got


def parse_numbered(text: str) -> tuple[dict[str, str], list[str]]:
    """`12|text` or `k0012 | text` per line → ({cue id: text}, lines that are neither)."""
    got, bad = {}, []
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"\s*k?(\d+)\s*\|(.*)$", line)
        if m and f"k{int(m[1]):04d}" not in got:
            got[f"k{int(m[1]):04d}"] = m[2].strip()
        else:
            bad.append(line.strip())
    return got, bad


def fill_review(text: str, new: dict[str, str]) -> tuple[str, list[str]]:
    """The review file with these translations written in (and their `auto` marks gone), and the ids
    that are not in it."""
    left, out = dict(new), []
    for line in text.splitlines():
        m = LINE.match(line.rstrip())
        if m and m["id"] in left:
            head = line.split("|", 1)[0].rstrip()
            if m["auto"]:
                head = re.sub(rf"\s+{AUTO}$", "", head)
            line = f"{head} | {m['src'].strip()} | {left.pop(m['id'])}".rstrip()
        out.append(line)
    return "\n".join(out) + "\n", sorted(left)


def parse_auto(text: str) -> set[str]:
    """Cue ids still marked `auto` (prefilled, not read yet)."""
    return {m["id"] for m in map(LINE.match, (ln.rstrip() for ln in text.splitlines())) if m and m["auto"]}


def wrap(text: str, lang: str) -> list[str]:
    """Lines of one caption: the translator's ` / ` breaks, else one line, else two balanced lines."""
    maxc, max_lines, _ = rule(lang)
    if " / " in text:
        return [p.strip() for p in text.split(" / ") if p.strip()]
    if count(text, lang) <= maxc or max_lines == 1:
        return [text]
    cjk = lang.split("-")[0].lower() in ("ja", "zh", "ko") and " " not in text.strip()
    cuts = range(1, len(text)) if cjk else [i for i, ch in enumerate(text) if ch == " "]
    if not cuts:
        return [text]
    i = min(cuts, key=lambda k: max(count(text[:k], lang), count(text[k:], lang)))
    return [text[:i].strip(), text[i:].strip()]


def build(lang: str, cues: list[dict], got: dict[str, tuple[str, str]], glossary: dict[str, dict]) -> tuple[
        list[dict], list[str], list[str]]:
    """Translated cues ([{id, ids, start, end, lines}]), errors, warnings."""
    maxc, max_lines, cps = rule(lang)
    out, errors, warnings = [], [], []
    for c in cues:
        src, tr = got.get(c["id"], (None, ""))
        if src is None:
            errors.append(f"{c['id']}: missing from the review file (prepare again)")
            continue
        if src != c["text"]:
            errors.append(f"{c['id']}: the Chinese line changed since prepare ({src} → {c['text']}) — prepare again")
            continue
        if tr == "":
            errors.append(f"{c['id']}: not translated")
            continue
        if tr == DROP:
            continue
        if tr == MERGE:
            if not out:
                errors.append(f"{c['id']}: '{MERGE}' needs a caption above it")
                continue
            out[-1]["end"] = c["end"]
            out[-1]["ids"].append(c["id"])
            continue
        out.append({"id": c["id"], "ids": [c["id"]], "start": c["start"], "end": c["end"], "text": tr,
                    "source": [c["text"]]})
    by_id = {c["id"]: c for c in cues}
    for o in out:
        o["source"] = [by_id[i]["text"] for i in o["ids"]]
        o["lines"] = wrap(o["text"], lang)
        if len(o["lines"]) > max_lines:
            errors.append(f"{o['id']}: {len(o['lines'])} lines — at most {max_lines} for {lang}")
        for ln in o["lines"]:
            if count(ln, lang) > maxc:
                errors.append(f"{o['id']}: \"{ln}\" is {count(ln, lang):g} characters — at most {maxc} per line "
                              + ("(condense, or ` / ` to break)" if max_lines > 1 else "(condense)"))
        dur = max(o["end"] - o["start"], 0.01)
        speed = sum(count(ln, lang) for ln in o["lines"]) / dur
        if speed > cps:
            warnings.append(f"{o['id']}: {speed:.0f} characters/s (≤ {cps:g} reads comfortably) — condense, or "
                            f"'{MERGE}' the next line into it")
        for term, langs in glossary.items():
            want = (langs or {}).get(lang)
            if want and any(term in s for s in o["source"]) and want.lower() not in o["text"].lower():
                warnings.append(f"{o['id']}: '{term}' is '{want}' in the glossary — not in \"{o['text']}\"")
    return out, errors, warnings


def srt(cues: list[dict]) -> str:
    out = []
    for k, c in enumerate(cues, 1):
        out += [str(k), f"{srt_time(c['start'])} --> {srt_time(c['end'])}", *c["lines"], ""]
    return "\n".join(out)


def spot_checks(cues: list[dict], n: int = 5) -> list[dict]:
    """A few lines to back-translate for the user: the longest one and others spread over the film."""
    if not cues:
        return []
    pick = {max(cues, key=lambda c: len(c["text"]))["id"]}
    step = max(1, len(cues) // n)
    pick |= {c["id"] for c in cues[::step][:n - 1]}
    return [c for c in cues if c["id"] in pick]
