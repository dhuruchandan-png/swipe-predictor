"""Step 3 — RETRIEVE. Reference library (hand-noted Most Replayed observations) + pattern rules.

Evidence counts ("dipped in x of N reference videos") are computed here from the
observations CSV. They are never hard-coded anywhere else.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

from . import lexicon as L

DATA = Path(__file__).resolve().parent.parent / "data"

OBS_COLUMNS = ["video_id", "title", "type", "language", "duration", "time", "peak_dip", "intensity",
               "what_happens", "moment_type", "dimensions", "ts_comment_mentions", "held_out"]


def _norm_col(c: str) -> str:
    c = re.sub(r"[^a-z0-9]+", "_", str(c).strip().lower()).strip("_")
    aliases = {"video": "video_id", "peak_or_dip": "peak_dip", "peak_dip_": "peak_dip",
               "what_happens_our_words": "what_happens", "dimensions_affected": "dimensions",
               "timestamp_comment_mentions": "ts_comment_mentions", "comment_mentions": "ts_comment_mentions",
               "held_out_y_n": "held_out", "intensity_0_1": "intensity"}
    return aliases.get(c, c)


def load_observations(path_or_buffer=None) -> pd.DataFrame:
    src = path_or_buffer or (DATA / "library_observations.csv")
    df = pd.read_csv(src)
    df.columns = [_norm_col(c) for c in df.columns]
    for col in OBS_COLUMNS:
        if col not in df.columns:
            df[col] = "" if col not in ("intensity", "ts_comment_mentions") else 0
    df["peak_dip"] = df["peak_dip"].astype(str).str.strip().str.lower().map(
        lambda x: "peak" if x.startswith("p") else ("dip" if x.startswith(("d", "t")) else x))
    df["moment_type"] = df["moment_type"].astype(str).str.strip().str.lower().str.replace(r"[^a-z0-9]+", "_", regex=True)
    df["held_out"] = df["held_out"].astype(str).str.strip().str.upper().str.startswith("Y")
    df["ts_comment_mentions"] = pd.to_numeric(df["ts_comment_mentions"], errors="coerce").fillna(0)
    df["intensity"] = pd.to_numeric(df["intensity"], errors="coerce")
    return df


def load_patterns(path=None) -> list[dict]:
    with open(path or (DATA / "patterns.json"), encoding="utf-8") as f:
        return json.load(f)["patterns"]


def is_demo(df: pd.DataFrame) -> bool:
    return bool(len(df)) and df["video_id"].astype(str).str.upper().str.startswith("DEMO").all()


def library_stats(df: pd.DataFrame) -> dict:
    train = df[~df["held_out"]]
    return {
        "videos_total": int(df["video_id"].nunique()),
        "videos_train": int(train["video_id"].nunique()),
        "videos_held_out": int(df[df["held_out"]]["video_id"].nunique()),
        "moments": int(len(df)),
        "peaks": int((df["peak_dip"] == "peak").sum()),
        "dips": int((df["peak_dip"] == "dip").sum()),
        "languages": sorted(set(df["language"].astype(str)) - {"", "nan"}),
        "demo": is_demo(df),
    }


def pattern_evidence(df: pd.DataFrame, patterns: list[dict]) -> dict:
    """pattern_id -> {x, n, examples, comments_at_moments, comments_median_peaks, text}"""
    train = df[~df["held_out"]]
    n = int(train["video_id"].nunique())
    peak_comments = train[train["peak_dip"] == "peak"]["ts_comment_mentions"]
    med_peaks = float(peak_comments.median()) if len(peak_comments) else 0.0
    demo = " (DEMO data, not real videos)" if is_demo(df) else ""
    out = {}
    for p in patterns:
        mt = [m.lower() for m in p.get("moment_types", [])]
        rows = train[(train["moment_type"].isin(mt)) & (train["peak_dip"] == p["direction"])]
        x = int(rows["video_id"].nunique())
        ex = [f"{r.video_id} {r.time}" for r in rows.head(3).itertuples()]
        cm = float(rows["ts_comment_mentions"].median()) if len(rows) else None
        verb = "peaked" if p["direction"] == "peak" else "dipped"
        if n == 0:
            text = "no reference videos loaded"
        elif x == 0:
            text = f"not yet seen in the library (0 of {n}): treat as a hypothesis"
        else:
            text = f"similar moments {verb} in {x} of {n} reference videos{demo}"
        out[p["id"]] = {"x": x, "n": n, "examples": ex, "comments_at_moments": cm,
                        "comments_median_peaks": med_peaks, "text": text,
                        "lines": [str(r.what_happens) for r in rows.head(3).itertuples()]}
    return out


# --------------------------------------------------------------------------- rule matching
def _kw(name_or_list, text: str) -> bool:
    names = name_or_list if isinstance(name_or_list, list) else [name_or_list]
    return any(getattr(L, n).search(text) for n in names if hasattr(L, n))


def beat_features(beats: list[dict], total: float) -> list[dict]:
    """Derived features used by pattern conditions: run length, open loops, position."""
    feats = []
    open_set: list[str] = []
    run = 0.0
    for i, b in enumerate(beats):
        prev = beats[i - 1] if i else None
        same_run = (prev is not None and prev["type"] in ("dialogue", "vo") and b["type"] in ("dialogue", "vo")
                    and prev.get("speaker") == b.get("speaker") and not b.get("new_info"))
        run = (run + b["duration"]) if same_run else (b["duration"] if b["type"] in ("dialogue", "vo") else 0.0)
        for q in b.get("question_closed", []):
            if q in open_set:
                open_set.remove(q)
        for q in b.get("question_opened", []):
            open_set.append(q["id"])
        feats.append({
            "run": run,
            "open_loops_after": len(open_set),
            "first3": b["start"] < 3.0,
            "last5": b["end"] > total - 5.0,
            "prev_stakes": prev.get("stakes_change", 0) if prev else 0,
        })
    return feats


def match_patterns(beat: dict, feat: dict, patterns: list[dict]) -> list[dict]:
    text = f"{beat.get('text', '')} {beat.get('scene_direction', '')}"
    hits = []
    for p in patterns:
        c = p.get("condition", {})
        ok = True
        pos = c.get("position")
        if pos == "first3" and not feat["first3"]:
            ok = False
        if pos == "last5" and not feat["last5"]:
            ok = False
        if pos == "after3" and feat["first3"]:
            ok = False
        if ok and "type_in" in c and beat["type"] not in c["type_in"]:
            ok = False
        if ok and "keywords" in c and not _kw(c["keywords"], text):
            ok = False
        if ok and "regex" in c and not re.search(c["regex"], text, re.I):
            ok = False
        if ok and "new_info" in c and bool(beat.get("new_info")) != c["new_info"]:
            ok = False
        if ok and "stakes_min" in c and beat.get("stakes_change", 0) < c["stakes_min"]:
            ok = False
        if ok and "stakes_max" in c and beat.get("stakes_change", 0) > c["stakes_max"]:
            ok = False
        if ok and "prev_stakes_min" in c and feat["prev_stakes"] < c["prev_stakes_min"]:
            ok = False
        if ok and "opens_question" in c and bool(beat.get("question_opened")) != c["opens_question"]:
            ok = False
        if ok and "closes_question" in c and bool(beat.get("question_closed")) != c["closes_question"]:
            ok = False
        if ok and "min_run" in c and feat["run"] < c["min_run"]:
            ok = False
        if ok and "min_duration" in c and beat["duration"] < c["min_duration"]:
            ok = False
        if ok and "max_duration" in c and beat["duration"] > c["max_duration"]:
            ok = False
        if ok and "open_loops_max" in c and feat["open_loops_after"] > c["open_loops_max"]:
            ok = False
        for flag in ("shouting", "reaction_shot", "cut_mid_reveal"):
            if ok and flag in c and bool(beat.get(flag)) != c[flag]:
                ok = False
        if ok and c.get("speaker_missing") and beat.get("speaker"):
            ok = False
        if ok:
            hits.append(p)
    return hits


def patterns_prompt_block(patterns: list[dict], evidence: dict) -> str:
    lines = []
    for p in patterns:
        ev = evidence.get(p["id"], {})
        lines.append(f"{p['id']} [{p['direction']}] {p['name']} | {' '.join(p['dimensions'])} | "
                     f"evidence: {ev.get('text', 'n/a')} | rule: {p['rule']}")
    return "\n".join(lines)


def few_shot_block(df: pd.DataFrame, k: int = 5) -> str:
    """3-5 paraphrased library moments (our own words) as calibration examples."""
    train = df[~df["held_out"]].copy()
    if train.empty:
        return "(library empty)"
    train = train.sort_values("intensity", ascending=False)
    picks = pd.concat([train.head(k // 2 + 1), train.tail(k // 2)]).drop_duplicates()
    out = []
    for r in picks.itertuples():
        out.append(f"- {r.video_id} {r.time} ({r.peak_dip}, intensity {r.intensity}): {r.what_happens} "
                   f"[{r.moment_type}; {r.dimensions}]")
    return "\n".join(out)
