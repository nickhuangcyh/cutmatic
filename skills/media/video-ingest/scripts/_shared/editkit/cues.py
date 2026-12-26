"""The captions on disk: what a build writes, and how one line of text is changed.

`corrections.json` holds every fix keyed by the source words it replaces, so a fix is applied
again after any re-cut; `cues.json`, `captions.srt` and `review.md` are built from the cut, the
transcripts and those fixes. video-captions and video-studio both work through here.
"""

from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime
from pathlib import Path

from . import captioning as sg
from . import timemap
from .jsonio import read_json, write_json
from .paths import Workspace

# `k0012 00:29.2 [c006] ?| text` — groups: id, time, marks, text. The `[c006]` (the rough
# cut's clip ids, as burned in on screen) is optional, so older review.md files still parse.
LINE = re.compile(r"^(k\d{4})\s+(\S+)(?:\s+\[[^\]|]*\])?\s*([?✎]*)\s*\|\s?(.*)$")


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def tc(t: float) -> str:
    m, s = divmod(max(t, 0.0), 60)
    return f"{int(m):02d}:{s:04.1f}"


def srt_time(t: float) -> str:
    ms = int(round(max(t, 0.0) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def load_words(ws: Workspace, media_ids) -> dict[str, list[dict]]:
    out = {}
    for m in media_ids:
        p = ws.analysis(m) / "transcript.json"
        if p.exists():
            out[m] = [w for seg in read_json(p).get("segments", []) for w in seg.get("words", [])]
    return out


def project(ws: Workspace) -> dict:
    return read_json(ws.project) if ws.project.exists() else {}


def settings(proj: dict) -> dict:
    return {**sg.DEFAULTS, **(proj.get("captions") or {})}


def corrections_path(ws: Workspace) -> Path:
    return ws.captions_dir / "corrections.json"


def load_corrections(ws: Workspace) -> dict:
    p = corrections_path(ws)
    return read_json(p, schema="caption-corrections") if p.exists() else {"version": 1, "items": []}


def zh(proj: dict) -> bool:
    return str(proj.get("language", "")).lower().startswith("zh")


def add_notes(cues: list[dict], tl: dict, notes: list[dict]) -> list[dict]:
    """Note captions: text where nobody speaks ("(滑倒了...)"), anchored to a moment of a
    source clip (`media`, `src` seconds, `len`), so they follow that moment through re-cuts.
    Their only "word" is `note:<id>`, which keeps the caption id stable across builds.
    A note whose moment is no longer in the cut is skipped; it is cut short before the
    next caption so they never overlap."""
    out = list(cues)
    for n in notes:
        if not n.get("text"):
            continue
        hit = next((c for c in tl["clips"] if c["media"] == n["media"]
                    and c["in"] <= n["src"] < c["out"]), None)
        if hit is None:
            continue
        sp = hit.get("speed", 1.0) or 1.0
        start = hit["at"] + (n["src"] - hit["in"]) / sp
        end = min(start + n.get("len", 2.0) / sp, hit["at"] + (hit["out"] - hit["in"]) / sp)
        out.append({"start": round(start, 3), "end": round(end, 3), "text": n["text"],
                    "words": [f"note:{n['id']}"], "clips": [hit["id"]], "low": False, "note": n["id"]})
    out.sort(key=lambda c: c["start"])
    for a, b in zip(out, out[1:]):
        if a.get("note") and a["end"] > b["start"]:
            a["end"] = round(b["start"] - 0.04, 3)
        elif b.get("note") and a["end"] > b["start"]:
            b["start"] = round(a["end"] + 0.04, 3)
    return [c for c in out if c["end"] - c["start"] > 0.3]


def compose(ws: Workspace, tl: dict, corr: dict, previous: list[dict]) -> dict:
    """The captions of a normalized timeline. `previous`: the captions before, which keep their ids."""
    proj = project(ws)
    st = settings(proj)
    words = timemap.map_words(tl, load_words(ws, {c["media"] for c in tl["clips"]}))
    terms = tuple(t for g in proj.get("glossary", []) for t in [g["term"], *g.get("aliases", [])])
    cues, unmatched = sg.make_cues(words, corr["items"], timemap.cut_points(tl), st, tl["settings"]["duration"], terms=terms)
    cues = add_notes(cues, tl, corr.get("notes", []))
    sg.keep_ids(cues, previous)
    scene_of = {c["id"]: c.get("scene") for c in tl["clips"]}
    for c in cues:
        c["scene"] = next((scene_of.get(k) for k in c["clips"] if scene_of.get(k)), None)
    return {"version": 1, "timeline_revision": tl.get("revision"), "language": proj.get("language", ""),
            "built_at": now(), "build_id": uuid.uuid4().hex[:12], "settings": st, "cues": cues,
            "dropped_corrections": [{"id": u["id"], "orig": u["orig"], "text": u["text"]} for u in unmatched]}


def rebuild(ws: Workspace, tl: dict, previous: list[dict] | None = None) -> dict:
    """Build the captions of a normalized timeline and write cues.json, captions.srt and review.md."""
    path = ws.captions_dir / "cues.json"
    if previous is None:
        previous = read_json(path)["cues"] if path.exists() else []
    data = compose(ws, tl, load_corrections(ws), previous)
    write_json(path, data, schema="captions")
    write_srt(ws.captions_dir / "captions.srt", data["cues"])
    write_review(ws, tl, data, project(ws))
    return data


def write_srt(path: Path, cues: list[dict]) -> None:
    lines = []
    for k, c in enumerate(cues, 1):
        lines += [str(k), f"{srt_time(c['start'])} --> {srt_time(c['end'])}", c["text"], ""]
    path.write_text("\n".join(lines), encoding="utf-8")


REVIEW_HEAD = {
    True: """# 字幕校對（第 3 關）

時間軸第 {rev} 版 · 全長 {dur} · {n} 句字幕 · {stamp}

直接改每行 `|` 後面的字，存檔後跟我說「改好了」。
- 錯字、專有名詞：直接改。
- 一句想拆成兩句：在要拆的地方打 ` / `。
- 整句不要：把 `|` 後面清空。
- 行首標記：`?` 辨識信心低，請特別看；`✎` 已經修正過。
- 行首的編號和時間不要改。
""",
    False: """# Caption review (gate 3)

Timeline revision {rev} · {dur} · {n} captions · {stamp}

Edit the text after `|` on each line, save, and tell me you're done.
- Typos, names: just fix them.
- Split a caption: type ` / ` where it should break.
- Remove a caption: clear the text after `|`.
- Marks: `?` low recognition confidence — check these; `✎` already corrected.
- Leave the id and time at the start of each line as they are.
""",
}


def clip_label(cue: dict) -> str:
    """The rough cut's clip ids a caption is heard in (`[c006]`, `[c006,c007]`), so a note
    given by clip id ("c006 達成 九五峯") maps straight to its lines."""
    ids = list(dict.fromkeys(cue.get("clips") or []))
    return f" [{','.join(ids)}]" if ids else ""


def stubs(cues: list[dict]) -> list[dict]:
    """Captions with at most one real character (「峰」, 「…」): almost always what was left
    over after a fix moved words around, rarely something that was really said alone."""
    return [c for c in cues if sg.is_stub(c["text"])]


def write_review(ws: Workspace, tl: dict, data: dict, proj: dict) -> None:
    titles = {s["id"]: s.get("title", s["id"]) for s in tl.get("scenes", [])}
    out = [REVIEW_HEAD[zh(proj)].format(rev=tl.get("revision"), dur=tc(tl["settings"]["duration"]),
                                        n=len(data["cues"]), stamp=f"build {data['build_id']}")]
    if data["dropped_corrections"]:
        out.append("**" + ("這些修正對應的話已經不在影片裡（重剪過），沒有套用：" if zh(proj)
                           else "These corrections no longer match the cut (re-cut) and were not applied:") + "**")
        out += [f"- {d['orig']} → {d['text']}" for d in data["dropped_corrections"]]
        out.append("")
    if stubs(data["cues"]):
        out.append("**" + ("這些字幕只有一個字（多半是改字後留下的殘字）：確認真的有人只說這個字，否則清空："
                           if zh(proj) else "These captions have a single character (usually left over after a "
                           "fix): keep them only if that is really all that was said, otherwise clear them:") + "**")
        out += [f"- {c['id']} {tc(c['start'])}{clip_label(c)} 「{c['text']}」" for c in stubs(data["cues"])]
        out.append("")
    scene = object()
    for c in data["cues"]:
        if c.get("scene") != scene:
            scene = c.get("scene")
            out.append(f"\n## {scene} {titles.get(scene, '')}".rstrip())
        mark = ("✎" if c.get("correction") else "") + ("?" if c.get("low") else "")
        out.append(f"{c['id']} {tc(c['start'])}{clip_label(c)} {mark}| {c['text']}".replace("  |", " |"))
    (ws.captions_dir / "review.md").write_text("\n".join(out) + "\n", encoding="utf-8")


def parse_review(path: Path) -> tuple[str | None, dict[str, str]]:
    stamp, edits = None, {}
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.search(r"build (\S+)", line)
        if m and stamp is None:
            stamp = m.group(1)
        m = LINE.match(line.rstrip())
        if m:
            edits[m.group(1)] = m.group(4).strip()
    return stamp, edits


def unapplied(ws: Workspace) -> int:
    """How many lines of review.md the user edited that were not applied yet (a rebuild would lose them)."""
    cues_p, review_p = ws.captions_dir / "cues.json", ws.captions_dir / "review.md"
    if not cues_p.exists() or not review_p.exists():
        return 0
    data = read_json(cues_p)
    stamp, edits = parse_review(review_p)
    if stamp != data.get("build_id"):
        return 0
    return sum(c["id"] in edits and _tidy(edits[c["id"]]) != c["text"] for c in data["cues"])


# ------------------------------------------------------------------ changing one line

def _tidy(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def heard_text(ws: Workspace, cues: list[dict]) -> dict[str, str]:
    """{word id: what the recognizer heard} for the words these captions show."""
    ids = {w for c in cues for w in c["words"] if not w.startswith("note:")}
    return {w["id"]: w["text"] for ws_ in load_words(ws, {i.rsplit(":", 1)[0] for i in ids}).values()
            for w in ws_ if w["id"] in ids}


def set_text(corr: dict, cues: list[dict], cue_id: str, text: str, heard: dict[str, str], by: str) -> bool:
    """Record new text for one caption in `corr`: `''` removes it, ` / ` splits it. False if nothing changes."""
    cue = next(c for c in cues if c["id"] == cue_id)
    text = _tidy(text)
    if text == cue["text"]:
        return False
    items, stamp = corr["items"], now()
    if cue["words"][0].startswith("note:"):                # a note caption: edit or remove the note
        nt = next((x for x in corr.get("notes", []) if x["id"] == cue["words"][0][5:]), None)
        if nt is not None:
            nt.setdefault("history", []).append({"by": nt.get("by"), "text": nt["text"], "at": nt.get("at", "")})
            nt.update(text=text, by=by, at=stamp)
        return nt is not None

    def add(**item) -> None:
        items.append({"id": f"x{1 + max((int(i['id'][1:]) for i in items), default=0):04d}", **item})

    def machine(words: list[str]) -> str:
        return "".join(heard.get(w, "") for w in words).strip()

    # one piece of a line that a fix split: give every piece a fix of its own first, or the new
    # one would push the old one out and its other pieces would fall back to what was heard
    owner = next((i for i in items if i["id"] == cue.get("correction")), None)
    if owner and len(owner["words"]) > len(cue["words"]):
        pieces = list({tuple(c["words"]): c for c in cues if c.get("correction") == owner["id"]}.values())
        if sum(len(c["words"]) for c in pieces) == len(owner["words"]):
            items.remove(owner)
            for c in pieces:
                add(words=c["words"], orig=machine(c["words"]), text=c["text"], by=owner["by"], at=owner.get("at", stamp),
                    **{k: list(owner[k]) for k in ("clips", "history") if owner.get(k)})
        elif not owner.get("clips"):          # not every piece is on screen: change this one inside the fix
            owner.setdefault("history", []).append({"by": owner["by"], "text": owner["text"], "at": owner.get("at", "")})
            owner.update(text=replace_piece(owner["text"], cue["text"], text), by=by, at=stamp)
            return True
    if not text:                              # removing a line removes it here only, not where
        add(words=cue["words"], orig=cue["text"], text="", by=by, at=stamp, clips=cue["clips"])   # the same words recur
        return True
    same = next((i for i in items if i["words"] == cue["words"] and not i.get("clips")), None)
    if same:
        same.setdefault("history", []).append({"by": same["by"], "text": same["text"], "at": same.get("at", "")})
        same.update(text=text, by=by, at=stamp)
        return True
    inner = [i for i in items if set(i["words"]) <= set(cue["words"])]
    orig = machine_text(cue, inner)
    for i in inner:                           # a fix of the whole caption replaces fixes inside it
        items.remove(i)
    add(words=cue["words"], orig=orig, text=text, by=by, at=stamp)
    return True


def replace_piece(text: str, piece: str, new: str) -> str:
    """`text` (a fix, pieces split by ' / ') with `piece` replaced by `new`, or dropped when
    `new` is empty. A piece that came from wrapping a long fix is replaced where it occurs."""
    pieces = [p.strip() for p in re.split(r"\s*/\s*", text)]
    if piece in pieces:
        k = pieces.index(piece)
        pieces[k:k + 1] = [new] if new else []
        return " / ".join(pieces)
    return re.sub(r"\s{2,}", " ", text.replace(piece, new, 1)).strip()


def machine_text(cue: dict, inner: list[dict]) -> str:
    """The recognizer's text for this caption: undo earlier fixes inside it."""
    text = cue["text"]
    for i in inner:
        text = text.replace(i["text"], i["orig"]) if i["text"] else text
    return text
