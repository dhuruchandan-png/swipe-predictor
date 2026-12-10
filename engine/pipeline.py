"""Orchestrator: script -> parse -> time -> retrieve -> score -> aggregate (-> fix).

Everything the UI needs comes back in one dict. Results are cached in memory by
SHA-256(script + settings); nothing is written to disk.
"""
from __future__ import annotations

import hashlib
import json
import re
import time

from . import (agreement, aggregate, beatcheck, calibration, genre, library, panel, parse, rewrite, rewrite_best, score, timing,
               verifier)
from .layer_cfg import layer_cfg
from .layer_core import run_layer
from .llm import available_providers

PIPELINE_VERSION = "2.0"
LIGHT = {"USE_BEAT_CHECKER": False, "USE_GENRE": False, "USE_VIEWER_PANEL": False, "USE_VERIFIER": False, "JUDGE_RUNS": 1,
         "REWRITE_CANDIDATES": 1}   # for A/B and batch scans, where speed and a like-for-like comparison matter more than extra layers


def settings_default() -> dict:
    prov = available_providers()
    judges = (["gemini"] if prov.get("gemini") else []) + ["rules"]       # Gemini is the only AI provider offered
    return {
        "parser": "gemini" if prov["gemini"] else None,
        "judges": judges,
        "rewriter": "gemini" if prov["gemini"] else None,
        "timing_mode": "syllable",
        "params": dict(aggregate.DEFAULT_PARAMS),
        "layers": {},                      # overrides for engine.layer_cfg.LAYER_DEFAULTS (UI toggles)
    }


def script_hash(script: str, settings: dict) -> str:
    key = json.dumps({"s": script, "p": settings.get("parser"), "j": settings.get("judges"),
                      "t": settings.get("timing_mode"), "l": layer_cfg(settings.get("layers")), "v": PIPELINE_VERSION}, sort_keys=True)
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


class Library:
    def __init__(self, obs_df=None, patterns=None):
        self.df = obs_df if obs_df is not None else library.load_observations()
        self.patterns = patterns or library.load_patterns()
        self.evidence = library.pattern_evidence(self.df, self.patterns)
        self.fewshot = library.few_shot_block(self.df)
        self.stats = library.library_stats(self.df)


def layer_provider(settings: dict) -> str | None:
    """The model that reads/writes for the optional layers (genre, beat check, critic, viewer panel, candidates). None = code-only mode."""
    return settings.get("layer_llm", settings.get("parser"))


def analyze_beats(beats_raw: list[dict], lib: Library, settings: dict, meta: dict | None = None,
                  progress=None) -> dict:
    """Steps 2-5 on already-parsed beats (used for re-scoring, edits and rewrites), plus the optional layers (each fails soft)."""
    t0 = time.time()
    if not beats_raw:
        raise ValueError("No dialogue or action found. Paste an episode with speaker lines (NAME: line) or [scene directions].")
    cfg = layer_cfg(settings.get("layers"))
    prov, tmo = (None if cfg["FAST_DEMO"] else layer_provider(settings)), cfg["LAYER_TIMEOUT_SEC"]   # fast mode: AI only reads and judges; the extra layers run in code
    meta = dict(meta or {})
    layers = dict(meta.pop("layers_pre", {}))
    beats = timing.build_timeline(beats_raw, settings.get("timing_mode", "syllable"))
    if progress:
        progress("time", f"{len(beats)} beats on a {beats[-1]['end']:.0f}s clock" if beats else "no beats")
    params = dict(settings.get("params") or aggregate.DEFAULT_PARAMS)
    if cfg["USE_GENRE"]:
        g = run_layer(layers, "genre", lambda: genre.detect(beats, prov), tmo)
        if g:
            meta["genre"] = {**g, "label": genre.load()[g["genre"]]["label"]}
            params = genre.apply_weights(params, g["genre"])
    if cfg["USE_CALIBRATION"]:
        ok, msg = calibration.usable(calibration.load())
        layers["calibration"] = {"ok": ok, "skipped": not ok, "error": None if ok else msg, "seconds": 0, "note": msg}
        if ok:
            params["calibration"] = {k: calibration.load()[k] for k in ("a", "b")}
    sc = score.score_beats(beats, lib.patterns, lib.evidence, lib.fewshot, settings["judges"], runs=cfg["JUDGE_RUNS"])
    if progress:
        progress("score", f"judges: {', '.join(sc['judges_used'])}" + (f" x{cfg['JUDGE_RUNS']} runs" if cfg["JUDGE_RUNS"] > 1 and prov else ""))
    agg = aggregate.run(beats, sc["merged"], sc["per_judge"], params, lib.evidence, lib.patterns)
    if progress:
        progress("aggregate", f"retention {agg['headline']['retention']:.0f}")
    meta["warnings"] = length_warnings(agg["duration"])
    meta["params"] = agg["params"]
    res = {"meta": meta, "beats": beats, "scores": sc, "agg": agg, "layers": layers, "layer_cfg": cfg}
    if cfg["USE_VERIFIER"]:
        v = run_layer(layers, "verifier", lambda: verifier.verify(res, lib, prov, settings["judges"]), tmo)
        if v:
            res["verification"] = v
            if v["rescored"]:      # a beat's scores changed, so the maths must be redone from them
                res["agg"] = aggregate.run(beats, sc["merged"], sc["per_judge"], params, lib.evidence, lib.patterns)
    pnl = None
    if cfg["USE_VIEWER_PANEL"]:
        pnl = run_layer(layers, "viewer_panel", lambda: panel.run(res, prov, cfg["PANEL_RUNS_PER_PERSONA"]), tmo)
        if pnl:
            res["panel"] = pnl
    ag = run_layer(layers, "agreement", lambda: agreement.run(res, pnl), tmo)
    if ag:
        res["agreement"] = ag
    res["elapsed_s"] = round(time.time() - t0, 1)
    return res


MIN_SECONDS, MAX_SECONDS = 30, 150


def length_warnings(duration: float) -> list[str]:
    """The model is calibrated for 1-2 minute episodes; outside that range Retention is not comparable."""
    if duration < MIN_SECONDS:
        return [f"Only {duration:.0f}s long. Micro-drama episodes run 1-2 minutes, and a very short clip loses few viewers by "
                "construction, so Retention looks inflated. Read the Hook and drop-offs, not the headline."]
    if duration > MAX_SECONDS:
        return [f"{duration:.0f}s long. The model is tuned for 1-2 minute episodes, so Retention will read low "
                "on long scripts. Compare episodes of similar length."]
    return []


def analyze(script: str, lib: Library, settings: dict, progress=None) -> dict:
    t0 = time.time()
    parsed = parse.parse(script, settings.get("parser"))
    if not any(re.search(r"[^\W\d_]", re.sub(r"^\S{1,30}:$", "", b.get("text", "").strip())) for b in parsed["beats"]) or max((len(w) for w in script.split()), default=0) > 200:
        raise ValueError("No dialogue or action found: only digits, speaker names with no lines, or one endless word. "
                         "Paste an episode with speaker lines (NAME: what they say).")
    if progress:
        progress("parse", f"{len(parsed['beats'])} beats · {parsed.get('language')} · parser: {parsed['parser']}")
    meta = {"title": parsed.get("title"), "language": parsed.get("language"), "parser": parsed["parser"],
            "parser_error": parsed.get("parser_error"), "hash": script_hash(script, settings)[:12],
            "script": script}
    cfg = layer_cfg(settings.get("layers"))
    layers: dict = {}
    beats_raw = parsed["beats"]
    if cfg["USE_BEAT_CHECKER"]:
        bc = run_layer(layers, "beat_checker", lambda: beatcheck.check(script, beats_raw, layer_provider(settings),
                                                                       settings.get("timing_mode", "syllable")), cfg["LAYER_TIMEOUT_SEC"])
        if bc:
            beats_raw = bc["beats"]
            meta["parser_corrections"] = bc["changes"]
            if bc.get("note"):
                layers["beat_checker"]["note"] = bc["note"]
            if progress and bc["changes"]:
                progress("beatcheck", f"{len(bc['changes'])} beat correction(s)")
    meta["layers_pre"] = layers
    res = analyze_beats(beats_raw, lib, settings, meta, progress)
    res["elapsed_s"] = round(time.time() - t0, 1)
    return res


def reaggregate(res: dict, lib: Library, params: dict) -> dict:
    """What-if tuner: recompute maths only (no AI call)."""
    sc = res["scores"]
    agg = aggregate.run(res["beats"], sc["merged"], sc["per_judge"], params, lib.evidence, lib.patterns)
    return {**res, "agg": agg}


def apply_overrides(res: dict, lib: Library, overrides: dict, params: dict | None = None) -> dict:
    """Writer overrides (beat_id -> {dim: value}) replace the ensemble median. Judgment stays human."""
    import copy
    sc = copy.deepcopy(res["scores"])
    for bid, dims in overrides.items():
        for d, v in dims.items():
            sc["merged"][bid][d] = v
            for j in sc["per_judge"]:
                sc["per_judge"][j][bid][d] = v
    agg = aggregate.run(res["beats"], sc["merged"], sc["per_judge"], params or res["agg"]["params"], lib.evidence, lib.patterns)
    return {**res, "scores": sc, "agg": agg, "overridden": True}


def propose_fixes(res: dict, settings: dict, lib: Library | None = None) -> list[dict]:
    targets = rewrite.pick_targets(res["beats"], res["agg"])
    if not targets:
        return []
    cfg = layer_cfg(settings.get("layers"))
    if lib is not None and cfg["REWRITE_CANDIDATES"] > 1:       # L8: 3 candidates, safety-checked and re-scored in context, best safe one wins
        try:
            cand_judges = ["rules"] if cfg["FAST_DEMO"] else settings["judges"]     # fast mode: rank candidates with the free rule judge; Gemini only writes them and scores the final before/after
            best = rewrite_best.best_of(res, targets, settings.get("rewriter"), cand_judges, lib, cfg["REWRITE_CANDIDATES"])
            if best:
                return best
            res.setdefault("meta", {})["rewrite_error"] = "no safe candidate could be scored; fell back to single rewrites"
        except Exception as e:  # noqa: BLE001
            res.setdefault("meta", {})["rewrite_error"] = f"best-of-3 failed ({str(e)[:200]}); fell back to single rewrites"
    rw = []
    if settings.get("rewriter"):
        try:
            rw = rewrite.rewrite_llm(settings["rewriter"], res["beats"], targets, res["agg"])
        except Exception as e:  # noqa: BLE001
            rw = []
            res.setdefault("meta", {})["rewrite_error"] = str(e)[:300]
    got = {r["target_id"] for r in rw}
    missing = [t for t in targets if t["target_id"] not in got]
    if missing:
        rw += rewrite.rewrite_offline(res["beats"], missing)
    return rewrite.safety_check(settings.get("rewriter"), rw)


def apply_fixes(res: dict, accepted: list[dict], lib: Library, settings: dict) -> dict:
    new_raw = rewrite.apply_rewrites(res["beats"], accepted)
    meta = dict(res["meta"])
    meta["patched_from"] = meta.get("hash")
    meta["script"] = rewrite.beats_to_script(new_raw)
    out = analyze_beats(new_raw, lib, settings, meta)
    return out


# --------------------------------------------------------------------------- power-ups
def ab_openings(opening_a: str, opening_b: str, rest: str, lib: Library, settings: dict) -> dict:
    """Score two alternative openings (0-5s) in front of the same episode body; higher Hook wins."""
    settings = {**settings, "layers": {**settings.get("layers", {}), **LIGHT}}
    out = {}
    for key, op in (("A", opening_a), ("B", opening_b)):
        r = analyze((op.strip() + "\n" + (rest or "")).strip(), lib, settings)
        A = r["agg"]["A"]
        out[key] = {"result": r, "hook": r["agg"]["headline"]["hook"],
                    "first5": round(sum(A[:5]) / max(1, len(A[:5])), 1),
                    "r5": round(100 * r["agg"]["R"][min(4, len(A) - 1)], 1)}
    win = "A" if (out["A"]["hook"], out["A"]["first5"]) >= (out["B"]["hook"], out["B"]["first5"]) else "B"
    out["winner"] = win
    lose = "B" if win == "A" else "A"
    first = {k: out[k]["result"]["agg"]["adjusted"][out[k]["result"]["beats"][0]["id"]] for k in (win, lose)}
    top = sorted(aggregate.DIMS, key=lambda d: first[win][d] - first[lose][d], reverse=True)[:2]
    out["edges"] = [{"dimension": d, "winner": first[win][d], "loser": first[lose][d]} for d in top]
    out["reason"] = first[win].get("reason", "")
    return out


EP_SPLIT = re.compile(r"^\s*(?:={3,}.*|#{1,3}\s*(?:episode|ep)\b.*|(?:episode|ep)\s*\d+\b.*)$", re.I | re.M)


def split_episodes(text: str) -> list[tuple[str, str]]:
    marks = list(EP_SPLIT.finditer(text))
    if not marks:
        return [("Episode 1", text)]
    eps = []
    for i, m in enumerate(marks):
        body = text[m.end(): marks[i + 1].start() if i + 1 < len(marks) else len(text)].strip()
        name = re.sub(r"[=#]", "", m.group(0)).strip() or f"Episode {i + 1}"
        if body:
            eps.append((name, body))
    return eps


def batch_scan(text: str, lib: Library, settings: dict, paywall_after: int | None = None, progress=None) -> dict:
    settings = {**settings, "layers": {**settings.get("layers", {}), **LIGHT}}
    eps = split_episodes(text)
    rows, skipped = [], []
    for i, (name, body) in enumerate(eps, 1):
        try:
            r = analyze(body, lib, settings)
        except ValueError as e:
            skipped.append(f"{name}: {e}")
            continue
        h = r["agg"]["headline"]
        rows.append({"n": i, "name": name, "result": r, **{k: h[k] for k in ("retention", "completion", "hook", "cliffhanger", "unlock_p")}})
        if progress:
            progress(i, len(eps), name)
    weakest = min(rows, key=lambda x: x["retention"]) if rows else None
    flag = None
    if weakest and paywall_after and weakest["n"] in (paywall_after, paywall_after - 1):
        flag = f"{weakest['name']} is your weakest episode and it sits right before the paywall."
    elif paywall_after and paywall_after <= len(rows):
        gate = rows[paywall_after - 1]
        if gate["cliffhanger"] < 60:
            flag = f"The last free episode ({gate['name']}) has a Cliffhanger Score of {gate['cliffhanger']:.0f}: weak for a paywall gate."
    return {"rows": rows, "weakest": weakest, "paywall_flag": flag, "skipped": skipped}
