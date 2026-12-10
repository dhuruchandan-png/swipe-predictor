"""L7 Agreement meter (pure Python): how much do the independent signals agree about each beat?

Per beat three signals are compared:
  (a) formula : the beat's mean attention A(t) is in the bottom 25% of the episode
  (b) panel   : >= 30% of the viewers still watching swiped on this beat
  (c) judges  : the spread between judge runs / models is <= 15 points on every dimension
Confidence: High = (a) and (b) agree AND (c) holds. Medium = exactly one of those two conditions holds. Low = neither.
Without a panel (b) does not exist, so confidence is reported as "n/a" rather than guessed.
"""
from __future__ import annotations

from .aggregate import DIMS

BOTTOM_SHARE = 0.25
PANEL_SWIPE_SHARE = 0.30
SPREAD_LIMIT = 15


def _beat_mean_attention(agg: dict, n_beats: int) -> dict:
    sums, cnt = {}, {}
    for a, bi in zip(agg["A"], agg["beat_index"], strict=True):
        sums[bi] = sums.get(bi, 0.0) + a
        cnt[bi] = cnt.get(bi, 0) + 1
    return {i: sums[i] / cnt[i] for i in sums}


def beat_flags(res: dict, panel: dict | None) -> dict:
    beats, agg, merged = res["beats"], res["agg"], res["scores"]["merged"]
    means = _beat_mean_attention(agg, len(beats))
    ordered = sorted(means.values())
    cut = ordered[max(0, int(len(ordered) * BOTTOM_SHARE) - 1)] if ordered else 0
    out = {}
    for i, b in enumerate(beats):
        row = merged[b["id"]]
        spread = max(row[f"{d}_hi"] - row[f"{d}_lo"] for d in DIMS)
        a = means.get(i, 100) <= cut
        pb = panel["by_beat"].get(b["id"]) if panel else None
        bflag = (pb["share"] >= PANEL_SWIPE_SHARE and pb["remaining_before"] > 0) if pb else None
        c = spread <= SPREAD_LIMIT
        if bflag is None:
            conf = "n/a"
        elif a == bflag and c:
            conf = "High"
        elif (a == bflag) or c:
            conf = "Medium"
        else:
            conf = "Low"
        out[b["id"]] = {"formula_low": a, "panel_swipe": bflag, "judges_agree": c, "spread": spread, "confidence": conf}
    return out


def run(res: dict, panel: dict | None) -> dict:
    flags = beat_flags(res, panel)
    scored = [f["confidence"] for f in flags.values() if f["confidence"] != "n/a"]
    pct = round(100 * scored.count("High") / len(scored)) if scored else None
    drop_conf = {}
    for d in res["agg"].get("dropoffs", []):
        fs = [flags[i] for i in d["beat_ids"] if i in flags]
        if not fs or panel is None:
            drop_conf[d["rank"]] = {"confidence": "n/a", "note": "Needs the viewer panel."}
            continue
        a, b, c = any(f["formula_low"] for f in fs), any(f["panel_swipe"] for f in fs), all(f["judges_agree"] for f in fs)
        conf = "High" if (a == b and c) else ("Medium" if (a == b or c) else "Low")
        drop_conf[d["rank"]] = {"confidence": conf, "formula": a, "panel": b, "judges": c,
                                "note": "Possible risk: models disagree" if conf == "Low" else
                                ("Formula and viewer panel both flag this" if (a and b) else
                                 "Only one signal flags this" if conf == "Medium" else "Signals agree this is not a leak")}
    return {"percent": pct, "by_beat": flags, "dropoffs": drop_conf, "available": panel is not None,
            "rule": "High = formula and viewer panel agree and judge spread <= 15; Medium = one of those holds; Low = neither."}
