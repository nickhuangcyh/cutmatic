"""Lay the director's music blocks on a video's timeline.

`.edit/plan/music.json` (vlog-director) groups neighbouring scenes into blocks and names a
library track for each. `blocks()` turns that into output times and checks it against the
user's rules; `library.py place` fits each track to its block, renders it into
`.edit/music/`, and writes `timeline.music[]` for audio-master to mix.

A block runs from its first scene's first frame to the next block's first frame (the last
block to the end of the video), so the music never stops between blocks.
"""

from __future__ import annotations

from editkit import timemap

SHORT = 25.0              # s; a block this short is a teaser / sting, not a 2–3 min bed
BLOCK_MIN, BLOCK_MAX = 60.0, 200.0
TALKY = 0.3               # share of a block spent talking above which the track must sit under a voice
BED_MIN = 0.5


def _voice_seconds(tl: dict, a: float, b: float) -> float:
    total = 0.0
    for c in tl["clips"]:
        if c.get("track", "main") != "main" or (c.get("audio") or {}).get("role", "voice") != "voice":
            continue
        s, e = c["at"], c["at"] + timemap.clip_duration(c)
        total += max(0.0, min(e, b) - max(s, a))
    return total


def blocks(plan: dict, tl: dict, tracks: dict[str, dict] | None = None) -> tuple[list[dict], list[str], list[str]]:
    """Output range of each block, plus errors (must fix) and warnings (say to the user).

    `tl` must be normalized. `tracks` maps library ids to index entries, to check that each
    track exists, is used once, and suits a block with talking."""
    errors, warnings = [], []
    spans = timemap.scene_spans(tl)
    order = sorted(spans, key=lambda s: spans[s][0])
    pos = {s: i for i, s in enumerate(order)}
    seen: dict[str, str] = {}
    out = []
    for b in plan["blocks"]:
        unknown = [s for s in b["scenes"] if s not in spans]
        if unknown:
            errors.append(f"{b['id']}: no scene {', '.join(unknown)} in the timeline (scenes: {', '.join(order)})")
            continue
        for s in b["scenes"]:
            if s in seen:
                errors.append(f"{s} is in two blocks ({seen[s]} and {b['id']})")
            seen[s] = b["id"]
        idx = sorted(pos[s] for s in b["scenes"])
        if idx != list(range(idx[0], idx[-1] + 1)):
            errors.append(f"{b['id']}: scenes {', '.join(b['scenes'])} are not neighbours — a block is one "
                          "stretch of the video, and the track changes only between blocks")
        out.append({**b, "start": spans[order[idx[0]]][0], "first": idx[0]})
    missing = [s for s in order if s not in seen]
    if missing:
        errors.append(f"no block has {', '.join(missing)} — music runs under the whole video")
    if errors:
        return [], errors, warnings
    out.sort(key=lambda b: b["first"])
    out[0]["start"] = 0.0
    end = tl["settings"]["duration"]
    used: dict[str, str] = {}
    for i, b in enumerate(out):
        b["end"] = out[i + 1]["start"] if i + 1 < len(out) else end
        b["length"] = round(b["end"] - b["start"], 3)
        b["voice_share"] = round(_voice_seconds(tl, b["start"], b["end"]) / max(b["length"], 1e-6), 2)
        del b["first"]
        if not (b["length"] <= SHORT or BLOCK_MIN <= b["length"] <= BLOCK_MAX):
            warnings.append(f"{b['id']} is {b['length']:.0f} s — blocks are usually 2–3 min "
                            f"({'join it with a neighbour' if b['length'] < BLOCK_MIN else 'split it at a scene cut'})")
        tid = b.get("track")
        if not tid:
            errors.append(f"{b['id']} has no track yet — pick one: library.py list --mood {b.get('mood') or 'calm'} "
                          f"--min-len {int(b['length'] * 0.6)}" + (" --bed" if b["voice_share"] > TALKY else ""))
            continue
        if tid in used:
            errors.append(f"{tid} is used twice ({used[tid]} and {b['id']}) — every block gets its own track")
        used[tid] = b["id"]
        if tracks is None:
            continue
        t = tracks.get(tid)
        if t is None:
            close = [k for k in tracks if tid.lower() in k][:3]
            errors.append(f"{b['id']}: no track {tid!r} in the library" + (f" (did you mean {', '.join(close)}?)" if close else ""))
            continue
        if b["length"] > SHORT and b["voice_share"] > TALKY and (t.get("talk_bed") or 0) < BED_MIN:
            warnings.append(f"{b['id']}: {b['voice_share']:.0%} talking, but {tid} is busy under a voice "
                            f"(bed {t.get('talk_bed') or 0:.2f}) — fine if the user likes it, else pick with --bed")
    return out, errors, warnings
