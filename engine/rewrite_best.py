"""L8 Best-of-3 rewrites. For each flagged target: 3 candidates (sharper_line / faster_reveal / new_hook) -> safety + originality check
-> re-score each IN CONTEXT (the beats before and after it) with the existing scorer -> keep the highest-scoring SAFE one, show the
other two as alternatives. Code picks the winner; the model only writes the candidates.
"""
from __future__ import annotations

import json

from . import aggregate, rewrite, timing
from . import layer_core as lc
from . import score as S
from .parse import normalise_beats

STRATEGIES = ["sharper_line", "faster_reveal", "new_hook"]
TECH = {"sharper_line": "sharper line", "faster_reveal": "faster reveal", "new_hook": "new hook"}
CONTEXT_BEATS = 2


def _validate(raw: dict) -> dict:
    cands = raw.get("candidates")
    if not isinstance(cands, list):
        raise ValueError("candidates must be a list")
    out = []
    for c in cands:
        s = c.get("strategy")
        if s not in STRATEGIES or not c.get("new_beats"):
            continue
        nb = normalise_beats(c["new_beats"])
        if nb:
            out.append({"strategy": s, "why": str(c.get("why", ""))[:300], "new_beats": nb})
    if not out:
        raise ValueError("no valid candidate")
    return {"candidates": out}


def candidates_llm(provider: str, beats: list[dict], target: dict, n: int) -> list[dict]:
    schema = {"type": "object", "required": ["candidates"], "properties": {"candidates": {"type": "array", "items": {"type": "object"}}}}
    system = (rewrite.REWRITE_SYSTEM + "\nReturn JSON {\"candidates\":[{\"strategy\":\"sharper_line|faster_reveal|new_hook\","
              "\"why\":\"one plain sentence\",\"new_beats\":[...same beat fields as input...]}]} with ONE candidate per strategy, "
              f"{n} in total. Each must be a different way to fix the same problem.")
    view = "\n".join(rewrite._beat_txt(b) for b in beats)
    tb = [b for b in beats if b["id"] in target["beat_ids"]]
    user = (f"Full episode for context:\n{view}\n\nTARGET {target['target_id']} ({target['label']}). Why it is weak: {target['reason']}\n"
            "Beats to replace:\n" + "\n".join(rewrite._beat_txt(b) for b in tb))
    out = lc.llm_json(provider, system, user, schema, _validate, name=f"candidates_{target['target_id']}", max_tokens=6000)
    return out["candidates"][:n]


def candidates_offline(beats: list[dict], target: dict, n: int) -> list[dict]:
    out = []
    for s in STRATEGIES[:n]:
        tech = TECH[s]
        if target["target_id"] == "CLIFF" and s == "new_hook":
            tech = "sharper cliffhanger"
        r = rewrite.rewrite_offline(beats, [{**target, "technique": tech}])[0]
        out.append({"strategy": s, "why": r["why"], "new_beats": r["new_beats"]})
    return out


def local_score(beats: list[dict], ids: list[int], new_beats: list[dict] | None, judges: list[str], lib) -> float:
    """Mean attention of the (original or replacement) beats, scored in a window of CONTEXT_BEATS before and after."""
    first = next(i for i, b in enumerate(beats) if b["id"] == ids[0])
    last = next(i for i, b in enumerate(beats) if b["id"] == ids[-1])
    before, after = beats[max(0, first - CONTEXT_BEATS):first], beats[last + 1:last + 1 + CONTEXT_BEATS]
    mid = beats[first:last + 1] if new_beats is None else new_beats
    strip = lambda bs: [{k: v for k, v in b.items() if k not in ("start", "end", "duration", "timing")} for b in bs]  # noqa: E731
    raw = strip(before) + strip(mid) + strip(after)
    for i, b in enumerate(raw, 1):
        b["id"] = i
    win = timing.build_timeline(raw)
    sc = S.score_beats(win, lib.patterns, lib.evidence, lib.fewshot, judges)
    adj, _ = aggregate.adjusted_scores(win, sc["merged"], aggregate.DEFAULT_PARAMS)
    own = [b for b in win[len(before):len(before) + len(mid)]]
    vals = [aggregate._attention(adj[b["id"]], aggregate.DEFAULT_PARAMS, 10) for b in own]
    return sum(vals) / len(vals)


def best_of(res: dict, targets: list[dict], provider: str | None, judges: list[str], lib, n: int = 3) -> list[dict]:
    """Returns one rewrite per target in the shape propose_fixes already returns, plus 'alternatives' and 'candidate_scores'."""
    beats = res["beats"]
    outs = lc.parallel([(lambda t=t: candidates_llm(provider, beats, t, n)) if provider else (lambda t=t: candidates_offline(beats, t, n))
                        for t in targets], workers=5)
    rewrites = []
    for t, cands in zip(targets, outs, strict=True):
        if isinstance(cands, Exception):                       # AI failed for this target: use the code templates, say so
            cands = candidates_offline(beats, t, n)
            for c in cands:
                c["why"] += " (AI candidates failed; template used)"
            src = "offline"
        else:
            src = provider or "offline"
        pseudo = [{**t, "target_id": f"{t['target_id']}:{c['strategy']}", "new_beats": c["new_beats"]} for c in cands]
        rewrite.safety_check(provider, pseudo)
        scored = lc.parallel([lambda c=c: local_score(beats, t["beat_ids"], c["new_beats"], judges, lib) for c in cands], workers=6)
        base = local_score(beats, t["beat_ids"], None, judges, lib)
        rows = []
        for c, p, sc in zip(cands, pseudo, scored, strict=True):
            rows.append({**c, "safety": p["safety"], "score": None if isinstance(sc, Exception) else round(sc, 1)})
        ok = [r for r in rows if r["safety"]["ok"] and r["score"] is not None]
        if not ok:
            continue                                            # nothing safe and scorable: propose no fix rather than an unchecked one
        win = max(ok, key=lambda r: r["score"])
        rewrites.append({**t, "technique": TECH[win["strategy"]], "strategy": win["strategy"], "why": win["why"], "new_beats": win["new_beats"],
                         "source": src, "safety": win["safety"], "local_score": win["score"], "local_score_before": round(base, 1),
                         "alternatives": [r for r in rows if r is not win]})
    return rewrites


def to_json(rw: list[dict]) -> str:
    return json.dumps(rw, ensure_ascii=False, default=str)
