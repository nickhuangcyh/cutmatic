# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "jsonschema>=4.22",
#   "opencc-python-reimplemented>=0.1.7",
#   "httpx>=0.27",
#   "numpy>=1.26",
#   "onnxruntime>=1.18",
#   "mlx-whisper>=0.4; sys_platform == 'darwin' and platform_machine == 'arm64'",
#   "faster-whisper>=1.1; sys_platform != 'darwin' or platform_machine != 'arm64'",
# ]
# ///
"""Transcribe every clip's speech into word-timed text, before any editing happens.

    uv run scripts/transcribe.py [--root DIR] [--backend auto|mlx|faster|groq] [--language zh]
                                 [--media ID ...] [--force]

Reads `.edit/media/index.json` (video-ingest) and, if present, `.edit/project.json`
(brief, language, glossary). Writes `.edit/analysis/<id>/transcript.json` (schema
references/schemas/transcript.schema.json) and a readable `transcript.txt` beside it.

Transcribing the *raw* clips is deliberate: the director needs the words to decide
what to keep, the full context gives better recognition than cut fragments, and the
word timings are later mapped onto the final cut (editkit.timemap) — so the cut is
never re-transcribed.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "_shared"))
sys.path.insert(0, str(HERE))
import backends  # noqa: E402
import textproc  # noqa: E402
import vad  # noqa: E402
from editkit import ffmpeg  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

LANG_NAMES = {"chinese": "zh", "mandarin": "zh", "english": "en", "japanese": "ja", "korean": "ko",
              "cantonese": "yue", "taiwanese": "zh"}
TEXTPROC_VERSION = 5  # bump when post-processing changes so cached transcripts are rebuilt
MIN_VOICED = 0.3   # a segment needs at least this share of detected voice to be kept
PROMPT_LEAD = {
    # A punctuated example sentence is the most reliable way to make Whisper punctuate.
    "zh": "大家好，歡迎收看這支影片。今天天氣很好，我們出發吧！",
    "en": "The following is a narrated video, with punctuation.",
    "ja": "以下は動画のナレーションです。",
}


def build_prompt(project: dict, language: str | None) -> str:
    """Brief + glossary as the model's initial prompt (Whisper reads ~220 tokens of it).

    The prompt nudges spelling of proper nouns and, for Chinese, Traditional characters
    and punctuation. It is a hint, not a guarantee — caption review (gate 3) catches the rest.
    """
    lead = PROMPT_LEAD.get(textproc.lang_key(language or project.get("language", "")), "")
    parts = [lead] if lead else []
    if project.get("brief"):
        parts.append(project["brief"].strip())
    terms = [g["term"] for g in project.get("glossary", []) if g.get("term")]
    if terms:
        parts.append("、".join(terms[:40]))
    return " ".join(parts)[:400]


def extract_audio(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(".part.wav")
    ffmpeg.run(["-i", str(src), "-map", "0:a:0", "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(tmp)])
    tmp.replace(dst)


def normalise(media_id: str, raw: list[dict], language: str, caption_script: str,
              speech: list[list[float]] | None = None, terms: list[str] | None = None) -> tuple[list[dict], list[dict]]:
    zh = textproc.lang_key(language) in ("zh", "yue")
    kept, dropped = textproc.drop_hallucinations(raw, expect_cjk=zh)
    if speech is not None:
        voiced = []
        for s in kept:
            if vad.overlap(s["start"], s["end"], speech) < MIN_VOICED:
                dropped.append({**s, "dropped_reason": "no voice activity (VAD)"})
            else:
                voiced.append(s)
        kept = voiced
    # 1) words with converted text, each remembering its backend segment's confidence
    flat: list[dict] = []
    for s in kept:
        words = s["words"] or [{"start": s["start"], "end": s["end"], "text": s["text"], "prob": None}]
        texts = [w["text"] for w in words]
        if zh and caption_script == "zh-Hant":
            texts = textproc.to_traditional(texts, terms=terms)
        if zh:
            texts = textproc.zh_punct(texts)
        for w, t in zip(words, texts):
            flat.append({**w, "text": t, "_lp": s.get("avg_logprob"), "_nsp": s.get("no_speech_prob")})
    # 2) sentence-sized segments with stable ids
    segs, n = [], 0
    sep = "" if zh or textproc.lang_key(language) == "ja" else " "
    for k, group in enumerate(textproc.resegment(flat)):
        out_words = []
        for w in group:
            out_words.append({"id": f"{media_id}:w{n:05d}", "start": round(w["start"], 3), "end": round(w["end"], 3),
                              "text": w["text"], **({"prob": round(w["prob"], 3)} if w.get("prob") is not None else {})})
            n += 1
        lps = [w["_lp"] for w in group if w.get("_lp") is not None]
        segs.append({"id": f"{media_id}:s{k:04d}", "start": out_words[0]["start"], "end": out_words[-1]["end"],
                     "text": sep.join(w["text"] for w in out_words).strip(), "words": out_words,
                     "avg_logprob": round(sum(lps) / len(lps), 3) if lps else None})
    textproc.flag_segments(segs, language)
    return segs, dropped


def fmt(t: float) -> str:
    m, s = divmod(t, 60)
    return f"{int(m):02d}:{s:04.1f}"


def write_txt(path: Path, media_id: str, segs: list[dict]) -> None:
    lines = [f"# {media_id}"]
    for s in segs:
        tag = f"  [{','.join(s['flags'])}]" if s.get("flags") else ""
        lines.append(f"[{fmt(s['start'])}-{fmt(s['end'])}] {s['text']}{tag}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root")
    ap.add_argument("--backend", default="auto", choices=["auto", *backends.BACKENDS])
    ap.add_argument("--model", help="override the backend's default model")
    ap.add_argument("--language", help="spoken language code (zh, en, ja …); default: project.json, else auto-detect")
    ap.add_argument("--media", nargs="*")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    ws = Workspace(args.root)
    if not ws.media_index.exists():
        print("No .edit/media/index.json — run video-ingest first.")
        return 1
    project = read_json(ws.project) if ws.project.exists() else {}
    language = args.language or (project.get("language") if project.get("language") not in (None, "", "auto") else None)
    caption_script = project.get("caption_script", "zh-Hant")
    prompt = build_prompt(project, language)
    terms = [g["term"] for g in project.get("glossary", []) if g.get("term")]
    try:
        backend = backends.choose(args.backend, model=args.model)
    except RuntimeError as e:
        print(f"Cannot transcribe: {e}")
        return 1
    sig = hashlib.sha1(f"{backend.name}|{backend.model}|{language}|{prompt}|{caption_script}|{TEXTPROC_VERSION}".encode()).hexdigest()[:12]

    media = [m for m in read_json(ws.media_index)["media"] if m.get("audio")]
    no_audio = [m["id"] for m in read_json(ws.media_index)["media"] if m["kind"] == "video" and not m.get("audio")]
    if args.media:
        media = [m for m in media if m["id"] in set(args.media)]
    todo = []
    for m in media:
        out = ws.analysis(m["id"]) / "transcript.json"
        if out.exists() and not args.force:
            prev = read_json(out)
            if prev.get("signature") == sig and prev.get("source_fingerprint") == m.get("fingerprint"):
                continue
        todo.append(m)
    print(f"backend {backend.name} ({backend.model}); language {language or 'auto'}; "
          f"{len(media) - len(todo)} up to date, {len(todo)} to transcribe", file=sys.stderr)
    if backend.name == "groq" and todo:
        print("note: groq uploads each clip's audio to api.groq.com", file=sys.stderr)

    t0, langs = time.time(), {}
    cache = ws.edit / "cache" / "audio"
    for i, m in enumerate(todo, 1):
        wav = cache / f"{m['id']}.wav"
        try:
            if not wav.exists():
                extract_audio(ws.root / m["path"], wav)
            speech = vad.speech_intervals(str(wav))
            raw, lang = backend.transcribe(str(wav), language, prompt) if speech else ([], language or "unknown")
        except Exception as e:  # noqa: BLE001 — one bad clip must not stop a 200-clip folder
            print(f"  [{i}/{len(todo)}] {m['id']}: FAILED {e}", file=sys.stderr)
            continue
        lang = LANG_NAMES.get(str(lang).lower(), str(lang).lower())
        segs, dropped = normalise(m["id"], raw, lang, caption_script, speech, terms)
        voiced = sum(e - s for s, e in speech)
        doc = {"version": 1, "media": m["id"], "language": lang, "backend": backend.name, "model": backend.model,
               "prompt": prompt, "signature": sig, "source_fingerprint": m.get("fingerprint"),
               "speech_ratio": round(min(1.0, voiced / m["duration"]) if m["duration"] else 0.0, 3),
               "speech": speech, "segments": segs, "dropped": dropped}
        out_dir = ws.analysis(m["id"])
        write_json(out_dir / "transcript.json", doc, schema="transcript")
        write_txt(out_dir / "transcript.txt", m["id"], segs)
        langs[lang] = langs.get(lang, 0) + 1
        print(f"  [{i}/{len(todo)}] {m['id']}: {len(segs)} segments, lang {lang}"
              + (f", dropped {len(dropped)} suspected hallucination(s)" if dropped else ""), file=sys.stderr)

    retakes = flag_retakes_across(ws, media)
    summarise(ws, media, no_audio, time.time() - t0, langs, retakes)
    return 0


def flag_retakes_across(ws: Workspace, media: list[dict]) -> int:
    """Retakes often span clips (stop recording, try again), so compare on the shared clock."""
    docs, allsegs = {}, []
    for m in media:
        p = ws.analysis(m["id"]) / "transcript.json"
        if not p.exists():
            continue
        d = read_json(p)
        docs[m["id"]] = (p, d)
        base = 0.0
        if m.get("creation_time"):
            try:
                base = datetime.fromisoformat(m["creation_time"]).timestamp()
            except ValueError:
                pass
        for s in d["segments"]:
            s.pop("retake_of", None)
            if "flags" in s:
                s["flags"] = [f for f in s["flags"] if f != "retake_candidate"] or None
                if s["flags"] is None:
                    del s["flags"]
            allsegs.append({**s, "_ref": s, "abs_start": base + s["start"]})
    allsegs.sort(key=lambda s: s["abs_start"])
    textproc.flag_retakes(allsegs)
    n = 0
    for s in allsegs:
        if "retake_of" in s:
            s["_ref"]["retake_of"] = s["retake_of"]
            s["_ref"]["flags"] = s["flags"]
            n += 1
    for p, d in docs.values():
        write_json(p, d, schema="transcript")
        write_txt(p.with_name("transcript.txt"), d["media"], d["segments"])
    return n


def summarise(ws: Workspace, media: list[dict], no_audio: list[str], secs: float, langs: dict, retakes: int) -> None:
    talk, segs, flags = [], 0, {}
    for m in media:
        p = ws.analysis(m["id"]) / "transcript.json"
        if not p.exists():
            continue
        d = read_json(p)
        segs += len(d["segments"])
        if d.get("speech_ratio", 0) >= 0.3:
            talk.append(m["id"])
        for s in d["segments"]:
            for f in s.get("flags", []):
                flags[f] = flags.get(f, 0) + 1
    print(f"\nTranscribed in {secs:.0f}s. {segs} segments across {len(media)} clips with audio; "
          f"{len(talk)} clips are mostly talking (speech ≥ 30 %).")
    if langs:
        print("  detected languages this run: " + ", ".join(f"{k} ×{v}" for k, v in langs.items()))
    if flags:
        print("  flags: " + ", ".join(f"{k} ×{v}" for k, v in sorted(flags.items())))
    if no_audio:
        print(f"  no audio track ({len(no_audio)}): " + ", ".join(no_audio))
    print("  readable text: .edit/analysis/<id>/transcript.txt")


if __name__ == "__main__":
    sys.exit(main())
