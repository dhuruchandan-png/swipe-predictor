"""Test-case engine: one place that CLI (tools/run_cases.py), pytest and the in-app Test Lab all use.

A case is `cases/<name>.txt` (the script) plus an optional `cases/<name>.json` of expectations:

    {"why": "what this case proves",
     "error": "text the ValueError must contain",          # script that must be rejected cleanly
     "language": "Hindi",
     "beats": [min, max], "duration": [min_s, max_s],
     "ranges": {"retention": [lo, hi], "hook": [lo, hi], "cliffhanger": [lo, hi], "completion": [lo, hi]},
     "unlock_band": ["High", "Medium"],
     "dropoffs": [min, max],
     "dropoff_patterns_any": ["P07"],                       # at least one drop-off cites one of these
     "length_warning": true}                                # a too-short/too-long warning must be shown

`cases/_comparisons.json` holds pairwise expectations: [{"higher": "a", "lower": "b", "metric": "retention", "margin": 10}].

Every case also gets the universal invariants below, so a script with no .json is still checked.
Numeric ranges assume the offline rule judge (deterministic); with AI judges pass `ranges=False`.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import aggregate, pipeline

CASES_DIR = Path(__file__).resolve().parent.parent / "cases"
HEADLINE_KEYS = ("retention", "completion", "hook", "cliffhanger", "unlock_p", "unlock_band")


def rules_settings() -> dict:
    return {**pipeline.settings_default(), "judges": ["rules"], "parser": None, "rewriter": None}


def load_cases(folder: Path = CASES_DIR) -> list[dict]:
    out = []
    for txt in sorted(Path(folder).glob("*.txt")):
        exp_path = txt.with_suffix(".json")
        out.append({"name": txt.stem, "script": txt.read_text(encoding="utf-8"),
                    "expect": json.loads(exp_path.read_text(encoding="utf-8")) if exp_path.exists() else {}})
    return out


def load_comparisons(folder: Path = CASES_DIR) -> list[dict]:
    path = Path(folder) / "_comparisons.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def _chk(name: str, ok: bool, detail: str = "") -> dict:
    return {"check": name, "ok": bool(ok), "detail": detail}


def invariants(res: dict) -> list[dict]:
    """Properties that must hold for ANY script, whatever the numbers are."""
    agg, beats, merged = res["agg"], res["beats"], res["scores"]["merged"]
    h = agg["headline"]
    dims_ok = all(isinstance(merged[b["id"]][d], int | float) and 0 <= merged[b["id"]][d] <= 100
                  for b in beats for d in aggregate.DIMS)
    reasons_ok = all(str(merged[b["id"]].get("reason", "")).strip() for b in beats)
    R = agg["R"]
    drops = agg["dropoffs"]
    band = "High" if h["unlock_p"] >= 0.7 else "Medium" if h["unlock_p"] >= 0.4 else "Low"
    times = [(b["start"], b["end"]) for b in beats]
    return [
        _chk("six dimensions in 0-100 for every beat", dims_ok),
        _chk("every beat score has a written reason", reasons_ok),
        _chk("survival curve is in [0,1] and never rises", all(0 <= r <= 1 for r in R) and all(a >= b - 1e-12 for a, b in zip(R, R[1:], strict=False))),
        _chk("attention curve is in 0-100", all(0 <= a <= 100 for a in agg["A"])),
        _chk("beat timeline is contiguous", all(abs(times[i][1] - times[i + 1][0]) < 0.011 for i in range(len(times) - 1)), "no gaps or overlaps"),
        _chk("headline scores are in range", all(0 <= h[k] <= 100 for k in ("retention", "completion", "hook", "cliffhanger")) and 0 <= h["unlock_p"] <= 1),
        _chk("unlock band matches its probability", h["unlock_band"] == band, f"p={h['unlock_p']} band={h['unlock_band']}"),
        _chk("at most 3 drop-offs, none inside the first 3s", len(drops) <= 3 and all(d["start"] >= 3 for d in drops)),
        _chk("every drop-off has timestamp, reason and weak dimensions",
             all(d["label"] and d["reason"] and d["weak_dims"] for d in drops)),
        _chk("drop-offs are ranked by audience lost", [d["viewers_lost"] for d in drops] == sorted((d["viewers_lost"] for d in drops), reverse=True)),
    ]


def _in(v: float, lo_hi) -> bool:
    return lo_hi[0] <= v <= lo_hi[1]


def expectation_checks(res: dict, exp: dict, ranges: bool) -> list[dict]:
    h, agg = res["agg"]["headline"], res["agg"]
    out = []
    if "language" in exp:
        out.append(_chk(f"language is {exp['language']}", res["meta"]["language"] == exp["language"], f"got {res['meta']['language']}"))
    if "beats" in exp:
        out.append(_chk(f"beat count in {exp['beats']}", _in(len(res["beats"]), exp["beats"]), f"got {len(res['beats'])}"))
    if "duration" in exp:
        out.append(_chk(f"duration in {exp['duration']}s", _in(agg["duration"], exp["duration"]), f"got {agg['duration']:.0f}s"))
    if "dropoffs" in exp:
        out.append(_chk(f"drop-off count in {exp['dropoffs']}", _in(len(agg["dropoffs"]), exp["dropoffs"]), f"got {len(agg['dropoffs'])}"))
    if "length_warning" in exp:
        has = bool(res["meta"].get("warnings"))
        out.append(_chk("length warning shown" if exp["length_warning"] else "no length warning", has == exp["length_warning"]))
    if exp.get("dropoff_patterns_any"):
        cited = {p["id"] for d in agg["dropoffs"] for p in d["patterns"]}
        out.append(_chk(f"a drop-off cites one of {exp['dropoff_patterns_any']}", bool(cited & set(exp["dropoff_patterns_any"])),
                        f"cited {sorted(cited) or 'none'}"))
    if ranges:
        for k, lo_hi in exp.get("ranges", {}).items():
            out.append(_chk(f"{k} in {lo_hi}", _in(h[k], lo_hi), f"got {h[k]}"))
        if "unlock_band" in exp:
            out.append(_chk(f"unlock band in {exp['unlock_band']}", h["unlock_band"] in exp["unlock_band"], f"got {h['unlock_band']}"))
    return out


def run_case(case: dict, lib, settings: dict | None = None, ranges: bool = True) -> dict:
    """Returns {name, why, status, checks, summary, result}. status is PASS / FAIL."""
    settings = settings or rules_settings()
    exp = case.get("expect", {})
    base = {"name": case["name"], "why": exp.get("why", ""), "result": None, "summary": {}}
    try:
        res = pipeline.analyze(case["script"], lib, settings)
    except ValueError as e:
        if "error" in exp:
            checks = [_chk("rejected with a clear message", exp["error"].lower() in str(e).lower(), str(e)[:80])]
        else:
            checks = [_chk("script analysed", False, f"unexpected error: {e}")]
        return {**base, "status": "PASS" if all(c["ok"] for c in checks) else "FAIL", "checks": checks}
    if "error" in exp:
        return {**base, "status": "FAIL", "checks": [_chk("rejected with a clear message", False, "script was analysed instead")],
                "result": res}
    h = res["agg"]["headline"]
    summary = {"language": res["meta"]["language"], "beats": len(res["beats"]), "seconds": round(res["agg"]["duration"]),
               **{k: h[k] for k in HEADLINE_KEYS},
               "top_dropoff": (res["agg"]["dropoffs"][0]["label"] if res["agg"]["dropoffs"] else "none")}
    checks = invariants(res) + expectation_checks(res, exp, ranges)
    return {**base, "status": "PASS" if all(c["ok"] for c in checks) else "FAIL", "checks": checks, "summary": summary, "result": res}


def run_comparisons(results: dict[str, dict], comparisons: list[dict]) -> list[dict]:
    """results: case name -> run_case output. Pairwise: `higher` must beat `lower` by `margin` on `metric`."""
    out = []
    for c in comparisons:
        a, b = results.get(c["higher"]), results.get(c["lower"])
        label = f"{c['higher']} > {c['lower']} on {c['metric']} (+{c.get('margin', 0)})"
        if not a or not b or not a["summary"] or not b["summary"]:
            out.append({"check": label, "ok": False, "detail": "case missing or not analysed", "why": c.get("why", "")})
            continue
        va, vb = a["summary"][c["metric"]], b["summary"][c["metric"]]
        out.append({"check": label, "ok": va >= vb + c.get("margin", 0), "detail": f"{va} vs {vb}", "why": c.get("why", "")})
    return out


def run_all(lib, folder: Path = CASES_DIR, settings: dict | None = None, ranges: bool = True) -> dict:
    cases = load_cases(folder)
    runs = [run_case(c, lib, settings, ranges) for c in cases]
    comps = run_comparisons({r["name"]: r for r in runs}, load_comparisons(folder)) if ranges else []
    passed = sum(r["status"] == "PASS" for r in runs) + sum(c["ok"] for c in comps)
    return {"runs": runs, "comparisons": comps, "passed": passed, "total": len(runs) + len(comps)}


def starter_expectations(summary: dict) -> dict:
    """A first-draft expectations file (+/-10 bands around today's numbers). Edit it to what you EXPECT, not what it did."""
    if not summary:
        return {"why": "TODO", "error": "No dialogue or action"}
    band = lambda v, w=10: [max(0, round(v - w)), min(100, round(v + w))]  # noqa: E731
    return {"why": "TODO: say what this case proves", "language": summary["language"], "beats": [summary["beats"], summary["beats"]],
            "ranges": {k: band(summary[k]) for k in ("retention", "hook", "cliffhanger")}, "unlock_band": [summary["unlock_band"]]}
