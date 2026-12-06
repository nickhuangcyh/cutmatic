"""Backend-independent clean-up of raw speech-to-text output.

Pure functions (plus OpenCC) so they are unit-tested in the repo's tests/ folder:
  * to_traditional  — Simplified -> Taiwan Traditional (OpenCC s2twp), word timing preserved
  * drop_hallucinations — Whisper's well-known inventions on silence / music
  * flag_segments   — filler words, stutters, low confidence
  * flag_retakes    — earlier attempts of a line the speaker said again later
"""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

# Phrases Whisper is known to invent over silence, music or wind (it learned them from
# subtitle credits in its training data). Matched after punctuation is stripped.
HALLUCINATIONS = [
    "字幕由amara.org社區提供", "字幕由amara.org社区提供", "請不吝點贊訂閱轉發打賞支持明鏡與點點欄目",
    "请不吝点赞订阅转发打赏支持明镜与点点栏目", "優優獨播劇場", "优优独播剧场", "謝謝觀看", "谢谢观看",
    "感謝觀看", "感谢观看", "訂閱我的頻道", "订阅我的频道", "字幕志願者", "字幕志愿者", "中文字幕",
    "thank you for watching", "thanks for watching", "please subscribe", "subtitles by the amara.org community",
    "ご視聴ありがとうございました",
]

# Short lines Whisper produces from noise. Real speech can say them too, so they are only
# dropped together with a very low word confidence (or no voice activity, see vad.py).
STOCK_PHRASES = {
    "thankyou", "thanks", "thankyouverymuch", "amen", "you", "bye", "byebye", "okay", "ok",
    "謝謝", "谢谢", "謝謝大家", "谢谢大家", "謝謝收看", "嗯", "好", "拜拜",
}

FILLERS = {
    "zh": {"嗯", "呃", "欸", "誒", "額", "额", "那個", "那个", "就是", "然後", "然后", "對", "对"},
    "en": {"um", "uh", "erm", "er", "ah", "hmm", "mm", "like", "you know"},
    "ja": {"えーと", "えっと", "あの", "その", "えー", "まあ"},
}
# Fillers that are also real words: only count them when they stand alone as a whole segment
# or repeat — "就是這裡", "那個步道" are not fillers.
_WEAK_FILLERS = {"那個", "那个", "就是", "然後", "然后", "對", "对", "like", "you know", "その", "まあ"}
# Sentence particles carry the speaker's tone ("這邊超陡啊", "好喔") — cutting them out of the
# audio leaves an audible jump. They are fillers only as a hesitation: a segment on their own,
# or opening one with a pause after.
PARTICLES = {"啊", "阿", "哦", "喔", "噢", "耶", "啦", "呀", "吧", "欸"}
PARTICLE_PAUSE = 0.3
# A repeated CJK character said in one breath is a word ("散步步道", "走走", "慢慢"), not a
# stutter; a restart has a gap ("我… 我們") or comes three times ("我我我").
STUTTER_GAP = 0.2

_PUNCT = re.compile(r"[\s\W_]+", re.UNICODE)


def norm(text: str) -> str:
    """Lower-case, strip punctuation and spaces, NFKC — for comparisons only."""
    return _PUNCT.sub("", unicodedata.normalize("NFKC", text).lower())


# ---------------------------------------------------------------- Traditional Chinese

_converters: dict[str, object] = {}


def _cc(config: str):
    if config not in _converters:
        from opencc import OpenCC
        _converters[config] = OpenCC(config)
    return _converters[config]


# Taiwan everyday usage prefers 台 over the formal 臺 that OpenCC's s2twp produces.
TW_PREFER = {"臺": "台"}
_FULLWIDTH = {",": "，", "?": "？", "!": "！", ":": "：", ";": "；"}
_CJK = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")


def has_cjk(text: str) -> bool:
    return bool(_CJK.search(text))


def zh_punct(words: list[str]) -> list[str]:
    """ASCII , ? ! : ; next to Chinese characters -> full-width (captions read better)."""
    out = []
    for i, w in enumerate(words):
        chars = list(w)
        for j, ch in enumerate(chars):
            if ch in _FULLWIDTH:
                before = "".join(words[:i]) + w[:j]
                after = w[j + 1:] + "".join(words[i + 1:])
                if (before and has_cjk(before[-1])) or (after and has_cjk(after[:1])):
                    chars[j] = _FULLWIDTH[ch]
        out.append("".join(chars))
    return out


def protect_terms(original: list[str], converted: list[str], terms: list[str]) -> list[str]:
    """Undo conversion inside glossary terms: the user's spelling of a name always wins."""
    if not terms:
        return converted
    joined_o, joined_c = "".join(original), "".join(converted)
    if len(joined_o) != len(joined_c):
        return converted
    chars = list(joined_c)
    for term in terms:
        start = 0
        conv_term = _cc("s2twp").convert(term)
        while True:
            k = joined_c.find(conv_term, start) if conv_term else -1
            if k < 0:
                break
            chars[k:k + len(term)] = list(term) if len(term) == len(conv_term) else chars[k:k + len(term)]
            start = k + len(conv_term)
    out, i = [], 0
    joined = "".join(chars)
    for w in converted:
        out.append(joined[i:i + len(w)])
        i += len(w)
    return out


def to_traditional(words: list[str], config: str = "s2twp", terms: list[str] | None = None,
                   prefer: dict[str, str] | None = None) -> list[str]:
    """Simplified/mixed -> Taiwan Traditional, keeping glossary spellings and everyday 台."""
    prefer = TW_PREFER if prefer is None else prefer
    conv = _to_traditional(words, config)
    if prefer:
        conv = ["".join(prefer.get(ch, ch) for ch in w) for w in conv]
    return protect_terms(words, conv, terms or [])


def _to_traditional(words: list[str], config: str = "s2twp") -> list[str]:
    """Convert a segment's words to Taiwan Traditional without breaking word timing.

    s2twp also swaps vocabulary (软件 -> 軟體), which works best on the whole sentence.
    If the converted sentence keeps its length, slice it back onto the original words;
    otherwise (a phrase changed length, e.g. U盘 -> 隨身碟) fall back to converting each
    word on its own with character-level s2tw.
    """
    joined = "".join(words)
    conv = _cc(config).convert(joined)
    if len(conv) == len(joined):
        out, i = [], 0
        for w in words:
            out.append(conv[i:i + len(w)])
            i += len(w)
        return out
    return [_cc("s2tw").convert(w) for w in words]


# ---------------------------------------------------------------- hallucinations

def is_hallucination(seg: dict, expect_cjk: bool = False) -> str | None:
    """Return a reason string if this segment is probably invented, else None."""
    t = norm(seg.get("text", ""))
    if not t:
        return "empty"
    for h in HALLUCINATIONS:
        hn = norm(h)
        if hn and (t == hn or (hn in t and len(t) <= len(hn) + 4)):
            return f"known hallucination phrase ({h})"
    words = seg.get("words") or []
    probs = [w["prob"] for w in words if w.get("prob") is not None]
    if expect_cjk and not has_cjk(seg.get("text", "")) and probs and sum(probs) / len(probs) < 0.5:
        return "no Chinese characters in a Chinese clip, low confidence"
    if t in STOCK_PHRASES and probs and min(probs) < 0.25:
        return f"stock phrase with low confidence ({seg.get('text', '').strip()})"
    if (seg.get("no_speech_prob") or 0) > 0.6 and (seg.get("avg_logprob") or 0) < -1.0:
        return "no speech detected and low confidence"
    if (seg.get("compression_ratio") or 0) > 2.4:
        return "repetition loop"
    if len(words) >= 3:
        span = words[-1]["end"] - words[0]["start"]
        if span > 0 and len(t) / span > 12:  # > 12 characters per second is not human speech
            return "impossibly fast speech"
    return None


def drop_hallucinations(segments: list[dict], expect_cjk: bool = False) -> tuple[list[dict], list[dict]]:
    kept, dropped = [], []
    prev = None
    for seg in segments:
        reason = is_hallucination(seg, expect_cjk)
        if not reason and prev is not None and norm(seg["text"]) == norm(prev["text"]) and len(norm(seg["text"])) > 6:
            reason = "identical to previous segment"
        if reason:
            dropped.append({**seg, "dropped_reason": reason})
        else:
            kept.append(seg)
            prev = seg
    return kept, dropped


# ---------------------------------------------------------------- flags

def lang_key(language: str) -> str:
    return (language or "").split("-")[0].lower()


def flag_segments(segments: list[dict], language: str, low_conf: float = 0.45) -> None:
    """Add `flags` and per-word `filler` / `stutter` markers in place.

    The flags decide what an editor cuts out of the audio, so they lean towards keeping:
    a missed stutter is a small blemish, a wrongly cut syllable is a jump in the voice."""
    fillers = FILLERS.get(lang_key(language), set()) | FILLERS["en"]
    for seg in segments:
        flags = set(seg.get("flags", []))
        words = seg.get("words", [])
        nt = [norm(w["text"]) for w in words]
        spoken = [k for k, x in enumerate(nt) if x]
        for i, w in enumerate(words):
            t = nt[i]
            if not t:
                continue
            alone = len(spoken) == 1
            repeated = (i > 0 and nt[i - 1] == t) or (i + 1 < len(nt) and nt[i + 1] == t)
            if t in PARTICLES:
                nxt = next((words[k] for k in spoken if k > i), None)
                opens = i == spoken[0] and nxt is not None and _gap(w, nxt) >= PARTICLE_PAUSE
                if alone or opens:
                    w["filler"] = True
                    flags.add("filler")
            elif t in fillers and (t not in _WEAK_FILLERS or alone or repeated):
                w["filler"] = True
                flags.add("filler")
            elif i > 0 and t == nt[i - 1] and len(t) <= 4 and _is_stutter(words, nt, i):
                w["stutter"] = True
                flags.add("stutter")
        probs = [w.get("prob") for w in words if w.get("prob") is not None]
        if probs and sum(probs) / len(probs) < low_conf:
            flags.add("low_confidence")
        if flags:
            seg["flags"] = sorted(flags)


def _gap(a: dict, b: dict) -> float:
    return float(b.get("start", 0)) - float(a.get("end", 0))


def _is_cjk(t: str) -> bool:
    return any("\u3040" <= ch <= "\u9fff" or "\uac00" <= ch <= "\ud7af" for ch in t)


def _is_stutter(words: list[dict], nt: list[str], i: int) -> bool:
    """words[i] repeats words[i-1]. Latin: always a stutter ("the the"). CJK: only with a gap
    or a third time — otherwise it is reduplication or the inside of a word."""
    t = nt[i]
    if not _is_cjk(t):
        return True
    if _gap(words[i - 1], words[i]) >= STUTTER_GAP:
        return True
    return (i > 1 and nt[i - 2] == t) or (i + 1 < len(nt) and nt[i + 1] == t)


def flag_retakes(segments: list[dict], window: float = 90.0, threshold: float = 0.6, min_chars: int = 4) -> None:
    """Mark a segment as `retake_candidate` when a later segment repeats it.

    Vloggers often restart a line ("今天我們要去— 今天我們要去爬山"). The usual
    editing rule is to keep the *last* take, so earlier near-duplicates are flagged
    with `retake_of` pointing at the later segment. Segments must carry `media` and
    `abs_start` (seconds on a shared clock) so retakes across consecutive clips are found.
    """
    for i, a in enumerate(segments):
        na = norm(a["text"])
        if len(na) < min_chars:
            continue
        for b in segments[i + 1:]:
            if b["abs_start"] - a["abs_start"] > window:
                break
            nb = norm(b["text"])
            if len(nb) < min_chars:
                continue
            # compare a with the start of b (a restart is usually a prefix of the final take)
            ratio = SequenceMatcher(None, na, nb[:max(len(na), int(len(na) * 1.3))]).ratio()
            if ratio >= threshold:
                a.setdefault("flags", [])
                if "retake_candidate" not in a["flags"]:
                    a["flags"] = sorted({*a["flags"], "retake_candidate"})
                a["retake_of"] = b["id"]
                break


# ---------------------------------------------------------------- re-segmentation

_SENT_END = ("。", "！", "？", "!", "?", ".", "…")
_SOFT_END = ("，", ",", "、", "；", ";", "：", ":")


def resegment(words: list[dict], pause: float = 0.6, soft_after: float = 8.0, hard_after: float = 15.0) -> list[list[dict]]:
    """Split a clip's words into sentence-sized groups, whatever the backend's segmentation was.

    Breaks after sentence-ending punctuation, at pauses longer than `pause`, after a comma
    once a group is longer than `soft_after` seconds, and anywhere past `hard_after`.
    Sentence-sized units are what the director picks from and what captions are built on.
    """
    groups, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        length = w["end"] - cur[0]["start"]
        t = w["text"].rstrip()
        gap = (nxt["start"] - w["end"]) if nxt else 0.0
        # Whisper sometimes drops punctuation for long stretches; then a short breath is the cue.
        brk = (nxt is None or t.endswith(_SENT_END) or gap > pause
               or (length > soft_after and (t.endswith(_SOFT_END) or gap > 0.2)) or length > hard_after)
        if brk:
            groups.append(cur)
            cur = []
    return groups
