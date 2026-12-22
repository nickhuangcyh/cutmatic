# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22"]
# ///
"""Compile the director's edit decisions (`.edit/plan/cut.json`) into `.edit/timeline.json`.

    uv run scripts/build.py [--root DIR] [--dry-run] [--unlock]

cut.json names *what* to use — sentences to say, shots to show, B-roll to lay over — by
id (see references/cut-format.md). This script works out *exactly where to cut*:
in/out points land in the pauses between words (never inside one), filler words and
long pauses are cut out, B-roll uses the steadiest part of each shot, transitions that
would fade speech become cuts. Clip ids (c001, b001 …) are stored back into cut.json
so the ids burned into the rough cut stay the same across revisions.

Refuses to change a picture-locked timeline unless --unlock (which also unlocks
captions) — only after the user agreed to reopen the cut.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
from editkit import lock, timemap  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from footage import Footage  # noqa: E402

LEAD = 0.10         # s of room before the first word of a sentence
TAIL = 0.18         # s after the last word
GUARD = 0.03        # s kept clear of a neighbouring (excluded) word
MAX_PAUSE = 0.8     # s; longer pauses inside a spoken run are cut down to KEEP_PAUSE
KEEP_PAUSE = 0.25
JOIN_GAP = 1.5      # s; listed sentences this close in the same clip play as one continuous take
SHOT_LEN = 3.0      # default length of a picture-only shot
TRANSITION_LEN = 0.5
PHRASE_PAUSE = 0.12  # s; a gap at least this long between words counts as a place to cut a sound bite


class CutError(ValueError):
    pass


# ------------------------------------------------------------------ speech

def speech_runs(fx: Footage, sentence_ids: list[str]) -> list[dict]:
    """Group listed sentences into continuous runs: same clip, in order, close together."""
    runs = []
    for sid in sentence_ids:
        seg = fx.sentences.get(fx.resolve(sid))
        if seg is None:
            raise CutError(f"unknown sentence id {sid}")
        prev = runs[-1] if runs else None
        if (prev and prev["media"] == seg["media"] and 0 <= seg["start"] - prev["end"] <= JOIN_GAP):
            prev["segments"].append(seg)
            prev["end"] = seg["end"]
        else:
            runs.append({"media": seg["media"], "segments": [seg], "start": seg["start"], "end": seg["end"]})
    return runs


def run_pieces(fx: Footage, run: dict, drop_fillers: bool, tighten: bool,
               drop: frozenset = frozenset()) -> list[tuple[float, float, list[dict]]]:
    """Split a run at removed words and long pauses; return (in, out, words) per piece.

    `drop`: word ids the director removed by hand (cut.json `drop_words`), e.g. a
    leading 然後 / 所以 — removed like fillers, the cut landing in the word gaps.
    """
    words = [w for seg in run["segments"] for w in seg.get("words", [])]
    if not words:  # no word timing: use sentence bounds
        return [(max(0.0, run["start"] - LEAD), run["end"] + TAIL, [])]
    keep = [w for w in words if not (drop_fillers and (w.get("filler") or w.get("stutter")))
            and w["id"] not in drop]
    if not keep:
        return []
    pieces, cur = [], [keep[0]]
    dropped_ids = {w["id"] for w in words} - {w["id"] for w in keep}
    for w in keep[1:]:
        prev = cur[-1]
        # words removed between prev and w?
        between = [x for x in words if prev["end"] <= x["start"] < w["start"] and x["id"] in dropped_ids]
        long_pause = tighten and (w["start"] - prev["end"]) > MAX_PAUSE
        if between or long_pause:
            pieces.append(cur)
            cur = [w]
        else:
            cur.append(w)
    pieces.append(cur)
    out = []
    for p in pieces:
        out.append((*bounds(fx, run["media"], p), p))
    return out


def bounds(fx: Footage, media: str, piece: list[dict]) -> tuple[float, float]:
    """In/out around a list of consecutive words, kept clear of the neighbouring words."""
    all_w = fx.words.get(media, [])
    first, last = piece[0], piece[-1]
    before = [w for w in all_w if w["end"] <= first["start"] + 1e-6 and w["id"] != first["id"]]
    after = [w for w in all_w if w["start"] >= last["end"] - 1e-6 and w["id"] != last["id"]]
    lo = first["start"] - LEAD
    hi = last["end"] + TAIL
    if before:
        lo = max(lo, before[-1]["end"] + GUARD)
        lo = min(lo, first["start"])
    if after:
        hi = min(hi, after[0]["start"] - GUARD)
        hi = max(hi, last["end"])
    dur = fx.media[media].get("duration") or hi
    return round(max(0.0, lo), 3), round(min(dur, hi), 3)


def limit_pieces(fx: Footage, pieces: list[tuple[str, float, float, list[dict]]], max_len: float):
    """Keep only the first `max_len` seconds of speech, ending at a word gap.

    Whole pieces are kept while they fit; the piece that would overflow is cut after the
    word whose following pause is the longest (a phrase boundary), among cut points that
    keep at least half of the remaining time. Returns (pieces, note): note is "" when
    nothing was cut, else says where it ended — and, when there was no real pause to cut
    at, which max_len would end at the next one.
    """
    out, total = [], 0.0
    for media, a, b, words in pieces:
        if total + (b - a) <= max_len + 1e-6:
            out.append((media, a, b, words))
            total += b - a
            continue
        room = max_len - total
        options = []
        for i in range(1, len(words)):
            lo, hi = bounds(fx, media, words[:i])
            if hi - lo <= room + 1e-6:
                options.append((hi - lo, words[i]["start"] - words[i - 1]["end"], i, lo, hi))
        note = "cut"
        if options:
            late = [o for o in options if o[0] >= room / 2] or options
            _, gap, i, lo, hi = max(late, key=lambda o: (round(o[1], 2), o[0]))
            out.append((media, lo, hi, words[:i]))
            if gap < PHRASE_PAUSE:
                nxt = next((j for j in range(i + 1, len(words))
                            if words[j]["start"] - words[j - 1]["end"] >= PHRASE_PAUSE), None)
                if nxt is not None:
                    lo2, hi2 = bounds(fx, media, words[:nxt])
                    tail = "".join(w["text"] for w in words[:nxt]).strip()[-8:]
                    note = f"mid-phrase (no pause to cut at) — max_len {total + hi2 - lo2 + 0.05:.1f} would end on “…{tail}”"
                else:
                    note = "mid-phrase (no pause to cut at)"
        return out, note
    return out, ""


def hold_after(fx: Footage, piece: tuple, hold: float) -> tuple[tuple, str]:
    """Let the shot run `hold` s past the last word (the camera turning to what was just
    pointed at), stopping before the next spoken word and at the end of the clip."""
    media, a, b, words = piece
    last_end = words[-1]["end"] if words else b
    want = last_end + hold
    nxt = [w["start"] for w in fx.words.get(media, []) if w["start"] >= last_end + 1e-6]
    limit = min([fx.media[media].get("duration") or want] + [n - GUARD for n in nxt[:1]])
    out = round(max(b, min(want, limit)), 3)
    note = f"hold stopped at {out - last_end:.1f}s (next word or end of clip)" if want > limit + 0.05 else ""
    return (media, a, out, words), note


# ------------------------------------------------------------------ shots

def shot_range(fx: Footage, ref: str, length: float | None, start: float | None, end: float | None) -> tuple[str, float, float]:
    shot = fx.shots.get(fx.resolve(ref))
    if shot is None:
        raise CutError(f"unknown shot id {ref}")
    media = shot["media"]
    if start is not None or end is not None:
        a = shot["start"] + (start or 0.0)
        b = shot["start"] + end if end is not None else a + (length or SHOT_LEN)
        b = min(b, shot["end"], fx.media[media].get("duration") or b)
        if b - a < 0.1:
            raise CutError(f"{ref}: in/out ({start}–{end}) leave nothing — they are seconds from the start of the "
                           f"shot, which is {shot['end'] - shot['start']:.1f}s long")
        return media, round(a, 3), round(b, 3)
    full = shot["end"] - shot["start"]
    want = min(length or SHOT_LEN, full)
    best = (fx.quality.get(shot["id"]) or {}).get("best_range")
    lo, hi = (best if best and best[1] - best[0] > 0.5 else (shot["start"], shot["end"]))
    mid = (lo + hi) / 2
    a = max(shot["start"], min(mid - want / 2, shot["end"] - want))
    return media, round(a, 3), round(a + want, 3)


def speech_inside(fx: Footage, media: str, a: float, b: float) -> bool:
    return any(w["end"] > a + GUARD and w["start"] < b - GUARD for w in fx.words.get(media, []))


# ------------------------------------------------------------------ ids

def assign_ids(cut: dict) -> bool:
    """Give every item / B-roll entry a stable id (written back to cut.json). True if any was added."""
    used = {it.get("id") for sc in cut["scenes"] for it in sc.get("items", []) if it.get("id")}
    used |= {b.get("id") for sc in cut["scenes"] for it in sc.get("items", []) for b in it.get("broll", []) if b.get("id")}
    changed = False

    # Never reuse the id of a deleted item: the user has learned ids from earlier rough cuts,
    # so a new item continues after the highest id ever given (kept in cut.json `last_ids`).
    last = cut.setdefault("last_ids", {})

    def next_id(prefix: str) -> str:
        nums = [int(u[len(prefix):]) for u in used if u.startswith(prefix) and u[len(prefix):].isdigit()]
        n = max([last.get(prefix, 0), *nums]) + 1
        last[prefix] = n
        used.add(f"{prefix}{n:03d}")
        return f"{prefix}{n:03d}"
    for sc in cut["scenes"]:
        for it in sc.get("items", []):
            if not it.get("id"):
                it["id"] = next_id("c")
                changed = True
            for b in it.get("broll", []):
                if not b.get("id"):
                    b["id"] = next_id("b")
                    changed = True
    return changed


# ------------------------------------------------------------------ compile

def compile_cut(fx: Footage, cut: dict) -> tuple[dict, list[str]]:
    warnings: list[str] = []
    chosen = {fx.resolve(s) for sc in cut["scenes"] for it in sc.get("items", []) for s in it.get("say", [])}
    clips, pending_broll = [], []
    for sc in cut["scenes"]:
        for it in sc.get("items", []):
            iid, why = it["id"], it.get("why")
            first_clip = len(clips)
            if "say" in it:
                for s in it["say"]:
                    seg = fx.sentences.get(fx.resolve(s))
                    if seg and "retake_candidate" in seg.get("flags", []):
                        later = fx.sid(seg.get("retake_of", "?"))
                        if seg.get("retake_of") in chosen:
                            warnings.append(f"{iid}: both takes used — {fx.sid(seg['id'])} is an earlier take of {later}")
                        else:
                            warnings.append(f"{iid}: {fx.sid(seg['id'])} is an earlier take of {later}, "
                                            "which is not used — intended?")
                pieces = []
                drop = frozenset(fx.resolve(w) for w in it.get("drop_words", []))
                for run in speech_runs(fx, it["say"]):
                    pieces += [(run["media"], a, b, ws) for a, b, ws in
                               run_pieces(fx, run, it.get("drop_fillers", True), it.get("tighten", True), drop)]
                if it.get("max_len"):
                    pieces, note = limit_pieces(fx, pieces, float(it["max_len"]))
                    if note:
                        kept = "".join(w["text"] for p in pieces for w in p[3]).strip()
                        msg = (f"{iid}: cut to {sum(p[2] - p[1] for p in pieces):.1f}s by max_len — ends on “…{kept[-12:]}”"
                               if kept else f"{iid}: max_len too short for any word")
                        warnings.append(msg + ("" if note == "cut" else f"; {note}"))
                if pieces and it.get("hold"):
                    pieces[-1], note = hold_after(fx, pieces[-1], float(it["hold"]))
                    if note:
                        warnings.append(f"{iid}: {note}")
                if not pieces:
                    warnings.append(f"{iid}: nothing left to say after removing fillers")
                for k, (media, a, b, _) in enumerate(pieces):
                    clips.append({"id": iid if k == 0 else f"{iid}-{k + 1}", "scene": sc["id"], "media": media,
                                  "in": a, "out": b, "audio": {"role": "voice", **({"gain_db": it["gain_db"]} if "gain_db" in it else {})},
                                  **({"reason": why} if why else {})})
            elif "shot" in it:
                if not fx.usable(fx.resolve(it["shot"])):
                    warnings.append(f"{iid}: {it['shot']} was rejected by video-quality")
                media, a, b = shot_range(fx, it["shot"], it.get("len"), it.get("in"), it.get("out"))
                role = it.get("audio", "ambience")
                audio = {"role": role}
                if role == "ambience":
                    audio["gain_db"] = it.get("gain_db", -6.0)
                elif "gain_db" in it:
                    audio["gain_db"] = it["gain_db"]
                clip = {"id": iid, "scene": sc["id"], "media": media, "in": a, "out": b, "shot": fx.resolve(it["shot"]),
                        "audio": audio, **({"reason": why} if why else {})}
                if it.get("speed"):
                    clip["speed"] = float(it["speed"])
                clips.append(clip)
            elif "asset" in it:
                a = fx.assets.get(it["asset"])
                if a is None:
                    raise CutError(f"{iid}: unknown asset {it['asset']} — run the skill that makes it "
                                   "(see .edit/assets/index.json)")
                start = float(it.get("in", 0.0))
                end = float(it["out"]) if "out" in it else start + float(it.get("len") or a["duration"])
                clips.append({"id": iid, "scene": sc["id"], "media": a["id"], "in": round(start, 3),
                              "out": round(min(end, a["duration"]), 3), "audio": {"role": "mute"},
                              "reason": why or a.get("title", "")})
            else:
                raise CutError(f"{iid}: an item needs 'say' (sentence ids), 'shot' (a shot id) or "
                               "'asset' (a generated clip)")
            if len(clips) > first_clip:
                if it.get("transition") and first_clip > 0:
                    clips[first_clip]["transition_in"] = {"type": it["transition"],
                                                          "duration": float(it.get("transition_len", TRANSITION_LEN))}
                for b in it.get("broll", []):
                    pending_broll.append((first_clip, len(clips), sc["id"], b))

    if not clips:
        raise CutError("cut.json has no items")
    # transitions must not fade speech: check both sides of each overlap
    for i in range(1, len(clips)):
        tr = clips[i].get("transition_in")
        if not tr or tr["type"] == "cut":
            continue
        d, prev, cur = tr["duration"], clips[i - 1], clips[i]
        if (speech_inside(fx, prev["media"], prev["out"] - d, prev["out"])
                or speech_inside(fx, cur["media"], cur["in"], cur["in"] + d)):
            warnings.append(f"{cur['id']}: {tr['type']} would fade speech — made a cut instead")
            del cur["transition_in"]

    tl = {"clips": clips, "settings": {}}
    timemap.normalize(tl)
    # B-roll over speech items, positioned relative to the item's start
    for first, last, scene, b in pending_broll:
        item_start = clips[first]["at"]
        item_end = clips[last - 1]["at"] + timemap.clip_duration(clips[last - 1])
        at = item_start + float(b.get("at", 0.0))
        length = min(float(b.get("len", SHOT_LEN)), item_end - at)
        if length < 0.5:
            warnings.append(f"{b['id']}: starts too close to the end of its item — skipped")
            continue
        media, a, e = shot_range(fx, b["shot"], length, b.get("in"), b.get("out"))
        clips.append({"id": b["id"], "scene": scene, "media": media, "in": a, "out": e, "track": "overlay",
                      "at": round(at, 3), "shot": fx.resolve(b["shot"]), "audio": {"role": "mute"},
                      **({"reason": b["why"]} if b.get("why") else {})})
    return {"clips": clips}, warnings


def output_settings(fx: Footage, clips: list[dict], cut: dict) -> dict:
    if cut.get("settings"):
        return dict(cut["settings"])
    out = fx.project.get("output") or {}
    if out.get("width") and out.get("height") and out.get("fps"):
        return {"width": out["width"], "height": out["height"], "fps": out["fps"]}
    fps_count: dict[float, float] = {}
    tall = 0
    for c in clips:
        m = fx.playable[c["media"]]
        f = round(float(m.get("fps") or 30), 3)
        fps_count[f] = fps_count.get(f, 0) + (c["out"] - c["in"])
        tall = max(tall, min(m.get("display_width") or 1920, m.get("display_height") or 1080))
    fps = max(fps_count, key=fps_count.get) if fps_count else 30.0
    fps = min(fps, 60.0)
    return ({"width": 3840, "height": 2160} if tall >= 2160 else {"width": 1920, "height": 1080}) | {"fps": fps}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root")
    ap.add_argument("--dry-run", action="store_true", help="print the result, write nothing")
    ap.add_argument("--unlock", action="store_true", help="reopen a picture-locked timeline (user agreed)")
    args = ap.parse_args()

    fx = Footage(args.root)
    cut_path = fx.ws.edit / "plan" / "cut.json"
    if not cut_path.exists():
        print("No .edit/plan/cut.json — write it first (references/cut-format.md).")
        return 1
    cut = json.loads(cut_path.read_text(encoding="utf-8"))
    old = read_json(fx.ws.timeline, schema="timeline") if fx.ws.timeline.exists() else None
    if old and lock.is_locked(old, "picture") and not args.unlock:
        print("The timeline is picture-locked (gate 2 approved). Ask the user before reopening the cut; "
              "then run with --unlock (this also unlocks captions).")
        return 1
    ids_added = assign_ids(cut)
    try:
        body, warnings = compile_cut(fx, cut)
    except CutError as ex:
        print(f"cut.json: {ex}")
        return 1
    scenes = [{"id": sc["id"], "title": sc.get("title", sc["id"]), **({"purpose": sc["purpose"]} if sc.get("purpose") else {})}
              for sc in cut["scenes"]]
    tl = {"version": 1, "settings": output_settings(fx, body["clips"], cut),
          "strategy": cut.get("strategy", "talk") if cut.get("strategy") in ("talk", "visual") else "talk",
          "lock": {"picture": False, "captions": False}, "scenes": scenes, "clips": body["clips"]}
    timemap.normalize(tl)
    same = old is not None and json.dumps([old.get("clips"), old.get("scenes"), old.get("settings")], sort_keys=True) == \
        json.dumps([tl["clips"], tl["scenes"], tl["settings"]], sort_keys=True)
    tl["revision"] = (old.get("revision", 0) if same else (old or {}).get("revision", 0) + 1) if old else 1
    if old and args.unlock and lock.is_locked(old, "picture"):
        warnings.append("picture lock released (captions lock too); lock again after the user approves")
    if old and old.get("music") and not same:
        warnings.append(f"the {len(old['music'])} music blocks were dropped: scene times changed. After the captions "
                        "are locked again, run music-library place (the tracks in .edit/plan/music.json are kept)")
    elif old and old.get("music"):
        tl["music"] = old["music"]
    if old and old.get("overlays") and not same:
        warnings.append(f"the {len(old['overlays'])} on-screen cards were dropped: scene times changed. After the "
                        "captions are locked again, check .edit/plan/graphics.json and run video-motion-graphics render")
    elif old and old.get("overlays"):
        tl["overlays"] = old["overlays"]

    # ---- report
    total = tl["settings"]["duration"]
    target = cut.get("target_duration") or fx.project.get("target_duration")
    rows = []
    for sc in scenes:
        mine = [c for c in tl["clips"] if c.get("scene") == sc["id"]]
        main = [c for c in mine if c.get("track", "main") == "main"]
        if not main:
            continue
        a = min(c["at"] for c in main)
        b = max(c["at"] + timemap.clip_duration(c) for c in main)
        rows.append(f"  {sc['id']:<5} {fmt(a)}–{fmt(b)}  {b - a:5.1f}s  {len(main):3d} clips"
                    f"{f' + {len(mine) - len(main)} B-roll' if len(mine) > len(main) else ''}  {sc['title']}")
    print(f"revision {tl['revision']}{' (unchanged)' if same else ''}: {fmt(total)} "
          f"({len([c for c in tl['clips'] if c.get('track', 'main') == 'main'])} clips, "
          f"{len([c for c in tl['clips'] if c.get('track') == 'overlay'])} B-roll)"
          + (f", target {fmt(target)}" if target else ""))
    print("\n".join(rows))
    for w in warnings:
        print(f"  warning: {w}")
    if args.dry_run:
        print("(dry run: nothing written)")
        return 0
    if ids_added:
        cut_path.write_text(json.dumps(cut, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if not same:
        tl["built_at"] = datetime.now(UTC).isoformat(timespec="seconds")
        write_json(fx.ws.timeline, tl, schema="timeline")
        write_review(fx, tl, cut)
    print("Next: render the rough cut (video-render --roughcut), then video-qc.")
    return 0


def fmt(t: float) -> str:
    m, s = divmod(max(t, 0.0), 60)
    return f"{int(m):02d}:{s:04.1f}"


def write_review(fx: Footage, tl: dict, cut: dict) -> None:
    """A readable list of the cut for review gate 2: what plays when, in the user's terms."""
    lines = [f"# Rough cut r{tl['revision']} — {fmt(tl['settings']['duration'])}", ""]
    for sc in tl["scenes"]:
        mine = [c for c in tl["clips"] if c.get("scene") == sc["id"]]
        if not mine:
            continue
        lines += [f"## {sc['id']} {sc['title']}", *( [f"_{sc['purpose']}_", ""] if sc.get("purpose") else [""])]
        for c in sorted(mine, key=lambda c: c["at"]):
            what = ""
            if c["media"] in fx.assets:
                what = fx.assets[c["media"]].get("title", "")
            elif c.get("track") == "overlay" or c.get("shot"):
                what = (fx.describe.get(c.get("shot", "")) or {}).get("summary", "")
            else:
                ws = [w["text"] for w in fx.words.get(c["media"], []) if c["in"] <= (w["start"] + w["end"]) / 2 < c["out"]]
                what = "「" + "".join(ws).strip() + "」"
            kind = "B-roll " if c.get("track") == "overlay" else ""
            lines.append(f"- {fmt(c['at'])} **{c['id']}** {kind}{fx.sid(c['media'])} "
                         f"{c['in']:.1f}-{c['out']:.1f}s {what}")
        lines.append("")
    path = fx.ws.edit / "plan" / f"roughcut-r{tl['revision']}.md"
    path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
