"""YouTube metadata (pure): chapters from the scenes, the description composed from its parts,
and YouTube's limits checked. No I/O — metadata.py reads and writes the files."""

from __future__ import annotations

import math
import re
import unicodedata

from editkit.digest import fmt_time

TITLE_MAX = 100              # characters (YouTube rejects longer)
TITLE_SHOWN = 70             # display columns (CJK = 2) before search results and phones cut it off
DESCRIPTION_MAX = 5000       # bytes, UTF-8
TAGS_MAX = 500               # characters, counted YouTube's way
HASHTAGS_MAX = 15            # more and YouTube ignores every hashtag of the video
HASHTAGS_SHOWN = 3           # the first 3 show above the title
CHAPTER_MIN = 10.0           # s, YouTube's shortest chapter
CHAPTERS_MIN = 3             # fewer and YouTube shows no chapters
ANGLE = re.compile(r"[<>]")

CATEGORIES = {
    "1": "Film & Animation", "2": "Autos & Vehicles", "10": "Music", "15": "Pets & Animals", "17": "Sports",
    "19": "Travel & Events", "20": "Gaming", "22": "People & Blogs", "23": "Comedy", "24": "Entertainment",
    "25": "News & Politics", "26": "Howto & Style", "27": "Education", "28": "Science & Technology",
    "29": "Nonprofits & Activism",
}

# Headings inside the composed description, by the first part of the language code.
HEADINGS = {
    "zh": {"chapters": "章節", "credits": "配樂"},
    "ja": {"chapters": "チャプター", "credits": "使用楽曲"},
    "ko": {"chapters": "챕터", "credits": "음악"},
    "es": {"chapters": "Capítulos", "credits": "Música"},
    "fr": {"chapters": "Chapitres", "credits": "Musique"},
    "de": {"chapters": "Kapitel", "credits": "Musik"},
}
DEFAULT_HEADINGS = {"chapters": "Chapters", "credits": "Music"}


def headings(lang: str) -> dict:
    return HEADINGS.get((lang or "").split("-")[0].lower(), DEFAULT_HEADINGS)


def width(s: str) -> int:
    """Display columns: CJK and other wide characters count 2."""
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)


def tags_length(tags: list[str]) -> int:
    """YouTube's count: a tag with a space is quoted (+2), tags are joined by commas."""
    return sum(len(t) + (2 if " " in t else 0) for t in tags) + max(0, len(tags) - 1)


def scene_list(timeline: dict, spans: dict) -> list[dict]:
    """Scenes on the timeline, in output order: [{id, title, start, end}]."""
    rows = [{"id": s["id"], "title": s.get("title", ""), "start": spans[s["id"]][0], "end": spans[s["id"]][1]}
            for s in timeline.get("scenes", []) if s["id"] in spans]
    return sorted(rows, key=lambda r: r["start"])


def propose_chapters(scenes: list[dict]) -> list[dict]:
    """Chapters from scenes: one per scene, a scene shorter than CHAPTER_MIN joins the chapter
    before it (the opening teaser joins the next one, so the first chapter starts at 0:00)."""
    out: list[dict] = []
    pending: list[str] = []                       # short scenes before the first chapter
    for s in scenes:
        short = s["end"] - s["start"] < CHAPTER_MIN
        if short and out:
            out[-1]["scenes"].append(s["id"])
            out[-1]["end"] = s["end"]
        elif short:
            pending.append(s["id"])
        else:
            out.append({"scene": s["id"], "title": s["title"], "start": s["start"], "end": s["end"],
                        "scenes": pending + [s["id"]]})
            pending = []
    if pending:                                   # everything was short
        if out:
            out[-1]["scenes"] += pending
        else:
            out.append({"scene": pending[0], "title": scenes[0]["title"], "start": scenes[0]["start"],
                        "end": scenes[-1]["end"], "scenes": pending})
    if out:
        out[0]["start"] = 0.0
    return out


def chapter_times(wanted: list[dict], scenes: list[dict]) -> tuple[list[dict], list[str]]:
    """The agent's chapters ([{scene, title}]) placed on the film: ([{at, time, title, scenes}], errors).
    A chapter runs from its scene's start (the first from 0:00) until the next listed scene."""
    if not wanted:
        return [], []
    order = {s["id"]: i for i, s in enumerate(scenes)}
    errors = []
    for w in wanted:
        if w["scene"] not in order:
            errors.append(f"chapter '{w['title']}': scene {w['scene']} is not on the timeline")
    if errors:
        return [], errors
    idx = [order[w["scene"]] for w in wanted]
    if idx != sorted(idx) or len(set(idx)) != len(idx):
        return [], ["chapters must follow the film's scene order, one scene each"]
    end = scenes[-1]["end"]
    out = []
    for k, (w, i) in enumerate(zip(wanted, idx)):
        j = idx[k + 1] if k + 1 < len(idx) else len(scenes)
        at = 0.0 if k == 0 else scenes[i]["start"]
        until = scenes[j]["start"] if j < len(scenes) else end
        whole = 0 if k == 0 else math.floor(at + 0.5)
        out.append({"at": round(at, 3), "time": fmt_time(whole), "title": w["title"].strip(),
                    "scenes": [s["id"] for s in scenes[i if k else 0:j]], "_len": until - at, "_whole": whole})
    for a, b in zip(out, out[1:]):
        if b["_whole"] - a["_whole"] < CHAPTER_MIN:
            errors.append(f"chapter '{a['title']}' ({a['time']}) is shorter than {CHAPTER_MIN:g} s — "
                          f"join it with the next one (drop '{b['title']}' or start it later)")
    if out and out[-1]["_len"] < CHAPTER_MIN:
        errors.append(f"the last chapter '{out[-1]['title']}' is shorter than {CHAPTER_MIN:g} s — join it to the one before")
    if len(out) < CHAPTERS_MIN:
        errors.append(f"{len(out)} chapter(s): YouTube needs at least {CHAPTERS_MIN} to show any — "
                      f"list more, or set description.chapters to false")
    for c in out:
        if not c["title"]:
            errors.append(f"chapter at {c['time']} has no title")
        c.pop("_len")
        c.pop("_whole")
    return out, errors


def compose(parts: dict, chapters: list[dict], credits: str, footer: str, hashtags: list[str], lang: str,
            flags: dict) -> str:
    """The description as YouTube will show it."""
    h = headings(lang)
    blocks = [parts.get("hook", "").strip(), parts.get("body", "").strip()]
    if flags.get("chapters", True) and chapters:
        blocks.append("\n".join([h["chapters"]] + [f"{c['time']} {c['title']}" for c in chapters]))
    if flags.get("credits", True) and credits.strip() and credits.strip() != "(no credit needed)":
        blocks.append(f"{h['credits']}\n{credits.strip()}")
    if flags.get("footer", True) and footer.strip():
        blocks.append(footer.strip())
    if hashtags:
        blocks.append(" ".join(hashtags))
    return "\n\n".join(b for b in blocks if b) + "\n"


def norm_hashtag(t: str) -> str:
    t = t.strip()
    return t if t.startswith("#") else f"#{t}"


def check_text(title: str, description: str, where: str = "") -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    pre = f"{where}: " if where else ""
    if not title.strip():
        errors.append(f"{pre}no title")
    if len(title) > TITLE_MAX:
        errors.append(f"{pre}title is {len(title)} characters — YouTube allows {TITLE_MAX}")
    elif width(title) > TITLE_SHOWN:
        warnings.append(f"{pre}title is {width(title)} columns wide: search and phones show about {TITLE_SHOWN} — "
                        "keep the words that sell it at the front")
    if ANGLE.search(title) or ANGLE.search(description):
        errors.append(f"{pre}'<' or '>' in the title or description — YouTube rejects them")
    n = len(description.encode("utf-8"))
    if n > DESCRIPTION_MAX:
        errors.append(f"{pre}description is {n} bytes — YouTube allows {DESCRIPTION_MAX} (shorten the body)")
    return errors, warnings


def check_tags(tags: list[str], hashtags: list[str]) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    n = tags_length(tags)
    if n > TAGS_MAX:
        errors.append(f"tags are {n} characters counted YouTube's way — the limit is {TAGS_MAX}; drop the weakest")
    if any(ANGLE.search(t) or "," in t for t in tags):
        errors.append("a tag holds '<', '>' or ',' — YouTube rejects it")
    if len(tags) < 5:
        warnings.append(f"only {len(tags)} tag(s): add the place names, the activity and common misspellings")
    if len(hashtags) > HASHTAGS_MAX:
        errors.append(f"{len(hashtags)} hashtags: with more than {HASHTAGS_MAX} YouTube ignores all of them")
    bad = [h for h in hashtags if re.search(r"\s", h.strip()) or len(h.strip()) < 2]
    if bad:
        errors.append(f"hashtags cannot hold spaces: {', '.join(bad)}")
    return errors, warnings
