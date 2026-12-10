"""youtube-analytics: report requests, assembling the answers, finding retention drops / rises and
mapping them to the edit, search terms vs title, the brief, Studio numbers, the channel summary and
insights, against a fake API (no network)."""

import json
import subprocess
import sys
from argparse import Namespace
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "skills" / "media" / "youtube-analytics" / "scripts"
sys.path[:0] = [str(SCRIPTS), str(REPO / "shared" / "py")]
A = pytest.importorskip("an")
cli_mod = pytest.importorskip("analytics")
api_mod = pytest.importorskip("api")
from editkit import publish  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

DUR = 200.0


def W(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False) if not isinstance(data, str) else data, encoding="utf-8")


def curve():
    """Slow decline, a steep drop at 40–46% (80–92 s), a rewatch bump at 70–72% (140–144 s)."""
    pts, w = [], 1.0
    for i in range(1, 101):
        r = i / 100
        w -= 0.004
        if 0.40 < r <= 0.46:
            w -= 0.03
        if 0.70 < r <= 0.72:
            w += 0.04
        if 0.72 < r <= 0.74:
            w -= 0.04
        pts.append([r, round(w, 4), 0.35 if 0.40 < r <= 0.46 else 0.55])
    return pts


class FakeAnalytics:
    def __init__(self, missing=("impressions", "demographics")):
        self.missing, self.calls = set(missing), []

    def my_channel(self):
        return {"id": "UC1", "title": "Nick 走走"}

    def video(self, vid):
        return {"id": vid, "title": "七星山最短路線", "published_at": "2026-12-01T12:00:00Z", "duration": DUR,
                "privacy": "public", "tags": ["七星山", "台北登山"], "description": "小油坑登山口出發",
                "statistics": {"viewCount": 1200}}

    def query(self, **p):
        self.calls.append(p)
        m, d = p["metrics"], p.get("dimensions", "")
        if "videoThumbnailImpressions" in m and "impressions" in self.missing:
            raise RuntimeError("Unknown identifier (videoThumbnailImpressions) given in field parameters.metrics")
        if d == "ageGroup,gender" and "demographics" in self.missing:
            raise RuntimeError("not enough data")
        if d == "elapsedVideoTimeRatio":
            return {"columns": ["elapsedVideoTimeRatio", "audienceWatchRatio", "relativeRetentionPerformance"],
                    "rows": curve()}
        if d == "insightTrafficSourceType":
            return {"columns": [d, "views", "estimatedMinutesWatched"],
                    "rows": [["YT_SEARCH", 600, 900], ["RELATED_VIDEO", 400, 500], ["EXT_URL", 200, 100]]}
        if d == "insightTrafficSourceDetail":
            return {"columns": [d, "views"], "rows": [["七星山", 300], ["七星山 小油坑", 120], ["陽明山 一日遊", 40]]}
        if d == "country":
            return {"columns": [d, "views", "estimatedMinutesWatched"], "rows": [["TW", 900, 1200], ["JP", 200, 200], ["US", 100, 90]]}
        if d == "deviceType":
            return {"columns": [d, "views", "estimatedMinutesWatched"], "rows": [["MOBILE", 900, 1000], ["DESKTOP", 300, 500]]}
        if d == "subscribedStatus":
            return {"columns": [d, "views", "averageViewDuration", "averageViewPercentage"],
                    "rows": [["SUBSCRIBED", 300, 120, 60.0], ["UNSUBSCRIBED", 900, 80, 40.0]]}
        if d == "ageGroup,gender":
            return {"columns": ["ageGroup", "gender", "viewerPercentage"], "rows": [["age25-34", "male", 40.0]]}
        if d == "day":
            return {"columns": ["day", "views", "estimatedMinutesWatched"], "rows": [["2026-12-01", 500, 700]]}
        if "videoThumbnailImpressions" in m:
            return {"columns": ["videoThumbnailImpressions", "videoThumbnailImpressionsClickRate"], "rows": [[20000, 6.0]]}
        return {"columns": ["views", "estimatedMinutesWatched", "averageViewDuration", "averageViewPercentage",
                            "subscribersGained", "subscribersLost", "likes", "comments", "shares"],
                "rows": [[1200, 1500, 90, 45.0, 30, 2, 80, 12, 5]]}


@pytest.fixture
def ws(tmp_path, monkeypatch):
    monkeypatch.setenv("EDITKIT_YOUTUBE_DIR", str(tmp_path / "cfg"))
    root = tmp_path / "trip"
    e = root / ".edit"
    clips = [{"id": "c001", "scene": "S00", "media": "A", "in": 0, "out": 20, "shot": "A-s1"},
             {"id": "c002", "scene": "S01", "media": "B", "in": 0, "out": 60, "shot": "B-s1"},
             {"id": "c003", "scene": "S02", "media": "C", "in": 10, "out": 50, "shot": "C-s1"},
             {"id": "c004", "scene": "S02", "media": "D", "in": 0, "out": 80, "shot": "D-s1"}]
    W(e / "timeline.json", {"version": 1, "revision": 3, "settings": {"width": 1920, "height": 1080, "fps": 30},
                            "scenes": [{"id": "S00", "title": "預告"}, {"id": "S01", "title": "登山口"},
                                       {"id": "S02", "title": "往主峰"}],
                            "clips": clips, "overlays": [{"at": 85.0, "scene": "S02", "params": {"title": "七星山主峰"}}]})
    for m, summ in (("A", "山頂全景"), ("B", "小油坑噴氣孔"), ("C", "步道階梯行走"), ("D", "主峰三角點")):
        W(e / "analysis" / m / "describe.json", {"shots": [{"shot": f"{m}-s1", "summary": summ, "shot_type": "walking",
                                                           "highlight": 0.5}]})
    W(e / "captions" / "cues.json", {"timeline_revision": 3, "cues": [
        {"id": "k0001", "text": "今天來爬七星山", "start": 2.0, "end": 4.0},
        {"id": "k0002", "text": "這裡是小油坑", "start": 25.0, "end": 27.0},
        {"id": "k0003", "text": "終於到主峰了", "start": 141.0, "end": 143.0}]})
    W(e / "render" / "final.json", {"version": 1, "file": ".edit/render/final.mp4", "timeline_revision": 3})
    W(e / "publish" / "publish.json", {"version": 1, "video_id": "abcdefghijk", "sent": {"privacy": "public"},
                                       "history": []})
    chan = tmp_path / "頻道"
    W(chan / "channel.json", {"version": 1, "name": "Nick 走走"})
    W(e / "project.json", {"version": 1, "channel": str(chan)})
    return Workspace(root)


def run(ws, cmd, **kw):
    d = {"fetch": {"video": None, "start": None, "end": "2026-12-10"}, "map": {"file": None}, "brief": {"file": None},
         "studio": {"impressions": 15000, "ctr": 4.8, "file": None}, "channel": {"days": 90}, "compare": {},
         "insight": {"text": "x"}}[cmd]
    return getattr(cli_mod, f"cmd_{cmd}")(ws, Namespace(**{**d, **kw}))


def test_query_params_and_durations():
    p = A.query_params("search_terms", A.VIDEO_REPORTS["search_terms"], "2026-12-01", "2026-12-10", "abcdefghijk")
    assert p == {"startDate": "2026-12-01", "endDate": "2026-12-10", "metrics": "views",
                 "dimensions": "insightTrafficSourceDetail", "sort": "-views", "maxResults": 25,
                 "filters": "video==abcdefghijk;insightTrafficSourceType==YT_SEARCH"}
    assert "filters" not in A.query_params("geography", A.VIDEO_REPORTS["geography"], "a", "b", None)
    assert api_mod.iso_seconds("PT1H2M3S") == 3723 and api_mod.iso_seconds("PT45S") == 45
    assert publish.video_id("https://youtu.be/abcdefghijk?t=4") == "abcdefghijk"


def test_moments_find_the_drop_and_the_rise():
    rec = {"retention": [{"ratio": r, "watch": w, "relative": rel} for r, w, rel in curve()]}
    m = A.moments(rec["retention"], DUR)
    assert m["hook"]["seconds"] == 30 and 0.93 < m["hook"]["kept"] < 0.95
    d = m["drops"][0]
    assert 79 <= d["start"] <= 81 and 91 <= d["end"] <= 93 and d["change"] < -0.2 and d["relative"] == 0.35
    assert len(m["drops"]) == 2                                                        # the bump's fall-back too
    r = m["rises"][0]
    assert 139 <= r["start"] <= 141 and r["change"] > 0.07
    assert A.moments([], DUR)["drops"] == []


def test_fetch_maps_and_briefs(ws, monkeypatch, capsys):
    fake = FakeAnalytics()
    monkeypatch.setattr(cli_mod, "connect", lambda interactive=True: fake)
    assert run(ws, "fetch") == 0
    out = capsys.readouterr().out
    assert "impressions: not available" in out and "demographics: not available" in out
    rec = json.loads((ws.publish_dir / "analytics" / "2026-12-10.json").read_text())
    assert rec["video_id"] == "abcdefghijk" and rec["days_since_publish"] == 9
    assert rec["geography"][0] == {"country": "TW", "views": 900, "share": 0.75}
    assert rec["traffic"][0]["name"] == "YouTube search" and rec["traffic"][0]["share"] == 0.5
    assert "impressions" not in rec and set(rec["unavailable"]) == {"impressions", "demographics"}
    assert all("video==abcdefghijk" in c.get("filters", "") for c in fake.calls)
    mom = json.loads((ws.publish_dir / "analytics" / "moments.json").read_text())
    d = mom["drops"][0]
    assert d["scene"] == "S02" and d["scene_title"] == "往主峰" and [c["clip"] for c in d["clips"]] == ["c003"]
    assert d["speech"] is False and d["cards"][0]["title"] == "七星山主峰"
    assert any(s["summary"] == "步道階梯行走" for s in d["shots"])
    assert mom["rises"][0]["said"] == ["終於到主峰了"]
    assert mom["teaser"]["end"] == 20 and not mom["warnings"]
    # the brief: numbers, mapped moments, search terms vs title/tags
    assert run(ws, "brief") == 0
    brief = (ws.publish_dir / "analytics" / "brief.md").read_text()
    assert "kept at 30 s" in brief and "(no speech)" in brief and "往主峰" in brief
    assert "七星山 — 300 views — title, tags, description" not in brief
    assert "陽明山 一日遊 — 40 views — NOT in title/tags/description" in brief
    assert "ask the user for Studio's numbers" in brief
    # localize reads geography from these records
    loc = subprocess.run([sys.executable, str(REPO / "skills/media/video-localize/scripts/localize.py"),
                          "--root", str(ws.root), "audience"], capture_output=True, text=True)
    assert loc.returncode == 0, loc.stdout + loc.stderr
    assert "viewers by country (2026-12-10): TW 75%, JP 17%, US 8%" in loc.stdout


def test_studio_numbers_summary_compare_and_insights(ws, monkeypatch, capsys):
    monkeypatch.setattr(cli_mod, "connect", lambda interactive=True: FakeAnalytics(missing=()))
    assert run(ws, "fetch") == 0
    rec = json.loads((ws.publish_dir / "analytics" / "2026-12-10.json").read_text())
    assert rec["impressions"] == {"impressions": 20000, "ctr": 0.06, "from": "api"}
    assert run(ws, "studio") == 0
    rec = json.loads((ws.publish_dir / "analytics" / "2026-12-10.json").read_text())
    assert rec["impressions"] == {"impressions": 15000, "ctr": 0.048, "from": "studio"}
    chan = Path(json.loads((ws.root / ".edit" / "project.json").read_text())["channel"])
    summ = json.loads((chan / "analytics" / "videos" / "abcdefghijk.json").read_text())
    assert summ["ctr"] == 0.048 and summ["views"] == 1200 and summ["subscribers"] == 28 and summ["kept_at_30s"] > 0.9
    W(chan / "analytics" / "videos" / "zzzzzzzzzzz.json", {**summ, "video_id": "zzzzzzzzzzz", "title": "大屯山",
                                                           "published_at": "2026-11-01T00:00:00Z", "ctr": 0.03})
    capsys.readouterr()
    assert run(ws, "compare") == 0
    table = capsys.readouterr().out
    assert table.index("大屯山") < table.index("七星山最短路線 ◀ this one") and "4.8%" in table
    assert run(ws, "insight", text="走路 B-roll 沒旁白超過 10 秒就掉") == 0
    assert run(ws, "insight", text="山頂畫面放進預告") == 0
    ins = (chan / "insights.md").read_text()
    assert ins.startswith("# What this channel has learned") and ins.count("《七星山最短路線》") == 2


def test_channel_report_feeds_localize(ws, monkeypatch):
    fake = FakeAnalytics()
    monkeypatch.setattr(cli_mod, "connect", lambda interactive=True: fake)
    assert run(ws, "channel") == 0
    assert all("video==" not in c.get("filters", "") for c in fake.calls)
    chan = Path(json.loads((ws.root / ".edit" / "project.json").read_text())["channel"])
    f = next((chan / "analytics").glob("channel-*.json"))
    assert json.loads(f.read_text())["geography"][1]["country"] == "JP"


def test_moved_cut_and_no_video(ws, monkeypatch, capsys):
    fake = FakeAnalytics()
    fake.video = lambda vid: {**FakeAnalytics.video(fake, vid), "duration": 260.0}
    monkeypatch.setattr(cli_mod, "connect", lambda interactive=True: fake)
    assert run(ws, "fetch") == 0
    mom = json.loads((ws.publish_dir / "analytics" / "moments.json").read_text())
    assert "may not match the edit" in mom["warnings"][0]
    (ws.publish_dir / "publish.json").unlink()
    assert run(ws, "fetch") == 1 and "which video" in capsys.readouterr().out


def test_director_status_shows_analytics(ws, monkeypatch):
    status = REPO / "skills" / "media" / "vlog-director" / "scripts" / "status.py"
    W(ws.edit / "media" / "index.json", {"version": 1, "media": []})

    def line():
        r = subprocess.run([sys.executable, str(status), "--root", str(ws.root)], capture_output=True, text=True)
        return next(ln for ln in r.stdout.splitlines() if ln.startswith("26."))

    assert "not fetched" in line()
    monkeypatch.setattr(cli_mod, "connect", lambda interactive=True: FakeAnalytics())
    run(ws, "fetch")
    assert "fetched 2026-12-10 (9 days after publishing); report not written yet" in line()
    W(ws.publish_dir / "analytics" / "report.md", "# report")
    assert "report written" in line()
