"""Signals-only event log (Neon Postgres). Never stores script text, beat text, rewrite text or judge reasons.

Best-effort: a missing DATABASE_URL or any DB error is logged and never breaks an analysis.
"""
from __future__ import annotations

import logging
import threading

from .llm import _secret

log = logging.getLogger("swipe.events")
DIMS = ("hook", "conflict", "curiosity", "emotion", "pace", "clarity")
_SQL = "INSERT INTO events (kind, script_hash, payload) VALUES (%s, %s, %s)"


def enabled() -> bool:
    return bool(_secret("DATABASE_URL"))


def _write(url: str, kind: str, script_hash: str | None, payload: dict) -> None:
    try:
        import psycopg
        from psycopg.types.json import Jsonb
        with psycopg.connect(url, connect_timeout=5) as conn:
            conn.execute(_SQL, (kind, script_hash, Jsonb(payload)))
    except Exception as e:  # noqa: BLE001
        log.warning("event log failed (%s): %s", kind, e)


def log_event(kind: str, script_hash: str | None, payload: dict, wait: bool = False) -> None:
    url = _secret("DATABASE_URL")  # read here: session keys are thread-local
    if not url:
        return
    t = threading.Thread(target=_write, args=(url, kind, script_hash, payload), daemon=True)
    t.start()
    if wait:
        t.join(10)


def analysis_payload(res: dict) -> dict:
    h, sc, meta = res["agg"]["headline"], res["scores"], res["meta"]
    return {
        "language": meta.get("language"), "parser": meta.get("parser"), "judges": sc.get("judges_used"),
        "judge_errors": list((sc.get("errors") or {}).keys()), "beats": len(res["beats"]),
        "duration": res["agg"].get("duration"),
        "headline": {k: h.get(k) for k in ("retention", "completion", "hook", "cliffhanger", "unlock_p", "unlock_band")},
        "beat_scores": {str(i): {**{d: s.get(d) for d in DIMS}, "patterns": s.get("patterns", []),
                                 "rules": s.get("applied", [])} for i, s in sc["merged"].items()},
        "dropoffs": [{"start": d["start"], "end": d["end"], "viewers_lost": d["viewers_lost"],
                      "weak": d.get("weak_dim_keys"), "patterns": [p["id"] for p in d.get("patterns", [])]}
                     for d in res["agg"].get("dropoffs", [])],
    }
