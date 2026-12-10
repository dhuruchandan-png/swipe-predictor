"""Shared, minimal client for the official YouTube Data API v3 (used by the discover and comments tools).

Rules enforced here, once, for every caller:
  * Official endpoints only (googleapis.com/youtube/v3). No scraping, no watch-page HTML, no Most Replayed anything.
  * The API key is never printed, logged or put in an exception message.
  * Failures are raised as YouTubeError with a plain-English reason (never swallowed, never "no results").
  * `statistics` is never requested: no views or likes, so nothing can be scored from them (derived-metrics policy).
"""
from __future__ import annotations

import json
import os
import re
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

API = "https://www.googleapis.com/youtube/v3/"
ROOT = Path(__file__).resolve().parent.parent
FORBIDDEN_PARTS = {"statistics"}
calls: Counter = Counter()  # endpoint -> calls made this run

HINTS = {
    "quotaExceeded": "Daily quota used up (resets at midnight Pacific). Re-run tomorrow, or lower --max-searches.",
    "rateLimitExceeded": "Rate limited. Wait a minute and retry.",
    "keyInvalid": "The API key is not valid. Re-copy YOUTUBE_API_KEY from Google Cloud console > APIs & Services > Credentials.",
    "badRequest": "Request rejected (often an invalid key or parameter).",
    "accessNotConfigured": "YouTube Data API v3 is not enabled for this key's project. Enable it in Google Cloud console > API Library.",
    "forbidden": "Access forbidden: the key may be restricted to other APIs, IPs or referrers.",
    "commentsDisabled": "Comments are turned off on this video.",
    "videoNotFound": "Video not found or not public.",
    "ipRefererBlocked": "The key is restricted by IP or referrer; allow this machine or remove the restriction for local runs.",
}


class YouTubeError(RuntimeError):
    def __init__(self, reason: str, message: str = ""):
        self.reason = reason
        super().__init__(f"{reason}: {HINTS.get(reason, message or 'unexpected API error')}")


def api_key() -> str:
    """YOUTUBE_API_KEY from the environment, else from .streamlit/secrets.toml (both stay on this machine)."""
    k = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if not k:
        p = ROOT / ".streamlit" / "secrets.toml"
        if p.exists():
            k = str(tomllib.loads(p.read_text(encoding="utf-8")).get("YOUTUBE_API_KEY", "")).strip()
    if not k:
        raise YouTubeError("missingKey", "Set YOUTUBE_API_KEY (environment or .streamlit/secrets.toml). Create it in Google Cloud console.")
    return k


def get(endpoint: str, params: dict, key: str, retries: int = 2) -> dict:
    if FORBIDDEN_PARTS & set(str(params.get("part", "")).split(",")):
        raise ValueError("statistics is never requested: no scores from views or likes")
    url = API + endpoint + "?" + urllib.parse.urlencode({**params, "key": key})
    for attempt in range(retries + 1):
        try:
            calls[endpoint] += 1
            with urllib.request.urlopen(url, timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code >= 500 and attempt < retries:
                time.sleep(2 ** attempt)
                continue
            try:
                err = json.loads(e.read().decode("utf-8"))["error"]
                reason = (err.get("errors") or [{}])[0].get("reason") or err.get("status", "httpError")
                msg = err.get("message", "")
            except Exception:  # noqa: BLE001 - body unreadable; still raise, with the status code
                reason, msg = "httpError", f"HTTP {e.code}"
            raise YouTubeError(reason, msg) from None  # `from None`: the original error text contains the key URL
        except urllib.error.URLError as e:
            if attempt < retries:
                time.sleep(2 ** attempt)
                continue
            raise YouTubeError("network", f"Could not reach YouTube ({e.reason})") from None
    raise YouTubeError("network", "unreachable")


_DUR = re.compile(r"^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$")


def iso_seconds(d: str) -> int:
    """ISO 8601 duration ('PT1H38M10S', 'P1DT2H') to seconds. Live/unknown ('P0D', '') -> 0."""
    m = _DUR.match(d or "")
    if not m:
        return 0
    days, h, mi, s = (int(x or 0) for x in m.groups())
    return days * 86400 + h * 3600 + mi * 60 + s


def hms(sec: int) -> str:
    return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}"
