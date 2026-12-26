# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22"]
# ///
"""Where is this edit? Pipeline progress per step and the next thing to do.

    uv run scripts/status.py [--root DIR]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit.exportkey import export_key  # noqa: E402
from editkit.paths import Workspace  # noqa: E402


def load(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    except (OSError, json.JSONDecodeError):
        return None


def _audio_key(ws: Workspace, tl: dict | None) -> str | None:
    if not tl:
        return None
    from editkit import audio, timemap
    return audio.audio_key(timemap.normalize(json.loads(json.dumps(tl))))


def _cards(ws: Workspace, tl: dict | None) -> tuple[int, str | None]:
    """(cards on the timeline, why they are out of date or None)."""
    if not tl:
        return 0, None
    from editkit import overlays
    return len(tl.get("overlays") or []), overlays.stale_reason(ws, tl)


def _cards_key(tl: dict | None) -> str | None:
    from editkit import overlays
    return overlays.overlays_key(tl) if tl else None


def _publishing(ws: Workspace, tl: dict | None) -> None:
    """Lines 22+: what goes out with the video (optional skills), shown once started."""
    th = lz = None
    m = load(ws.metadata)
    if m:
        from editkit import publish
        c = m.get("compiled") or {}
        stale = bool(tl) and c.get("key") != publish.metadata_key(ws, tl)
        state = ("stale — the cut or the music changed: check again" if c and stale else
                 "approved" if (m.get("approved") or {}).get("hash") == c.get("hash") and c else
                 "checked, waiting for the user's OK" if c else "draft")
        langs = ", ".join(sorted(c.get("localizations") or {})) if c else ""
        print(f"22. YouTube metadata (youtube-metadata, optional): {state}" + (f"; also in {langs}" if langs else ""))
    th = load(ws.publish_dir / "thumbnails" / "thumbnails.json")
    if th:
        main_ = sorted({r["id"] for r in th.get("rendered", []) if not r.get("lang")})
        langs = sorted({r["lang"] for r in th.get("rendered", []) if r.get("lang")})
        rev = (tl or {}).get("revision")
        used = {r["frame"] for r in th.get("rendered", [])}
        frames = [c for c in th.get("candidates", []) if c.get("origin") == "film" and (c["id"] in used or not used)]
        old = sorted({c.get("timeline_revision", th.get("timeline_revision")) for c in frames} - {None, rev}) \
            if rev is not None else []
        when = old[0] if old else None
        state = (f"{len(main_)} rendered ({', '.join(main_)})" if main_ else
                 f"{len(th.get('candidates', []))} candidate frames, no variant rendered")
        if th.get("chosen"):
            state += f", chosen {', '.join(th['chosen'])}"
        if langs:
            state += f"; also in {', '.join(langs)}"
        if when is not None:
            state += f" — frames are from revision {when}, the cut is now {rev}: check they are still in the film"
        print(f"23. thumbnails (video-thumbnail, optional): {state}")
    lz = load(ws.localize_dir / "localize.json")
    if lz and lz.get("languages"):
        cues = load(ws.captions_dir / "cues.json")
        from editkit import publish
        stamp = publish.captions_stamp(cues["cues"]) if cues else None
        parts = []
        for lang, e in lz["languages"].items():
            if not e.get("applied_at"):
                parts.append(f"{lang} being translated")
            elif e.get("errors"):
                parts.append(f"{lang} has errors")
            elif stamp and e.get("cues_stamp") != stamp:
                parts.append(f"{lang} stale (captions changed)")
            else:
                parts.append(f"{lang} done")
        print(f"24. other languages (video-localize, optional): {', '.join(parts)}")
    pb = load(ws.publish_dir / "publish.json")
    if pb and pb.get("video_id"):
        sent = pb.get("sent") or {}
        m = load(ws.metadata) or {}
        behind = []
        if (m.get("compiled") or {}).get("hash") and (m["compiled"]["hash"] != sent.get("metadata_hash")):
            behind.append("metadata")
        if th and th.get("chosen") and th["chosen"][0] != (sent.get("thumbnail") or {}).get("id"):
            behind.append("thumbnail")
        if lz:
            behind += [f"{lang} captions" for lang, e in (lz.get("languages") or {}).items()
                       if e.get("applied_at") and not e.get("errors") and lang not in (sent.get("captions") or {})]
        failed = [h["step"] for h in (pb.get("history") or [])[-5:] if not h.get("ok")]
        state = f"video {pb['video_id']} ({sent.get('privacy', '?')}" + \
                (f", public at {sent['publish_at']}" if sent.get("publish_at") else "") + ")"
        if behind:
            state += f"; not sent yet: {', '.join(behind)} — publish.py plan"
        if failed:
            state += f"; last send failed at {failed[-1]}"
        print(f"25. on YouTube (youtube-publish, optional): {state}")
    ad = ws.publish_dir / "analytics"
    recs = sorted(f for f in ad.glob("*.json") if re.match(r"^\d{4}-\d{2}-\d{2}\.json$", f.name)) if ad.exists() else []
    if recs:
        rec = load(recs[-1]) or {}
        state = f"fetched {recs[-1].stem} ({rec.get('days_since_publish', '?')} days after publishing)"
        state += "; report written" if (ad / "report.md").exists() else "; report not written yet — analytics.py brief"
        print(f"26. analytics (youtube-analytics, optional): {state}")
    elif pb and pb.get("video_id"):
        print("26. analytics (youtube-analytics, optional): not fetched — a few days after it goes public")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root")
    args = ap.parse_args()
    ws = Workspace(args.root)
    idx = load(ws.media_index)
    if not idx:
        print("1. video-ingest: not run  → next: run video-ingest in this folder")
        return 0
    vids = [m["id"] for m in idx["media"] if m["kind"] == "video"]
    voiced = [m["id"] for m in idx["media"] if m["kind"] == "video" and m.get("audio")]
    have = {k: sum((ws.analysis(m) / f"{k}.json").exists() for m in (voiced if k == "transcript" else vids))
            for k in ("scenes", "quality", "transcript", "describe")}

    def nothing_to_describe(m: str) -> bool:
        """video-describe skips clips whose every shot video-quality rejected."""
        q = load(ws.analysis(m) / "quality.json")
        return bool(q and q.get("shots")) and not any(s.get("usable", True) for s in q["shots"])

    have["describe"] = sum((ws.analysis(m) / "describe.json").exists() or nothing_to_describe(m) for m in vids)
    plan = ws.edit / "plan"
    steps = [
        ("video-ingest", len(vids), len(vids)),
        ("video-scenes", have["scenes"], len(vids)),
        ("video-quality", have["quality"], len(vids)),
        ("video-transcribe", have["transcript"], len(voiced)),
        ("video-describe", have["describe"], len(vids)),
    ]
    nxt = None
    for i, (name, done, total) in enumerate(steps, 1):
        mark = "done" if done >= total else f"{done}/{total} clips"
        print(f"{i}. {name}: {mark}")
        if done < total and nxt is None:
            nxt = f"run {name}" + (" (it skips clips already done)" if done else "")
    cat = plan / "catalog.md"
    outline = plan / "outline.md"
    cut = plan / "cut.json"
    tl = load(ws.timeline)
    side = load(ws.render_dir / "roughcut.json")
    qc = load(ws.qc_dir / "roughcut.json")
    rev = (tl or {}).get("revision")
    print(f"6. catalog: {'built' if cat.exists() else 'not built'}")
    print(f"7. outline (gate 1): {'written' if outline.exists() else 'not written'}")
    print(f"8. cut / timeline: {'revision ' + str(rev) if tl else ('cut.json written' if cut.exists() else 'none')}")
    in_studio = tl is not None and (load(ws.edit / "studio" / "context.json") or {}).get("revision") == rev
    exp = load(ws.edit / "studio" / "export" / "status.json")
    r_ok = side and side.get("timeline_revision") == rev
    print(f"9. rough cut render: {'current' if r_ok else ('stale (revision ' + str(side.get('timeline_revision')) + ')' if side else 'none')}"
          + ("; the user has this revision open in video-studio" if in_studio else ""))
    q_ok = qc and qc.get("timeline_revision") == rev
    print(f"10. video-qc: {('passed' if qc['passed'] else 'FAILED') if q_ok else ('stale' if qc else 'none')}")
    locked = (tl or {}).get("lock", {})
    print(f"11. picture lock (gate 2): {'locked' if locked.get('picture') else 'open'}")
    cues = load(ws.captions_dir / "cues.json")
    cqc = load(ws.qc_dir / "captions.json")
    c_ok = cues and cues.get("timeline_revision") == rev
    print(f"12. captions: {('built, ' + str(len(cues['cues'])) + ' captions') if c_ok else ('stale' if cues else 'none')}")
    cq_ok = cqc and cqc.get("timeline_revision") == rev and c_ok and \
        (ws.qc_dir / "captions.json").stat().st_mtime >= (ws.captions_dir / "cues.json").stat().st_mtime
    print(f"13. captions qc: {('passed' if cqc['passed'] else 'FAILED') if cq_ok else ('stale' if cqc else 'none')}")
    print(f"14. captions lock (gate 3): {'locked' if locked.get('captions') else 'open'}")
    mplan = load(ws.music_plan)
    music = (tl or {}).get("music") or []
    m_rough = [m["block"] for m in music if m.get("clean") is False]
    print(f"15. music: {str(len(music)) + ' blocks placed' + (' (NOT clean: ' + ', '.join(m_rough) + ')' if m_rough else '') if music else ('blocks planned, not placed' if mplan else 'none')}")
    gplan = load(ws.graphics_plan)
    n_cards, cards_why = _cards(ws, tl)
    cards_ok = gplan is not None and cards_why is None
    print(f"16. cards (video-motion-graphics): "
          f"{(str(n_cards) + ' on the timeline') if cards_ok else ('out of date' if gplan else 'none planned')}")
    mixj = load(ws.edit / "audio" / "mix.json")
    pv = load(ws.render_dir / "preview.json")
    pq = load(ws.qc_dir / "preview.json")
    fin = load(ws.render_dir / "final.json")
    fq = load(ws.qc_dir / "final.json")
    mix_ok = bool(mixj and music and mixj.get("timeline_revision") == rev
                  and mixj.get("audio_key") == _audio_key(ws, tl))
    drawn = lambda r: r.get("overlays_key") == _cards_key(tl) and cards_why is None  # noqa: E731
    pv_ok = bool(pv and mix_ok and drawn(pv) and pv.get("audio_key") == mixj.get("audio_key") and pv.get("timeline_revision") == rev
                 and pv.get("mix_made_at") == mixj.get("made_at"))
    pq_ok = bool(pq and pv_ok and pq.get("timeline_revision") == rev
                 and (ws.qc_dir / "preview.json").stat().st_mtime >= (ws.render_dir / "preview.json").stat().st_mtime)
    fin_ok = bool(fin and mix_ok and drawn(fin) and fin.get("audio_key") == mixj.get("audio_key") and fin.get("mix_made_at") == mixj.get("made_at"))
    fq_ok = bool(fq and fin_ok and (ws.qc_dir / "final.json").stat().st_mtime >= (ws.render_dir / "final.json").stat().st_mtime)
    print(f"17. mix (audio-master): {('current, ' + str(mixj['measured'].get('integrated_lufs')) + ' LUFS') if mix_ok else ('stale' if mixj else 'none')}")
    print(f"18. preview + qc (gate 4): {('passed' if pq['passed'] else 'qc FAILED') if pq_ok else ('rendered, qc to run' if pv_ok else ('stale' if pv else 'none'))}")
    print(f"19. final + qc: {('passed' if fq['passed'] else 'qc FAILED') if fq_ok else ('rendered, qc to run' if fin_ok else ('stale' if fin else 'none'))}")
    exj = load(ws.export_dir / "export.json")
    if exj:
        current = bool(tl) and exj.get("export_key") == export_key(ws, tl)
        print(f"20. export for Resolve / Final Cut / Premiere (video-export-otio, optional): "
              f"{'current' if current else 'stale — export again'}")
    ccj = load(ws.export_dir / "capcut.json")
    if ccj:
        current = bool(tl) and ccj.get("export_key") == export_key(ws, tl)
        print(f"21. CapCut draft \"{ccj.get('name')}\" (video-export-capcut, optional): "
              f"{'current' if current else 'stale — export again'}")
    _publishing(ws, tl)
    if nxt is not None and tl and locked.get("picture"):
        nxt = None          # the cut is locked: unanalysed clips are ones the edit didn't need
    if nxt is None:
        if not cat.exists():
            nxt = "build the catalog (scripts/catalog.py)"
        elif not outline.exists():
            nxt = "write the outline and show it to the user (gate 1)"
        elif not tl:
            nxt = "write cut.json from the approved outline and run scripts/build.py"
        elif in_studio and not locked.get("picture"):
            nxt = "gate 2 in video-studio: apply their notes with studio.py op, or lock the picture when they approve"
        elif not r_ok and not locked.get("picture"):
            nxt = "gate 2: open the cut in video-studio, or render the rough cut (video-render --roughcut)"
        elif not q_ok and not locked.get("picture"):
            nxt = "run video-qc on the rough cut"
        elif not locked.get("picture") and not qc["passed"]:
            nxt = "fix what video-qc reported, rebuild, render, qc again"
        elif not locked.get("picture"):
            nxt = "show the rough cut to the user; apply their notes, or lock the picture when they approve"
        elif not c_ok:
            nxt = "build captions (video-captions), do the agent pass, then show review.md (gate 3)"
        elif not cq_ok:
            nxt = "run video-qc --captions"
        elif not cqc["passed"]:
            nxt = "fix what qc --captions reported (review.md, then captions.py apply)"
        elif not locked.get("captions"):
            nxt = "gate 3: the user reviews .edit/captions/review.md; apply their edits, or lock captions when approved"
        elif not mplan or not all(b.get("track") for b in mplan.get("blocks", [])):
            nxt = "gate 4, music: write .edit/plan/music.json from the outline's music blocks and pick a track per block (step 7)"
        elif not music:
            nxt = "fit the music: music-library place, then let the user listen to each block"
        elif gplan is None:
            nxt = ("propose the place cards (step 8): write .edit/plan/graphics.json, video-motion-graphics "
                   "graphics.py check, show the list to the user — an empty card list if they want none")
        elif not cards_ok:
            nxt = f"cards: {cards_why}"
        elif exp and exp.get("state") == "running":
            nxt = "video-studio is exporting: studio.py export --status says how far it is"
        elif not fin_ok and in_studio:
            nxt = "gate 4 in video-studio: the user sets the levels and presses Export, or asks you (studio.py export)"
        elif not fin_ok and not mix_ok:
            nxt = "mix the sound: audio-master scripts/mix.py (after the user approved the music)"
        elif not fin_ok and not pv_ok:
            nxt = "render the preview: video-render --preview"
        elif not fin_ok and not pq_ok:
            nxt = "run video-qc on .edit/render/preview.mp4"
        elif not fin_ok and not pq["passed"]:
            nxt = "fix what video-qc reported on the preview (loudness → audio-master), render, qc again"
        elif not fin_ok:
            nxt = "gate 4: the user watches the preview; apply notes, or render --final when they approve"
        elif not fq_ok:
            nxt = "run video-qc on .edit/render/final.mp4"
        else:
            nxt = ("final rendered and checked — hand over final.mp4, captions.srt and music credits "
                   "(to finish it in DaVinci Resolve, Final Cut Pro or Premiere Pro: video-export-otio; "
                   "in CapCut: video-export-capcut; to publish: title, description and chapters with "
                   "youtube-metadata — SKILL.md step 11)"
                   if fq["passed"] else "fix what video-qc reported on the final")
    print(f"\nNext: {nxt}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
