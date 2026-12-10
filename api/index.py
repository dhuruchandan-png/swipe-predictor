"""Vercel Python function: JSON API over the existing engine. No Streamlit. GEMINI_API_KEY / DATABASE_URL come from Vercel env vars."""
import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from engine import aggregate, events, extras, llm, pipeline, views  # noqa: E402
import yt_api, youtube_comments, youtube_discover  # noqa: E402,E401  (official YouTube Data API v3 only; see tools/yt_api.py)

SAMPLES = {"weak": ("🐢 Weak draft", "02_weak_english.txt"), "strong": ("💪 Strong draft", "01_strong_english.txt"),
           "hinglish": ("🇮🇳 Hinglish", "03_hinglish.txt"), "hidden": ("🕶️ Hidden identity", "05_hidden_identity_revenge.txt"),
           "series": ("📺 3-episode series", "04_series_3_episodes.txt")}
MAX_EPISODES = 5
MAX_CHARS = 20000
_LIB = None


def lib():
    global _LIB
    if _LIB is None:
        _LIB = pipeline.Library()
    return _LIB


def settings(fast: bool) -> dict:
    return {**pipeline.settings_default(), "layers": {"FAST_DEMO": True} if fast else {}}


def beat_view(b, adj):
    return {"id": b["id"], "start": b["start"], "end": b["end"], "type": b.get("type"), "speaker": b.get("speaker"), "text": b["text"],
            "scores": {d: adj[b["id"]][d] for d in aggregate.DIMS}, "reason": adj[b["id"]].get("reason", ""), "patterns": adj[b["id"]].get("patterns", []),
            "low_confidence": bool(adj[b["id"]].get("low_confidence"))}


def serialize(res: dict) -> dict:
    agg = res["agg"]
    adj = agg["adjusted"]
    ag = res.get("agreement") or {}
    pn = res.get("panel")
    v = res.get("verification")
    return {
        "meta": {k: res["meta"].get(k) for k in ("title", "language", "hash", "warnings", "genre", "parser_corrections", "rewrite_error")},
        "judges": res["scores"]["judges_used"], "judge_errors": res["scores"].get("errors", {}), "elapsed_s": res.get("elapsed_s"),
        "headline": agg["headline"], "duration": agg["duration"],
        "seconds": agg["seconds"], "A": agg["A"], "A_lo": agg.get("A_lo"), "A_hi": agg.get("A_hi"), "R": agg["R"], "h": agg["h"], "idx": agg["beat_index"],
        "beats": [beat_view(b, adj) for b in res["beats"]],
        "dims": {d: sum(adj[b["id"]][d] for b in res["beats"]) / len(res["beats"]) for d in aggregate.DIMS},
        "dropoffs": [{**{k: d[k] for k in ("rank", "label", "start", "end", "viewers_lost", "worst_text", "weak_dims", "reason", "mean_attention")},
                      "patterns": [{"id": p["id"], "name": p["name"], "text": p.get("text", ""), "examples": [f"{e}: {ln}" for e, ln in zip(p.get("examples", []), p.get("lines", []))]}
                                   for p in d["patterns"]],
                      "confidence": (ag.get("dropoffs", {}).get(d["rank"]) or {}).get("confidence")} for d in agg["dropoffs"]],
        "verification": {k: v[k] for k in ("checked", "passed")} | {"low_confidence": len(v["low_confidence"])} if v else None,
        "panel": {k: pn[k] for k in ("curve", "insight", "label", "mode", "retention", "first5_swipe_share")} | {"viewers": pn["viewers"]} if pn else None,
        "agreement": ag.get("percent"),
        "layers": {k: {"ok": s["ok"], "error": s.get("error")} for k, s in res.get("layers", {}).items()},
        "summary": views.writer_summary(res),
        "report": json.loads(views.build_report(res)),
        "markdown": extras.report_markdown(res, lib().evidence, None, None),
    }


def fix_view(f, beats):
    return {"label": f["label"], "technique": f["technique"], "why": f["why"], "safe": f.get("safety", {}).get("ok", True), "source": f.get("source"),
            "before": [{"speaker": b.get("speaker"), "text": b["text"]} for b in beats if b["id"] in f["beat_ids"]],
            "after": [{"speaker": n.get("speaker"), "text": n["text"]} for n in f["new_beats"]],
            "alternatives": [{"strategy": a["strategy"], "score": a["score"], "safe": a["safety"]["ok"], "text": " ".join(n["text"] for n in a["new_beats"])}
                             for a in f.get("alternatives", [])]}


def curve_view(r):
    return {"seconds": r["agg"]["seconds"], "R": r["agg"]["R"], "A": r["agg"]["A"]}


def handle_ab(body: dict) -> dict:
    a, b, rest = [(body.get(k) or "").strip() for k in ("opening_a", "opening_b", "rest")]
    if not a or not b:
        raise ValueError("Paste both openings (A and B).")
    if len(a) + len(b) + len(rest) > MAX_CHARS:
        raise ValueError("Too much text. Keep the openings short (0-5 seconds) and paste one episode body.")
    out = pipeline.ab_openings(a, b, rest, lib(), settings(True))
    return {"ab": {"winner": out["winner"], "edges": out["edges"], "reason": out["reason"],
                   **{k: {"hook": out[k]["hook"], "first5": out[k]["first5"], "r5": out[k]["r5"], "curve": curve_view(out[k]["result"])} for k in ("A", "B")}}}


def handle_series(body: dict) -> dict:
    text = (body.get("script") or "").strip()
    if not text or len(text) > 3 * MAX_CHARS:
        raise ValueError("Paste 2-5 episodes separated by lines like 'EPISODE 2'.")
    eps = pipeline.split_episodes(text)
    if len(eps) > MAX_EPISODES:
        raise ValueError(f"{len(eps)} episodes found; this web version scans up to {MAX_EPISODES} at a time to stay within the time limit.")
    paywall = body.get("paywall_after")
    out = pipeline.batch_scan(text, lib(), settings(True), int(paywall) if paywall else None)
    return {"series": {"rows": [{k: r[k] for k in ("n", "name", "retention", "completion", "hook", "cliffhanger", "unlock_p")} for r in out["rows"]],
                       "weakest": out["weakest"]["n"] if out["weakest"] else None, "paywall_flag": out["paywall_flag"], "skipped": out["skipped"]}}


REGION = {"English": ("en", "US"), "Hindi": ("hi", "IN"), "Tamil": ("ta", "IN"), "Telugu": ("te", "IN")}
VIDEO_ID = __import__("re").compile(r"^[\w-]{11}$")


def handle_yt(body: dict) -> dict:
    """Library builder. Official endpoints only; nothing is stored; commenter names and comment text are never returned."""
    try:
        key = yt_api.api_key()
    except yt_api.YouTubeError:
        raise ValueError("YouTube is not connected: add YOUTUBE_API_KEY in the Vercel project's Environment Variables, then redeploy.") from None
    try:
        if body["action"] == "yt_find":
            lang = body.get("lang") if body.get("lang") in REGION else "English"
            custom = (body.get("query") or "").strip()[:120]
            if custom:
                qs = [{"q": custom, "lang": lang, "relevanceLanguage": REGION[lang][0], "regionCode": REGION[lang][1]}]
            else:
                qs = [q for q in youtube_discover.load_queries() if q["lang"] == lang][:2]    # search.list has a small daily allowance: at most 2 per click
            rows, stats = youtube_discover.discover(qs, key, min_minutes=20, max_results=15)
            return {"yt": {"videos": [{k: r[k] for k in ("video_id", "url", "title", "channel_title", "duration", "query_lang", "published_at")} for r in rows],
                           "stats": stats, "queries": [q["q"] for q in qs]}}
        vid = (body.get("video_id") or "").strip()
        if not VIDEO_ID.match(vid):
            raise ValueError("That does not look like a YouTube video id (11 characters).")
        rows = youtube_comments.pull(vid, key, max_comments=300)
        counts = __import__("collections").Counter(t for r in rows for t in set(r["timestamps_found"].split()))
        info = youtube_comments.video_info(vid, key)
        return {"yt": {"video_id": vid, "title": info["title"], "comments_with_timestamps": len(rows),
                       "timestamps": [{"ts": t, "mentions": n} for t, n in counts.most_common(15)]}}
    except yt_api.YouTubeError as e:
        raise ValueError(f"YouTube said: {e}") from None
    except SystemExit as e:                                  # tools/youtube_comments.video_info exits when a video is private or missing
        raise ValueError(str(e)) from None


def handle(body: dict) -> dict:
    if str(body.get("action", "")).startswith("yt_"):
        return handle_yt(body)
    if body.get("action") == "ab":
        return handle_ab(body)
    if body.get("action") == "series":
        return handle_series(body)
    script = (body.get("script") or "").strip()
    if not script:
        raise ValueError("Paste a script first.")
    if len(script) > MAX_CHARS:
        raise ValueError(f"Script is too long ({len(script)} characters; limit {MAX_CHARS}). Paste one episode.")
    st = settings(bool(body.get("fast", True)))
    res = pipeline.analyze(script, lib(), st)
    events.log_event("analysis", res["meta"]["hash"], events.analysis_payload(res), wait=True)
    out = {"result": serialize(res)}
    if body.get("action") == "fix":
        fixes = [f for f in pipeline.propose_fixes(res, st, lib()) if f.get("safety", {}).get("ok", True)]
        out["fixes"] = [fix_view(f, res["beats"]) for f in fixes]
        if fixes:
            after = pipeline.apply_fixes(res, fixes, lib(), st)
            out["after"] = serialize(after)
            out["fixed_script"] = after["meta"].get("script", "")
            events.log_event("fixes_applied", res["meta"]["hash"], {"offered": len(fixes), "retention_before": res["agg"]["headline"]["retention"],
                                                                     "retention_after": after["agg"]["headline"]["retention"]}, wait=True)
    return out


class handler(BaseHTTPRequestHandler):
    def _send(self, code: int, obj) -> None:
        data = json.dumps(obj, ensure_ascii=False, default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if "samples" in self.path:
            return self._send(200, {k: {"label": lbl, "text": (ROOT / "samples" / fn).read_text(encoding="utf-8")} for k, (lbl, fn) in SAMPLES.items()})
        prov = llm.available_providers()
        try:
            yt = bool(yt_api.api_key())
        except yt_api.YouTubeError:
            yt = False
        self._send(200, {"ok": True, "youtube": yt, "gemini": bool(prov.get("gemini")), "database": events.enabled(), "library_demo": bool(lib().stats["demo"]),
                         "library": {"videos": lib().stats["videos_total"], "patterns": len(lib().patterns)}})

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 4 * MAX_CHARS:
                return self._send(413, {"error": "Request too large."})
            self._send(200, handle(json.loads(self.rfile.read(n) or b"{}")))
        except ValueError as e:
            self._send(400, {"error": str(e)})
        except Exception as e:  # noqa: BLE001
            print("api error:", repr(e), file=sys.stderr)       # shows in Vercel logs; the user sees a generic message, never keys or script text
            self._send(500, {"error": "The analysis failed on the server. Try again, or switch off deep mode."})
