"""Engagement texts for a published vlog: a pinned comment, a community-post quiz whose answers
are facts from the film (each with the time it is said) and a poll. The agent writes the words in
`.edit/publish/engage.json`; this checks them and writes `engage.md` for the user to paste by hand
(YouTube's API cannot create community posts).

    metadata.py engage prepare   start engage.json; list chapters and fact-like captions with times
    (the quiz and the poll are optional; the pinned comment is the one text every video gets)
    metadata.py engage check     check the rules; write .edit/publish/engage.md
"""

from __future__ import annotations

import re
import unicodedata
from datetime import UTC, datetime

from editkit import avoid, digest, timemap
from editkit.jsonio import read_json, write_json
from editkit.paths import Workspace

QUIZ_MIN, QUIZ_MAX = 2, 3
OPTIONS = 3
POLL_MIN, POLL_MAX = 2, 4
PINNED_MAX = 150             # characters: a pinned comment is read at a glance under the video
TIME = re.compile(r"(?<![\d:])(?:\d+:)?\d{1,2}:\d{2}(?![\d:])")
NEAR = 10.0                  # s: a caption this close to an answer's time may hold its keywords
LETTERS = "ABC"

# Captions that likely state a fact a quiz can ask about: numbers, names and their reasons.
FACT = re.compile(r"\d|[一二三四五六七八九十百千萬两兩幾]+\s*(度|公尺|米|公里|小時|分鐘|年|座|隻|頭|個|K|k)"
                  r"|為什麼|为什么|因為|因为|所以|之所以|得名|叫做|舊稱|旧称|後代|后代|海拔|溫度|温度|歷史|历史")


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def path(ws: Workspace):
    return ws.publish_dir / "engage.json"


def template() -> dict:
    quiz = [{"question": "", "options": [""] * OPTIONS, "answer": "", "at": "", "keywords": [], "explain": ""}
            for _ in range(QUIZ_MAX)]
    return {"version": 1, "pinned_comment": "", "quiz": quiz,
            "poll": {"question": "", "options": []}, "notes": ""}


def parse_at(v) -> float | None:
    """m:ss, h:mm:ss or seconds → seconds; None if it can't be read."""
    if isinstance(v, bool):
        return None
    if isinstance(v, int | float):
        return float(v)
    s = str(v or "").strip()
    if re.fullmatch(r"\d+(\.\d+)?", s):
        return float(s)
    m = re.fullmatch(r"(?:(\d+):)?(\d{1,2}):(\d{2})", s)
    if not m:
        return None
    return int(m[1] or 0) * 3600 + int(m[2]) * 60 + int(m[3])


def ends_with_question(text: str) -> bool:
    """Ends with ? or ？, allowing emoji and spaces after it."""
    t = text.rstrip()
    while t and (t[-1].isspace() or unicodedata.category(t[-1]) in ("So", "Sk", "Mn", "Cf")):
        t = t[:-1]
    return t.endswith(("?", "？"))


def candidates(cues: list[dict]) -> list[dict]:
    return [c for c in cues if FACT.search(c["text"])]


def public_texts(e: dict) -> list[tuple[str, str]]:
    """Every text viewers will read, with where it is."""
    out = [("pinned_comment", e.get("pinned_comment") or "")]
    for i, q in enumerate(e.get("quiz") or [], 1):
        out += [(f"quiz {i} question", q.get("question") or ""), (f"quiz {i} explain", q.get("explain") or "")]
        out += [(f"quiz {i} option", o) for o in q.get("options") or []]
    poll = e.get("poll") or {}
    out += [("poll question", poll.get("question") or "")] + [("poll option", o) for o in poll.get("options") or []]
    return out


def check(e: dict, duration: float, cues: list[dict], terms: list[dict] | None = None) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    errors += avoid.describe(avoid.find(public_texts(e), terms or []))
    pc = (e.get("pinned_comment") or "").strip()
    if not pc:
        errors.append("pinned_comment: empty — write the comment you will pin, ending with a question")
    elif not ends_with_question(pc):
        errors.append("pinned_comment: end it with a question (? or ？) so viewers have something to answer")
    if pc:
        if len(pc) > PINNED_MAX:
            warnings.append(f"pinned_comment: {len(pc)} characters — keep it to 2–4 short lines (≤ {PINNED_MAX}), "
                            "said the way the vlogger talks")
        if len(re.findall(r"[?？]", pc)) > 1:
            warnings.append("pinned_comment: more than one question — ask one that viewers can answer")
        if not TIME.search(pc):
            warnings.append("pinned_comment: no time in it — add one to the best moment (\"👉 11:30 …\"); "
                            "YouTube turns it into a link")
    quiz = [q for q in e.get("quiz") or [] if (q.get("question") or "").strip() or any(o.strip() for o in q.get("options") or [])]
    if quiz and not QUIZ_MIN <= len(quiz) <= QUIZ_MAX:
        errors.append(f"quiz: {len(quiz)} question(s) — write {QUIZ_MIN}–{QUIZ_MAX}, or none")
    for i, q in enumerate(quiz, 1):
        w = f"quiz {i}"
        if not (q.get("question") or "").strip():
            errors.append(f"{w}: no question")
        opts = [o.strip() for o in q.get("options") or []]
        if len(opts) != OPTIONS or not all(opts):
            errors.append(f"{w}: needs exactly {OPTIONS} options, none empty (has {len([o for o in opts if o])})")
        elif len(set(opts)) != len(opts):
            errors.append(f"{w}: two options are the same")
        ans = (q.get("answer") or "").strip()
        hits = opts.count(ans) if ans else 0
        if hits != 1:
            errors.append(f"{w}: `answer` must be exactly one of the options, written the same"
                          + (f" (\"{ans}\" is not)" if ans and not hits else ""))
        at = parse_at(q.get("at"))
        if at is None:
            errors.append(f"{w}: `at` — the film time the answer is given (m:ss) — is missing or unreadable")
            continue
        if not 0 <= at <= duration:
            errors.append(f"{w}: {digest.fmt_time(at)} is outside the film (0:00–{digest.fmt_time(duration)})")
            continue
        kws = [k.strip() for k in q.get("keywords") or [] if k.strip()]
        if not cues:
            warnings.append(f"{w}: no captions to check {digest.fmt_time(at)} against — watch it to be sure")
        elif not kws:
            warnings.append(f"{w}: no keywords — add words said where the answer is, so the time can be checked")
        else:
            near = [c for c in cues if c["start"] - NEAR <= at <= c["end"] + NEAR]
            if not any(k in c["text"] for c in near for k in kws):
                found = [c for c in cues if any(k in c["text"] for k in kws)]
                hint = f" — they are said at {', '.join(digest.fmt_time(c['start']) for c in found[:4])}" if found else ""
                warnings.append(f"{w}: no caption within {NEAR:g} s of {digest.fmt_time(at)} says "
                                f"{' / '.join(kws)}{hint}")
    spots = {[o.strip() for o in q.get("options") or []].index(q["answer"].strip()) for q in quiz
             if (q.get("answer") or "").strip() in [o.strip() for o in q.get("options") or []]}
    if len(quiz) > 1 and len(spots) == 1:
        warnings.append(f"quiz: every answer is option {LETTERS[spots.pop()]} — mix the order")
    poll = e.get("poll") or {}
    popts = [o.strip() for o in poll.get("options") or [] if o.strip()]
    if (poll.get("question") or "").strip() or popts:
        if not (poll.get("question") or "").strip():
            errors.append("poll: no question")
        if not POLL_MIN <= len(popts) <= POLL_MAX:
            errors.append(f"poll: {len(popts)} option(s) — give {POLL_MIN}–{POLL_MAX}")
    return errors, warnings


def markdown(e: dict, errors: list[str], warnings: list[str]) -> str:
    out = ["# Engagement — paste by hand", "",
           f"**Status:** {'ERRORS — fix before showing' if errors else 'ready for the user'}", "",
           "YouTube's API can't create community posts: paste these in YouTube Studio (Create → Post).", "",
           "## Pinned comment (right after publishing, then pin it)", "", "```text", (e.get("pinned_comment") or "").strip(),
           "```", ""]
    quiz = [q for q in e.get("quiz") or [] if (q.get("question") or "").strip()]
    if quiz:
        out += ["## Community post: quiz (1–2 days after release)", "",
                "A quiz post takes one question; post one per question, or all in one text post.", "", "```text"]
        for i, q in enumerate(quiz, 1):
            out.append(f"Q{i}. {q['question'].strip()}")
            out += [f"  {LETTERS[k]}. {o.strip()}" for k, o in enumerate(q.get("options") or []) if k < len(LETTERS)]
            out.append("")
        out[-1:] = ["```", "", "## Community post: answers (the next day)", "", "```text"]
        for i, q in enumerate(quiz, 1):
            opts = [o.strip() for o in q.get("options") or []]
            ans = (q.get("answer") or "").strip()
            letter = f"{LETTERS[opts.index(ans)]}. " if ans in opts and opts.index(ans) < len(LETTERS) else ""
            at = parse_at(q.get("at"))
            line = f"Q{i}: {letter}{ans}"
            if (q.get("explain") or "").strip():
                line += f" — {q['explain'].strip()}"
            if at is not None:
                line += f" ({digest.fmt_time(at)})"
            out.append(line)
        out += ["```", ""]
    poll = e.get("poll") or {}
    if (poll.get("question") or "").strip():
        out += ["## Community post: poll", "", "```text", poll["question"].strip()]
        out += [f"- {o.strip()}" for o in poll.get("options") or [] if o.strip()]
        out += ["```", ""]
    out += ["## Timing", "",
            "- Release on a Thursday or Friday evening, when people search for a weekend hike. This is a "
            "rule of thumb, not a measured fact; youtube-analytics shows when this channel's viewers watch.",
            "- Pin the comment as soon as the video is public.",
            "- Post the quiz 1–2 days after release, and the answers the next day, each with its time in the film.",
            "- Post the poll near the end of the week, or with the answers.", "",
            "## In YouTube Studio (by hand)", "",
            "- End screen: in the last 5–20 s, one video or playlist to watch next and the subscribe button, "
            "over a calm ending shot (not over talking or text).",
            "- Info cards: 0–1, only for a related video or playlist that is worth the click, at the moment it "
            "is mentioned. More cards are just noise.", ""]
    if errors or warnings:
        out += ["## Problems", ""] + [f"- ERROR {x}" for x in errors] + [f"- {x}" for x in warnings] + [""]
    return "\n".join(out)


def load_cues(ws: Workspace) -> list[dict]:
    p = ws.captions_dir / "cues.json"
    return read_json(p).get("cues", []) if p.exists() else []


def chapters(ws: Workspace, tl: dict) -> list[tuple[float, str]]:
    m = read_json(ws.metadata) if ws.metadata.exists() else {}
    got = (m.get("compiled") or {}).get("chapters")
    if got:
        return [(c["at"], c["title"]) for c in got]
    spans = timemap.scene_spans(tl)
    return sorted((spans[s["id"]][0], s.get("title", "")) for s in tl.get("scenes", []) if s["id"] in spans)


def cmd(ws: Workspace, action: str) -> int:
    tl = digest.timeline(ws)
    duration = float(tl["settings"]["duration"])
    cues = load_cues(ws)
    p = path(ws)
    if action == "prepare":
        if p.exists():
            print(f"{p.relative_to(ws.root)} exists — edit it")
        else:
            write_json(p, template(), "engage")
            print(f"wrote {p.relative_to(ws.root)} — fill pinned_comment; a quiz (2–3 questions) and a poll are optional")
        print(f"\nfilm: {digest.fmt_time(duration)}")
        print("chapters:")
        for at, title in chapters(ws, tl):
            print(f"  {digest.fmt_time(at):>7}  {title}")
        facts = candidates(cues)
        print(f"\nfact-like captions ({len(facts)} of {len(cues)}) — quiz answers come from what the film says:")
        for c in facts:
            print(f"  {digest.fmt_time(c['start']):>7}  {c['id']}  {c['text']}")
        if not cues:
            print("  (no captions yet — read .edit/publish/digest.md for what is said)")
        print("\nEach question: 3 options, `answer` = the right one, `at` = when the film says it, `keywords` = words "
              "said there. Then: metadata.py engage check")
        return 0
    if not p.exists():
        print("no .edit/publish/engage.json — run: metadata.py engage prepare")
        return 1
    e = read_json(p, "engage")
    errors, warnings = check(e, duration, cues, avoid.load(ws.root))
    (ws.publish_dir / "engage.md").write_text(markdown(e, errors, warnings), encoding="utf-8")
    e["checked"] = {"at": now(), "errors": len(errors)}
    write_json(p, e, "engage")
    for x in errors:
        print(f"ERROR {x}")
    for x in warnings:
        print(f"warn  {x}")
    print("\nwrote .edit/publish/engage.md" + (" — fix the ERRORs first" if errors else " — show it to the user"))
    return 1 if errors else 0
