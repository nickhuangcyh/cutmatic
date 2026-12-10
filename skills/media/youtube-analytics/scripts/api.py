"""The YouTube Analytics API v2 and Data API v3 reads youtube-analytics makes, behind one small
class so the logic (an.py) can be tested with a fake. Read-only scopes."""

from __future__ import annotations

import re


def iso_seconds(d: str) -> float:
    """ISO 8601 duration (PT1H2M3S) → seconds."""
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?", d or "")
    if not m:
        return 0.0
    days, h, mi, s = (float(x) if x else 0.0 for x in m.groups())
    return days * 86400 + h * 3600 + mi * 60 + s


class YouTube:
    def __init__(self, creds):
        from googleapiclient.discovery import build
        self.an = build("youtubeAnalytics", "v2", credentials=creds, cache_discovery=False)
        self.yt = build("youtube", "v3", credentials=creds, cache_discovery=False)

    def my_channel(self) -> dict:
        r = self.yt.channels().list(part="snippet", mine=True).execute()
        items = r.get("items") or []
        if not items:
            raise RuntimeError("this Google account has no YouTube channel")
        return {"id": items[0]["id"], "title": items[0]["snippet"]["title"]}

    def video(self, vid: str) -> dict | None:
        r = self.yt.videos().list(part="snippet,contentDetails,statistics,status", id=vid).execute()
        items = r.get("items") or []
        if not items:
            return None
        v = items[0]
        return {"id": vid, "title": v["snippet"]["title"], "published_at": v["snippet"].get("publishedAt"),
                "duration": iso_seconds(v["contentDetails"].get("duration", "")),
                "privacy": v.get("status", {}).get("privacyStatus"),
                "tags": v["snippet"].get("tags") or [], "description": v["snippet"].get("description", ""),
                "statistics": {k: int(x) for k, x in (v.get("statistics") or {}).items() if str(x).isdigit()}}

    def query(self, **params) -> dict:
        """One Analytics report → {"columns": [...], "rows": [[...]]}."""
        r = self.an.reports().query(ids="channel==MINE", **params).execute()
        return {"columns": [h["name"] for h in r.get("columnHeaders", [])], "rows": r.get("rows") or []}
