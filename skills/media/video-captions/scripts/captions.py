# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "jieba>=0.42", "opencc-python-reimplemented>=0.1.7"]
# ///
"""Captions for a picture-locked timeline (review gate 3).

    uv run scripts/captions.py build    [--root DIR]
    uv run scripts/captions.py apply    [--root DIR] [--by user|agent]
    uv run scripts/captions.py terms    [--root DIR]
    uv run scripts/captions.py glossary TERM [TERM ...] [--root DIR]

build  : words heard in the cut (video-transcribe words mapped through timeline.json)
         → one-line captions → `.edit/captions/cues.json`, `captions.srt` and the
         editable `review.md`. Corrections in `corrections.json` are applied again.
apply  : read the edited review.md, record each changed caption as a correction keyed
         by its source word ids (so it survives re-cuts), then build again.
terms  : words that corrections replaced (candidates for project.json glossary).
glossary: add terms to project.json `glossary` (helps the next transcription).

Needs timeline.lock.picture (set by vlog-director after gate 2).
"""

from __future__ import annotations

import argparse
import difflib
import re
import subprocess
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
import segment as sg  # noqa: E402
from editkit import ffmpeg, lock, timemap  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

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


# ------------------------------------------------------------------ inputs

def load_timeline(ws: Workspace) -> dict:
    if not ws.timeline.exists():
        raise SystemExit("No .edit/timeline.json — the cut comes first (vlog-director).")
    tl = read_json(ws.timeline, schema="timeline")
    try:
        lock.require(tl, "picture", skill="video-captions")
    except lock.LockError as e:
        raise SystemExit(str(e)) from None
    return timemap.normalize(tl)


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


# ------------------------------------------------------------------ notes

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


def note(ws: Workspace, media: str, src: float, length: float, text: str, by: str) -> int:
    idx = {m["id"]: m for m in read_json(ws.edit / "media" / "index.json")["media"]}
    full = media if media in idx else next((k for k in idx if k.endswith(media.split("_")[-1] + "_D")
                                            or media.split("_")[-1] in k.split("_")), None)
    if full is None:
        raise SystemExit(f"unknown media {media}")
    corr = load_corrections(ws)
    notes = corr.setdefault("notes", [])
    nid = f"n{1 + max((int(x['id'][1:]) for x in notes), default=0):04d}"
    notes.append({"id": nid, "media": full, "src": src, "len": length, "text": text, "by": by, "at": now()})
    write_json(corrections_path(ws), corr, schema="caption-corrections")
    print(f"note {nid}: 「{text}」 at {full} {src:.2f}s for {length:.1f}s")
    build(ws)
    return 0


# ------------------------------------------------------------------ build

def build(ws: Workspace, quiet: bool = False) -> dict:
    tl = load_timeline(ws)
    proj = project(ws)
    st = settings(proj)
    words = timemap.map_words(tl, load_words(ws, {c["media"] for c in tl["clips"]}))
    cuts = timemap.cut_points(tl)
    dur = tl["settings"]["duration"]
    corr = load_corrections(ws)
    terms = tuple(t for g in proj.get("glossary", []) for t in [g["term"], *g.get("aliases", [])])
    cues, unmatched = sg.make_cues(words, corr["items"], cuts, st, dur, terms=terms)
    cues = add_notes(cues, tl, corr.get("notes", []))
    prev = ws.captions_dir / "cues.json"
    before = read_json(prev)["cues"] if prev.exists() else []
    sg.keep_ids(cues, before)
    scene_of = {c["id"]: c.get("scene") for c in tl["clips"]}
    for c in cues:
        c["scene"] = next((scene_of.get(k) for k in c["clips"] if scene_of.get(k)), None)
    data = {"version": 1, "timeline_revision": tl.get("revision"), "language": proj.get("language", ""),
            "built_at": now(), "build_id": uuid.uuid4().hex[:12], "settings": st, "cues": cues,
            "dropped_corrections": [{"id": u["id"], "orig": u["orig"], "text": u["text"]} for u in unmatched]}
    write_json(ws.captions_dir / "cues.json", data, schema="captions")
    write_srt(ws.captions_dir / "captions.srt", cues)
    write_review(ws, tl, data, proj)
    note = preview(ws, data, proj)
    if not quiet:
        report(ws, data, cuts)
        show_changes(before, cues)
        print(note)
    return data


LANG3 = {"zh": "chi", "en": "eng", "ja": "jpn", "ko": "kor", "fr": "fre", "de": "ger", "es": "spa"}


def preview(ws: Workspace, data: dict, proj: dict) -> str:
    """The rough cut with the captions as a switchable subtitle track (streams copied, nothing
    re-encoded), so the user can check them against picture and voice in any player —
    QuickTime can't load a side-car .srt."""
    out = ws.render_dir / "roughcut_captions.mp4"
    src, meta = ws.render_dir / "roughcut.mp4", ws.render_dir / "roughcut.json"
    rev = read_json(meta).get("timeline_revision") if meta.exists() else None
    if not src.exists() or rev != data["timeline_revision"]:
        out.unlink(missing_ok=True)
        return "  (no captioned preview: the rough cut is not rendered for this timeline revision)"
    exe = ffmpeg.find("ffmpeg")
    if not exe:
        return "  (no captioned preview: ffmpeg not found)"
    lang = LANG3.get(str(proj.get("language", ""))[:2].lower(), "und")
    r = subprocess.run([exe, "-v", "error", "-y", "-i", str(src), "-i", str(ws.captions_dir / "captions.srt"),
                        "-map", "0", "-map", "1", "-c", "copy", "-c:s", "mov_text",
                        "-metadata:s:s:0", f"language={lang}", "-disposition:s:0", "default", str(out)],
                       capture_output=True, text=True)
    if r.returncode:
        out.unlink(missing_ok=True)
        return f"  (no captioned preview: ffmpeg failed — {r.stderr.strip()[:200]})"
    return "→ .edit/render/roughcut_captions.mp4 (rough cut + these captions, to watch in any player)"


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


def report(ws: Workspace, data: dict, cuts: list[float]) -> None:
    cues, st = data["cues"], data["settings"]
    long_ = [c for c in cues if sg.width(c["text"]) > st["max_chars"]]
    fast = [c for c in cues if sg.cps(c) > st["cps_warn"]]
    low = [c for c in cues if c.get("low")]
    chars = sum(len(c["text"]) for c in cues)
    print(f"{len(cues)} captions, {chars} characters (timeline revision {data['timeline_revision']})")
    print("→ .edit/captions/review.md (edit this), captions.srt, cues.json")
    if low:
        print(f"  {len(low)} marked ? (low recognition confidence) — check these first")
    if fast:
        print(f"  {len(fast)} faster than {st['cps_warn']:g} characters/s (warning only; text is never shortened)")
    if long_:
        print(f"  {len(long_)} longer than {st['max_chars']} characters — shorten or split with ' / ': "
              + ", ".join(c["id"] for c in long_[:10]))
    if data["dropped_corrections"]:
        print(f"  {len(data['dropped_corrections'])} corrections no longer match the cut (listed at the top of review.md)")
    for c in stubs(cues):
        print(f"  WARNING {c['id']} {tc(c['start'])}{clip_label(c)} | {c['text']}  ← a single character: "
              "a leftover from a fix? Clear it in review.md unless it was really said alone")


def show_changes(before: list[dict], after: list[dict]) -> None:
    """Every caption that is new, changed or gone since the previous build, one per line —
    a count alone ("117 captions") hides a leftover word that became its own caption."""
    if not before:
        return
    old = {c["id"]: c for c in before}
    new_ids = {c["id"] for c in after}
    added = [c for c in after if c["id"] not in old]
    changed = [c for c in after if c["id"] in old and c["text"] != old[c["id"]]["text"]]
    gone = [c for c in before if c["id"] not in new_ids]
    if not (added or changed or gone):
        print("  no caption text changed since the previous build")
        return
    print(f"  since the previous build: {len(added)} new, {len(changed)} changed, {len(gone)} removed")
    for c in changed:
        print(f"  ~ {c['id']} {tc(c['start'])}{clip_label(c)} | {old[c['id']]['text']} → {c['text']}")
    for c in added:
        warn = "   ← NEW single-character caption: a leftover?" if sg.is_stub(c["text"]) else ""
        print(f"  + {c['id']} {tc(c['start'])}{clip_label(c)} | {c['text']}{warn}")
    for c in gone:
        print(f"  - {c['id']} {tc(c['start'])}{clip_label(c)} | {c['text']}")


# ------------------------------------------------------------------ apply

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


def apply(ws: Workspace, by: str) -> int:
    cues_p, review_p = ws.captions_dir / "cues.json", ws.captions_dir / "review.md"
    if not cues_p.exists() or not review_p.exists():
        raise SystemExit("Nothing to apply — run: captions.py build")
    data = read_json(cues_p, schema="captions")
    stamp, edits = parse_review(review_p)
    if stamp != data.get("build_id"):
        raise SystemExit("review.md is not from the latest build (cues.json is newer). Rebuild, then edit "
                         "the new review.md — your earlier fixes are kept in corrections.json.")
    corr = load_corrections(ws)
    items = corr["items"]
    next_n = 1 + max((int(i["id"][1:]) for i in items), default=0)
    changed = 0
    missing = [c["id"] for c in data["cues"] if c["id"] not in edits]
    for c in data["cues"]:
        if c["id"] not in edits:
            continue
        new = re.sub(r"\s+", " ", edits[c["id"]]).strip()
        if new == c["text"]:
            continue
        changed += 1
        if c["words"] and c["words"][0].startswith("note:"):   # a note caption: edit or remove the note
            nt = next((x for x in corr.get("notes", []) if x["id"] == c["words"][0][5:]), None)
            if nt is not None:
                nt.setdefault("history", []).append({"by": nt.get("by"), "text": nt["text"], "at": nt.get("at", "")})
                nt.update(text=new, by=by, at=now())
            continue
        stamp_now = now()
        parent = next((i for i in items if i["id"] == c.get("correction") and not i.get("clips")
                       and set(c["words"]) < set(i["words"])), None)
        if parent is not None:                # one piece of a split fix ("…主 / 峰"): change that
            parent.setdefault("history", []).append(   # piece inside the fix — a separate fix for
                {"by": parent["by"], "text": parent["text"], "at": parent.get("at", "")})  # its words
            parent.update(text=replace_piece(parent["text"], c["text"], new), by=by, at=stamp_now)
            continue                          # would knock out the rest of the fix
        if not new:                           # removing a line removes it here only, not where
            items.append({"id": f"x{next_n:04d}", "words": c["words"], "orig": c["text"], "text": "",
                          "by": by, "at": stamp_now, "clips": c["clips"]})   # the same words recur
            next_n += 1
            continue
        same = next((i for i in items if i["words"] == c["words"] and not i.get("clips")), None)
        if same:
            same.setdefault("history", []).append({"by": same["by"], "text": same["text"], "at": same.get("at", "")})
            same.update(text=new, by=by, at=stamp_now)
            continue
        cover = set(c["words"])
        inner = [i for i in items if set(i["words"]) <= cover]
        orig = machine_text(c, inner)
        for i in inner:                       # a fix of the whole caption replaces fixes inside it
            items.remove(i)
        items.append({"id": f"x{next_n:04d}", "words": c["words"], "orig": orig, "text": new, "by": by,
                      "at": stamp_now})
        next_n += 1
    write_json(corrections_path(ws), corr, schema="caption-corrections")
    print(f"{changed} caption(s) changed by {by} → .edit/captions/corrections.json")
    if missing:
        print(f"  note: {len(missing)} line(s) missing from review.md were left as they were "
              "(to remove a caption, keep its line and clear the text)")
    build(ws)
    return 0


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


# ------------------------------------------------------------------ glossary

def term_changes(items: list[dict]) -> list[tuple[str, str, str]]:
    out = []
    for i in items:
        a, b = i["orig"], i["text"]
        for op, a0, a1, b0, b1 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if op in ("replace", "insert"):
                old, new = a[a0:a1].strip(), b[b0:b1].strip()
                if sum(sg.is_cjk(ch) or ch.isalnum() for ch in new) >= 2 and old != new:
                    out.append((old, new, i["by"]))
    return out


def terms(ws: Workspace) -> int:
    ch = term_changes(load_corrections(ws)["items"])
    if not ch:
        print("No word replacements in corrections.json yet.")
        return 0
    known = {g["term"] for g in project(ws).get("glossary", [])}
    for old, new, by in ch:
        print(f"  {old or '∅'} → {new}  ({by}){'  [in glossary]' if new in known else ''}")
    print("Add proper nouns with: captions.py glossary TERM …  (they help the next transcription)")
    return 0


def glossary(ws: Workspace, new_terms: list[str]) -> int:
    proj = project(ws)
    if not proj:
        raise SystemExit("No .edit/project.json")
    g = proj.setdefault("glossary", [])
    have = {x["term"] for x in g}
    added = [t for t in new_terms if t not in have]
    g += [{"term": t} for t in added]
    write_json(ws.project, proj, schema="project")
    print(f"added {len(added)}: {', '.join(added) or '—'}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build")
    p = sub.add_parser("apply")
    p.add_argument("--by", choices=["user", "agent"], default="user")
    sub.add_parser("terms")
    p = sub.add_parser("glossary")
    p.add_argument("terms", nargs="+")
    p = sub.add_parser("note", help="add a caption where nobody speaks, anchored to a source moment")
    p.add_argument("--media", required=True, help="clip id, short ids like DJI_0387 work")
    p.add_argument("--at", type=float, required=True, help="seconds into that source clip")
    p.add_argument("--len", type=float, default=2.5)
    p.add_argument("--by", choices=["user", "agent"], default="user")
    p.add_argument("text")
    args = ap.parse_args()
    ws = Workspace(args.root)
    if args.cmd == "build":
        build(ws)
        return 0
    if args.cmd == "apply":
        return apply(ws, args.by)
    if args.cmd == "terms":
        return terms(ws)
    if args.cmd == "note":
        return note(ws, args.media, args.at, args.len, args.text, args.by)
    return glossary(ws, args.terms)


if __name__ == "__main__":
    sys.exit(main())
