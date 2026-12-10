"""Step 5 — AGGREGATE. Pure maths, no AI. Reproducible from beats + scores + params.

A(t)  = 0.25 Curiosity + 0.20 Conflict + 0.20 Emotion + 0.15 Pace + 0.10 Clarity + 0.10 Hook
        (t < 3s: 0.6 Hook + 0.4 x rest)
F(t)  = min(1, since_new / 12)
Curiosity += 5 per open question (cap +15); closing without opening = -5 ("resolution sag")
h(t)  = h0 * exp(-(A - 50)/25) * (1 + F) ; x3 in the first 3 seconds
R(t)  = prod(1 - h(s)), s <= t   -> "% still watching"
"""
from __future__ import annotations

import math
import statistics
from copy import deepcopy

from .timing import fmt_ts, per_second_index

DEFAULT_PARAMS = {
    "w_curiosity": 0.25, "w_conflict": 0.20, "w_emotion": 0.20, "w_pace": 0.15, "w_clarity": 0.10, "w_hook": 0.10,
    "hook_open_weight": 0.6,       # share of Hook in A(t) for t < 3s
    "h0": 0.012,                   # base hazard per second (prior, tune on backtest)
    "hazard_scale": 25.0,          # A-50 divisor
    "open_mult": 3.0,              # hazard multiplier in first 3s (exits are front-loaded)
    "fatigue_window": 12.0,        # seconds without new info -> full fatigue
    "loop_bonus": 5.0, "loop_cap": 15.0, "sag_penalty": 5.0,
    "dropoff_ratio": 1.5,          # h(t) > ratio x median -> drop-off candidate
    "low_attention": 40.0,         # OR A(t) below this absolute floor (catches uniformly weak scripts)
}

DIMS = ["hook", "conflict", "curiosity", "emotion", "pace", "clarity"]
DIM_LABEL = {"hook": "Hook", "conflict": "Conflict", "curiosity": "Curiosity", "emotion": "Emotion",
             "pace": "Pace", "clarity": "Clarity"}


def _attention(s: dict, p: dict, t: float) -> float:
    rest_w = p["w_curiosity"] + p["w_conflict"] + p["w_emotion"] + p["w_pace"] + p["w_clarity"]
    full = (p["w_curiosity"] * s["curiosity"] + p["w_conflict"] * s["conflict"] + p["w_emotion"] * s["emotion"]
            + p["w_pace"] * s["pace"] + p["w_clarity"] * s["clarity"] + p["w_hook"] * s["hook"])
    full /= (rest_w + p["w_hook"]) or 1
    if t < 3.0:
        return p["hook_open_weight"] * s["hook"] + (1 - p["hook_open_weight"]) * full
    return full


def adjusted_scores(beats: list[dict], merged: dict, p: dict) -> tuple[dict, list[int]]:
    """Apply the open-question ledger to Curiosity. Returns (scores per beat, open loops after each beat)."""
    adj = {}
    open_set: list[str] = []
    loops_after = []
    for b in beats:
        s = deepcopy(merged[b["id"]])
        closed = [q for q in b.get("question_closed", []) if q in open_set]
        for q in closed:
            open_set.remove(q)
        opened = [q["id"] for q in b.get("question_opened", [])]
        open_set += opened
        bonus = min(p["loop_cap"], p["loop_bonus"] * len(open_set))
        sag = p["sag_penalty"] if (closed and not opened) else 0.0
        for key in ("curiosity", "curiosity_lo", "curiosity_hi"):
            if key in s:
                s[key] = max(0.0, min(100.0, s[key] + bonus - sag))
        s["loop_bonus"] = bonus
        s["sag"] = sag
        adj[b["id"]] = s
        loops_after.append(len(open_set))
    return adj, loops_after


def hazard_survival(attention: list[float], fatigue: list[float], p: dict) -> tuple[list[float], list[float]]:
    """h(t) = h0 * exp(-(A-50)/scale) * (1+F), x open_mult in the first 3s, capped at 0.6; R(t) = prod(1-h)."""
    H, R, surv = [], [], 1.0
    for sec, (a, f) in enumerate(zip(attention, fatigue, strict=True)):
        h = p["h0"] * math.exp(-(a - 50.0) / p["hazard_scale"]) * (1.0 + f)
        if sec < 3:
            h *= p["open_mult"]
        h = min(h, 0.6)
        surv *= 1.0 - h
        H.append(h)
        R.append(surv)
    return H, R


def run(beats: list[dict], merged: dict, per_judge: dict | None = None, params: dict | None = None,
        evidence: dict | None = None, patterns: list[dict] | None = None) -> dict:
    p = {**DEFAULT_PARAMS, **(params or {})}
    if not beats:
        return {}
    adj, loops_after = adjusted_scores(beats, merged, p)
    idx = per_second_index(beats)
    n = len(idx)

    # fatigue clock: start time of the latest beat that carried new information (None until the first one)
    new_start, latest = [], None
    for bb in beats:
        if bb.get("new_info"):
            latest = bb["start"]
        new_start.append(latest)
    F_raw = []
    for sec in range(n):
        anchor = new_start[idx[sec]]
        since = (sec + 0.5) - (anchor if anchor is not None else 0.0)
        F_raw.append(min(1.0, max(0.0, since / p["fatigue_window"])))
    judge_adj = {j: adjusted_scores(beats, js, p)[0] for j, js in (per_judge or {}).items()}

    def attention_series(scores: dict) -> list[float]:
        series = [_attention(scores[beats[idx[sec]]["id"]], p, sec) for sec in range(n)]
        cal = p.get("calibration")           # optional L9 map a*A+b, present only when it was fitted on real data (see calibration.usable)
        return [min(100.0, max(0.0, cal["a"] * v + cal["b"])) for v in series] if cal else series

    A_raw = attention_series(adj)
    H, R = hazard_survival(A_raw, F_raw, p)
    judge_series = [attention_series(js) for js in judge_adj.values()]
    if judge_series:
        lo = [min(v) for v in zip(*judge_series, strict=True)]
        hi = [max(v) for v in zip(*judge_series, strict=True)]
    else:
        lo = hi = A_raw
    A, F = [round(a, 2) for a in A_raw], [round(f, 3) for f in F_raw]
    loops = [loops_after[idx[sec]] for sec in range(n)]

    total = beats[-1]["end"]
    retention = 100.0 * statistics.fmean(R)
    completion = 100.0 * R[-1]
    hook_score = statistics.fmean(A[: min(3, n)])

    # Cliffhanger (last 5s)
    tail = list(range(max(0, n - 5), n))
    tail_beats = {idx[s] for s in tail}
    cur = statistics.fmean(adj[beats[idx[s]]["id"]]["curiosity"] for s in tail)
    emo = statistics.fmean(adj[beats[idx[s]]["id"]]["emotion"] for s in tail)
    open_end = loops_after[-1]
    open_norm = min(open_end, 3) / 3.0 * 100.0
    cut_flag = 100.0 if any(beats[i].get("cut_mid_reveal") for i in tail_beats) else 0.0
    cliff = 0.4 * cur + 0.3 * open_norm + 0.2 * emo + 0.1 * cut_flag
    unlock_p = 1.0 / (1.0 + math.exp(-(-4.0 + 0.05 * cliff + 0.03 * retention)))
    unlock_band = "High" if unlock_p >= 0.7 else "Medium" if unlock_p >= 0.4 else "Low"

    dropoffs = find_dropoffs(beats, adj, idx, H, R, A, p, evidence or {}, patterns or [])

    # headline band across judges
    band = {}
    if len(judge_series) > 1:
        rets = [100.0 * statistics.fmean(hazard_survival(series, F_raw, p)[1]) for series in judge_series]
        band = {"retention_lo": min(rets), "retention_hi": max(rets)}

    return {
        "params": p, "seconds": list(range(n)), "beat_index": idx, "A": A, "A_lo": lo, "A_hi": hi,
        "F": F, "h": H, "R": R, "open_loops": loops, "adjusted": adj, "loops_after": loops_after,
        "duration": total,
        "headline": {
            "retention": round(retention, 1), "completion": round(completion, 1),
            "hook": round(hook_score, 1), "cliffhanger": round(cliff, 1),
            "unlock_p": round(unlock_p, 3), "unlock_band": unlock_band,
            "cliff_parts": {"curiosity": round(cur, 1), "open_questions_end": open_end,
                            "open_norm": round(open_norm, 1), "emotion": round(emo, 1), "cut_mid_reveal": bool(cut_flag)},
            **{k: round(v, 1) for k, v in band.items()},
        },
        "dropoffs": dropoffs,
    }


def find_dropoffs(beats, adj, idx, H, R, A, p, evidence, patterns, top_k: int = 3) -> list[dict]:
    """Seconds >= 3 with h > ratio x median (first 3s excluded: the x3 opening multiplier is structural).
    Contiguous seconds form windows; windows are ranked by viewers lost inside them."""
    n = len(H)
    if n <= 4:
        return []
    body = H[3:]
    med = statistics.median(body)
    flagged = [s for s in range(3, n) if H[s] > p["dropoff_ratio"] * med or A[s] < p.get("low_attention", 0)]
    windows = []
    for s in flagged:
        if windows and s - windows[-1][-1] <= 2:
            windows[-1].append(s)
        else:
            windows.append([s])
    pat_by_id = {pp["id"]: pp for pp in patterns}
    out = []
    for w in windows:
        a, b_ = w[0], w[-1]
        before = R[a - 1] if a > 0 else 1.0
        lost = (before - R[b_]) * 100.0
        beat_ids = []
        for s in range(a, b_ + 1):
            bid = beats[idx[s]]["id"]
            if bid not in beat_ids:
                beat_ids.append(bid)
        # the weakest beat inside the window explains it
        worst = min(beat_ids, key=lambda i: statistics.fmean(adj[i][d] for d in DIMS))
        s = adj[worst]
        weak = sorted(DIMS, key=lambda d: s[d])[:2]
        pats = [pid for pid in s.get("patterns", []) if pat_by_id.get(pid, {}).get("direction") == "dip"] or s.get("patterns", [])
        ev = [{"id": pid, "name": pat_by_id.get(pid, {}).get("name", pid), **evidence.get(pid, {})} for pid in pats]
        beat_obj = next(bb for bb in beats if bb["id"] == worst)
        out.append({
            "start": a, "end": b_ + 1, "label": f"{fmt_ts(a)}–{fmt_ts(b_ + 1)}",
            "viewers_lost": round(lost, 1), "peak_hazard": round(max(H[a:b_ + 1]), 4),
            "hazard_vs_median": round(max(H[a:b_ + 1]) / med, 2) if med else None,
            "mean_attention": round(statistics.fmean(A[a:b_ + 1]), 1),
            "beat_ids": beat_ids, "worst_beat": worst, "worst_text": beat_obj["text"],
            "weak_dims": [f"{DIM_LABEL[d]} {int(s[d])}" for d in weak],
            "weak_dim_keys": weak,
            "reason": s.get("reason", ""), "patterns": ev,
        })
    out.sort(key=lambda d: d["viewers_lost"], reverse=True)
    for i, d in enumerate(out):
        d["rank"] = i + 1
    return out[:top_k]


def compare(before: dict, after: dict) -> dict:
    keys = ["retention", "completion", "hook", "cliffhanger", "unlock_p"]
    return {k: {"before": before["headline"][k], "after": after["headline"][k],
                "delta": round(after["headline"][k] - before["headline"][k], 3)} for k in keys}
