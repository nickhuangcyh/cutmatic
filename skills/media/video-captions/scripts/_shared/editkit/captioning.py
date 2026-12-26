"""Turn the words heard in the cut into one-line caption cues. Pure functions, no I/O.

Input words are video-transcribe words projected onto the output by
`editkit.timemap.map_words` (`id`, `text`, `out_start`, `out_end`, `clip`, `media`,
optional `prob`, `filler`). Output cues carry the source word ids they show, so a text
fix (a *correction*, keyed by those ids) is applied again after any re-cut.

Pipeline: units (words, or a corrected group of words) → runs (speech separated by a
pause) → cues (≤ max_chars, chosen by a small dynamic programme that prefers breaks at
pauses, before conjunctions, and at picture cuts, and never inside a Chinese word) →
timing (linger a little, never overlap, no flicker gaps).
"""

from __future__ import annotations

import bisect
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache

# ------------------------------------------------------------------ settings

DEFAULTS = {"max_chars": 16, "punctuation": "space", "cps_warn": 9.0, "drop_fillers": True}

RUN_GAP = 0.7          # s of silence that always ends a caption
CLAUSE_GAP = 0.28      # s of (effective) pause shown as a clause break inside a caption
STRETCH_SLACK = 0.2    # s a word may run long before the extra counts as a pause (timing smear)
MIN_DUR = 0.8          # s a caption stays on screen at least (if there is room)
LINGER = 0.3           # s a caption may stay after its last word
FLICKER_GAP = 0.35     # s: shorter gaps between captions are closed
FRAME = 0.04           # s kept between one caption's end and the next one's start
LOW_MEAN = 0.5         # mean word probability below which the review marks a caption "?"
LOW_MIN = 0.15         # … or any single word below this

# Pure hesitation sounds: never captioned. Sentence-final particles (啊 喔 耶 啦 …)
# carry the speaker's tone and stay, even when video-transcribe flagged them.
HESITATIONS = {"嗯", "呃", "欸", "誒", "额", "額", "um", "uh", "erm", "er", "hmm", "mm"}
CONJUNCTIONS = ("所以", "然後", "但是", "可是", "不過", "因為", "如果", "而且", "結果", "還有",
                "接著", "然后", "因为", "不过", "还有", "那我們", "那我们", "那", "就是說", "就")
QUESTION_END = ("嗎", "吗")
# A line should not end on a word that leans on what follows, nor start with one that
# leans on what came before.
LEAN_FORWARD = set("才就也都在是要會会把被跟和與与從从到給给讓让對对向往很最更再又還还先的地得")
LEAN_BACK = set("的了嗎吗呢吧啊喔耶啦嘛著着過过")
UNITS = {"K", "KM", "M", "CM", "MM", "KG", "G", "%", "°", "°C", "H", "MIN", "L"}
CLAUSE_MARKS = "，,、；;：:。．."          # in transcripts: clause / sentence ends
KEEP_MARKS = "？?！!"                     # kept as they are (full-width in Chinese text)


def has(mark: str, marks: str) -> bool:
    """`mark in marks`, but an empty mark is in nothing ('' in 'abc' is True in Python)."""
    return bool(mark) and mark in marks


def is_cjk(ch: str) -> bool:
    return "CJK" in unicodedata.name(ch, "") or "぀" <= ch <= "ヿ"


def is_stub(text: str) -> bool:
    """At most one real character (CJK, letter or digit): 「峰」, 「…」, 「?」. Such a caption is
    usually a leftover word split off by a fix; the review flags it."""
    return sum(1 for ch in text if is_cjk(ch) or ch.isalnum()) <= 1


def width(text: str) -> float:
    """Display width in caption characters: CJK / full-width = 1, everything else = 0.5."""
    w = 0.0
    for ch in text:
        if is_cjk(ch) or unicodedata.east_asian_width(ch) in ("W", "F"):
            w += 1.0
        else:
            w += 0.5
    return w


# ------------------------------------------------------------------ units

@dataclass
class Unit:
    words: list[dict]              # mapped words (one, or a corrected group)
    text: str                      # bare text, transcript punctuation stripped
    mark: str = ""                 # punctuation that followed in the transcript ("，" "？" …)
    correction: str | None = None  # id of the correction that set the text
    fixed: bool = False            # text comes from a correction: shown exactly as written
    word_end: bool = True          # a Chinese word ends after this unit (set per run)
    hard_end: bool = False         # a caption must end after this unit (a ' / ' in a fix)

    @property
    def start(self) -> float:
        return self.words[0]["out_start"]

    @property
    def end(self) -> float:
        return self.words[-1]["out_end"]

    @property
    def ids(self) -> list[str]:
        return [w["id"] for w in self.words]


def split_mark(text: str) -> tuple[str, str]:
    t = text.strip()
    mark = ""
    while t and (t[-1] in CLAUSE_MARKS or t[-1] in KEEP_MARKS):
        if not mark or t[-1] in KEEP_MARKS:
            mark = t[-1]
        t = t[:-1].rstrip()
    t = t.lstrip("，,、。 ")
    return t, mark


def drop_word(w: dict, drop_fillers: bool) -> bool:
    if not drop_fillers:
        return False
    bare, _ = split_mark(w["text"])
    return bare.lower() in HESITATIONS


def places(words: list[dict]) -> dict[str, list[int]]:
    """Word id -> the indexes it is heard at."""
    out: dict[str, list[int]] = {}
    for i, w in enumerate(words):
        out.setdefault(w["id"], []).append(i)
    return out


def find_occurrences(words: list[dict], ids: list[str], where: dict[str, list[int]] | None = None) -> list[int]:
    """Start indexes where `ids` appear as consecutive words (a word can be heard twice)."""
    n = len(ids)
    if not n:
        return []
    return [i for i in (where if where is not None else places(words)).get(ids[0], [])
            if i + n <= len(words) and all(words[i + k]["id"] == ids[k] for k in range(n))]


def build_units(words: list[dict], corrections: list[dict], drop_fillers: bool = True
                ) -> tuple[list[Unit], list[dict]]:
    """Words → units, applying corrections. Returns (units, corrections that matched nowhere)."""
    taken: dict[int, tuple[dict, int]] = {}      # word index -> (correction, start index)
    unmatched = []
    # A text fix applies wherever its words are heard (the same mishearing); one with `clips`
    # (a removed caption) only where it was removed — the teaser and the body share words.
    # Scoped ones go first (a removed teaser line stays removed when the body's line is fixed
    # later), then newest first; the id breaks ties within the same second.
    order = sorted(corrections, reverse=True,
                   key=lambda c: (bool(c.get("clips")), c.get("at", ""), int(c["id"][1:])))
    where = places(words)
    for c in order:
        n = len(c["words"])
        occ = [i for i in find_occurrences(words, c["words"], where)
               if not c.get("clips") or any(words[j].get("clip") in c["clips"] for j in range(i, i + n))]
        if not occ:
            unmatched.append(c)       # its words (or the clip it was scoped to) left the cut
            continue
        hits = [i for i in occ if not any(j in taken for j in range(i, i + n))]
        for i in hits:
            for j in range(i, i + len(c["words"])):
                taken[j] = (c, i)
    units: list[Unit] = []
    i = 0
    while i < len(words):
        if i in taken:
            c, start = taken[i]
            n = len(c["words"])
            grp = words[start:start + n]
            i = start + n
            if c["text"].strip() == "":
                continue                         # the fix removes this caption
            units.append(Unit(grp, c["text"].strip(), correction=c["id"], fixed=True))
            continue
        w = words[i]
        i += 1
        if drop_word(w, drop_fillers):
            continue
        bare, mark = split_mark(w["text"])
        if not bare:
            if units and mark:
                units[-1].mark = units[-1].mark or mark
            continue
        prev = units[-1] if units else None
        if (prev and not prev.fixed and prev.mark in ("", ".", "．") and prev.text[-1:].isdigit()
                and bare[:1].isdigit() and w["out_start"] - prev.end < (0.8 if prev.mark else 0.3)
                and source(w) == source(prev.words[-1])):
            prev.words.append(w)              # "10" "8" -> "108", "0." "2" -> "0.2"
            prev.text += ("." if prev.mark else "") + bare
            prev.mark = mark
            continue
        units.append(Unit([w], bare, mark))
    return units, unmatched


# ------------------------------------------------------------------ runs and breaks

def effective_gap(a: Unit, b: Unit) -> float:
    """Pause between two units. Whisper often stretches a word over the pause after it,
    so a single character lasting much longer than speech allows counts as a pause too."""
    gap = b.start - a.end
    if not a.fixed:
        spoken = 0.12 + 0.22 * max(1.0, width(a.text))
        gap += max(0.0, (a.end - a.start) - spoken - STRETCH_SLACK)
    return max(0.0, gap)


def source(word: dict) -> str:
    """The media a word was spoken in (video-transcribe word ids are '<media>:wNNNNN')."""
    return word.get("media") or word["id"].rsplit(":", 1)[0]


def runs(units: list[Unit]) -> list[list[Unit]]:
    out: list[list[Unit]] = []
    for u in units:
        last = out[-1][-1] if out else None
        # a corrected caption is a line the user (or agent) wrote: it stands alone
        if (last and not last.hard_end and not last.fixed and not u.fixed
                and u.start - last.end < RUN_GAP and not has(last.mark, "。．")
                and source(u.words[0]) == source(last.words[-1])):
            out[-1].append(u)
        else:
            out.append([u])
    return out


def word_boundaries(text: str, cut=None, terms: tuple[str, ...] = ()) -> set[int]:
    """Character offsets in `text` where a word ends (jieba when available).

    Glossary terms (place names …) are never broken, whatever jieba thinks."""
    return set(_known_boundaries(text, terms) if cut is None else _boundaries(text, cut, terms))


@lru_cache(maxsize=20000)
def _known_boundaries(text: str, terms: tuple[str, ...]) -> frozenset[int]:
    """Kept, because changing one caption builds them all again and the others say the same as before."""
    return frozenset(_boundaries(text, None, terms))


def _boundaries(text: str, cut, terms: tuple[str, ...]) -> set[int]:
    if cut is None:
        cut = _jieba_cut()
        if cut is None:  # pragma: no cover - jieba is a script dependency
            return set(range(len(text) + 1))
        simp = to_simplified(text)
        if len(simp) == len(text):            # jieba's dictionary is Simplified
            text = simp
    pos, out = 0, {0}
    for tok in cut(text):
        pos += len(tok)
        out.add(pos)
    for term in terms:
        for t in {term, to_simplified(term)}:
            k = text.find(t)
            while t and k >= 0:
                out -= set(range(k + 1, k + len(t)))
                out |= {k, k + len(t)}
                k = text.find(t, k + 1)
    return out


def _jieba_cut():
    """jieba.lcut, or None without jieba. jieba's source has invalid escape sequences
    ("\\d" in plain strings): Python ≥ 3.12 prints a SyntaxWarning for each whenever it
    compiles them (every run where the .pyc can't be cached), which buries the script's
    own output — so they are silenced for the import only."""
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        warnings.simplefilter("ignore", DeprecationWarning)
        try:
            import jieba  # type: ignore
        except ImportError:
            return None
    jieba.setLogLevel(60)
    return jieba.lcut


_T2S = None


def to_simplified(text: str) -> str:
    global _T2S
    if _T2S is None:
        try:
            from opencc import OpenCC  # type: ignore
            _T2S = OpenCC("t2s").convert
        except ImportError:  # pragma: no cover
            _T2S = str
    return _T2S(text)


@dataclass
class Draft:
    units: list[Unit]
    text: str = ""
    corrections: list[str] = field(default_factory=list)


def join(units: list[Unit], punctuation: str) -> str:
    """Caption text for consecutive units: clause breaks become spaces (or marks)."""
    parts: list[str] = []
    for k, u in enumerate(units):
        if k:
            prev = units[k - 1]
            brk = _break_between(prev, u)
            parts.append(_sep(prev, u, brk, punctuation))
        parts.append(u.text)
    text = "".join(parts)
    last = units[-1]
    if has(last.mark, KEEP_MARKS) and not last.fixed:
        text += _mark(last.mark, last.text)
    elif not last.fixed and _ends_question(last.text):
        text += "？" if is_cjk(last.text[-1]) else "?"
    return text.strip()


def _break_between(a: Unit, b: Unit) -> bool:
    if has(a.mark, CLAUSE_MARKS + KEEP_MARKS):
        return True
    if not a.word_end and not (a.fixed or b.fixed):
        return False
    g = effective_gap(a, b)
    return g >= CLAUSE_GAP or (g >= 0.15 and b.text.startswith(CONJUNCTIONS))


def _ends_question(t: str) -> bool:
    return t.endswith(QUESTION_END)


def _mark(m: str, before: str) -> str:
    cjk = bool(before) and is_cjk(before[-1])
    return {"?": "？", "!": "！"}.get(m, m) if cjk else {"？": "?", "！": "!"}.get(m, m)


def _sep(a: Unit, b: Unit, brk: bool, punctuation: str) -> str:
    latin_a = bool(a.text) and not is_cjk(a.text[-1])
    latin_b = bool(b.text) and not is_cjk(b.text[0])
    if a.fixed or b.fixed:
        return " " if (latin_a and latin_b) or brk else ""
    if a.text[-1:].isdigit() and b.text.upper() in UNITS and not has(a.mark, CLAUSE_MARKS + KEEP_MARKS):
        return ""                       # "0.2K", "959M", "30%"
    if latin_a and latin_b:             # English keeps its own punctuation
        m = a.mark if has(a.mark, ",.?!") else {"，": ",", "。": ".", "？": "?", "！": "!", "、": ","}.get(a.mark, "")
        return m + " "
    if not brk:
        return ""
    if has(a.mark, KEEP_MARKS):
        return _mark(a.mark, a.text) + ("" if is_cjk(a.text[-1]) else " ")   # ？！ need no space after
    if latin_a:                         # English clause before Chinese: keep a comma
        return ", "
    if _ends_question(a.text):
        return "？" if punctuation != "none" else " "
    if punctuation == "full":
        return "，"
    return " "


def segment_run(run: list[Unit], max_chars: float, punctuation: str, cuts: list[float],
                boundaries=None, terms: tuple[str, ...] = ()) -> list[list[Unit]]:
    """Split one run of speech into captions of at most `max_chars`."""
    if not run:
        return []
    raw = "".join(u.text for u in run)
    wb = word_boundaries(raw, terms=terms) if boundaries is None else boundaries(raw)
    ends, pos = [], 0
    for u in run:
        pos += len(u.text)
        ends.append(pos)
        u.word_end = pos in wb
    n = len(run)
    INF = float("inf")
    best = [0.0] + [INF] * n
    back = [0] * (n + 1)
    for j in range(1, n + 1):
        for i in range(j - 1, -1, -1):
            text = join(run[i:j], punctuation)
            w = width(text)
            if w > max_chars and j - i > 1:
                break
            cost = best[i] + _cue_cost(run, i, j, w, max_chars, wb, ends, cuts)
            if cost < best[j]:
                best[j], back[j] = cost, i
    out, j = [], n
    while j > 0:
        i = back[j]
        out.append(run[i:j])
        j = i
    return out[::-1]


def _single(text: str, wb: set[int], end: int) -> bool:
    """The last character of the unit is a one-character word (per the word boundaries)."""
    return (end - 1) in wb or len(text) == 1


def _cue_cost(run, i, j, w, max_chars, wb, ends, cuts) -> float:
    cost = 1.0                                   # every extra caption costs a little
    if w > max_chars:                            # a single over-long unit (a long fix)
        cost += 50
    cost += 2.0 * ((max_chars - w) / max_chars) ** 2
    if w < 4 and not (i == 0 and j == len(run)):
        cost += 2.5
    if j < len(run):                             # quality of the break after unit j-1
        a, b = run[j - 1], run[j]
        g = effective_gap(a, b)
        if ends[j - 1] not in wb and not (a.fixed or b.fixed):
            cost += 12                           # would split a Chinese word
        if a.mark:
            cost -= 2.0
        cost -= min(g, 0.7) * 5
        if b.text.startswith(CONJUNCTIONS):
            cost -= 1.0
        if a.text.endswith(CONJUNCTIONS) and not a.mark:
            cost += 2.5                          # a line should not end on "然後"
        if g < 0.3 and not a.mark and not a.fixed and a.text[-1:] in LEAN_FORWARD and _single(a.text, wb, ends[j - 1]):
            cost += 3.0                          # …走快一點才 / 有機會
        if not b.fixed and b.text[:1] in LEAN_BACK and g < 0.3:
            cost += 3.0                          # … / 的地方
        if g < 0.1 and not a.mark and not b.text.startswith(CONJUNCTIONS):
            cost += 2.5                          # mid-phrase
        mid = (a.end + b.start) / 2
        k = bisect.bisect_left(cuts, mid)
        if any(abs(c - mid) <= 0.25 for c in cuts[max(0, k - 1):k + 1]):
            cost -= 0.8                          # the picture changes here too
    return cost


# ------------------------------------------------------------------ cues

def expand_fixed(u: Unit, max_chars: float) -> list[Unit]:
    """A corrected unit written with ' / ', or longer than a line: split it, timing by length."""
    parts = [p.strip() for p in re.split(r"\s*/\s*", u.text) if p.strip()]
    if len(parts) == 1 and width(parts[0]) > max_chars:
        parts = _wrap(parts[0], max_chars)
    if len(parts) <= 1:
        return [u]
    total = sum(width(p) for p in parts)
    out, acc, k0 = [], 0.0, 0
    n = len(u.words)
    for p_i, p in enumerate(parts):
        acc += width(p)
        k1 = n if p_i == len(parts) - 1 else max(k0 + 1, min(n - (len(parts) - 1 - p_i), round(n * acc / total)))
        out.append(Unit(u.words[k0:k1], p, correction=u.correction, fixed=True, hard_end=p_i < len(parts) - 1))
        k0 = k1
    return [x for x in out if x.words]


def _wrap(text: str, max_chars: float) -> list[str]:
    tokens = re.split(r"(\s+)", text)
    lines, cur = [], ""
    for t in tokens:
        if width((cur + t).strip()) <= max_chars or not cur.strip():
            cur += t
        else:
            lines.append(cur.strip())
            cur = t
    if cur.strip():
        lines.append(cur.strip())
    final = []
    for ln in lines:                      # no spaces to wrap at: cut by width
        while width(ln) > max_chars:
            k, w = 0, 0.0
            while k < len(ln) and w + width(ln[k]) <= max_chars:
                w += width(ln[k])
                k += 1
            final.append(ln[:k])
            ln = ln[k:].lstrip()
        if ln:
            final.append(ln)
    return final


def make_cues(words: list[dict], corrections: list[dict], cuts: list[float], settings: dict,
              duration: float | None = None, boundaries=None, terms: tuple[str, ...] = ()
              ) -> tuple[list[dict], list[dict]]:
    """Mapped words → caption cues `{id, start, end, text, words, clips, correction?, low}`."""
    st, cuts = {**DEFAULTS, **(settings or {})}, sorted(cuts)
    units, unmatched = build_units(words, corrections, st["drop_fillers"])
    expanded: list[Unit] = []
    for u in units:
        expanded.extend(expand_fixed(u, st["max_chars"]) if u.fixed else [u])
    groups: list[list[Unit]] = []
    for r in runs(expanded):
        groups.extend(segment_run(r, st["max_chars"], st["punctuation"], cuts, boundaries, terms))
    cues = []
    for g in groups:
        text = join(g, st["punctuation"])
        if not text:
            continue
        ws = [w for u in g for w in u.words]
        cue = {"start": g[0].start, "end": g[-1].end, "text": text, "words": [w["id"] for w in ws],
               "clips": list(dict.fromkeys(w.get("clip") for w in ws if w.get("clip")))}
        corr = [u.correction for u in g if u.correction]
        if corr:
            cue["correction"] = corr[0]
        probs = [w["prob"] for w in ws if w.get("prob") is not None]
        cue["low"] = bool(probs) and not corr and (sum(probs) / len(probs) < LOW_MEAN or min(probs) < LOW_MIN)
        cues.append(cue)
    cues.sort(key=lambda c: c["start"])
    time_cues(cues, duration)
    for k, c in enumerate(cues, 1):
        c["id"] = f"k{k:04d}"
    return cues, unmatched


def keep_ids(cues: list[dict], previous: list[dict]) -> None:
    """Give each caption the id it had in the previous build, so ids the user already knows
    ("k0066") keep pointing at the same line after a caption is removed, split or re-cut.
    Of the old captions sharing source words with it, a caption takes the nearest in time (so the
    first piece of a split keeps the id, and a teaser bite and its repeat keep theirs); new
    captions get numbers after the highest one."""
    if not previous:
        return
    having: dict[str, list[int]] = {}
    for k, p in enumerate(previous):
        for w in set(p["words"]):
            having.setdefault(w, []).append(k)
    pairs = sorted(((-abs(c["start"] - previous[k]["start"]), shared, -n, previous[k]["id"])
                    for n, c in enumerate(cues)
                    for k, shared in Counter(k for w in set(c["words"]) for k in having.get(w, ())).items()), reverse=True)
    given: dict[int, str] = {}
    used: set[str] = set()
    for _, _, n, pid in pairs:
        n = -n
        if n not in given and pid not in used:
            given[n] = pid
            used.add(pid)
    top = max(int(p["id"][1:]) for p in previous)
    for n, c in enumerate(cues):
        if n in given:
            c["id"] = given[n]
        else:
            top += 1
            c["id"] = f"k{top:04d}"


def time_cues(cues: list[dict], duration: float | None) -> None:
    """Linger after speech, keep a minimum time on screen, close flicker gaps, never overlap."""
    for k, c in enumerate(cues):
        nxt = cues[k + 1]["start"] if k + 1 < len(cues) else (duration if duration else c["end"] + 5)
        limit = nxt - FRAME
        end = max(c["end"] + LINGER, c["start"] + MIN_DUR)
        if nxt - end < FLICKER_GAP:
            end = limit
        c["end"] = round(max(min(end, limit), c["start"] + 0.2), 3)
        c["start"] = round(c["start"], 3)
        if duration:
            c["end"] = min(c["end"], round(duration, 3))


def cps(cue: dict) -> float:
    chars = sum(1 for ch in cue["text"] if is_cjk(ch)) + \
        0.5 * sum(1 for ch in cue["text"] if ch.isalnum() and not is_cjk(ch))
    return chars / max(cue["end"] - cue["start"], 0.01)


def crosses_cut(cue: dict, cuts: list[float], margin: float = 0.3) -> float | None:
    for c in cuts:
        if cue["start"] + margin < c < cue["end"] - margin:
            return c
    return None
