"""Phase 7 'show more' data: everything here is derived from numbers the run already has. No model calls."""
from __future__ import annotations

import json

from .aggregate import DIM_LABEL, DIMS
from .timing import fmt_ts


def emotion_arc(res: dict) -> dict:
    adj, idx = res["agg"]["adjusted"], res["agg"]["beat_index"]
    beats = res["beats"]
    return {"seconds": res["agg"]["seconds"], "emotion": [adj[beats[i]["id"]]["emotion"] for i in idx]}


def open_questions(res: dict) -> list[dict]:
    """One bar per question: opens at the start of the beat that raised it, closes at the start of the beat that answered it.
    Never answered = open to the end (still_open), which is what drives the cliffhanger."""
    end = res["agg"]["duration"]
    opened: dict[str, dict] = {}
    for b in res["beats"]:
        for q in b.get("question_closed", []):
            if q in opened and opened[q]["close"] is None:
                opened[q]["close"] = b["start"]
        for q in b.get("question_opened", []):
            opened.setdefault(q["id"], {"id": q["id"], "question": q.get("q", ""), "open": b["start"], "close": None, "beat_id": b["id"]})
    out = []
    for q in opened.values():
        out.append({**q, "close": q["close"] if q["close"] is not None else end, "still_open": q["close"] is None,
                    "open_label": fmt_ts(q["open"]), "close_label": fmt_ts(q["close"] if q["close"] is not None else end)})
    return out


def why_drawer(res: dict, lib, beat_id: int) -> dict:
    b = next(x for x in res["beats"] if x["id"] == beat_id)
    row = res["agg"]["adjusted"][beat_id]
    merged = res["scores"]["merged"][beat_id]
    pats = []
    for pid in merged.get("patterns", []):
        p = next((x for x in lib.patterns if x["id"] == pid), None)
        ev = lib.evidence.get(pid, {})
        if p:
            pats.append({"id": pid, "name": p.get("name", ""), "rule": p.get("rule", p.get("name", "")), "evidence": ev.get("text", ""),
                         "closest_moment": (ev.get("examples") or [None])[0]})
    return {"beat": b, "scores": {DIM_LABEL[d]: row[d] for d in DIMS}, "reason": merged.get("reason", ""), "patterns": pats,
            "critic": {"low_confidence": bool(merged.get("low_confidence")), "note": merged.get("critic_note", "")},
            "demo_library": bool(lib.stats.get("demo"))}


def writer_summary(res: dict, limit: int = 3) -> list[str]:
    """The biggest fixes, one plain line each: ranked by audience lost, then hook and ending when they are weak."""
    out = []
    for d in sorted(res["agg"].get("dropoffs", []), key=lambda x: -x["viewers_lost"])[:limit]:
        weak = ", ".join(d["weak_dims"][:2]) or "attention is low"
        out.append(f"{d['label']}: about {d['viewers_lost']:.0f} points of the audience leave here ({weak}). “{d['worst_text'][:70]}”")
    h = res["agg"]["headline"]
    if len(out) < limit and h["hook"] < 60:
        out.append(f"0:00-0:03: the opening is weak (Hook {h['hook']:.0f}); start on the trouble, not the setup.")
    if len(out) < limit and h["cliffhanger"] < 60:
        out.append(f"Last 5 seconds: the ending is flat (Cliffhanger {h['cliffhanger']:.0f}); end on a new question.")
    return out[:limit] or ["No drop-off crosses the threshold. Nothing needs fixing."]


def build_report(res: dict, include_script: bool = False) -> str:
    """JSON report: scores, reasons, curves, layer status. The raw script is included only when asked for."""
    agg, sc = res["agg"], res["scores"]["merged"]
    rep = {"disclaimer": "Attention scores are AI estimates, not real audience data for this script.",
           "headline": agg["headline"], "genre": res["meta"].get("genre"), "params": agg["params"],
           "curves": {"seconds": agg["seconds"], "attention": agg["A"], "formula_survival": agg["R"],
                      "panel_survival": (res.get("panel") or {}).get("curve")},
           "beats": [{"id": b["id"], "start": b["start"], "end": b["end"], "type": b["type"],
                      "scores": {d: sc[b["id"]][d] for d in DIMS}, "reason": sc[b["id"]].get("reason"), "patterns": sc[b["id"]].get("patterns"),
                      "low_confidence": sc[b["id"]].get("low_confidence", False)} for b in res["beats"]],
           "dropoffs": [{k: d[k] for k in ("rank", "label", "viewers_lost", "reason", "beat_ids", "weak_dims")} for d in agg["dropoffs"]],
           "verification": res.get("verification"), "viewer_panel": {k: v for k, v in (res.get("panel") or {}).items() if k != "curve"} or None,
           "agreement": {"percent": (res.get("agreement") or {}).get("percent"), "dropoffs": (res.get("agreement") or {}).get("dropoffs")},
           "layers": res.get("layers"), "writer_summary": writer_summary(res)}
    if include_script:
        rep["script"] = res["meta"].get("script", "")
    return json.dumps(rep, ensure_ascii=False, indent=1, default=str)
