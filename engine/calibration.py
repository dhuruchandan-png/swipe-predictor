"""L9 Calibration (optional, OFF by default): a linear map  calibrated = a*A + b  fitted on REAL held-out videos.

Never faked: it can only be switched on when data/calibration.json exists, was fitted on >= 3 real videos (not the synthetic demo)
and the fit's rank correlation is at least MIN_RHO. Fit it with `python tools/fit_calibration.py` after data/backtest_real.json exists.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

PATH = Path(__file__).resolve().parent.parent / "data" / "calibration.json"
MIN_VIDEOS, MIN_RHO = 3, 0.3


def spearman(x, y) -> float:
    rx, ry = np.argsort(np.argsort(x)), np.argsort(np.argsort(y))
    return float(np.corrcoef(rx, ry)[0, 1]) if len(x) > 2 and np.std(rx) and np.std(ry) else 0.0


def fit(pred: list[float], truth: list[float], n_videos: int, source: str) -> dict:
    a, b = np.polyfit(np.asarray(pred, float), np.asarray(truth, float) * 100, 1)
    return {"a": round(float(a), 4), "b": round(float(b), 3), "n_videos": n_videos, "n_points": len(pred),
            "rho": round(spearman(pred, truth), 3), "source": source}


def usable(c: dict | None) -> tuple[bool, str]:
    if not c:
        return False, "No calibration fitted yet (needs the real backtest, data/backtest_real.json)."
    if str(c.get("source", "")).lower().startswith(("synthetic", "demo")):
        return False, "Calibration was fitted on synthetic demo data, so it is not applied."
    if c["n_videos"] < MIN_VIDEOS:
        return False, f"Only {c['n_videos']} real video(s); need at least {MIN_VIDEOS}."
    if c["rho"] < MIN_RHO:
        return False, f"Fit is weak (rho = {c['rho']:.2f} < {MIN_RHO}); not applied."
    return True, f"Calibrated on {c['n_videos']} held-out videos (n = {c.get('n_points', '?')}, rho = {c['rho']:.2f})."


def load(path: Path = PATH) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def apply(A: list[float], c: dict) -> list[float]:
    return [float(min(100.0, max(0.0, c["a"] * v + c["b"]))) for v in A]
