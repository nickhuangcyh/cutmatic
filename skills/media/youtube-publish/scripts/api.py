"""The few YouTube Data API v3 calls youtube-publish makes, behind one small class so the
planning and sending logic (pub.py) can be tested with a fake. Quota units per call follow
https://developers.google.com/youtube/v3/determine_quota_cost (checked December 2026)."""

from __future__ import annotations

from pathlib import Path

COST = {"videos.list": 1, "videos.insert": 1600, "videos.update": 50, "thumbnails.set": 50, "captions.list": 50,
        "captions.insert": 400, "captions.update": 450, "playlists.list": 1, "playlists.insert": 50, "playlists.update": 50,
        "playlistItems.list": 1, "playlistItems.insert": 50, "channels.list": 1}
DAILY_QUOTA = 10_000


class YouTube:
    def __init__(self, creds):
        from googleapiclient.discovery import build
        self.yt = build("youtube", "v3", credentials=creds, cache_discovery=False)

    # -- channel
    def my_channel(self) -> dict:
        r = self.yt.channels().list(part="snippet", mine=True).execute()
        items = r.get("items") or []
        if not items:
            raise RuntimeError("this Google account has no YouTube channel")
        return {"id": items[0]["id"], "title": items[0]["snippet"]["title"]}

    # -- videos
    def get_video(self, vid: str) -> dict | None:
        r = self.yt.videos().list(part="snippet,status,localizations,recordingDetails,processingDetails",
                                  id=vid).execute()
        items = r.get("items") or []
        return items[0] if items else None

    def recent_uploads(self, n: int = 25) -> list[dict]:
        """The channel's newest uploads, private ones too: {id, title, uploaded, privacy, file, bytes}."""
        ch = self.yt.channels().list(part="contentDetails", mine=True).execute().get("items") or []
        if not ch:
            raise RuntimeError("this Google account has no YouTube channel")
        r = self.yt.playlistItems().list(part="contentDetails", maxResults=min(n, 50),
                                         playlistId=ch[0]["contentDetails"]["relatedPlaylists"]["uploads"]).execute()
        ids = [i["contentDetails"]["videoId"] for i in r.get("items") or []]
        if not ids:
            return []
        r = self.yt.videos().list(part="snippet,status,fileDetails", id=",".join(ids)).execute()
        out = []
        for v in r.get("items") or []:
            fd = v.get("fileDetails") or {}
            out.append({"id": v["id"], "title": v["snippet"]["title"], "uploaded": v["snippet"].get("publishedAt", ""),
                        "privacy": v["status"].get("privacyStatus", ""), "file": fd.get("fileName", ""),
                        "bytes": int(fd.get("fileSize") or 0)})
        return out

    def insert_video(self, file: Path, body: dict, progress=None) -> dict:
        from googleapiclient.http import MediaFileUpload
        media = MediaFileUpload(str(file), chunksize=16 * 1024 * 1024, resumable=True, mimetype="video/mp4")
        req = self.yt.videos().insert(part=",".join(body), body=body, media_body=media, notifySubscribers=False)
        resp = None
        while resp is None:
            status, resp = req.next_chunk()
            if status and progress:
                progress(status.progress())
        return resp

    def update_video(self, body: dict) -> dict:
        parts = [p for p in body if p != "id"]
        return self.yt.videos().update(part=",".join(parts), body=body).execute()

    def set_thumbnail(self, vid: str, file: Path) -> dict:
        from googleapiclient.http import MediaFileUpload
        return self.yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(file), mimetype="image/jpeg")).execute()

    # -- captions
    def list_captions(self, vid: str) -> list[dict]:
        r = self.yt.captions().list(part="snippet", videoId=vid).execute()
        return [{"id": i["id"], "language": i["snippet"]["language"], "name": i["snippet"].get("name", ""),
                 "kind": i["snippet"].get("trackKind", "")} for i in r.get("items") or []]

    def insert_caption(self, vid: str, lang: str, name: str, file: Path) -> dict:
        from googleapiclient.http import MediaFileUpload
        body = {"snippet": {"videoId": vid, "language": lang, "name": name, "isDraft": False}}
        return self.yt.captions().insert(part="snippet", body=body,
                                         media_body=MediaFileUpload(str(file), mimetype="application/octet-stream")).execute()

    def update_caption(self, cid: str, file: Path) -> dict:
        from googleapiclient.http import MediaFileUpload
        return self.yt.captions().update(part="snippet", body={"id": cid, "snippet": {"isDraft": False}},
                                         media_body=MediaFileUpload(str(file), mimetype="application/octet-stream")).execute()

    # -- playlists
    def find_playlist(self, title: str) -> str | None:
        req = self.yt.playlists().list(part="snippet", mine=True, maxResults=50)
        while req is not None:
            r = req.execute()
            for p in r.get("items") or []:
                if p["snippet"]["title"].strip() == title.strip():
                    return p["id"]
            req = self.yt.playlists().list_next(req, r)
        return None

    def create_playlist(self, title: str, privacy: str) -> str:
        r = self.yt.playlists().insert(part="snippet,status", body={
            "snippet": {"title": title}, "status": {"privacyStatus": privacy}}).execute()
        return r["id"]

    def get_playlist(self, pid: str) -> dict | None:
        r = self.yt.playlists().list(part="snippet,status", id=pid).execute()
        items = r.get("items") or []
        return items[0] if items else None

    def update_playlist(self, pid: str, snippet: dict, privacy: str) -> dict:
        """playlists.update replaces the whole snippet: pass the current title and description back."""
        return self.yt.playlists().update(part="snippet,status", body={
            "id": pid, "snippet": snippet, "status": {"privacyStatus": privacy}}).execute()

    def in_playlist(self, pid: str, vid: str) -> bool:
        r = self.yt.playlistItems().list(part="snippet", playlistId=pid, videoId=vid, maxResults=5).execute()
        return bool(r.get("items"))

    def add_to_playlist(self, pid: str, vid: str) -> dict:
        return self.yt.playlistItems().insert(part="snippet", body={"snippet": {
            "playlistId": pid, "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute()
