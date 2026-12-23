"""Words that must never appear in anything published (project.json `avoid_terms`).

A vlog shot on a trip with an organisation, a client or a group often has names in its
sources (an itinerary booklet, a sign, a badge) that the user does not want on YouTube:
the organisation's name, a colleague's full name, a colleague's full name. The director
asks for them at gate 1 and keeps them in `.edit/project.json`:

    "avoid_terms": [{"term": "某某科技", "aliases": ["某某"], "why": "不提公司名"}, "王小明"]

Every skill that writes text for the audience (captions, cards, title, description,
tags, thumbnail text, translations, Shorts) checks it with `find()` and refuses to go on.
Matching is case-insensitive and ignores spaces, and a Traditional Chinese term also
matches its Simplified spelling when OpenCC is installed, so a translation cannot slip
the name back in.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path

from .jsonio import read_json


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", s).casefold()


def _variants(term: str) -> set[str]:
    out = {term}
    try:  # optional: Simplified / Traditional spellings of a CJK term
        from opencc import OpenCC  # type: ignore

        for cfg in ("t2s", "s2t", "tw2s", "s2tw"):
            out.add(OpenCC(cfg).convert(term))
    except Exception:  # noqa: BLE001 - OpenCC missing or a bad config: plain matching only
        pass
    return {_norm(v) for v in out if v.strip()}


def terms_of(project: dict) -> list[dict]:
    """`avoid_terms` as [{"term", "aliases", "why"}] (strings are accepted as bare terms)."""
    out = []
    for t in project.get("avoid_terms") or []:
        if isinstance(t, str):
            t = {"term": t}
        if t.get("term", "").strip():
            out.append({"term": t["term"], "aliases": list(t.get("aliases") or []), "why": t.get("why", "")})
    return out


def load(root: str | Path) -> list[dict]:
    """The avoid terms of the footage folder `root` (empty when there is no project.json)."""
    p = Path(root) / ".edit" / "project.json"
    return terms_of(read_json(p)) if p.exists() else []


def find(texts: dict[str, str] | Iterable[tuple[str, str]], terms: list[dict]) -> list[dict]:
    """Every avoid term found in `texts` ({where: text} or (where, text) pairs).

    Returns [{"where", "term", "found", "why"}]; `found` is the spelling that matched."""
    pairs = texts.items() if isinstance(texts, dict) else texts
    pats = [(t, v) for t in terms for s in [t["term"], *t["aliases"]] for v in sorted(_variants(s))]
    hits = []
    for where, text in pairs:
        if not text:
            continue
        flat = _norm(str(text))
        seen = set()
        for t, v in pats:
            if v and v in flat and t["term"] not in seen:
                seen.add(t["term"])
                hits.append({"where": where, "term": t["term"], "found": v, "why": t["why"]})
    return hits


def describe(hits: list[dict]) -> list[str]:
    """One line per hit, for an ERROR list."""
    return [f"{h['where']}: contains 「{h['term']}」" + (f" ({h['why']})" if h["why"] else "")
            + " — project.json avoid_terms says it must never appear" for h in hits]
