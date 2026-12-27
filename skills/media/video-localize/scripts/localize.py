# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "opencc-python-reimplemented>=0.1.7"]
# ///
"""Other-language versions of a finished vlog: captions, title / description / chapters / tags,
and the thumbnail texts — translated by the agent, checked here.

    uv run scripts/localize.py audience                 facts for choosing languages
    uv run scripts/localize.py prepare en ja            files to translate, per language
    uv run scripts/localize.py prepare                  the languages saved for the series / channel
    uv run scripts/localize.py channel-save             keep the glossary, footers and languages for the next video
    uv run scripts/localize.py fill en FILE             write numbered translations (`12|text` lines) into review.md
    uv run scripts/localize.py apply en                 check + write the SRT, metadata, thumbnail texts
    uv run scripts/localize.py status

All take `--root DIR` (the footage folder; default: here). Per language, in `.edit/localize/<lang>/`:
`review.md` (captions: `k0012 00:29.2 | 原文 | translation`), `text.json` (title, hook, body,
chapter titles, tags, hashtags, thumbnail texts). `apply` writes `captions.<lang>.srt` there,
the language into `.edit/publish/metadata.json` → localizations (youtube-metadata composes it)
and into `.edit/plan/thumbnails.json` → localized (video-thumbnail draws it).

Simplified Chinese (zh-Hans, zh-CN, zh-SG) from a Traditional original: `prepare` fills the empty
captions and texts with an OpenCC tw2sp conversion, marked `auto` in review.md and listed under
`prefilled` in text.json until the agent has read them.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
import loc as L  # noqa: E402
from editkit import avoid, channel, digest, publish, timemap  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

LANG_NAMES = {"en": "English", "ja": "日本語", "ko": "한국어", "zh-Hans": "简体中文", "zh-CN": "简体中文", "zh-SG": "简体中文",
              "es": "Español", "fr": "Français", "de": "Deutsch", "th": "ไทย", "vi": "Tiếng Việt", "id": "Bahasa Indonesia"}


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def record_path(ws: Workspace) -> Path:
    return ws.localize_dir / "localize.json"


def load_record(ws: Workspace) -> dict:
    p = record_path(ws)
    return read_json(p, "localize") if p.exists() else {"version": 1, "languages": {}}


def glossary_path(ws: Workspace) -> Path:
    return ws.localize_dir / "glossary.json"


def load_cues(ws: Workspace) -> dict:
    p = ws.captions_dir / "cues.json"
    if not p.exists():
        raise SystemExit("no captions yet — video-captions builds them (gate 3); translate after they are locked")
    return json.loads(p.read_text(encoding="utf-8"))


def cues_stamp(cues: list[dict]) -> str:
    return publish.captions_stamp(cues)


def scene_map(ws: Workspace, cues: list[dict]) -> tuple[dict[str, str], dict[str, str]]:
    tl = digest.timeline(ws)
    spans = timemap.scene_spans(tl)
    titles = {s["id"]: s.get("title", "") for s in tl.get("scenes", [])}
    of = {}
    for c in cues:
        of[c["id"]] = next((sid for sid, (a, b) in spans.items() if a - 1e-6 <= c["start"] < b - 1e-6), "")
    return of, titles


# ------------------------------------------------------------------ sources

def metadata_source(ws: Workspace) -> dict:
    m = read_json(ws.metadata) if ws.metadata.exists() else {}
    desc = m.get("description") or {}
    return {"title": m.get("title", ""), "hook": desc.get("hook", ""), "body": desc.get("body", ""),
            "chapters": {c["scene"]: c["title"] for c in m.get("chapters") or []}}


def thumbnail_source(ws: Workspace) -> dict:
    p = ws.edit / "plan" / "thumbnails.json"
    if not p.exists():
        return {}
    plan = read_json(p)
    keys = ("text", "subtext", "badge", "pill")
    return {v["id"]: {k: v[k] for k in keys if v.get(k)} for v in plan.get("variants", []) if any(v.get(k) for k in keys)}


# ------------------------------------------------------------------ audience

def cmd_audience(ws: Workspace, a) -> int:
    if a.recommend or a.choose or a.note:
        rec = load_record(ws)
        au = rec.setdefault("audience", {})
        if a.recommend:
            au["recommended"] = a.recommend
        if a.choose:
            au["chosen"] = a.choose
        if a.note:
            au["notes"] = a.note
        write_json(record_path(ws), rec, "localize")
        print(f"recorded: recommended {', '.join(au.get('recommended', [])) or '—'}; "
              f"chosen by the user {', '.join(au.get('chosen', [])) or '— (ask them)'}")
        return 0
    d = digest.build(ws)
    _, ch = channel.load(ws)
    print(f"film: {d['title'] or '(untitled)'} — {digest.fmt_time(d['duration'])}, filmed {', '.join(d['dates']) or '?'}")
    if d["route"]:
        print(f"route: {d['route']['km']} km; waypoints {', '.join(d['route']['waypoints'][:8])}")
    places = sorted({x["location"] for x in d["best"] if x.get("location")} | {c.get("title", "") for s in d["scenes"]
                                                                               for c in s["cards"]} - {""})
    if places:
        print(f"places on screen: {', '.join(places)}")
    print(f"spoken language: {d['language'] or '?'}; captions: {sum(len(s['said']) for s in d['scenes'])} lines")
    if ch:
        print(f"channel audience: {ch.get('audience') or '(not set)'}")
        print(f"channel language: {ch.get('language', '?')}")
    found = False
    for f in sorted((ws.publish_dir / "analytics").glob("*.json")) if (ws.publish_dir / "analytics").exists() else []:
        data = json.loads(f.read_text(encoding="utf-8"))
        geo = data.get("geography") or []
        if geo:
            found = True
            top = ", ".join(f"{g['country']} {g.get('share', 0):.0%}" for g in geo[:8])
            print(f"viewers by country ({f.stem}): {top}")
    ch_dir = channel.linked_dir(ws)
    if ch_dir and (ch_dir / "analytics").exists():
        for f in sorted((ch_dir / "analytics").glob("channel-*.json"))[-1:]:
            data = json.loads(f.read_text(encoding="utf-8"))
            geo = data.get("geography") or []
            if geo:
                found = True
                print(f"channel viewers by country ({f.stem}): "
                      + ", ".join(f"{g['country']} {g.get('share', 0):.0%}" for g in geo[:8]))
    if not found:
        print("no analytics yet (youtube-analytics) — ask the user where their viewers are")
    rec = load_record(ws)
    if rec["languages"]:
        print(f"already started: {', '.join(rec['languages'])}")
    return 0


# ------------------------------------------------------------------ prepare

def from_traditional(ws: Workspace) -> bool:
    lang = original_language(ws).lower()
    return lang == "zh" or lang.startswith(("zh-tw", "zh-hk", "zh-mo", "zh-hant"))


def prefill_text(text: dict, conv, ws: Workspace) -> list[str]:
    """Fill the empty texts of a Simplified text.json with the converted original; the fields filled."""
    src, done = text["source"], []

    def fill(key: str, value: str) -> str:
        if value.strip():
            done.append(key)
        return conv(value)
    for k in ("title", "hook", "body"):
        if not text[k] and src.get(k):
            text[k] = fill(k, src[k])
    for s, t in src["chapters"].items():
        if not text["chapters"].get(s) and t:
            text["chapters"][s] = fill(f"chapters.{s}", t)
    m = read_json(ws.metadata) if ws.metadata.exists() else {}
    for k in ("tags", "hashtags"):
        if not text[k] and m.get(k):
            text[k] = [conv(t) for t in m[k]]
            done.append(k)
    for v, fields in src["thumbnails"].items():
        for k, t in fields.items():
            if not text["thumbnails"].get(v, {}).get(k):
                text["thumbnails"].setdefault(v, {})[k] = fill(f"thumbnails.{v}.{k}", t)
    return done


def channel_terms(ws: Workspace, cues: list[dict], extra: list[str]) -> dict:
    """The channel glossary's terms that this video uses (in its captions, title or thumbnail texts)."""
    d, _ = channel.load(ws)
    terms = channel.glossary(d).get("terms") or {}
    blob = "\n".join([c["text"] for c in cues] + extra)
    return {t: v for t, v in terms.items() if t and t in blob}


def cmd_prepare(ws: Workspace, a) -> int:
    if not a.langs:
        _, ch = channel.load(ws)
        s, _ = channel.series_of(ws)
        a.langs = [lg for lg in channel.languages(ch, s) if lg != original_language(ws)]
        if not a.langs:
            print("which languages? none saved for this series or channel — run `audience`, ask the user, then "
                  "prepare en ja …")
            return 1
        print(f"languages saved for {'series ' + s['id'] if s and s.get('languages') else 'the channel'}: "
              f"{' '.join(a.langs)} (confirm with the user; give others to change)")
    data = load_cues(ws)
    cues = data["cues"]
    stamp = cues_stamp(cues)
    scene_of, titles = scene_map(ws, cues)
    rec = load_record(ws)
    gl = read_json(glossary_path(ws)) if glossary_path(ws).exists() else {"version": 1, "terms": {}}
    proj = read_json(ws.project) if ws.project.exists() else {}
    tl = digest.timeline(ws)
    seeds = [t["term"] for t in proj.get("glossary") or []] + \
            [o.get("params", {}).get("title", "") for o in tl.get("overlays") or []]
    for term in filter(None, seeds):
        gl["terms"].setdefault(term, {})
    msrc0 = metadata_source(ws)
    reused = channel_terms(ws, cues, [msrc0.get("title", "")] +
                           [t for f in thumbnail_source(ws).values() for t in f.values()])
    filled = 0
    for term, names in reused.items():
        mine = gl["terms"].setdefault(term, {})
        for lg, name in names.items():
            if name and not mine.get(lg):
                mine[lg] = name
                filled += 1
    if filled:
        print(f"channel glossary: {filled} name(s) filled from earlier videos ({', '.join(list(reused)[:8])}"
              f"{' …' if len(reused) > 8 else ''}) — check they fit this video")
    _, ch_ = channel.load(ws)
    for lang in a.langs:
        for term in gl["terms"]:
            gl["terms"][term].setdefault(lang, "")
    write_json(glossary_path(ws), gl)
    msrc, tsrc = metadata_source(ws), thumbnail_source(ws)
    conv = None
    if any(L.is_simplified(lg) for lg in a.langs) and from_traditional(ws):
        conv = L.simplifier()
        if conv is None:
            print("note: OpenCC is not installed, so Simplified Chinese is not prefilled — run this script with "
                  "`uv run` (it installs opencc-python-reimplemented), or translate by hand")
    for lang in a.langs:
        d = ws.localize_dir / lang
        d.mkdir(parents=True, exist_ok=True)
        rv = d / "review.md"
        done, auto = {}, set()
        if rv.exists():
            old_review = rv.read_text(encoding="utf-8")
            _, got = L.parse_review(old_review)
            by_id = {c["id"]: c["text"] for c in cues}
            done = {k: tr for k, (src, tr) in got.items() if by_id.get(k) == src and tr}
            auto = L.parse_auto(old_review) & done.keys()
        kept = len(done)
        if conv and L.is_simplified(lang):
            for c in cues:
                if c["id"] not in done:
                    done[c["id"]] = conv(c["text"])
                    auto.add(c["id"])
        rv.write_text(L.review_text(lang, cues, done, scene_of, titles, stamp, auto), encoding="utf-8")
        tj = d / "text.json"
        old = json.loads(tj.read_text(encoding="utf-8")) if tj.exists() else {}
        text = {"version": 1, "lang": lang,
                "source": {**msrc, "thumbnails": tsrc},
                "title": old.get("title", ""), "hook": old.get("hook", ""), "body": old.get("body", ""),
                "chapters": {s: (old.get("chapters") or {}).get(s, "") for s in msrc["chapters"]},
                "tags": old.get("tags", []), "hashtags": old.get("hashtags", []),
                "thumbnails": {v: {k: ((old.get("thumbnails") or {}).get(v) or {}).get(k, "") for k in src}
                               for v, src in tsrc.items()},
                "notes": old.get("notes", ""), "prefilled": list(old.get("prefilled") or [])}
        if old.get("footer"):
            text["footer"] = old["footer"]
        elif isinstance((ch_ or {}).get("description_footer"), dict) and ch_["description_footer"].get(lang):
            text["footer"] = ch_["description_footer"][lang]          # the channel's footer in this language
        if conv and L.is_simplified(lang):
            text["prefilled"] += [k for k in prefill_text(text, conv, ws) if k not in text["prefilled"]]
        if not text["prefilled"]:
            del text["prefilled"]
        tj.write_text(json.dumps(text, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        left = len(cues) - kept
        rec["languages"].setdefault(lang, {})
        rec["languages"][lang].update({"prepared_at": now(), "cues_stamp": stamp})
        print(f"{lang}: {rv.relative_to(ws.root)} — {left} of {len(cues)} captions to translate"
              + (f" ({kept} kept from before)" if kept else "")
              + (f" ({len(done) - kept} prefilled by OpenCC, marked `auto`: read every one)" if len(done) > kept else "")
              + f"; {tj.relative_to(ws.root)} — title, hook, body, {len(msrc['chapters'])} chapters, "
                f"{len(tsrc)} thumbnail text(s)")
    write_json(record_path(ws), rec, "localize")
    empty = [t for t, v in gl["terms"].items() if any(not v.get(lg) for lg in a.langs)]
    if empty:
        print(f"glossary {glossary_path(ws).relative_to(ws.root)}: fill these first so every line uses the same name — "
              + ", ".join(empty))
    if not msrc["title"]:
        print("note: no YouTube title yet (youtube-metadata) — text.json has nothing to translate for it")
    return 0


# ------------------------------------------------------------------ apply

def apply_text(ws: Workspace, lang: str, text: dict, msrc: dict, tsrc: dict) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    if text.get("source", {}).get("title") != msrc["title"] or \
            text.get("source", {}).get("hook") != msrc["hook"] or \
            text.get("source", {}).get("chapters") != msrc["chapters"]:
        warnings.append("the Chinese title / description / chapters changed since prepare — prepare again and "
                        "update the translation")
    if msrc["title"]:
        if not text.get("title", "").strip():
            errors.append("text.json: no title")
        elif len(text["title"]) > 100:
            errors.append(f"text.json: title is {len(text['title'])} characters (YouTube allows 100)")
        if msrc["hook"] and not text.get("hook", "").strip():
            errors.append("text.json: no hook")
        if msrc["body"] and not text.get("body", "").strip():
            warnings.append("text.json: the body is not translated — the description will have only the hook")
        miss = [s for s in msrc["chapters"] if not (text.get("chapters") or {}).get(s, "").strip()]
        if miss:
            errors.append(f"text.json: chapter titles missing for {', '.join(miss)}")
    tmiss = [f"{v}.{k}" for v, src in tsrc.items() for k in src
             if not ((text.get("thumbnails") or {}).get(v) or {}).get(k, "").strip()]
    if tmiss:
        errors.append(f"text.json: thumbnail texts missing: {', '.join(tmiss)}")
    if errors:
        return errors, warnings
    if msrc["title"] and ws.metadata.exists():
        m = read_json(ws.metadata, "metadata")
        loc = {"title": text["title"].strip(), "hook": text.get("hook", "").strip(), "body": text.get("body", "").strip(),
               "chapters": {k: v.strip() for k, v in (text.get("chapters") or {}).items()},
               "tags": [t.strip() for t in text.get("tags") or [] if t.strip()],
               "hashtags": [t.strip() for t in text.get("hashtags") or [] if t.strip()]}
        if text.get("footer"):
            loc["footer"] = text["footer"]
        m.setdefault("localizations", {})[lang] = loc
        write_json(ws.metadata, m, "metadata")
    plan_p = ws.edit / "plan" / "thumbnails.json"
    if tsrc and plan_p.exists():
        plan = read_json(plan_p, "thumbnail-plan")
        plan.setdefault("localized", {})[lang] = {v: {k: s.strip() for k, s in t.items() if s.strip()}
                                                  for v, t in (text.get("thumbnails") or {}).items()}
        write_json(plan_p, plan, "thumbnail-plan")
    return errors, warnings


def public_texts(cues: list[dict], text: dict) -> list[tuple[str, str]]:
    """Every translated text viewers will see, with where it is."""
    out = [(c["id"], c["text"]) for c in cues]
    out += [(f"text.json {k}", text.get(k) or "") for k in ("title", "hook", "body", "footer")
            if isinstance(text.get(k), str)]
    out += [(f"text.json chapters.{k}", v) for k, v in (text.get("chapters") or {}).items()]
    out += [(f"text.json {k}", t) for k in ("tags", "hashtags") for t in text.get(k) or []]
    out += [(f"text.json thumbnails.{v}.{k}", t) for v, f in (text.get("thumbnails") or {}).items()
            for k, t in (f or {}).items()]
    return out


def avoid_errors(ws: Workspace, cues: list[dict], text: dict) -> list[str]:
    """project.json avoid_terms in the translation (a Simplified spelling of a Traditional name too)."""
    return avoid.describe(avoid.find(public_texts(cues, text), avoid.load(ws.root)))


def cmd_fill(ws: Workspace, a) -> int:
    rv = ws.localize_dir / a.lang / "review.md"
    if not rv.exists():
        print(f"no {a.lang} files — run: localize.py prepare {a.lang}")
        return 1
    new, bad = L.parse_numbered(Path(a.file).read_text(encoding="utf-8"))
    text, unknown = L.fill_review(rv.read_text(encoding="utf-8"), new)
    if bad or unknown or not new:
        for ln in bad[:10]:
            print(f"ERROR not `number|text`, or its number came before: {ln[:80]}")
        if unknown:
            print(f"ERROR not in review.md: {', '.join(unknown)}")
        print("nothing written" + ("" if new else ": no translations in the file"))
        return 1
    rv.write_text(text, encoding="utf-8")
    empty = [k for k, (_, tr) in L.parse_review(text)[1].items() if not tr]
    print(f"{a.lang}: {len(new)} lines filled" + (f"; still empty: {', '.join(empty)}" if empty else "; none empty")
          + f". Next: localize.py apply {a.lang}")
    return 0


def cmd_apply(ws: Workspace, a) -> int:
    lang = a.lang
    d = ws.localize_dir / lang
    if not (d / "review.md").exists():
        print(f"no {lang} files — run: localize.py prepare {lang}")
        return 1
    data = load_cues(ws)
    cues = data["cues"]
    gl = read_json(glossary_path(ws)) if glossary_path(ws).exists() else {"terms": {}}
    _, got = L.parse_review((d / "review.md").read_text(encoding="utf-8"))
    out, errors, warnings = L.build(lang, cues, got, gl.get("terms", {}))
    text = json.loads((d / "text.json").read_text(encoding="utf-8")) if (d / "text.json").exists() else {}
    unread = L.parse_auto((d / "review.md").read_text(encoding="utf-8"))
    if unread:
        warnings.append(f"{len(unread)} caption(s) still marked `auto` (converted, not read yet) — read them, then "
                        f"delete the mark: {', '.join(sorted(unread)[:10])}{' …' if len(unread) > 10 else ''}")
    if text.get("prefilled"):
        warnings.append(f"text.json: prefilled and not read yet: {', '.join(text['prefilled'])} — read them, then "
                        "empty `prefilled`")
    errors += avoid_errors(ws, out, text)
    msrc, tsrc = metadata_source(ws), thumbnail_source(ws)
    rec = load_record(ws)
    entry = rec["languages"].setdefault(lang, {})
    if errors:
        for e in errors[:40]:
            print(f"ERROR {e}")
        if len(errors) > 40:
            print(f"… {len(errors) - 40} more")
        print(f"\n{lang}: not written — fix review.md and apply again")
        entry.update({"errors": len(errors)})
        write_json(record_path(ws), rec, "localize")
        return 1
    srt = d / f"captions.{lang}.srt"
    srt.write_text(L.srt(out), encoding="utf-8")
    (d / "cues.json").write_text(json.dumps({"version": 1, "language": lang, "cues_stamp": cues_stamp(cues),
                                             "timeline_revision": data.get("timeline_revision"), "cues": out},
                                            ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    terrs, twarns = apply_text(ws, lang, text, msrc, tsrc) if text else (["no text.json — prepare again"], [])
    warnings += twarns
    for e in terrs:
        print(f"ERROR {e}")
    for w in warnings:
        print(f"warn  {w}")
    entry.update({"applied_at": now(), "cues_stamp": cues_stamp(cues), "captions": len(out),
                  "srt": str(srt.relative_to(ws.root)), "metadata": bool(msrc["title"]) and not terrs,
                  "thumbnails": bool(tsrc) and not terrs, "errors": len(terrs), "warnings": warnings})
    write_json(record_path(ws), rec, "localize")
    print(f"\n{lang}: {len(out)} captions → {srt.relative_to(ws.root)}"
          + (" ; title / description → metadata.json localizations" if entry["metadata"] else "")
          + (" ; thumbnail texts → plan localized" if entry["thumbnails"] else ""))
    if entry["metadata"]:
        print("next: youtube-metadata `metadata.py check` (composes and checks this language; the user approves again)")
    if entry["thumbnails"]:
        print(f"next: video-thumbnail `thumbnail.py render --lang {lang}`")
    budget = tag_budget(ws)
    for i, line in enumerate(budget):
        print(("warn  " if i else "") + line)
    if text.get("notes"):
        print(f"\nnotes (tell the user): {text['notes']}")
    print("\nspot checks — back-translate these for the user:")
    for c in L.spot_checks(out):
        print(f"  {c['id']} {L.tc(c['start'])}  {' / '.join(c['source'])}  →  {' / '.join(c['lines'])}")
    return 1 if terrs else 0


def tags_length(tags: list[str]) -> int:
    """YouTube's count (as youtube-metadata counts it): a tag with a space is quoted, tags joined by commas."""
    return sum(len(t) + (2 if " " in t else 0) for t in tags) + max(0, len(tags) - 1)


TAGS_MAX = 500


def tag_budget(ws: Workspace) -> list[str]:
    """Every language's tags share one 500-character budget on YouTube: what is used, by whom."""
    if not ws.metadata.exists():
        return []
    m = read_json(ws.metadata)
    tags = list(dict.fromkeys(t.strip() for t in m.get("tags") or [] if t.strip()))
    main = tags_length(tags)
    per = {}
    for code, loc in (m.get("localizations") or {}).items():
        new = [t.strip() for t in loc.get("tags") or [] if t.strip() and t.strip() not in tags]
        before = tags_length(tags)
        tags += new
        per[code] = tags_length(tags) - before
    total = tags_length(tags)
    line = (f"tags: {total}/{TAGS_MAX} characters for every language together (original {main}, "
            + ", ".join(f"{c} {n}" for c, n in per.items()) + ")")
    if total <= TAGS_MAX:
        return [line]
    n = max(1, len(per))
    quota = max(0, (TAGS_MAX - main) // n)
    return [line, f"over YouTube's limit — keep 2–5 of each language's most searched tags (about {quota} "
                  "characters per language), or drop weak original tags; youtube-metadata `check` refuses it"]


def original_language(ws: Workspace) -> str:
    """The language the title and captions are written in (metadata.json, else the channel's)."""
    if ws.metadata.exists():
        lang = read_json(ws.metadata).get("language")
        if lang:
            return lang
    _, ch = channel.load(ws)
    return (ch or {}).get("language") or "zh-TW"


def cmd_channel_save(ws: Workspace, a) -> int:
    """Keep what the next video of the channel reuses: the glossary's filled names, each language's
    footer and the languages themselves (in the series when the video has one, else the channel)."""
    d, ch = channel.require(ws)
    rec = load_record(ws)
    langs = a.langs or [lg for lg, e in rec["languages"].items() if e.get("applied_at")]
    if not langs:
        print("no language applied yet — apply first")
        return 1
    gl = read_json(glossary_path(ws)) if glossary_path(ws).exists() else {"terms": {}}
    cg = channel.glossary(d)
    added = 0
    for term, names in (gl.get("terms") or {}).items():
        keep = {lg: n for lg, n in names.items() if n and lg in langs}
        if not keep or (a.terms and term not in a.terms):
            continue
        mine = cg["terms"].setdefault(term, {})
        for lg, n in keep.items():
            if mine.get(lg) != n and (a.overwrite or not mine.get(lg)):
                mine[lg] = n
                added += 1
    f = channel.save_glossary(d, cg)
    print(f"{f}: {added} name(s) saved, {len(cg['terms'])} terms in all")
    foot = ch.get("description_footer") or ""
    if not isinstance(foot, dict):
        foot = {ch.get("language") or original_language(ws): foot} if foot else {}
    nf = 0
    for lg in langs:
        tj = ws.localize_dir / lg / "text.json"
        t = json.loads(tj.read_text(encoding="utf-8")) if tj.exists() else {}
        if t.get("footer") and (a.overwrite or not foot.get(lg)):
            foot[lg] = t["footer"]
            nf += 1
    if foot:
        ch["description_footer"] = foot
    s, _ = channel.series_of(ws)
    target = s if s is not None else ch.setdefault("localize", {})
    target["languages"] = list(dict.fromkeys(list(target.get("languages") or []) + langs))
    write_json(d / channel.CHANNEL_FILE, ch, "channel")
    print(f"channel.json: {nf} footer(s) saved; languages {' '.join(target['languages'])} saved "
          f"{'for series ' + s['id'] if s is not None else 'for the channel'}")
    print("the next video: `localize.py prepare` (no languages) starts from these")
    return 0


def cmd_status(ws: Workspace, a) -> int:
    rec = load_record(ws)
    if not rec["languages"]:
        print("no languages yet")
        return 0
    stamp = cues_stamp(load_cues(ws)["cues"]) if (ws.captions_dir / "cues.json").exists() else None
    for lang, e in rec["languages"].items():
        print(f"{lang} ({LANG_NAMES.get(lang, lang)}): {state(e, stamp)}")
    return 0


def state(e: dict, stamp: str | None) -> str:
    if not e.get("applied_at"):
        return "prepared, being translated"
    parts = [f"{e.get('captions', 0)} captions"]
    if e.get("metadata"):
        parts.append("metadata")
    if e.get("thumbnails"):
        parts.append("thumbnail texts")
    s = ", ".join(parts)
    if e.get("errors"):
        s += f" ({e['errors']} error(s))"
    if stamp and e.get("cues_stamp") != stamp:
        s += " — the captions changed since: prepare + apply again"
    return s


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("audience")
    s.add_argument("--recommend", nargs="+", help="record your recommendation (language codes, best first)")
    s.add_argument("--choose", nargs="+", help="record the languages the user chose")
    s.add_argument("--note", help="record why (one paragraph)")
    s = sub.add_parser("prepare")
    s.add_argument("langs", nargs="*", help="YouTube language codes: en ja ko zh-Hans es … (default: the ones saved "
                   "for the series or channel)")
    s = sub.add_parser("channel-save", help="keep glossary names, footers and languages in the channel folder")
    s.add_argument("langs", nargs="*", help="default: every applied language")
    s.add_argument("--terms", nargs="+", help="save only these glossary terms (default: all filled ones)")
    s.add_argument("--overwrite", action="store_true", help="replace names / footers the channel already has")
    s = sub.add_parser("fill", help="write numbered translations into review.md")
    s.add_argument("lang")
    s.add_argument("file", help="lines of `12|translation` (the cue's number; ^ and - as in review.md)")
    s = sub.add_parser("apply")
    s.add_argument("lang")
    sub.add_parser("status")
    a = ap.parse_args()
    ws = Workspace(a.root) if a.root else Workspace()
    if a.cmd == "prepare":
        orig = original_language(ws)
        if orig in a.langs:
            ap.error(f"{orig} is the video's own language — translate into others")
    try:
        return {"audience": cmd_audience, "prepare": cmd_prepare, "apply": cmd_apply, "fill": cmd_fill, "status": cmd_status,
                "channel-save": cmd_channel_save}[a.cmd](ws, a)
    except (FileNotFoundError, ValueError, channel.ChannelError) as e:
        print(e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
