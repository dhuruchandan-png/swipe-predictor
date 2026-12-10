"""YouTube tools: mocked API (no network, no quota). Checks the compliance rules and the failure paths."""
import datetime as dt
import io
import json
import os
import sys
import urllib.error
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import youtube_comments as yc  # noqa: E402
import youtube_discover as yd  # noqa: E402
import yt_api  # noqa: E402

KEY = "not-a-real-key-test-only"


def fake_api(search_ids, details):
    seen = []

    def get(endpoint, params, key, retries=2):
        seen.append((endpoint, dict(params)))
        if endpoint == "search":
            return {"items": [{"id": {"videoId": v}} for v in search_ids]}
        if endpoint == "videos":
            return {"items": [{"id": v, "snippet": {"title": f"T {v}", "channelTitle": "Official Channel", "channelId": "UC1",
                                                     "publishedAt": "2026-01-01T00:00:00Z", "defaultAudioLanguage": "hi",
                                                     "liveBroadcastContent": live},
                               "contentDetails": {"duration": dur}} for v, (dur, live) in details.items() if v in params["id"]]}
        raise AssertionError(endpoint)
    return get, seen


def test_iso_durations():
    assert yt_api.iso_seconds("PT1H38M10S") == 5890
    assert yt_api.iso_seconds("PT15M51S") == 951
    assert yt_api.iso_seconds("P1DT2H") == 93600
    assert yt_api.iso_seconds("P0D") == 0 and yt_api.iso_seconds("") == 0 and yt_api.iso_seconds("garbage") == 0
    assert yt_api.hms(5890) == "1:38:10"


def test_discover_filters_dedupes_and_never_asks_for_statistics(monkeypatch):
    get, seen = fake_api(["a", "b", "c", "d", "a"], {"a": ("PT1H5M", "none"), "b": ("PT8M", "none"), "c": ("PT2H", "live"), "d": ("PT45M", "none")})
    monkeypatch.setattr(yt_api, "get", get)
    qs = [{"lang": "Hindi", "q": "x", "relevanceLanguage": "hi", "regionCode": "IN"}, {"lang": "English", "q": "y"}]
    rows, stats = yd.discover(qs, KEY, min_minutes=20, max_results=25, today=dt.date(2026, 12, 10))
    assert [r["video_id"] for r in rows] == ["a", "d"]                       # b too short, c live, a not duplicated
    assert stats == {"found": 4, "kept": 2, "too_short": 1, "live": 1, "not_returned": 0}
    assert rows[0]["delete_by"] == "2026-01-09" or rows[0]["delete_by"] == "2027-01-09"
    assert rows[0]["fetched_at"] == "2026-12-10" and rows[0]["keep"] == "" and rows[0]["most_replayed_visible"] == ""
    for endpoint, params in seen:
        assert "statistics" not in params.get("part", "")
        assert params.get("order", "relevance") == "relevance"               # never ranked by viewCount
    assert not any(k in rows[0] for k in ("views", "likes", "viewCount", "likeCount"))


def test_statistics_part_is_refused_by_the_client():
    with pytest.raises(ValueError):
        yt_api.get("videos", {"part": "snippet,statistics", "id": "x"}, KEY)


def test_videos_list_is_batched_by_50(monkeypatch):
    ids = [f"v{i}" for i in range(120)]
    get, seen = fake_api(ids, {})
    monkeypatch.setattr(yt_api, "get", get)
    yd.video_details(ids, KEY)
    assert [len(p["id"].split(",")) for e, p in seen if e == "videos"] == [50, 50, 20]


def test_http_errors_become_plain_messages_and_never_leak_the_key(monkeypatch):
    body = json.dumps({"error": {"code": 403, "message": "m", "errors": [{"reason": "quotaExceeded"}]}}).encode()

    def boom(url, timeout):
        raise urllib.error.HTTPError(url, 403, "Forbidden", {}, io.BytesIO(body))
    monkeypatch.setattr(yt_api.urllib.request, "urlopen", boom)
    with pytest.raises(yt_api.YouTubeError) as e:
        yt_api.get("search", {"part": "snippet"}, KEY)
    assert "quota" in str(e.value).lower() and KEY not in str(e.value) and KEY not in repr(e.value.__cause__)


def test_server_errors_are_retried_then_raised(monkeypatch):
    n = {"c": 0}

    def boom(url, timeout):
        n["c"] += 1
        raise urllib.error.HTTPError(url, 503, "x", {}, io.BytesIO(b"{}"))
    monkeypatch.setattr(yt_api.urllib.request, "urlopen", boom)
    monkeypatch.setattr(yt_api.time, "sleep", lambda s: None)
    with pytest.raises(yt_api.YouTubeError):
        yt_api.get("videos", {"part": "snippet"}, KEY, retries=2)
    assert n["c"] == 3


def test_missing_key_is_a_clear_error(monkeypatch, tmp_path):
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    monkeypatch.setattr(yt_api, "ROOT", tmp_path)
    with pytest.raises(yt_api.YouTubeError, match="YOUTUBE_API_KEY"):
        yt_api.api_key()
    monkeypatch.setenv("YOUTUBE_API_KEY", " abc ")
    assert yt_api.api_key() == "abc"


def test_comments_keep_only_text_and_date_and_only_timestamped_ones(monkeypatch):
    item = lambda text: {"snippet": {"topLevelComment": {"snippet": {"textOriginal": text, "publishedAt": "2026-02-02T00:00:00Z",
                                                                       "authorDisplayName": "SECRET NAME", "authorChannelId": {"value": "UCSECRET"},
                                                                       "authorProfileImageUrl": "http://x"}}}}
    monkeypatch.setattr(yt_api, "get", lambda e, p, k, retries=2: {"items": [item("OMG 22:05 the sir scene"), item("nice"), item("1:05:30 and 3:07")]})
    rows = yc.pull("vid", KEY, 10)
    assert [r["timestamps_found"] for r in rows] == ["22:05", "1:05:30 3:07"]
    flat = json.dumps(rows)
    assert "SECRET" not in flat and "UCSECRET" not in flat and set(rows[0]) == {"text", "published_at", "timestamps_found"}


def test_purge_deletes_only_old_files(tmp_path):
    old, new = tmp_path / "old.csv", tmp_path / "new.csv"
    old.write_text("x"), new.write_text("x")
    t = new.stat().st_mtime
    os.utime(old, (t - 31 * 86400, t - 31 * 86400))
    assert yd.purge([tmp_path, tmp_path / "missing"], now=t) == [old]
    assert new.exists() and not old.exists()


def test_query_file_is_valid_and_small():
    qs = yd.load_queries()
    assert 3 <= len(qs) <= 12 and {q["lang"] for q in qs} >= {"English", "Hindi", "Tamil"}
    assert all(len(q["q"]) > 8 for q in qs)


def test_dry_run_makes_no_api_calls(monkeypatch, capsys):
    monkeypatch.setattr(yt_api, "get", lambda *a, **k: (_ for _ in ()).throw(AssertionError("network call in dry run")))
    monkeypatch.setattr(sys, "argv", ["x", "--dry-run", "--max-searches", "2"])
    yd.main()
    assert "Plan: 2 search.list" in capsys.readouterr().out
