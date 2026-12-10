"""Other-language captions (pure): the review file the agent translates, line breaking and
reading-speed rules per language, merged cues, glossary consistency and the SRT. No I/O."""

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
LINE = re.compile(r"^(k\d{4})\s+(\S+)\s*\|\s?(.*?)\s*\|\s?(.*)$")
MERGE, DROP = "^", "-"


def rule(lang: str) -> tuple[int, int, float]:
    return RULES.get(lang.split("-")[0].lower(), DEFAULT_RULE)


def wide(ch: str) -> bool:
    return unicodedata.east_asian_width(ch) in "WF"


def count(text: str, lang: str) -> int:
    """Characters as subtitle guidelines count them: CJK scripts without spaces, others with."""
    base = lang.split("-")[0].lower()
    if base in ("ja", "ko", "zh"):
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


def review_text(lang: str, cues: list[dict], done: dict[str, str], scene_of: dict[str, str], titles: dict[str, str],
                stamp: str) -> str:
    """The file the agent translates: `k0012 00:29.2 | 原文 | translation`."""
    maxc, lines, cps = rule(lang)
    out = [f"# Captions → {lang} ({stamp})", "",
           f"Translate after the second `|`. One caption per line; ` / ` breaks it into two lines "
           f"(at most {lines} line(s) of {maxc} characters; reading speed ≤ {cps:g} characters/s — condense, "
           f"subtitles are not word for word). `{MERGE}` = this caption's time joins the line above "
           f"(when the translation reads better as one); `{DROP}` = no caption here.", ""]
    scene = object()
    for c in cues:
        sc = scene_of.get(c["id"])
        if sc != scene:
            scene = sc
            out += ["", f"## {sc or ''} {titles.get(sc, '')}".rstrip()]
        out.append(f"{c['id']} {tc(c['start'])} | {c['text']} | {done.get(c['id'], '')}".rstrip())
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
            got[m.group(1)] = (m.group(3).strip(), m.group(4).strip())
    return stamp, got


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
                errors.append(f"{o['id']}: \"{ln}\" is {count(ln, lang)} characters — at most {maxc} per line "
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
