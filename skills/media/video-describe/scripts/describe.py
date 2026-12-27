# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "pillow>=10"]
# ///
"""Prepare candidate shots for visual description, then merge the descriptions back.

    uv run scripts/describe.py prepare [--media ID ...] [--batch-size 20] [--include-rejects] [--redo]
    uv run scripts/describe.py merge
    uv run scripts/describe.py status

The describing itself is done by the agent (or parallel subagents) looking at the batch
images: this script never calls a model. `prepare` picks the shots worth looking at
(video-scenes shots minus video-quality rejects), groups them into batches in shooting
order and writes, per batch, a contact sheet `batch-NN.jpg` and a self-contained task
`batch-NN.md` under `.edit/describe/`. Whoever describes a batch writes
`batch-NN.result.json`; `merge` validates those and writes
`.edit/analysis/<id>/describe.json` for each clip.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace, pick_media  # noqa: E402

SKILL_DIR = Path(__file__).resolve().parent.parent
RUBRIC = SKILL_DIR / "references" / "rubric.md"
METHOD = "agent-vision"
SHOT_TYPES = {"establishing", "wide", "medium", "closeup", "detail", "pov", "selfie", "talking", "other"}
TEXT_FIELDS = ("summary", "subject", "location", "action", "mood")
THUMB_W = 320
GAP_SPLIT = 30 * 60   # start a new batch at a shooting gap this long (s)…
MIN_BATCH = 8         # …once the current batch has at least this many shots
# Measured cost of one batch of 20 when subagents do the reading (image, task text, written
# result, plus each subagent's own overhead): 10 batches over 2 subagents took ~172k tokens.
TOKENS_PER_BATCH = 17000
LANG_NAMES = {"zh-Hant": "繁體中文 (Taiwan Traditional Chinese)", "zh-Hans": "简体中文", "en": "English", "ja": "日本語"}


# ------------------------------------------------------------------ helpers

def fmt(t: float) -> str:
    m, s = divmod(max(t, 0.0), 60)
    return f"{int(m):02d}:{s:04.1f}"


def short_media(media_id: str) -> str:
    """DJI_20261128114925_0655_D -> DJI_0655: keeps labels short on the sheet."""
    parts = media_id.split("_")
    if len(parts) >= 3 and parts[0].isalpha() and len(parts[1]) >= 12 and parts[1].isdigit():
        return f"{parts[0]}_{parts[2]}"
    return media_id if len(media_id) <= 16 else media_id[:15] + "…"


def scenes_signature(scenes: dict) -> str:
    """Changes when video-scenes re-cut the clip: old descriptions then point at the wrong pictures."""
    key = json.dumps([[s["id"], round(s["start"], 2), round(s["end"], 2)] for s in scenes.get("shots", [])])
    return hashlib.sha1(key.encode()).hexdigest()[:12]


def parse_time(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def speech_for(transcript: dict | None, start: float, end: float, limit: int = 70) -> str:
    if not transcript:
        return ""
    # Word level, by each word's midpoint: a sentence that runs across a sub-shot boundary is
    # split between the two shots instead of being shown in full on both.
    parts = []
    for seg in transcript.get("segments", []):
        if seg["end"] <= start or seg["start"] >= end:
            continue
        words = seg.get("words") or []
        if not words:
            parts.append(seg["text"])
            continue
        parts.append("".join(w["text"] for w in words if start <= (w["start"] + w["end"]) / 2 < end))
    text = "".join(parts)
    text = " ".join(text.split()).replace("|", "/")
    return text if len(text) <= limit else text[:limit - 1] + "…"


def load_optional(path: Path) -> dict | None:
    try:
        return read_json(path) if path.exists() else None
    except (OSError, json.JSONDecodeError):
        return None


def project_language(ws: Workspace) -> tuple[str, str]:
    proj = load_optional(ws.project) or {}
    script = proj.get("caption_script") or ""
    lang = proj.get("language") or ""
    key = script if script in LANG_NAMES else ("zh-Hant" if lang.startswith("zh") else lang.split("-")[0])
    return proj.get("brief", ""), LANG_NAMES.get(key, "the user's language (Traditional Chinese if unsure)")


# ------------------------------------------------------------------ prepare

def collect(ws: Workspace, only: set[str] | None, include_rejects: bool, redo: bool) -> tuple[list[dict], dict]:
    """Candidate shots in shooting order, plus counts for the report."""
    index = read_json(ws.media_index)
    stats = {"clips": 0, "no_scenes": [], "shots": 0, "rejected": 0, "done": 0, "stale": []}
    cands = []
    for m in index["media"]:
        if m["kind"] != "video" or (only and m["id"] not in only):
            continue
        stats["clips"] += 1
        a = ws.analysis(m["id"])
        scenes = load_optional(a / "scenes.json")
        if not scenes:
            stats["no_scenes"].append(m["id"])
            continue
        quality = {q["shot"]: q for q in (load_optional(a / "quality.json") or {}).get("shots", [])}
        transcript = load_optional(a / "transcript.json")
        sig = scenes_signature(scenes)
        prev = load_optional(a / "describe.json")
        described = set()
        if prev and not redo:
            if prev.get("scenes_signature") == sig:
                described = {s["shot"] for s in prev.get("shots", [])}
            else:
                stats["stale"].append(m["id"])
        t0 = parse_time(m.get("creation_time")) if m.get("creation_time_source") != "mtime" else None
        for s in scenes["shots"]:
            stats["shots"] += 1
            q = quality.get(s["id"])
            if q is not None and not q.get("usable", True) and not include_rejects:
                stats["rejected"] += 1
                continue
            if s["id"] in described:
                stats["done"] += 1
                continue
            cands.append({
                "shot": s["id"], "media": m["id"], "start": s["start"], "end": s["end"],
                "keyframes": [k["path"] for k in s.get("keyframes", [])],
                "abs": (t0.timestamp() + s["start"]) if t0 else None,
                "clock": (t0.astimezone().strftime("%H:%M") if t0 else ""),
                "quality": q.get("score") if q else None,
                "faces": q.get("faces") if q else None,
                "speech": speech_for(transcript, s["start"], s["end"]),
                "gps": m.get("gps"),
            })
    # shooting order; clips without a trusted time go last, in name order
    cands.sort(key=lambda c: (c["abs"] is None, c["abs"] or 0.0, c["media"], c["start"]))
    return cands, stats


def make_batches(cands: list[dict], size: int) -> list[list[dict]]:
    batches, cur = [], []
    for c in cands:
        gap = (c["abs"] - cur[-1]["abs"]) if cur and c["abs"] is not None and cur[-1]["abs"] is not None else 0
        if cur and (len(cur) >= size or (gap > GAP_SPLIT and len(cur) >= MIN_BATCH)):
            batches.append(cur)
            cur = []
        cur.append(c)
    if cur:
        batches.append(cur)
    return batches


def draw_sheet(batch: list[dict], root: Path, out: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont

    try:
        font = ImageFont.load_default(size=26)
    except TypeError:  # Pillow < 10.1
        font = ImageFont.load_default()
    thumbs = []
    for c in batch:
        ims = []
        for p in c["keyframes"][:3]:
            try:
                im = Image.open(root / p).convert("RGB")
            except OSError:
                continue
            # fit in a THUMB_W x THUMB_W box: landscape fills the width, portrait keeps rows short
            k = min(THUMB_W / im.width, THUMB_W / im.height)
            if abs(k - 1) > 0.01:
                im = im.resize((max(2, round(im.width * k)), max(2, round(im.height * k))))
            ims.append(im)
        thumbs.append(ims)
    label_h, cell_w = 34, THUMB_W * 3 + 12
    pairs = [thumbs[i:i + 2] for i in range(0, len(thumbs), 2)]
    row_h = [max((im.height for cell in pair for im in cell), default=180) + label_h for pair in pairs]
    sheet = Image.new("RGB", (cell_w * 2, sum(row_h)), (24, 24, 24))
    draw = ImageDraw.Draw(sheet)
    for j, (c, ims) in enumerate(zip(batch, thumbs)):
        x0, y0 = (j % 2) * cell_w, sum(row_h[:j // 2])
        label = f"#{j + 1:02d}  {short_media(c['media'])}:{c['shot'].split(':')[-1]}  {c['end'] - c['start']:.1f}s"
        draw.text((x0 + 6, y0 + 4), label, fill=(255, 220, 0), font=font)
        if not ims:
            draw.text((x0 + 6, y0 + label_h + 6), "(no keyframes)", fill=(200, 80, 80), font=font)
        for k, im in enumerate(ims):
            sheet.paste(im, (x0 + k * THUMB_W + (THUMB_W - im.width) // 2, y0 + label_h))
    sheet.save(out, quality=85)


def task_text(bid: str, batch: list[dict], sheet: Path, result: Path, brief: str, language: str) -> str:
    rows = []
    for j, c in enumerate(batch, 1):
        q = "" if c["quality"] is None else f"{c['quality']:.2f}"
        rows.append(f"| #{j:02d} | `{c['shot']}` | {c['end'] - c['start']:.1f}s | {c['clock']} | {q} "
                    f"| {c['faces'] if c['faces'] is not None else ''} | {c['speech']} |")
    gps = next((c["gps"] for c in batch if c.get("gps")), None)
    example = {"batch": bid, "shots": [{
        "shot": batch[0]["shot"], "summary": "…", "subject": "…", "location": "…", "action": "…",
        "mood": "…", "shot_type": "wide", "highlight": 0.4, "tags": ["trail", "forest"]}]}
    return "\n".join([
        f"# Describe {bid} ({len(batch)} shots)",
        "",
        f"- Project brief: {brief or '(none given)'}",
        f"- Write `summary`, `subject`, `location`, `action`, `mood` in: {language}. `tags` in English.",
        *([f"- GPS of some clips in this batch: {gps.get('lat'):.4f}, {gps.get('lon'):.4f}"] if gps and "lat" in gps else []),
        f"- Look at this image (read it once, full size): `{sheet}`",
        "  Each cell = one shot, frames at 15 % / 50 % / 85 % left to right, labelled `#NN`.",
        "",
        "| # | shot id | length | clock | quality | faces | speech during the shot |",
        "|---|---|---|---|---|---|---|",
        *rows,
        "",
        f"Write the result as JSON to `{result}` — one entry per row above, `shot` copied from the table:",
        "",
        "```json",
        json.dumps(example, ensure_ascii=False, indent=2),
        "```",
        "",
        "---",
        "",
        RUBRIC.read_text(encoding="utf-8").strip(),
        "",
    ])


def cmd_prepare(args) -> int:
    ws = Workspace(args.root)
    if not ws.media_index.exists():
        print("No .edit/media/index.json — run video-ingest first.")
        return 1
    only = {m["id"] for m in pick_media(read_json(ws.media_index)["media"], args.media)} if args.media else None
    cands, st = collect(ws, only, args.include_rejects, args.redo)
    out_dir = ws.edit / "describe"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("batch-*"):
        old.unlink()
    if st["no_scenes"]:
        print(f"{len(st['no_scenes'])} clip(s) have no scenes.json — run video-scenes first: "
              + ", ".join(st["no_scenes"][:8]) + (" …" if len(st["no_scenes"]) > 8 else ""))
    brief, language = project_language(ws)
    batches = make_batches(cands, args.batch_size)
    manifest = {"version": 1, "prepared_at": datetime.now(UTC).isoformat(timespec="seconds"),
                "method": METHOD, "batches": []}
    for n, batch in enumerate(batches, 1):
        bid = f"batch-{n:02d}"
        sheet, task, result = (out_dir / f"{bid}.{ext}" for ext in ("jpg", "md", "result.json"))
        draw_sheet(batch, ws.root, sheet)
        task.write_text(task_text(bid, batch, sheet, result, brief, language), encoding="utf-8")
        manifest["batches"].append({"id": bid, "task": task.relative_to(ws.root).as_posix(),
                                    "sheet": sheet.relative_to(ws.root).as_posix(),
                                    "result": result.relative_to(ws.root).as_posix(),
                                    "shots": [c["shot"] for c in batch]})
    write_json(out_dir / "manifest.json", manifest)

    print(f"{st['shots']} shots in {st['clips']} clips: {st['rejected']} rejected by video-quality, "
          f"{st['done']} already described, {len(cands)} to describe.")
    if st["stale"]:
        print(f"Re-describing {len(st['stale'])} clip(s) whose shots changed since they were described.")
    if not batches:
        print("Nothing to describe. Run `describe.py merge` if result files are waiting, else you're done.")
        return 0
    print(f"{len(batches)} batch(es) of up to {args.batch_size} shots, about "
          f"{len(batches) * TOKENS_PER_BATCH // 1000}k tokens to read them all.")
    for b in manifest["batches"]:
        print(f"  {ws.root / b['task']}  ({len(b['shots'])} shots)")
    print("\nFor each batch: read the .md task, look at its .jpg, write the .result.json it names. "
          "Then run `describe.py merge`.")
    return 0


# ------------------------------------------------------------------ merge

def check_entry(e: dict, allowed: set[str]) -> tuple[dict | None, str | None]:
    if not isinstance(e, dict):
        return None, "entry is not an object"
    shot = e.get("shot")
    if shot not in allowed:
        return None, f"unknown shot id {shot!r}"
    if not str(e.get("summary") or "").strip():
        return None, f"{shot}: empty summary"
    try:
        hl = float(e.get("highlight"))
    except (TypeError, ValueError):
        return None, f"{shot}: highlight missing or not a number"
    if not 0 <= hl <= 1:
        return None, f"{shot}: highlight {hl} outside 0–1"
    out = {"shot": shot, "highlight": round(hl, 2)}
    for f in TEXT_FIELDS:
        v = str(e.get(f) or "").strip()
        if v:
            out[f] = v
    st = str(e.get("shot_type") or "").strip().lower()
    if st:
        if st not in SHOT_TYPES:
            return None, f"{shot}: shot_type {st!r} is not one of {sorted(SHOT_TYPES)}"
        out["shot_type"] = st
    tags = e.get("tags") or []
    if isinstance(tags, str):
        tags = [t for t in tags.replace("，", ",").split(",")]
    out["tags"] = sorted({str(t).strip().lower() for t in tags if str(t).strip()})
    if not out["tags"]:
        del out["tags"]
    return out, None


def cmd_merge(args) -> int:
    ws = Workspace(args.root)
    out_dir = ws.edit / "describe"
    mpath = out_dir / "manifest.json"
    if not mpath.exists():
        print("No .edit/describe/manifest.json — run `describe.py prepare` first.")
        return 1
    manifest = read_json(mpath)
    new: dict[str, dict[str, dict]] = {}
    errors, missing_batches, missing_shots = [], [], []
    for b in manifest["batches"]:
        rp = ws.root / b["result"]
        if not rp.exists():
            missing_batches.append(b["id"])
            continue
        try:
            data = json.loads(rp.read_text(encoding="utf-8"))
        except json.JSONDecodeError as ex:
            errors.append(f"{b['id']}: not valid JSON ({ex})")
            continue
        entries = data.get("shots", []) if isinstance(data, dict) else data
        allowed = set(b["shots"])
        seen = set()
        for e in entries:
            entry, err = check_entry(e, allowed)
            if err:
                errors.append(f"{b['id']}: {err}")
                continue
            seen.add(entry["shot"])
            new.setdefault(entry["shot"].rsplit(":", 1)[0], {})[entry["shot"]] = entry
        missing_shots += [f"{b['id']}: {s}" for s in b["shots"] if s not in seen]

    written = 0
    for media_id, shots in new.items():
        a = ws.analysis(media_id)
        scenes = load_optional(a / "scenes.json") or {}
        sig = scenes_signature(scenes)
        order = {s["id"]: i for i, s in enumerate(scenes.get("shots", []))}
        prev = load_optional(a / "describe.json")
        keep = {s["shot"]: s for s in prev.get("shots", [])} if prev and prev.get("scenes_signature") == sig else {}
        keep.update(shots)
        doc = {"version": 1, "media": media_id, "method": manifest.get("method", METHOD),
               "scenes_signature": sig,
               "updated_at": datetime.now(UTC).isoformat(timespec="seconds"),
               "shots": sorted(keep.values(), key=lambda s: order.get(s["shot"], 1 << 30))}
        write_json(a / "describe.json", doc, schema="describe")
        written += len(shots)

    print(f"Merged {written} shot description(s) into {len(new)} clip(s): .edit/analysis/<id>/describe.json")
    if missing_batches:
        print(f"{len(missing_batches)} batch(es) have no result yet: {', '.join(missing_batches)}")
    if missing_shots:
        print(f"{len(missing_shots)} shot(s) missing from their batch result:")
        for s in missing_shots[:20]:
            print(f"  {s}")
    if errors:
        print(f"{len(errors)} invalid entr{'y' if len(errors) == 1 else 'ies'} (fix the result file and merge again):")
        for e in errors[:20]:
            print(f"  {e}")
    return 1 if errors or missing_shots or missing_batches else 0


# ------------------------------------------------------------------ status

def cmd_status(args) -> int:
    ws = Workspace(args.root)
    if not ws.media_index.exists():
        print("No .edit/media/index.json — run video-ingest first.")
        return 1
    cands, st = collect(ws, None, False, False)
    print(f"{st['shots']} shots, {st['rejected']} rejected, {st['done']} described, {len(cands)} still to describe.")
    hl = []
    for m in read_json(ws.media_index)["media"]:
        d = load_optional(ws.analysis(m["id"]) / "describe.json")
        hl += [(s["highlight"], s["shot"], s["summary"]) for s in (d or {}).get("shots", [])]
    if hl:
        hl.sort(reverse=True)
        print("Top highlights:")
        for h, shot, summ in hl[:10]:
            print(f"  {h:.2f}  {shot}  {summ}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare", help="pick candidate shots and write batch sheets + tasks")
    p.add_argument("--media", nargs="*", help="only these media ids")
    p.add_argument("--batch-size", type=int, default=20)
    p.add_argument("--include-rejects", action="store_true", help="also describe shots video-quality rejected")
    p.add_argument("--redo", action="store_true", help="describe again even if already described")
    sub.add_parser("merge", help="validate batch results and write describe.json per clip")
    sub.add_parser("status", help="progress and top highlights")
    args = ap.parse_args()
    return {"prepare": cmd_prepare, "merge": cmd_merge, "status": cmd_status}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
