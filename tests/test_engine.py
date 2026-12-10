"""Run: pytest -q   (offline, no API keys needed)"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
for k in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"):
    os.environ.pop(k, None)

from engine import aggregate, extras, parse, pipeline, rewrite, timing  # noqa: E402

LIB = pipeline.Library()
SET = {**pipeline.settings_default(), "judges": ["rules"], "parser": None, "rewriter": None}


def sample(name):
    return (ROOT / "samples" / name).read_text(encoding="utf-8")


def test_syllables_english_and_hindi():
    assert timing.count_syllables("hello") == 2
    assert timing.count_syllables("नमस्ते") == 3          # na-mas-te
    assert timing.count_syllables("kyun bhai") == 2


def test_timing_allowances():
    d_action, _ = timing.beat_duration({"type": "action", "text": "She opens the door."})
    d_pause, _ = timing.beat_duration({"type": "pause", "text": "(pause)"})
    d_shout, _ = timing.beat_duration({"type": "dialogue", "text": "Get out of my house right now", "shouting": True})
    d_calm, _ = timing.beat_duration({"type": "dialogue", "text": "Get out of my house right now"})
    assert d_action == 1.0 and d_pause == 0.5 and d_shout < d_calm
    d_brief, _ = timing.beat_duration({"type": "dialogue", "text": "one two three four five"}, mode="brief")
    assert abs(d_brief - 2.0) < 1e-6                         # 5 words / 2.5 wps


def test_offline_parser_types_and_questions():
    p = parse.parse_offline(sample("01_strong_english.txt"))
    types = {b["type"] for b in p["beats"]}
    assert {"dialogue", "action"} <= types
    assert any(b["question_opened"] for b in p["beats"])
    assert p["beats"][-1]["cut_mid_reveal"]


def test_language_detection():
    assert parse.detect_language(sample("03_hinglish.txt")) == "Hinglish"
    assert parse.detect_language("यह घर मेरे पापा का है") == "Hindi"


def test_evidence_computed_from_csv_not_hardcoded():
    ev = LIB.evidence["P07"]
    assert ev["n"] == LIB.stats["videos_train"] and 0 <= ev["x"] <= ev["n"]
    assert "reference videos" in ev["text"]


def test_strong_beats_weak():
    s = pipeline.analyze(sample("01_strong_english.txt"), LIB, SET)
    w = pipeline.analyze(sample("02_weak_english.txt"), LIB, SET)
    assert s["agg"]["headline"]["retention"] > w["agg"]["headline"]["retention"] + 15
    assert s["agg"]["headline"]["cliffhanger"] > w["agg"]["headline"]["cliffhanger"]


def test_survival_monotone_and_bounded():
    r = pipeline.analyze(sample("02_weak_english.txt"), LIB, SET)
    R = r["agg"]["R"]
    assert all(0 < x <= 1 for x in R) and all(a >= b for a, b in zip(R, R[1:]))


def test_weak_script_flags_exposition_dropoff():
    r = pipeline.analyze(sample("02_weak_english.txt"), LIB, SET)
    cited = {p["id"] for d in r["agg"]["dropoffs"] for p in d["patterns"]}
    assert r["agg"]["dropoffs"] and ({"P07", "P08", "P09", "P13"} & cited)
    assert all(d["start"] >= 3 for d in r["agg"]["dropoffs"])


def test_determinism_same_input_same_numbers():
    a = pipeline.analyze(sample("01_strong_english.txt"), LIB, SET)
    b = pipeline.analyze(sample("01_strong_english.txt"), LIB, SET)
    assert a["agg"]["headline"] == b["agg"]["headline"] and a["meta"]["hash"] == b["meta"]["hash"]


def test_fix_loop_improves_weak_script():
    r = pipeline.analyze(sample("02_weak_english.txt"), LIB, SET)
    fixes = pipeline.propose_fixes(r, SET)
    assert fixes and all(f["safety"]["ok"] for f in fixes)
    after = pipeline.apply_fixes(r, fixes, LIB, SET)
    assert after["agg"]["headline"]["retention"] > r["agg"]["headline"]["retention"]


def test_safety_blocks_banned_words():
    rw = [{"target_id": "X", "new_beats": [{"text": "a gore scene", "scene_direction": ""}]}]
    assert not rewrite.safety_check(None, rw)[0]["safety"]["ok"]


def test_unlock_formula():
    h = pipeline.analyze(sample("01_strong_english.txt"), LIB, SET)["agg"]["headline"]
    import math
    expect = 1 / (1 + math.exp(-(-4 + 0.05 * h["cliffhanger"] + 0.03 * h["retention"])))
    assert abs(expect - h["unlock_p"]) < 0.01


def test_series_names_weakest_before_paywall():
    b = pipeline.batch_scan(sample("04_series_3_episodes.txt"), LIB, SET, paywall_after=3)
    assert len(b["rows"]) == 3 and b["weakest"]["n"] == 2 and b["paywall_flag"]


def test_ab_picks_stronger_opening():
    w = sample("02_weak_english.txt").splitlines()[2:5]
    s = sample("01_strong_english.txt").splitlines()[2:5]
    ab = pipeline.ab_openings("\n".join(w), "\n".join(s), "", LIB, SET)
    assert ab["winner"] == "B"


def test_spearman():
    assert abs(extras.spearman([1, 2, 3, 4], [10, 20, 30, 40]) - 1) < 1e-9
    assert abs(extras.spearman([1, 2, 3, 4], [4, 3, 2, 1]) + 1) < 1e-9


def test_whatif_reaggregate_has_no_ai_and_changes_curve():
    r = pipeline.analyze(sample("01_strong_english.txt"), LIB, SET)
    p = {**aggregate.DEFAULT_PARAMS, "h0": 0.03}
    r2 = pipeline.reaggregate(r, LIB, p)
    assert r2["agg"]["headline"]["retention"] < r["agg"]["headline"]["retention"]


def test_hindi_title_line_is_not_a_speaker():
    from engine import parse
    r = parse.parse_offline("शीर्षक: राहुल की सच्चाई\nसुनीता: निकल जाओ यहाँ से!\n")
    assert r["title"] == "राहुल की सच्चाई"
    assert all(b.get("speaker") != "शीर्षक" for b in r["beats"])


def test_event_payload_has_no_script_text(monkeypatch):
    import json
    from engine import events, pipeline as p
    monkeypatch.delenv("DATABASE_URL", raising=False)
    text = open("samples/02_weak_english.txt", encoding="utf-8").read()
    res = p.analyze(text, p.Library(), p.settings_default())
    blob = json.dumps(events.analysis_payload(res), ensure_ascii=False)
    assert "Good evening" not in blob and "MEERA" not in blob
    assert events.log_event("analysis", "x", {}) is None  # no DATABASE_URL: silent no-op, no crash


def test_retired_gemini_model_falls_back_to_the_alias(monkeypatch):
    from engine import llm
    monkeypatch.setattr(llm, "_dead_gemini_models", set())
    monkeypatch.setattr(llm, "_secret", lambda name, default="": "gemini-2.5-flash" if name == "GEMINI_MODEL" else default)
    tried = []

    class FakeModels:
        def generate_content(self, model, contents, config):
            tried.append(model)
            if model == "gemini-2.5-flash":
                raise RuntimeError("404 NOT_FOUND. This model is no longer available to new users")
            return "ok"

    class FakeClient:
        models = FakeModels()

    assert llm._gemini_generate(FakeClient(), "hi", None) == "ok"
    assert tried == ["gemini-2.5-flash", "gemini-flash-latest"]
    assert llm._gemini_generate(FakeClient(), "hi", None) == "ok"   # dead model is remembered, not retried
    assert tried[2:] == ["gemini-flash-latest"]
    # an unrelated error (bad key, quota) is not swallowed
    class Boom:
        class models:  # noqa: N801
            @staticmethod
            def generate_content(model, contents, config):
                raise RuntimeError("403 PERMISSION_DENIED")
    import pytest
    with pytest.raises(RuntimeError, match="403"):
        llm._gemini_generate(Boom(), "hi", None)


def test_gemini_discovers_a_working_model_when_configured_and_alias_are_dead(monkeypatch):
    from engine import llm
    monkeypatch.setattr(llm, "_dead_gemini_models", set())
    tried = []

    class M:
        def __init__(self, name):
            self.name, self.supported_actions = name, ["generateContent"]

    class Models:
        def list(self):
            return [M("models/gemini-2.5-pro"), M("models/gemini-3-flash"), M("models/gemini-3-flash-image")]

        def generate_content(self, model, contents, config):
            tried.append(model)
            if model == "gemini-3-flash":
                return "ok"
            raise RuntimeError("404 NOT_FOUND")

    class Client:
        models = Models()

    assert llm._gemini_generate(Client(), "hi", None) == "ok"
    assert tried[-1] == "gemini-3-flash" and "gemini-3-flash-image" not in tried
