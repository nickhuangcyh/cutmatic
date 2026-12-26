# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22"]
# ///
"""Title, description, tags, chapters and settings for YouTube, from the finished film.

    uv run scripts/metadata.py channel use DIR [--name N]  link this project to the channel folder
                                                           (creates DIR/channel.json to fill in)
    uv run scripts/metadata.py channel show                the channel as saved, with its edit preferences
    uv run scripts/metadata.py channel edit --set mix.duck_db=22 [--set K=V …] [--unset K …]
                                                           save editing preferences for the series
    uv run scripts/metadata.py series [show]               this video's series: label per language, playlist,
                                                           release slot, the episodes already out
    uv run scripts/metadata.py series use ID [--n 6]       this video is episode 6 of series ID
    uv run scripts/metadata.py series episode --n 4 --url URL [--title T]   record an earlier episode
    uv run scripts/metadata.py digest                      the film in one page: .edit/publish/digest.md
    uv run scripts/metadata.py chapters                    chapters proposed from the scenes
    uv run scripts/metadata.py draft                       start .edit/publish/metadata.json from the channel
    uv run scripts/metadata.py check                       compose + check; writes metadata.md, description.txt
    uv run scripts/metadata.py approve                     record the user's OK (youtube-publish needs it)
    uv run scripts/metadata.py engage prepare|check        pinned comment, quiz and poll (optional):
                                                           .edit/publish/engage.json → engage.md

All take `--root DIR` (the footage folder; default: here). The agent writes the words in
metadata.json; `check` composes the description (hook, body, chapters with exact times,
music credits, the channel's footer, hashtags) and checks YouTube's limits.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
import engage  # noqa: E402
import meta as M  # noqa: E402
from editkit import avoid, channel, digest, publish, schemas, timemap  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def scenes_of(ws: Workspace) -> tuple[dict, list[dict]]:
    tl = digest.timeline(ws)
    return tl, M.scene_list(tl, timemap.scene_spans(tl))


# ------------------------------------------------------------------ channel

def flat(d: dict, prefix: str = "") -> list[tuple[str, object]]:
    """Nested preferences as (dotted key, value) pairs."""
    out = []
    for k, v in d.items():
        if isinstance(v, dict) and v:
            out += flat(v, f"{prefix}{k}.")
        else:
            out.append((f"{prefix}{k}", v))
    return out


def parse_value(text: str):
    """A --set value: JSON when it parses (22, true, ["country"]), else the plain text."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def cmd_channel_edit(ws: Workspace, a) -> int:
    d, ch = channel.require(ws)
    if not a.set and not a.unset:
        print("nothing to change — give --set KEY=VALUE or --unset KEY (keys under edit, e.g. mix.duck_db)")
        return 1
    for item in a.set or []:
        key, eq, val = item.partition("=")
        if not eq or not key:
            print(f"--set {item}: expected KEY=VALUE")
            return 1
        channel.set_edit(ch, key.removeprefix("edit."), parse_value(val))
    for key in a.unset or []:
        if not channel.unset_edit(ch, key.removeprefix("edit.")):
            print(f"  edit.{key.removeprefix('edit.')} was not set")
    if "edit" in ch and not ch["edit"]:
        del ch["edit"]
    try:
        write_json(d / channel.CHANNEL_FILE, ch, "channel")
    except schemas.SchemaError as e:
        print(f"not saved — {e}")
        return 1
    print(f"saved {d / channel.CHANNEL_FILE}")
    show_edit(ch)
    return 0


def show_edit(ch: dict) -> None:
    prefs = flat(ch.get("edit") or {})
    if not prefs:
        print("edit preferences: none saved (channel edit --set KEY=VALUE)")
        return
    print("edit preferences:")
    for k, v in prefs:
        print(f"  {k} = {json.dumps(v, ensure_ascii=False)}")


def cmd_channel(ws: Workspace, a) -> int:
    if a.action == "edit":
        return cmd_channel_edit(ws, a)
    if a.action == "show":
        d, ch = channel.load(ws)
        if d is None:
            last = channel.defaults().get("channel")
            print("not linked to a channel folder — "
                  + (f"the one used last is {last}: confirm with the user, then: channel use \"{last}\""
                     if last else "ask the user where it is (or should be), then: channel use DIR"))
            return 1
        print(f"channel folder: {d}")
        if ch is None:
            print(f"{d / channel.CHANNEL_FILE} does not exist yet — run: channel use \"{d}\"")
            return 1
        for k, v in ch.items():
            if k not in ("version", "edit"):
                print(f"  {k}: {v}")
        show_edit(ch)
        ins = channel.insights(d)
        print(f"insights.md: {len(ins.splitlines())} lines" if ins else "insights.md: none yet")
        return 0
    folder = Path(a.dir).expanduser().resolve()
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / channel.CHANNEL_FILE
    if not f.exists():
        write_json(f, channel.template(a.name or ""), "channel")
        print(f"created {f} — fill it in with the user (SKILL.md, 'The channel'), once for every video")
    else:
        print(f"using {f}")
    channel.link(ws, folder)
    print(f"linked: .edit/project.json → channel = {folder}")
    return 0


# ------------------------------------------------------------------ series

def cmd_series(ws: Workspace, a) -> int:
    d, ch = channel.require(ws)
    lst = channel.series_list(ch)
    if a.action == "use":
        if not a.id:
            print("series use ID [--n N]")
            return 1
        if not any(x.get("id") == a.id for x in lst):
            print(f"no series '{a.id}' in {d / channel.CHANNEL_FILE} — add it to channel.json → series first "
                  f"(known: {', '.join(x['id'] for x in lst) or 'none'})")
            return 1
        channel.set_project_series(ws, a.id, a.n)
        print(f"linked: .edit/project.json → series = {a.id}" + (f", episode {a.n}" if a.n is not None else ""))
        return cmd_series_show(ws, ch)
    if a.action == "episode":
        s, _ = channel.series_of(ws)
        sid = a.id or (s or {}).get("id")
        if not sid or not a.url:
            print("series episode --url URL [--n N] [--title T] [--id SERIES]")
            return 1
        if not channel.add_episode(ch, sid, a.n, a.title or "", a.url):
            print(f"no series '{sid}' in channel.json")
            return 1
        write_json(d / channel.CHANNEL_FILE, ch, "channel")
        print(f"recorded episode {a.n if a.n is not None else '?'} of {sid}: {a.url}")
        return 0
    return cmd_series_show(ws, ch)


def cmd_series_show(ws: Workspace, ch: dict) -> int:
    lst = channel.series_list(ch)
    s, n = channel.series_of(ws)
    if s is None:
        if lst:
            print("this video is not linked to a series — if it is one, run: series use ID --n N "
                  f"(series: {', '.join(x['id'] + ' ' + x.get('title', '') for x in lst)})")
        else:
            print("the channel has no series yet. If this video belongs to one (sections of a long trail, a "
                  "numbered trip), add channel.json → series: id, title, label (with {n} or {n_zh}), "
                  "label_localized, playlist, release {weekday, time, timezone}, languages, episodes "
                  "(references/metadata-format.md, 'Series').")
        return 0
    print(f"series {s['id']}: {s.get('title', '')}" + (f" — episode {n}" if n is not None else " — episode number not set (series use ID --n N)"))
    if s.get("label"):
        langs = [ch.get("language") or "zh-TW", *sorted((s.get("label_localized") or {}).keys())]
        for lg in langs:
            print(f"  label {lg}: {channel.series_label(s, n, lg) or '(needs the episode number)'}")
    print(f"  playlist: {s.get('playlist') or '—'}")
    slot = channel.release_slot(s, ch)
    if slot:
        try:
            print(f"  release: {slot['weekday']} {slot['time']} {slot['timezone']} — next: "
                  f"{channel.next_release(slot).isoformat()} (youtube-publish --publish-at next)")
        except (channel.ChannelError, KeyError, ValueError) as e:
            print(f"  release: {slot} — {e}")
    langs = channel.languages(ch, s)
    print(f"  languages: {', '.join(langs) if langs else '— (video-localize asks, then saves them)'}")
    eps = s.get("episodes") or []
    if eps:
        print("  episodes out (for the description's series list, end screens and cards):")
        for e in eps:
            print(f"    {e.get('n', '?'):>3}  {e.get('title', '')}  {e['url']}")
    else:
        print("  episodes: none recorded (youtube-publish adds each one it sends; earlier ones: series episode)")
    return 0


# ------------------------------------------------------------------ digest, chapters, draft

def cmd_digest(ws: Workspace, a) -> int:
    p, d = digest.write(ws)
    print(f"wrote {p.relative_to(ws.root)} — read it before writing anything")
    print(f"  {len(d['scenes'])} scenes, {digest.fmt_time(d['duration'])}, lines from the {d['lines_from']}")
    if not d["locked"]["picture"]:
        print("  WARNING: the picture is not locked — scene times can still change")
    if d["film"] and not d["film"]["current"]:
        print(f"  WARNING: the {d['film']['mode']} render is older than the timeline")
    if not d["film"]:
        print("  note: no preview or final render yet")
    return 0


def cmd_chapters(ws: Workspace, a) -> int:
    _, scenes = scenes_of(ws)
    prop = M.propose_chapters(scenes)
    print(f"{len(scenes)} scenes → {len(prop)} chapter(s) (a scene under {M.CHAPTER_MIN:g} s joins its neighbour):")
    for c in prop:
        print(f"  {digest.fmt_time(c['start']):>7}  {c['scene']:<5} {c['end'] - c['start']:5.0f} s  "
              f"scenes {', '.join(c['scenes'])}  — {c['title']}")
    if len(prop) < M.CHAPTERS_MIN:
        print(f"YouTube shows chapters only with {M.CHAPTERS_MIN}+ of at least {M.CHAPTER_MIN:g} s: this film gets "
              "none — set description.chapters to false")
    else:
        print("Name each chapter for a viewer scanning the bar (what happens / where), and put them in "
              "metadata.json → chapters as [{\"scene\", \"title\"}].")
    return 0


def cmd_draft(ws: Workspace, a) -> int:
    if ws.metadata.exists() and not a.force:
        print(f"{ws.metadata.relative_to(ws.root)} exists — edit it (or --force to start over)")
        return 1
    _, ch = channel.load(ws)
    ch = ch or {}
    d = digest.build(ws)
    _, scenes = scenes_of(ws)
    prop = M.propose_chapters(scenes)
    lang = ch.get("language") or "zh-TW"
    data = {
        "version": 1, "language": lang, "audio_language": lang,
        "title_candidates": [], "title": "",
        "description": {"hook": "", "body": "", "chapters": len(prop) >= M.CHAPTERS_MIN, "credits": True,
                        "footer": True},
        "chapters": [{"scene": c["scene"], "title": c["title"]} for c in prop] if len(prop) >= M.CHAPTERS_MIN else [],
        "hashtags": list(ch.get("default_hashtags") or []), "tags": list(ch.get("default_tags") or []),
        "category_id": ch.get("category_id", "19"), "made_for_kids": bool(ch.get("made_for_kids", False)),
        "recording_date": d["dates"][0] if d["dates"] else "",
        "contains_synthetic_media": False, "notes": "",
    }
    s, _ = channel.series_of(ws)
    if s and s.get("playlist"):
        data["playlist"] = s["playlist"]
    write_json(ws.metadata, data, "metadata")
    print(f"wrote {ws.metadata.relative_to(ws.root)} — channel defaults filled in; chapter titles are the scene "
          "titles (rename them for viewers). Write title_candidates, title, description.hook/body, tags, then check.")
    if s:
        print(f"series {s['id']}: playlist {s.get('playlist') or '—'} filled in; the episodes already out "
              "(series show) go in the body's series list")
    return 0


# ------------------------------------------------------------------ check, approve

def compile_metadata(ws: Workspace, m: dict) -> tuple[dict, list[str], list[str]]:
    tl, scenes = scenes_of(ws)
    _, ch = channel.load(ws)
    ch = ch or {}
    errors, warnings = [], []
    lang = m.get("language") or ch.get("language") or ""
    if not lang:
        errors.append("language is not set (YouTube's code, e.g. zh-TW)")
    flags = m.get("description") or {}
    credits_f = ws.music_dir / "credits.txt"
    credits = credits_f.read_text(encoding="utf-8") if credits_f.exists() else ""
    if tl.get("music") and not credits:
        warnings.append("music is placed but .edit/music/credits.txt is missing — run music-library place again")

    chapters = []
    if flags.get("chapters", True):
        chapters, errs = M.chapter_times(m.get("chapters") or [], scenes)
        errors += errs
        if not m.get("chapters"):
            warnings.append("no chapters: run `chapters`, name them, or set description.chapters to false")
    hashtags = [M.norm_hashtag(h) for h in m.get("hashtags") or []]
    title = (m.get("title") or "").strip()
    desc = M.compose(flags, chapters, credits, channel.footer(ch, lang), hashtags, lang, flags)
    e, w = M.check_text(title, desc)
    errors += e
    warnings += w

    tags = list(dict.fromkeys(t.strip() for t in (m.get("tags") or []) if t.strip()))
    locs = {}
    for code, loc in (m.get("localizations") or {}).items():
        if code == lang:
            errors.append(f"localizations.{code} is the main language — edit title / description instead")
            continue
        wanted, names = m.get("chapters") or [], loc.get("chapters") or {}
        missing = [w["scene"] for w in wanted if not (names.get(w["scene"]) or "").strip()]
        lch = [{**c, "title": names.get(wanted[i]["scene"], "").strip()} for i, c in enumerate(chapters)]
        if chapters and missing:
            errors.append(f"localizations.{code}: chapter titles missing for {', '.join(missing)}")
        lhash = [M.norm_hashtag(h) for h in loc.get("hashtags") or hashtags]
        ltext = M.compose(loc, lch, credits, loc.get("footer") or channel.footer(ch, code), lhash, code, flags)
        e, w = M.check_text(loc.get("title", ""), ltext, where=f"localizations.{code}")
        errors += e
        warnings += w
        tags += [t.strip() for t in loc.get("tags") or [] if t.strip() and t.strip() not in tags]
        locs[code] = {"title": loc.get("title", "").strip(), "description": ltext}
    e, w = M.check_tags(tags, hashtags)
    errors += e
    warnings += w
    # project.json avoid_terms (an organisation's name, …) must never reach YouTube, in any language
    public = [("title", title), ("description", desc), *((f"tag '{t}'", t) for t in tags)]
    public += [(f"title_candidates[{i}]", t.get("title", "")) for i, t in enumerate(m.get("title_candidates") or [], 1)]
    public += [(f"localizations.{code}.{k}", loc[k]) for code, loc in locs.items() for k in ("title", "description")]
    errors += avoid.describe(avoid.find(public, avoid.load(ws.root)))

    cat = str(m.get("category_id") or ch.get("category_id") or "")
    if cat not in M.CATEGORIES:
        errors.append(f"category_id '{cat}' is not a YouTube category ({', '.join(f'{k} {v}' for k, v in M.CATEGORIES.items())})")
    if len(m.get("title_candidates") or []) < 3 and not m.get("approved"):
        warnings.append("fewer than 3 title candidates — give the user a real choice")
    if not (flags.get("hook") or "").strip():
        warnings.append("no hook: the first two lines are all most viewers read")
    if not m.get("recording_date"):
        warnings.append("no recording_date")
    if not (tl.get("lock") or {}).get("picture"):
        warnings.append("the picture is not locked — chapter times can still change")
    fin = ws.render_dir / "final.json"
    if not fin.exists():
        warnings.append("no final render yet — compose again after it if the cut changes")

    compiled = {
        "key": publish.metadata_key(ws, tl), "made_at": now(), "title": title, "description": desc, "tags": tags,
        "category_id": cat, "language": lang, "audio_language": m.get("audio_language") or lang,
        "made_for_kids": bool(m.get("made_for_kids", ch.get("made_for_kids", False))),
        "recording_date": m.get("recording_date", ""),
        "contains_synthetic_media": bool(m.get("contains_synthetic_media", False)),
        "chapters": chapters, "localizations": locs, "warnings": warnings,
    }
    compiled["hash"] = publish.sha({k: v for k, v in compiled.items() if k not in ("made_at", "warnings", "hash")})
    return compiled, errors, warnings


def review_md(m: dict, c: dict, errors: list[str]) -> str:
    out = ["# YouTube metadata — review", ""]
    state = "approved" if (m.get("approved") or {}).get("hash") == c["hash"] else (
        "ERRORS — fix before showing" if errors else "draft, waiting for the user")
    out += [f"**Status:** {state}", ""]
    if m.get("title_candidates"):
        out += ["## Title candidates", ""]
        for i, t in enumerate(m["title_candidates"], 1):
            pick = " ← chosen" if t["title"].strip() == c["title"] else ""
            out.append(f"{i}. **{t['title']}**{pick} ({M.width(t['title'])} cols)" + (f" — {t['why']}" if t.get("why") else ""))
        out.append("")
    out += ["## Title", "", c["title"] or "(none)", "", "## Description (exactly as it will appear)", "",
            "```text", c["description"].rstrip(), "```", "",
            f"## Tags ({len(c['tags'])}, {M.tags_length(c['tags'])}/{M.TAGS_MAX} characters)", "",
            ", ".join(c["tags"]) or "(none)", ""]
    out += ["## Settings", "",
            f"- Category: {c['category_id']} {M.CATEGORIES.get(c['category_id'], '?')}",
            f"- Language: {c['language']} · spoken: {c['audio_language']}",
            f"- Made for kids: {'yes' if c['made_for_kids'] else 'no'}",
            f"- Recording date: {c['recording_date'] or '—'}",
            f"- Altered or synthetic content (AI): {'yes' if c['contains_synthetic_media'] else 'no'}",
            f"- Paid promotion: {'yes — tick it in YouTube Studio' if m.get('paid_promotion') else 'no'}",
            f"- Playlist: {m.get('playlist') or '—'}", ""]
    for code, loc in c["localizations"].items():
        out += [f"## {code}", "", f"**{loc['title']}**", "", "```text", loc["description"].rstrip(), "```", ""]
    if errors or c["warnings"]:
        out += ["## Problems", ""] + [f"- ERROR {e}" for e in errors] + [f"- {w}" for w in c["warnings"]] + [""]
    return "\n".join(out)


def cmd_check(ws: Workspace, a) -> int:
    if not ws.metadata.exists():
        print("no .edit/publish/metadata.json — run: metadata.py draft")
        return 1
    m = read_json(ws.metadata, "metadata")
    c, errors, warnings = compile_metadata(ws, m)
    m["compiled"] = c
    write_json(ws.metadata, m, "metadata")
    (ws.publish_dir / "metadata.md").write_text(review_md(m, c, errors), encoding="utf-8")
    (ws.publish_dir / "description.txt").write_text(c["description"], encoding="utf-8")
    print(f"title: {c['title']}  ({len(c['title'])} chars, {M.width(c['title'])} cols)")
    print(f"description: {len(c['description'].encode())}/{M.DESCRIPTION_MAX} bytes, "
          f"{len(c['chapters'])} chapters; tags: {M.tags_length(c['tags'])}/{M.TAGS_MAX}")
    for code, loc in c["localizations"].items():
        print(f"  {code}: {loc['title']}")
    for e in errors:
        print(f"ERROR {e}")
    for w in warnings:
        print(f"warn  {w}")
    print("\nwrote .edit/publish/metadata.md (show it to the user) and description.txt"
          + (" — fix the ERRORs first" if errors else ""))
    return 1 if errors else 0


def cmd_approve(ws: Workspace, a) -> int:
    if not ws.metadata.exists():
        print("no metadata.json yet")
        return 1
    m = read_json(ws.metadata, "metadata")
    c, errors, _ = compile_metadata(ws, m)
    if errors:
        print("not approved — check reports errors:\n" + "\n".join(f"ERROR {e}" for e in errors))
        return 1
    old = m.get("compiled") or {}
    if old.get("hash") != c["hash"]:
        print("not approved — metadata.json changed since the user saw it (or the cut / credits did): "
              "run check, show metadata.md again")
        return 1
    m["approved"] = {"at": now(), "hash": c["hash"]}
    write_json(ws.metadata, m, "metadata")
    (ws.publish_dir / "metadata.md").write_text(review_md(m, old, []), encoding="utf-8")
    print(f"approved: {c['title']}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("channel")
    s.add_argument("action", choices=["use", "show", "edit"])
    s.add_argument("dir", nargs="?")
    s.add_argument("--name")
    s.add_argument("--set", action="append", metavar="KEY=VALUE",
                   help="an edit preference, dotted under edit (mix.duck_db=22); the value is JSON when it parses")
    s.add_argument("--unset", action="append", metavar="KEY", help="remove an edit preference")
    s = sub.add_parser("series")
    s.add_argument("action", nargs="?", default="show", choices=["show", "use", "episode"])
    s.add_argument("id", nargs="?")
    s.add_argument("--n", type=int, help="episode number")
    s.add_argument("--url")
    s.add_argument("--title")
    sub.add_parser("digest")
    sub.add_parser("chapters")
    s = sub.add_parser("draft")
    s.add_argument("--force", action="store_true")
    sub.add_parser("check")
    sub.add_parser("approve")
    s = sub.add_parser("engage")
    s.add_argument("action", choices=["prepare", "check"])
    a = ap.parse_args()
    ws = Workspace(a.root) if a.root else Workspace()
    if a.cmd == "channel" and a.action == "use" and not a.dir:
        ap.error("channel use needs the folder")
    try:
        return {"channel": cmd_channel, "series": cmd_series, "digest": cmd_digest, "chapters": cmd_chapters, "draft": cmd_draft,
                "check": cmd_check, "approve": cmd_approve,
                "engage": lambda ws, a: engage.cmd(ws, a.action)}[a.cmd](ws, a)
    except (channel.ChannelError, FileNotFoundError) as e:
        print(e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
