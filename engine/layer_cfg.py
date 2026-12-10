"""Switches and limits for the advanced layers. Every layer is optional and fails soft (see layer_core.run_layer)."""
from __future__ import annotations

LAYER_DEFAULTS = {
    "USE_BEAT_CHECKER": True,
    "USE_GENRE": True,
    "JUDGE_RUNS": 3,
    "USE_VIEWER_PANEL": True,
    "PANEL_RUNS_PER_PERSONA": 2,
    "USE_VERIFIER": True,
    "REWRITE_CANDIDATES": 3,
    "USE_CALIBRATION": False,
    "LAYER_TIMEOUT_SEC": 45,
    "FAST_DEMO": False,
}


def layer_cfg(over: dict | None = None) -> dict:
    """Defaults + overrides. FAST_DEMO turns off the beat checker and panel re-runs and sets JUDGE_RUNS = 1."""
    c = {**LAYER_DEFAULTS, **(over or {})}
    if c["FAST_DEMO"]:
        c.update(USE_BEAT_CHECKER=False, PANEL_RUNS_PER_PERSONA=1, JUDGE_RUNS=1)
    c["JUDGE_RUNS"] = max(1, int(c["JUDGE_RUNS"]))
    c["PANEL_RUNS_PER_PERSONA"] = max(1, min(2, int(c["PANEL_RUNS_PER_PERSONA"])))
    c["REWRITE_CANDIDATES"] = max(1, min(3, int(c["REWRITE_CANDIDATES"])))
    return c
