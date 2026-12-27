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
"""A second opinion on unclear sentences: the bigger speech model, with and without the glossary.

    uv run scripts/listen.py --media DJI_0019 DJI_0025 [--root DIR] [--language zh] [--model NAME]

Prints, per clip, the transcript as it is and two more hearings. Where all agree, the words are
right; where they differ, the reader decides (a place name on the route, a homophone) or asks the
user. The glossary helps a real name come out right, but it can also put a name where none was
said: a name that only appears with the glossary needs a second look. Changes nothing: corrections
go into review.md (video-captions).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "_shared"))
sys.path.insert(0, str(HERE))
import backends  # noqa: E402
import textproc  # noqa: E402
import transcribe  # noqa: E402
from editkit.jsonio import read_json  # noqa: E402
from editkit.paths import Workspace, pick_media, short_id  # noqa: E402


def hearings(backend, wav: Path, language: str | None, prompt: str, script: str, terms: list[str]) -> list[tuple[str, str]]:
    """[(what was given to the model, what it heard)]"""
    out = []
    for name, p in (("with glossary", prompt), ("without", "")):
        segs, lang = backend.transcribe(str(wav), language, p)
        text = " ".join(s["text"].strip() for s in segs)
        if textproc.lang_key(str(lang)) in ("zh", "yue") and script == "zh-Hant":
            text = "".join(textproc.to_traditional([text], terms=terms))
        out.append((name, text or "(nothing)"))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root")
    ap.add_argument("--media", nargs="+", required=True, help="clips by id, short id or file name")
    ap.add_argument("--backend", default="auto", choices=["auto", *backends.BACKENDS])
    ap.add_argument("--model", help="default: the backend's bigger model")
    ap.add_argument("--language")
    a = ap.parse_args()
    ws = Workspace(a.root)
    if not ws.media_index.exists():
        print("No .edit/media/index.json — run video-ingest first.")
        return 1
    media = pick_media([m for m in read_json(ws.media_index)["media"] if m.get("audio")], a.media)
    project = read_json(ws.project) if ws.project.exists() else {}
    language = a.language or (project.get("language") if project.get("language") not in (None, "", "auto") else None)
    try:
        backend = backends.choose(a.backend, model=a.model)
    except RuntimeError as e:
        print(f"Cannot transcribe: {e}")
        return 1
    if not a.model:
        backend = transcribe.bigger_backend(backend) or backend
    if backend.name == "groq":
        print("note: groq uploads each clip's audio to api.groq.com", file=sys.stderr)
    terms = [g["term"] for g in project.get("glossary", []) if g.get("term")]
    prompt = transcribe.build_prompt(project, language)
    print(f"second hearing by {backend.model}")
    for m in media:
        doc = ws.analysis(m["id"]) / "transcript.json"
        now = " ".join(s["text"] for s in read_json(doc)["segments"]) if doc.exists() else "(not transcribed)"
        print(f"\n{short_id(m['id'])}\n  transcript now  {now}")
        for name, text in hearings(backend, transcribe.audio_file(ws, m), language, prompt,
                                   project.get("caption_script", "zh-Hant"), terms):
            print(f"  {name:<14}  {text}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
