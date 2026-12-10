"""Vercel API (api/index.py): the same flows as the web page, called directly."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("api_index", ROOT / "api" / "index.py")
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)
S = ROOT / "samples"


def test_analyze_returns_json_with_every_dashboard_field():
    out = api.handle({"script": (S / "01_strong_english.txt").read_text(), "action": "analyze"})["result"]
    json.dumps(out)
    for k in ("headline", "A", "R", "beats", "dropoffs", "dims", "summary", "report", "markdown"):
        assert k in out
    assert out["report"]["disclaimer"].startswith("Attention scores are AI estimates")
    assert all(b["reason"] is not None for b in out["beats"])


def test_fix_improves_a_weak_script_and_rewrites_are_safe():
    out = api.handle({"script": (S / "02_weak_english.txt").read_text(), "action": "fix"})
    assert out["fixes"] and all(f["safe"] for f in out["fixes"])
    assert out["after"]["headline"]["retention"] > out["result"]["headline"]["retention"]


def test_ab_and_series_actions():
    ab = api.handle({"action": "ab", "opening_a": "VIKRAM: Good evening.", "opening_b": "[Glass shatters.] MEERA: You dare touch my ring?",
                     "rest": "VIKRAM: Explain.\nMEERA: Ask your father."})["ab"]
    assert ab["winner"] in ("A", "B") and ab["B"]["hook"] > ab["A"]["hook"]
    ser = api.handle({"action": "series", "script": (S / "04_series_3_episodes.txt").read_text(), "paywall_after": 2})["series"]
    assert len(ser["rows"]) == 3 and ser["weakest"] in (1, 2, 3)


def test_bad_input_is_rejected_with_a_plain_message():
    for body, msg in (({"script": ""}, "Paste a script"), ({"script": "x" * (api.MAX_CHARS + 1)}, "too long"),
                      ({"action": "ab", "opening_a": "", "opening_b": "x"}, "both openings")):
        with pytest.raises(ValueError, match=msg):
            api.handle(body)
    with pytest.raises(ValueError, match="up to 5"):
        api.handle({"action": "series", "script": "\n".join(f"EPISODE {i}\nA: hi there friend\nB: hello" for i in range(1, 8))})


def test_youtube_actions_use_only_official_calls_and_never_return_commenters(monkeypatch):
    calls = []

    def fake_get(endpoint, params, key, retries=2):
        calls.append((endpoint, params.get("part")))
        assert "statistics" not in str(params.get("part"))
        if endpoint == "search":
            return {"items": [{"id": {"videoId": "AAAAAAAAAAA"}}]}
        if endpoint == "videos":
            return {"items": [{"id": "AAAAAAAAAAA", "snippet": {"title": "Full drama", "channelTitle": "Chan", "channelId": "c", "publishedAt": "2026-01-01T00:00:00Z"},
                               "contentDetails": {"duration": "PT45M"}}]}
        return {"items": [{"snippet": {"topLevelComment": {"snippet": {"textOriginal": "best part at 12:34 and 12:34", "publishedAt": "x",
                                                                       "authorDisplayName": "SECRET NAME"}}}}]}
    monkeypatch.setattr(api.yt_api, "get", fake_get)
    monkeypatch.setattr(api.yt_api, "api_key", lambda: "test-key-not-real")
    found = api.handle({"action": "yt_find", "lang": "Hindi"})["yt"]
    assert found["videos"][0]["video_id"] == "AAAAAAAAAAA" and len(found["queries"]) <= 2
    com = api.handle({"action": "yt_comments", "video_id": "AAAAAAAAAAA"})["yt"]
    assert com["timestamps"] == [{"ts": "12:34", "mentions": 1}] and "SECRET NAME" not in json.dumps(com)
    assert {c[0] for c in calls} <= {"search", "videos", "commentThreads"}


def test_youtube_without_a_key_or_with_a_bad_id_gives_a_plain_message(monkeypatch):
    def nokey():
        raise api.yt_api.YouTubeError("missingKey")
    monkeypatch.setattr(api.yt_api, "api_key", nokey)
    with pytest.raises(ValueError, match="YOUTUBE_API_KEY"):
        api.handle({"action": "yt_find"})
    monkeypatch.setattr(api.yt_api, "api_key", lambda: "test-key-not-real")
    with pytest.raises(ValueError, match="11 characters"):
        api.handle({"action": "yt_comments", "video_id": "bad"})
