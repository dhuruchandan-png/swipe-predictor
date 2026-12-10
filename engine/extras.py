"""Backtest, Script Doctor (chat), credit calculator and exports."""
from __future__ import annotations

import json
import random
import re
import statistics

from .aggregate import DIM_LABEL, DIMS
from .llm import LLMError, chat
from .timing import fmt_ts

DISCLAIMER = "Attention scores are AI estimates, not real audience data for this script."


# --------------------------------------------------------------------------- backtest
def _rank(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    ranks = [0.0] * len(xs)
    i = 0
    while i < len(xs):
        j = i
        while j + 1 < len(xs) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def spearman(x, y) -> float:
    if len(x) < 3:
        return float("nan")
    rx, ry = _rank(list(x)), _rank(list(y))
    mx, my = statistics.fmean(rx), statistics.fmean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else float("nan")


def permutation_p(x, y, n_iter: int = 2000, seed: int = 1) -> float:
    rho = spearman(x, y)
    rnd = random.Random(seed)
    yy = list(y)
    hits = 0
    for _ in range(n_iter):
        rnd.shuffle(yy)
        if spearman(x, yy) >= rho:
            hits += 1
    return (hits + 1) / (n_iter + 1)


def score_segment_lines(lines: list[str], lib, settings: dict) -> list[float]:
    """Predicted attention (0-100) for each one-line segment description, scored blind with the same judges as a real script."""
    from . import aggregate, parse, score, timing
    raw = parse.parse_offline("\n".join(f"[{ln.strip()}]" for ln in lines))["beats"]
    while len(raw) < len(lines):
        raw.append({**raw[-1], "id": len(raw) + 1})
    raw = raw[: len(lines)]
    for b in raw:
        b["duration_override"] = 3.0
    beats = timing.build_timeline(raw)
    sc = score.score_beats(beats, lib.patterns, lib.evidence, lib.fewshot, settings["judges"])
    adj, _ = aggregate.adjusted_scores(beats, sc["merged"], aggregate.DEFAULT_PARAMS)
    return [aggregate._attention(adj[b["id"]], aggregate.DEFAULT_PARAMS, 10) for b in beats]


def backtest_segments(videos: list[dict], score_fn) -> dict:
    """videos: [{video_id, segments:[20 lines, our words], observed:[20 floats 0-1]}].
    score_fn(lines) -> predicted attention per line (0-100)."""
    per, all_p, all_o = [], [], []
    for v in videos:
        pred = score_fn(v["segments"])
        obs = v["observed"][: len(pred)]
        pred = pred[: len(obs)]
        per.append({"video_id": v["video_id"], "n": len(obs), "rho": round(spearman(pred, obs), 3),
                    "pred": pred, "obs": obs, "segments": v["segments"][: len(obs)]})
        all_p += pred
        all_o += obs
    rho = spearman(all_p, all_o)
    return {"per_video": per, "rho": round(rho, 3), "n": len(all_p),
            "p_value": round(permutation_p(all_p, all_o), 4) if len(all_p) >= 6 else None,
            "pred": all_p, "obs": all_o}


# --------------------------------------------------------------------------- script doctor
def analysis_context(res: dict, max_beats: int = 60) -> str:
    agg, beats = res["agg"], res["beats"]
    h = agg["headline"]
    lines = [f"Episode '{res['meta'].get('title')}' ({res['meta'].get('language')}), {agg['duration']:.0f}s.",
             f"Retention {h['retention']}, completion {h['completion']}%, Hook {h['hook']}, Cliffhanger {h['cliffhanger']}, "
             f"Unlock {h['unlock_band']} ({h['unlock_p']:.2f}).", "Drop-offs:"]
    for d in agg["dropoffs"]:
        lines.append(f" #{d['rank']} {d['label']} lost {d['viewers_lost']} pts; weak {', '.join(d['weak_dims'])}; "
                     f"patterns {', '.join(p['id'] for p in d['patterns'])}; reason: {d['reason']}")
    lines.append("Beats (id, time, text, scores, patterns):")
    for b in beats[:max_beats]:
        s = agg["adjusted"][b["id"]]
        lines.append(f" #{b['id']} {fmt_ts(b['start'])}-{fmt_ts(b['end'])} {b.get('speaker') or b['type']}: {b['text'][:90]} | "
                     + " ".join(f"{DIM_LABEL[d][:3]}{int(s[d])}" for d in DIMS) + f" | {','.join(s.get('patterns', []))}")
    return "\n".join(lines)


DOCTOR_SYSTEM = """You are the Script Doctor inside "Swipe Predictor", a pre-production tool for 1-2 minute vertical micro-dramas.
You explain the tool's predictions to a writer in plain words and suggest concrete, ORIGINAL fixes.
Rules: scores are AI estimates, not audience data, so say "predicted". Cite beat numbers, timestamps and pattern IDs from the analysis.
Never copy dialogue from existing shows or films. No stereotypes, explicit content or glorified violence. Keep answers under 150 words
unless asked for a rewrite. Reply in the user's language (English, Hindi or Hinglish).

ANALYSIS:
{ctx}"""


def doctor_reply(res: dict, history: list[dict], question: str, lib_evidence: dict) -> tuple[str, str]:
    """Returns (answer, source)."""
    try:
        msgs = [m for m in history if m["role"] in ("user", "assistant")][-8:] + [{"role": "user", "content": question}]
        return chat(DOCTOR_SYSTEM.format(ctx=analysis_context(res)), msgs), "llm"
    except (LLMError, Exception):  # noqa: BLE001
        return offline_doctor(res, question, lib_evidence), "offline"


def offline_doctor(res: dict, q: str, evidence: dict) -> str:
    agg, beats = res["agg"], res["beats"]
    h = agg["headline"]
    ql = q.lower()
    m = re.search(r"(\d{1,2}):(\d{2})", q)
    if m:
        sec = int(m.group(1)) * 60 + int(m.group(2))
        sec = min(sec, len(agg["A"]) - 1)
        b = beats[agg["beat_index"][sec]]
        s = agg["adjusted"][b["id"]]
        weak = sorted(DIMS, key=lambda d: s[d])[:2]
        pats = "; ".join(f"{p} ({evidence.get(p, {}).get('text', '')})" for p in s.get("patterns", [])) or "none"
        return (f"At {fmt_ts(sec)} we're in beat #{b['id']} (\"{b['text'][:80]}\"). Predicted attention there is "
                f"{agg['A'][sec]:.0f}/100 and {100 * agg['R'][sec]:.0f}% are predicted to still be watching. Weakest: "
                f"{DIM_LABEL[weak[0]]} {s[weak[0]]:.0f}, {DIM_LABEL[weak[1]]} {s[weak[1]]:.0f}. Why: {s.get('reason')} "
                f"Patterns: {pats}.")
    if any(k in ql for k in ("worst", "drop", "swipe", "lose", "weak")) and agg["dropoffs"]:
        d = agg["dropoffs"][0]
        return (f"The biggest predicted leak is {d['label']} (about {d['viewers_lost']:.0f} points of the audience). "
                f"Weak dimensions: {', '.join(d['weak_dims'])}. {d['reason']} Open the Fix Lab to get a rewrite for it.")
    if "hook" in ql:
        return (f"Hook Score is {h['hook']:.0f}/100 (mean attention over 0–3s). "
                + ("Strong: trouble is on screen immediately." if h["hook"] >= 70 else
                   "To raise it, open on visible trouble in the first second (humiliation, threat, an impossible image) and say the conflict out loud for half-watching viewers (P01, P18)."))
    if "cliff" in ql or "end" in ql:
        cp = h["cliff_parts"]
        return (f"Cliffhanger Score {h['cliffhanger']:.0f}: curiosity {cp['curiosity']:.0f}, {cp['open_questions_end']} open question(s) "
                f"at the end, emotion {cp['emotion']:.0f}, cut mid-reveal: {'yes' if cp['cut_mid_reveal'] else 'no'}. "
                "End by cutting mid-reveal on one specific question (P11).")
    if "unlock" in ql:
        return (f"Unlock prediction is {h['unlock_band']} ({h['unlock_p']:.2f}). It's a heuristic: "
                "logistic(−4 + 0.05×Cliffhanger + 0.03×Retention). No public data links script features to unlock rates.")
    return (f"Predicted retention {h['retention']:.0f}, completion {h['completion']:.0f}%, Hook {h['hook']:.0f}, "
            f"Cliffhanger {h['cliffhanger']:.0f}. Ask me about a timestamp (e.g. 'what happens at 0:24?'), the hook, the "
            "ending or the worst drop-off. (Offline mode: add an API key for full answers.)")


# --------------------------------------------------------------------------- credits
def credit_calc(duration_s: float, episodes: int, price_per_month: float = 23.0, credits_per_month: int = 200,
                credits_per_min: int = 24, rerender_share: float = 0.3) -> dict:
    per_credit = price_per_month / credits_per_month
    ep_credits = credits_per_min * duration_s / 60.0
    season = ep_credits * episodes
    saved_credits = season * rerender_share
    return {"per_credit": per_credit, "episode_credits": ep_credits, "episode_cost": ep_credits * per_credit,
            "season_credits": season, "season_cost": season * per_credit,
            "saved_credits": saved_credits, "saved_cost": saved_credits * per_credit}


# --------------------------------------------------------------------------- exports
def per_second_csv(res: dict) -> str:
    """One row per second. First line is the disclaimer as a # comment (read with pandas comment='#')."""
    a = res["agg"]
    rows = ["second,attention,attention_lo,attention_hi,fatigue,hazard,still_watching,open_questions,beat"]
    for i, sec in enumerate(a["seconds"]):
        rows.append(",".join(str(v) for v in (sec, a["A"][i], round(a["A_lo"][i], 2), round(a["A_hi"][i], 2), a["F"][i],
                                              round(a["h"][i], 5), round(a["R"][i], 5), a["open_loops"][i],
                                              res["beats"][a["beat_index"][i]]["id"])))
    return f"# {DISCLAIMER}\n" + "\n".join(rows) + "\n"


def beats_scores_json(res: dict, overrides: dict | None = None) -> str:
    return json.dumps({"disclaimer": DISCLAIMER, "meta": {k: v for k, v in res["meta"].items() if k != "script"},
                       "overrides": overrides or {}, "beats": res["beats"], "scores": res["agg"]["adjusted"]},
                      default=str, ensure_ascii=False, indent=1)


def report_markdown(res: dict, evidence: dict, fixes: list[dict] | None = None, compare: dict | None = None) -> str:
    agg, beats, meta = res["agg"], res["beats"], res["meta"]
    h = agg["headline"]
    out = [f"# Swipe Predictor report: {meta.get('title') or 'Episode'}",
           "", f"> **{DISCLAIMER}**", "",
           f"Run ID `{meta.get('hash')}` · language {meta.get('language')} · judges {', '.join(res['scores']['judges_used'])} · "
           f"length {fmt_ts(agg['duration'])}", "", "## Headline (predicted)", "",
           "| Retention | Completion | Hook (0–3s) | Cliffhanger (last 5s) | Unlock |", "|---|---|---|---|---|",
           f"| {h['retention']:.0f} | {h['completion']:.0f}% | {h['hook']:.0f} | {h['cliffhanger']:.0f} | {h['unlock_band']} ({h['unlock_p']:.2f}) |",
           "", "## Top drop-offs", ""]
    for d in agg["dropoffs"]:
        out.append(f"**{d['rank']}. {d['label']}** · −{d['viewers_lost']:.1f} pts · {', '.join(d['weak_dims'])}  ")
        out.append(f"{d['reason']}  ")
        for p in d["patterns"]:
            out.append(f"- {p['id']} {p['name']}: {p.get('text', '')}")
        out.append("")
    out += ["## Beat by beat", "", "| # | Time | Beat | Hook | Conf | Cur | Emo | Pace | Clar | Patterns | Why |",
            "|---|---|---|---|---|---|---|---|---|---|---|"]
    for b in beats:
        s = agg["adjusted"][b["id"]]
        txt = (b.get("speaker") + ": " if b.get("speaker") else "") + b["text"]
        out.append(f"| {b['id']} | {fmt_ts(b['start'])}–{fmt_ts(b['end'])} | {txt[:70].replace('|', '/')} | "
                   + " | ".join(str(int(s[d])) for d in DIMS) + f" | {', '.join(s.get('patterns', []))} | {s.get('reason', '')[:120].replace('|', '/')} |")
    if fixes:
        out += ["", "## Suggested fixes", ""]
        for f in fixes:
            out.append(f"**{f['label']}** ({f['technique']}): {f['why']}")
            for nb in f["new_beats"]:
                out.append(f"> {(nb.get('speaker') + ': ') if nb.get('speaker') else ''}{nb['text']}")
            out.append("")
    if compare:
        out += ["## Before / after (predicted)", "", "| Metric | Before | After | Δ |", "|---|---|---|---|"]
        for k, v in compare.items():
            out.append(f"| {k} | {v['before']} | {v['after']} | {v['delta']:+} |")
    out += ["", "---", "Method: LLM reads beats and gives rubric scores with reasons; code computes timing, attention A(t), "
            "hazard h(t), survival R(t) and every headline score. Evidence counts come from our hand-noted Most Replayed "
            "library. Most Replayed measures rewatching on long-form video, not swiping: peaks = high interest, dips = relatively low interest."]
    return "\n".join(out)


def magic_agent_beatsheet(res: dict) -> str:
    """Concept hand-off: a beat sheet a script-to-video agent could consume (no live integration)."""
    agg = res["agg"]
    rows = []
    for b in res["beats"]:
        window = agg["A"][int(b["start"]):max(int(b["start"]) + 1, int(b["end"]))]
        att = round(sum(window) / max(1, len(window)), 1)
        rows.append({"beat": b["id"], "start_s": b["start"], "end_s": b["end"], "type": b["type"],
                     "speaker": b.get("speaker"), "line": b["text"], "direction": b.get("scene_direction"),
                     "predicted_attention": att, "risk": "high" if att < 45 else "medium" if att < 60 else "low",
                     "shot_note": "hold on reaction close-up" if b.get("reaction_shot") else
                                  ("pattern interrupt: insert B-roll / cut" if att < 45 else "")})
    return json.dumps({"schema": "swipe-predictor.beatsheet/v1", "note": "Concept export, not a live Magicroll integration.",
                       "title": res["meta"].get("title"), "disclaimer": DISCLAIMER,
                       "headline": agg["headline"], "beats": rows}, indent=2, ensure_ascii=False)
