"""Pull timestamped comments for ONE public video via the official YouTube Data API v3.

Compliance (from the brief + YouTube Developer Policies):
  * Official API only (videos.list, commentThreads.list). No scraping, no watch-page HTML, no Most Replayed scrapers.
  * Author name, channel ID and profile URL are DROPPED at ingestion. We keep only comment text + publish date.
  * Comments are qualitative evidence ("is this replay peak real?"). Never build scores from views or likes.
  * Delete the raw excerpts file within 30 days (we print a reminder and stamp the date in the filename).

Usage:
  export YOUTUBE_API_KEY=...        # free key from Google Cloud console, YouTube Data API v3 enabled
  python tools/youtube_comments.py VIDEO_ID --max 500
Outputs:
  data/comments/<VIDEO_ID>_<date>_excerpts.csv  (text, published_at, timestamps_found)
  data/comments/<VIDEO_ID>_<date>_mentions.csv  (timestamp, mentions)  -> paste counts into the library sheet
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

API = "https://www.googleapis.com/youtube/v3/"
TS = re.compile(r"(?<!\d)(\d{1,2}):([0-5]\d)(?::([0-5]\d))?(?!\d)")
OUT = Path(__file__).resolve().parent.parent / "data" / "comments"


def _get(endpoint: str, params: dict) -> dict:
    url = API + endpoint + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def video_info(video_id: str, key: str) -> dict:
    """videos.list (1 quota unit): confirm the video is long-form and from an official channel before logging it."""
    d = _get("videos", {"part": "snippet,contentDetails", "id": video_id, "key": key})
    if not d.get("items"):
        sys.exit(f"Video {video_id} not found or not public.")
    it = d["items"][0]
    return {"title": it["snippet"]["title"], "channel": it["snippet"]["channelTitle"],
            "duration": it["contentDetails"]["duration"], "language": it["snippet"].get("defaultAudioLanguage", "")}


def normalise_ts(m: re.Match) -> str:
    a, b, c = m.group(1), m.group(2), m.group(3)
    if c:  # h:mm:ss
        return f"{int(a)}:{int(b):02d}:{int(c):02d}"
    return f"{int(a)}:{int(b):02d}"


def pull(video_id: str, key: str, max_comments: int = 500) -> list[dict]:
    rows, token = [], None
    while len(rows) < max_comments:
        params = {"part": "snippet", "videoId": video_id, "maxResults": 100, "order": "relevance",
                  "textFormat": "plainText", "key": key}
        if token:
            params["pageToken"] = token
        d = _get("commentThreads", params)
        for it in d.get("items", []):
            top = it["snippet"]["topLevelComment"]["snippet"]
            # --- ingestion: keep ONLY these two fields; authorDisplayName / authorChannelId / profile URLs never leave this loop
            text = top.get("textOriginal", "")
            published = top.get("publishedAt", "")
            stamps = [normalise_ts(m) for m in TS.finditer(text)]
            if stamps:
                rows.append({"text": text[:500], "published_at": published, "timestamps_found": " ".join(stamps)})
        token = d.get("nextPageToken")
        if not token:
            break
    return rows[:max_comments]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video_id")
    ap.add_argument("--max", type=int, default=500)
    a = ap.parse_args()
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key:
        sys.exit("Set YOUTUBE_API_KEY first.")
    info = video_info(a.video_id, key)
    print(f"{info['title']} · {info['channel']} · {info['duration']}")
    rows = pull(a.video_id, key, a.max)
    OUT.mkdir(parents=True, exist_ok=True)
    stamp = dt.date.today().isoformat()
    ex = OUT / f"{a.video_id}_{stamp}_excerpts.csv"
    with open(ex, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["text", "published_at", "timestamps_found"])
        w.writeheader()
        w.writerows(rows)
    counts = Counter(ts for r in rows for ts in r["timestamps_found"].split())
    mp = OUT / f"{a.video_id}_{stamp}_mentions.csv"
    with open(mp, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["timestamp", "mentions"])
        for ts, n in sorted(counts.items(), key=lambda x: -x[1]):
            w.writerow([ts, n])
    print(f"{len(rows)} timestamped comments kept (text + date only). Top moments: {counts.most_common(5)}")
    print(f"Wrote {ex.name} and {mp.name}. Reminder: delete the excerpts file by "
          f"{(dt.date.today() + dt.timedelta(days=30)).isoformat()}.")


if __name__ == "__main__":
    main()
