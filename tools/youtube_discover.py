"""Find candidate long-form hidden-identity / revenge videos with the official YouTube Data API v3.

What it does (and does not):
  * search.list  -> candidate video IDs for each query in data/youtube_queries.json (ordered by relevance, NOT views).
  * videos.list  (part=snippet,contentDetails only) -> real duration, channel, language; drops anything shorter than --min-minutes,
                    live streams and duplicates.
  * Writes data/youtube_candidates/candidates_<date>.csv for Team B to CHECK BY HAND (Most Replayed visible? rights holder's own channel?).
  * It never writes to data/library_observations.csv, never reads Most Replayed, never requests views/likes, never stores comments here.
Usage:
  export YOUTUBE_API_KEY=...            # Google Cloud console > APIs & Services > Credentials (restrict it to YouTube Data API v3)
  python tools/youtube_discover.py --dry-run          # shows the plan and call count, spends nothing
  python tools/youtube_discover.py --max-searches 6
  python tools/youtube_discover.py --purge            # delete stored candidate/comment files older than 30 days
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import yt_api

ROOT = Path(__file__).resolve().parent.parent
QUERIES = ROOT / "data" / "youtube_queries.json"
OUT = ROOT / "data" / "youtube_candidates"
RETENTION_DAYS = 30
FIELDS = ["video_id", "url", "title", "channel_title", "channel_id", "duration", "duration_seconds", "language_hint", "query_lang",
          "query", "published_at", "fetched_at", "delete_by", "most_replayed_visible", "own_channel_of_rights_holder", "keep"]


def load_queries(path: Path = QUERIES) -> list[dict]:
    qs = json.loads(path.read_text(encoding="utf-8"))["queries"]
    bad = [q for q in qs if not q.get("q") or not q.get("lang")]
    if bad:
        raise ValueError(f"{path.name}: every query needs 'q' and 'lang'")
    return qs


def search_ids(q: dict, key: str, max_results: int = 25) -> list[str]:
    """search.list. part=snippet is the only allowed part; videoDuration=long keeps >20 min uploads (where Most Replayed exists)."""
    params = {"part": "snippet", "q": q["q"], "type": "video", "videoDuration": "long", "order": "relevance",
              "maxResults": max_results}
    for k in ("relevanceLanguage", "regionCode"):
        if q.get(k):
            params[k] = q[k]
    d = yt_api.get("search", params, key)
    return [it["id"]["videoId"] for it in d.get("items", []) if it.get("id", {}).get("videoId")]


def video_details(ids: list[str], key: str) -> dict[str, dict]:
    """videos.list in batches of 50 (documented maximum). snippet + contentDetails only: no statistics."""
    out: dict[str, dict] = {}
    for i in range(0, len(ids), 50):
        d = yt_api.get("videos", {"part": "snippet,contentDetails", "id": ",".join(ids[i:i + 50])}, key)
        for it in d.get("items", []):
            sn, cd = it["snippet"], it["contentDetails"]
            out[it["id"]] = {"title": sn.get("title", ""), "channel_title": sn.get("channelTitle", ""),
                             "channel_id": sn.get("channelId", ""), "published_at": sn.get("publishedAt", ""),
                             "language_hint": sn.get("defaultAudioLanguage") or sn.get("defaultLanguage") or "",
                             "live": sn.get("liveBroadcastContent", "none") != "none",
                             "seconds": yt_api.iso_seconds(cd.get("duration", ""))}
    return out


def discover(queries: list[dict], key: str, min_minutes: int, max_results: int, today: dt.date | None = None) -> tuple[list[dict], dict]:
    today = today or dt.date.today()
    found: dict[str, dict] = {}                      # video_id -> first query that surfaced it (keeps search relevance order)
    for q in queries:
        for vid in search_ids(q, key, max_results):
            found.setdefault(vid, q)
    details = video_details(list(found), key)
    rows, dropped = [], {"too_short": 0, "live": 0, "not_returned": 0}
    for vid, q in found.items():
        d = details.get(vid)
        if d is None:
            dropped["not_returned"] += 1
        elif d["live"]:
            dropped["live"] += 1
        elif d["seconds"] < min_minutes * 60:
            dropped["too_short"] += 1
        else:
            rows.append({"video_id": vid, "url": f"https://www.youtube.com/watch?v={vid}", "title": d["title"],
                         "channel_title": d["channel_title"], "channel_id": d["channel_id"], "duration": yt_api.hms(d["seconds"]),
                         "duration_seconds": d["seconds"], "language_hint": d["language_hint"], "query_lang": q["lang"], "query": q["q"],
                         "published_at": d["published_at"], "fetched_at": today.isoformat(),
                         "delete_by": (today + dt.timedelta(days=RETENTION_DAYS)).isoformat(),
                         "most_replayed_visible": "", "own_channel_of_rights_holder": "", "keep": ""})
    return rows, {"found": len(found), "kept": len(rows), **dropped}


def write_csv(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def purge(folders: list[Path], days: int = RETENTION_DAYS, now: float | None = None) -> list[Path]:
    """Delete stored API data older than `days` (YouTube developer policy: refresh or delete within 30 days)."""
    cutoff = (now or time.time()) - days * 86400
    gone = []
    for folder in folders:
        for p in folder.glob("*.csv") if folder.exists() else []:
            if p.stat().st_mtime < cutoff:
                p.unlink()
                gone.append(p)
    return gone


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--max-searches", type=int, default=6, help="cap on search.list calls this run (it has its own small daily allowance)")
    ap.add_argument("--max-results", type=int, default=25, help="results per search (API maximum is 50)")
    ap.add_argument("--min-minutes", type=int, default=20, help="drop videos shorter than this")
    ap.add_argument("--dry-run", action="store_true", help="print the plan, make no API calls")
    ap.add_argument("--purge", action="store_true", help="delete candidate/comment files older than 30 days and exit")
    a = ap.parse_args()
    if a.purge:
        gone = purge([OUT, ROOT / "data" / "comments"])
        print(f"Deleted {len(gone)} file(s) older than {RETENTION_DAYS} days.")
        return
    qs = load_queries()[: a.max_searches]
    print(f"Plan: {len(qs)} search.list call(s) + ceil(unique ids/50) videos.list call(s).")
    for q in qs:
        print(f"  [{q['lang']}] {q['q']}")
    if a.dry_run:
        return
    try:
        rows, stats = discover(qs, yt_api.api_key(), a.min_minutes, a.max_results)
    except yt_api.YouTubeError as e:
        sys.exit(f"YouTube API error: {e}")
    path = OUT / f"candidates_{dt.date.today().isoformat()}.csv"
    write_csv(rows, path)
    print(f"{stats['found']} found, {stats['kept']} kept ({stats['too_short']} too short, {stats['live']} live, {stats['not_returned']} unavailable).")
    print(f"API calls used: {dict(yt_api.calls)}")
    print(f"Wrote {path.relative_to(ROOT)}. Team B: open each URL, confirm Most Replayed is visible and the channel owns the show, then set keep=Y.")
    print(f"Delete or refresh by {(dt.date.today() + dt.timedelta(days=RETENTION_DAYS)).isoformat()} (python tools/youtube_discover.py --purge).")


if __name__ == "__main__":
    main()
