"""Advanced layers (L2-L9). TC21-TC26 from the upgrade brief, mapped onto this repo's cases/ scripts, plus unit tests per layer.
All offline: model calls are mocked; the rule-based fallbacks are what run."""
import json
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine import (  # noqa: E402
    agreement,
    aggregate,
    beatcheck,
    calibration,
    genre,
    layer_cfg,
    layer_core,
    llm,
    panel,
    pipeline,
    rewrite_best,
    score,
    verifier,
    views,
)

LIB = pipeline.Library()
SET = {**pipeline.settings_default(), "judges": ["rules"], "parser": None, "rewriter": None}


def case(name: str) -> str:
    return (ROOT / "cases" / name).read_text(encoding="utf-8")


def run(name_or_text: str, **layers):
    text = case(name_or_text) if name_or_text.endswith(".txt") else name_or_text
    return pipeline.analyze(text, LIB, {**SET, "layers": layers})


# ----------------------------------------------------------------------------- TC21 stability
def test_tc21_small_rewording_does_not_move_scores_or_dropoffs():
    base = case("01_strong_english.txt")
    lines = base.splitlines()
    i = next(k for k, ln in enumerate(lines) if ":" in ln and " the " in ln and "[" not in ln)
    lines[i] = lines[i].replace(" the ", " that ", 1)
    a, b = run(base), run("\n".join(lines))
    assert len(a["beats"]) == len(b["beats"])
    for ba in a["beats"]:
        for d in aggregate.DIMS:
            assert abs(a["scores"]["merged"][ba["id"]][d] - b["scores"]["merged"][ba["id"]][d]) <= 10
    assert [d["label"] for d in a["agg"]["dropoffs"]] == [d["label"] for d in b["agg"]["dropoffs"]]


# ----------------------------------------------------------------------------- TC22 panel sanity
def test_tc22_weak_hook_loses_half_the_panel_strong_hook_loses_few():
    weak, strong = run("02_weak_english.txt"), run("01_strong_english.txt")
    assert weak["panel"]["first5_swipe_share"] >= 0.5
    assert strong["panel"]["first5_swipe_share"] <= 0.2
    assert weak["panel"]["mode"] == "rules" and "not real people" in weak["panel"]["label"]


# ----------------------------------------------------------------------------- TC23 verifier catch
def test_tc23_verifier_flags_a_reason_that_contradicts_its_numbers_and_rescoring_fixes_it():
    res = run("01_strong_english.txt", USE_VERIFIER=False)
    bid = res["beats"][2]["id"]
    res["scores"]["merged"][bid].update(reason="nothing happens, very slow", pace=85, pace_lo=85, pace_hi=85)
    v = verifier.verify(res, LIB, None, ["rules"])
    assert bid in v["failed_first_pass"] and any("slow" in x for x in v["failed_first_pass"][bid])
    assert bid in v["rescored"] or bid in v["low_confidence"]            # re-scored once, else marked low confidence
    row = res["scores"]["merged"][bid]
    assert not verifier.rule_issues(res["beats"][2], row, {p["id"] for p in LIB.patterns}, False) or row.get("low_confidence")


def test_verifier_rule_checks():
    valid = {"P01"}
    ok = {d: 60 for d in aggregate.DIMS} | {"reason": "Open conflict on screen.", "patterns": ["P01"]}
    b = {"id": 1}
    assert verifier.rule_issues(b, ok, valid, True) == []
    assert any("unknown pattern" in i for i in verifier.rule_issues(b, {**ok, "patterns": ["P99"]}, valid, True))
    assert any("no library pattern" in i for i in verifier.rule_issues(b, {**ok, "patterns": []}, valid, True))
    assert verifier.rule_issues(b, {**ok, "patterns": []}, valid, False) == []       # rule judge: not required
    assert any("not an integer" in i for i in verifier.rule_issues(b, {**ok, "hook": 140}, valid, False))
    assert any("not an integer" in i for i in verifier.rule_issues(b, {**ok, "hook": 55.5}, valid, False))


def test_timeline_issues_catch_gaps_and_stray_dropoffs():
    beats = [{"id": 1, "start": 0, "end": 3}, {"id": 2, "start": 3.1, "end": 6}, {"id": 3, "start": 7.0, "end": 9}]
    assert any("beat 2 to 3" in i for i in verifier.timeline_issues(beats))
    assert not any("beat 1 to 2" in i for i in verifier.timeline_issues(beats))
    assert verifier.timeline_issues(beats[:2], [{"rank": 1, "start": 20, "end": 30, "beat_ids": [1]}])


# ----------------------------------------------------------------------------- TC24 best-of-3
def test_tc24_three_candidates_safe_winner_is_highest_scoring_and_original():
    res = run("03_hinglish.txt")
    targets = pipeline.rewrite.pick_targets(res["beats"], res["agg"])
    assert targets
    rw = rewrite_best.best_of(res, targets, None, ["rules"], LIB, 3)
    assert rw
    lib_lines = {str(x).strip().lower() for x in LIB.df["what_happens"]} if "what_happens" in LIB.df else set()
    for r in rw:
        assert len(r["alternatives"]) == 2 and r["safety"]["ok"]
        safe_scores = [a["score"] for a in r["alternatives"] if a["safety"]["ok"] and a["score"] is not None]
        assert r["local_score"] >= max(safe_scores, default=0)
        for nb in r["new_beats"]:
            assert nb["text"].strip().lower() not in lib_lines


def test_best_of_3_skips_unsafe_candidates(monkeypatch):
    res = run("03_hinglish.txt")
    t = pipeline.rewrite.pick_targets(res["beats"], res["agg"])[:1]
    real = rewrite_best.candidates_offline

    def poisoned(beats, target, n):
        c = real(beats, target, n)
        c[0]["new_beats"][0]["text"] = "that scene contains rape"           # blocked word list
        return c
    monkeypatch.setattr(rewrite_best, "candidates_offline", poisoned)
    rw = rewrite_best.best_of(res, t, None, ["rules"], LIB, 3)
    assert rw and rw[0]["strategy"] != "sharper_line"
    assert any(not a["safety"]["ok"] for a in rw[0]["alternatives"])


def test_propose_fixes_uses_best_of_3_when_a_library_is_given():
    res = run("02_weak_english.txt")
    fixes = pipeline.propose_fixes(res, {**SET, "layers": {}}, LIB)
    assert fixes and all("alternatives" in f for f in fixes)
    old = pipeline.propose_fixes(res, {**SET, "layers": {"REWRITE_CANDIDATES": 1}}, LIB)
    assert old and all("alternatives" not in f for f in old)


# ----------------------------------------------------------------------------- TC25 graceful failure
def test_tc25_a_broken_panel_still_returns_the_base_result(monkeypatch):
    monkeypatch.setattr(panel, "run", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("model not found: gemini-typo")))
    res = run("01_strong_english.txt")
    assert res["agg"]["headline"]["retention"] > 0 and "panel" not in res
    assert res["layers"]["viewer_panel"]["ok"] is False and "typo" in res["layers"]["viewer_panel"]["error"]
    assert res["agreement"]["available"] is False


def test_a_layer_that_hangs_is_abandoned_after_the_timeout():
    layers = {}
    t0 = time.time()
    assert layer_core.run_layer(layers, "slow", lambda: time.sleep(5), timeout=0.3) is None
    assert time.time() - t0 < 2 and "timed out" in layers["slow"]["error"]


# ----------------------------------------------------------------------------- TC26 genre
def test_tc26_genre_detection():
    assert run("05_hidden_identity_revenge.txt")["meta"]["genre"]["genre"] in ("hidden_identity", "property_inheritance")
    college = ("TITLE: Canteen\nRIYA: Did you finish the semester project, professor wants it today.\n"
               "ARJUN: My crush is in the canteen, I cannot think about any exam right now.\n[Riya laughs. The college fest posters flutter.]\n"
               "RIYA: Everyone in the hostel knows you like her.\nARJUN: Then I will tell her at the fest tonight.\n"
               "[A classmate drops her books on campus. Arjun runs to help.]\nARJUN: Are you hurt? I am sorry.\n"
               "MEERA: You are the one from my classmate group, right?")
    assert run(college)["meta"]["genre"]["genre"] in ("college_romance", "betrayal_cheating")


def test_genre_weights_sum_to_one_and_stay_positive_for_every_genre():
    base = aggregate.DEFAULT_PARAMS
    for g in genre.load():
        p = genre.apply_weights(base, g)
        assert abs(sum(p[k] for k in genre.W_KEYS) - 1.0) < 1e-9 and min(p[k] for k in genre.W_KEYS) >= 0.0
    assert genre.apply_weights(base, "crime_thriller")["w_curiosity"] > base["w_curiosity"]
    assert genre.apply_weights(base, "ceo_romance")["w_emotion"] > base["w_emotion"]
    assert genre.apply_weights(base, "revenge_humiliation")["hook_open_weight"] > base["hook_open_weight"]


# ----------------------------------------------------------------------------- other layers
def test_beat_checker_splits_long_beats_and_rejects_invented_text():
    long_text = " ".join(["This is a long speech about money and family and old promises."] * 8)
    raw = [{"id": 1, "type": "dialogue", "speaker": "A", "text": long_text, "scene_direction": ""}]
    out, ch = beatcheck.split_long(raw)
    assert len(out) == 2 and ch and "Split" in ch[0]
    v = beatcheck._validate_factory("RAHUL: Take the cake. KAVYA: No.")
    assert v({"beats": [{"type": "dialogue", "speaker": "RAHUL", "text": "Take the cake."}]})
    with pytest.raises(ValueError, match="invented"):
        v({"beats": [{"type": "dialogue", "speaker": "RAHUL", "text": "Take the diamond necklace and run to Paris tonight."}]})


def test_ai_beat_check_falls_back_to_the_parser_beats_when_the_model_fails(monkeypatch):
    monkeypatch.setattr(layer_core.llm, "call_json", lambda *a, **k: (_ for _ in ()).throw(llm.LLMError("down")))
    layer_core.clear_cache()
    raw = [{"id": 1, "type": "dialogue", "speaker": "A", "text": "Hello there.", "scene_direction": ""}]
    out = beatcheck.check("A: Hello there.", raw, "claude")
    assert out["beats"] and out["ai_used"] is False and "unavailable" in out["note"]


def test_llm_json_validates_retries_once_and_caches(monkeypatch):
    layer_core.clear_cache()
    calls = []

    def fake(provider, system, user, schema, name="x", max_tokens=1, temperature=0.0):
        calls.append(user)
        return {"ok": len(calls) > 1}
    monkeypatch.setattr(layer_core.llm, "call_json", fake)

    def validate(raw):
        if not raw["ok"]:
            raise ValueError("bad shape")
        return raw
    assert layer_core.llm_json("claude", "s", "u", {}, validate) == {"ok": True}
    assert len(calls) == 2 and "rejected" in calls[1]               # one retry, with the reason added
    layer_core.llm_json("claude", "s", "u", {}, validate)
    assert len(calls) == 2                                          # second identical call is served from memory
    monkeypatch.setattr(layer_core.llm, "call_json", lambda *a, **k: {"ok": False})
    layer_core.clear_cache()
    with pytest.raises(layer_core.LayerError):
        layer_core.llm_json("claude", "s", "u2", {}, validate)


def test_judge_runs_use_different_prompts_temperature_and_take_the_median(monkeypatch):
    layer_core.clear_cache()
    seen = []
    beats = pipeline.timing.build_timeline(pipeline.parse.parse_offline("A: Hello there.\nB: Who are you?\nA: Nobody.")["beats"])

    def fake_call(provider, system, user, schema, name="x", max_tokens=1, temperature=0.0):
        seen.append((temperature, system))
        k = len(seen)
        return {"scores": [{"beat_id": b["id"], "hook": 10 * k, "conflict": 50, "curiosity": 50, "emotion": 50, "pace": 50, "clarity": 50,
                            "reason": "r", "patterns": []} for b in beats]}
    monkeypatch.setattr(score, "call_json", fake_call)
    sc = score.score_beats(beats, LIB.patterns, LIB.evidence, LIB.fewshot, ["claude"], runs=3)
    assert len({s for _, s in seen}) == 3 and sorted(t for t, _ in seen) == [0.0, 0.3, 0.3]
    row = sc["merged"][beats[0]["id"]]
    assert row["hook_lo"] < row["hook"] < row["hook_hi"]             # spread across runs feeds the confidence band


def test_agreement_rules():
    res = run("02_weak_english.txt")
    ag = res["agreement"]
    assert ag["available"] and 0 <= ag["percent"] <= 100 and {f["confidence"] for f in ag["by_beat"].values()} <= {"High", "Medium", "Low"}
    nopanel = agreement.run(res, None)
    assert nopanel["percent"] is None and all(v["confidence"] == "n/a" for v in nopanel["by_beat"].values())


def test_agreement_confidence_levels_follow_the_stated_rule():
    res = run("01_strong_english.txt", USE_VIEWER_PANEL=False)
    beats = res["beats"]
    for b in beats:                                                 # tight judge spread everywhere
        for d in aggregate.DIMS:
            res["scores"]["merged"][b["id"]][f"{d}_lo"] = res["scores"]["merged"][b["id"]][f"{d}_hi"] = res["scores"]["merged"][b["id"]][d]
    fake_panel = {"by_beat": {b["id"]: {"remaining_before": 10, "swiped": 0, "share": 0.0} for b in beats}}
    flags = agreement.beat_flags(res, fake_panel)
    for f in flags.values():                                        # panel swipes nowhere: High where formula is also not low, else Medium
        assert f["confidence"] == ("High" if not f["formula_low"] else "Medium")
    low_id = next(i for i, f in flags.items() if f["formula_low"])
    res["scores"]["merged"][low_id]["hook_hi"] = res["scores"]["merged"][low_id]["hook"] + 40      # judges disagree too
    assert agreement.beat_flags(res, fake_panel)[low_id]["confidence"] == "Low"


def test_panel_ai_mode_stops_a_viewer_at_the_first_swipe(monkeypatch):
    res = run("01_strong_english.txt", USE_VIEWER_PANEL=False)
    ids = [b["id"] for b in res["beats"]]

    def fake(provider, system, user, schema, name="x", max_tokens=1, temperature=0.0):
        return {"decisions": [{"beat_id": f"b{ids[0]}", "stay": True, "reason": "ok"}, {"beat_id": ids[1], "stay": False, "reason": "bored"},
                              {"beat_id": ids[2], "stay": True, "reason": "must be ignored"}]}
    layer_core.clear_cache()
    monkeypatch.setattr(layer_core.llm, "call_json", fake)
    p = panel.run(res, "claude", 2)
    assert p["mode"] == "ai" and len(p["viewers"]) == 10 and all(v["swiped_at_beat"] == ids[1] for v in p["viewers"])
    assert p["curve"][0] == 1.0 and p["curve"][-1] == 0.0 and "AI personas" in p["label"]


def test_panel_ai_mode_fails_loudly_when_most_viewers_fail(monkeypatch):
    res = run("01_strong_english.txt", USE_VIEWER_PANEL=False)
    layer_core.clear_cache()
    monkeypatch.setattr(layer_core.llm, "call_json", lambda *a, **k: (_ for _ in ()).throw(llm.LLMError("quota")))
    with pytest.raises(layer_core.LayerError):
        panel.run(res, "claude", 2)


def test_calibration_is_never_faked():
    assert calibration.usable(None)[0] is False
    assert calibration.usable({"source": "synthetic demo", "n_videos": 3, "rho": 0.9})[0] is False
    assert calibration.usable({"source": "real held-out", "n_videos": 2, "rho": 0.9})[0] is False
    assert calibration.usable({"source": "real held-out", "n_videos": 3, "rho": 0.1})[0] is False
    assert calibration.usable({"source": "real held-out", "n_videos": 3, "rho": 0.5, "a": 1, "b": 0})[0] is True
    r = run("01_strong_english.txt", USE_CALIBRATION=True)             # no data/calibration.json in the repo
    assert r["layers"]["calibration"]["skipped"] is True and "calibration" not in r["agg"]["params"]


def test_calibration_changes_attention_only_through_a_fitted_map():
    res = run("01_strong_english.txt", USE_CALIBRATION=False)
    p = {**res["agg"]["params"], "calibration": {"a": 0.5, "b": 10.0}}
    cal = aggregate.run(res["beats"], res["scores"]["merged"], res["scores"]["per_judge"], p, LIB.evidence, LIB.patterns)
    assert all(abs(c - min(100, max(0, 0.5 * a + 10))) < 0.02 for a, c in zip(res["agg"]["A"], cal["A"], strict=True))


def test_fast_demo_switches():
    c = layer_cfg.layer_cfg({"FAST_DEMO": True, "JUDGE_RUNS": 3, "PANEL_RUNS_PER_PERSONA": 2})
    assert c["USE_BEAT_CHECKER"] is False and c["JUDGE_RUNS"] == 1 and c["PANEL_RUNS_PER_PERSONA"] == 1
    assert layer_cfg.layer_cfg()["JUDGE_RUNS"] == 3 and layer_cfg.layer_cfg()["USE_CALIBRATION"] is False


def test_views_and_report():
    res = run("05_hidden_identity_revenge.txt")
    arc = views.emotion_arc(res)
    assert len(arc["emotion"]) == len(res["agg"]["A"])
    qs = views.open_questions(res)
    assert all(q["close"] >= q["open"] for q in qs)
    d = views.why_drawer(res, LIB, res["beats"][0]["id"])
    assert set(d["scores"]) == {"Hook", "Conflict", "Curiosity", "Emotion", "Pace", "Clarity"}
    assert 1 <= len(views.writer_summary(res)) <= 3
    rep = json.loads(views.build_report(res))
    assert "script" not in rep and rep["disclaimer"].startswith("Attention scores are AI estimates")
    assert "script" in json.loads(views.build_report(res, include_script=True))


def test_layers_off_leaves_the_base_maths_untouched():
    off = {"USE_BEAT_CHECKER": False, "USE_GENRE": False, "USE_VIEWER_PANEL": False, "USE_VERIFIER": False, "JUDGE_RUNS": 1}
    a = run("01_strong_english.txt", **off)
    assert "panel" not in a and a["meta"].get("genre") is None
    assert {k: a["agg"]["params"][k] for k in aggregate.DEFAULT_PARAMS} == aggregate.DEFAULT_PARAMS


def test_fast_demo_makes_no_ai_calls_for_the_extra_layers(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("an extra layer called the model in fast mode")
    monkeypatch.setattr(layer_core.llm, "call_json", boom)
    res = pipeline.analyze(case("01_strong_english.txt"), LIB, {**SET, "layer_llm": "gemini", "layers": {"FAST_DEMO": True}})
    assert res["panel"]["mode"] == "rules" and all(s["ok"] for s in res["layers"].values())


def test_gemini_rate_limit_is_retried_with_a_wait_not_by_cycling_schema_variants(monkeypatch):
    calls = []

    def fake_generate(client, contents, cfg):
        calls.append(1)
        if len(calls) < 3:
            raise RuntimeError("429 RESOURCE_EXHAUSTED")
        return type("R", (), {"text": "{\"ok\": true}"})()
    monkeypatch.setattr(llm, "_gemini_generate", fake_generate)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    r = llm._gemini_retrying(None, "x", None)
    assert r.text and len(calls) == 3
    calls.clear()
    monkeypatch.setattr(llm, "_gemini_generate", lambda *a: (_ for _ in ()).throw(RuntimeError("400 INVALID_ARGUMENT")))
    with pytest.raises(RuntimeError):
        llm._gemini_retrying(None, "x", None)


def test_after_a_quota_error_gemini_is_paused_and_calls_fail_fast(monkeypatch):
    monkeypatch.setattr(llm, "_blocked_until", 0.0)
    monkeypatch.setattr(llm, "config", lambda: {"gemini_key": "test-key-not-real", "gemini_model": "m"})
    monkeypatch.setattr(llm, "_gemini_generate", lambda *a: (_ for _ in ()).throw(RuntimeError("429 RESOURCE_EXHAUSTED You exceeded your current quota")))
    with pytest.raises(llm.LLMError):
        llm._gemini_call("s", "u", {})
    n = []
    monkeypatch.setattr(llm, "_gemini_generate", lambda *a: n.append(1))
    with pytest.raises(llm.LLMError, match="paused"):
        llm._gemini_call("s", "u", {})
    assert not n                                                    # the second call never reached the API
    monkeypatch.setattr(llm, "_blocked_until", 0.0)


def test_meaningless_input_is_rejected_not_scored():
    for junk in ("1234567890 " * 50, "A:\nB:\nA:", "A" * 15000):
        with pytest.raises(ValueError, match="No dialogue or action"):
            pipeline.analyze(junk, LIB, SET)
    assert pipeline.analyze("RIYA: Hi.", LIB, SET)["beats"]          # a real one-liner still works (with the too-short warning)
