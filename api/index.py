"""Vercel Python function: JSON API over the existing engine. No Streamlit. GEMINI_API_KEY / DATABASE_URL come from Vercel env vars."""
import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine import aggregate, events, extras, llm, pipeline, views  # noqa: E402

SAMPLES = {"weak": ("🐢 Weak draft", "02_weak_english.txt"), "strong": ("💪 Strong draft", "01_strong_english.txt"),
           "hinglish": ("🇮🇳 Hinglish", "03_hinglish.txt"), "hidden": ("🕶️ Hidden identity", "05_hidden_identity_revenge.txt")}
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
        "seconds": agg["seconds"], "A": agg["A"], "A_lo": agg.get("A_lo"), "A_hi": agg.get("A_hi"), "R": agg["R"],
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


def handle(body: dict) -> dict:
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
        self._send(200, {"ok": True, "gemini": bool(prov.get("gemini")), "database": events.enabled(), "library_demo": bool(lib().stats["demo"])})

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
