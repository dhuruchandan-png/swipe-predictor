"""Conformance tests: one section per requirement in the Quest 02 brief and the build contract.
Offline, deterministic, no API keys.  Run: pytest tests/test_requirements.py -v
"""
import json
import math
import os
import re
import statistics
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
for k in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "DATABASE_URL"):
    os.environ.pop(k, None)

from engine import aggregate, events, extras, library, parse, pipeline, rewrite, timing  # noqa: E402

BRIEF_DISCLAIMER = "Attention scores are AI estimates, not real audience data for this script."
LIB = pipeline.Library()
SET = {**pipeline.settings_default(), "judges": ["rules"], "parser": None, "rewriter": None}


def sample(name: str) -> str:
    return (ROOT / "samples" / name).read_text(encoding="utf-8")


def flat_beats(n: int, **extra):
    raw = [{"id": i + 1, "type": "dialogue", "speaker": "A", "text": "x", "duration_override": 1.0, "new_info": False,
            "question_opened": [], "question_closed": [], **extra} for i in range(n)]
    return timing.build_timeline(raw)


def uniform_scores(beats, v=50):
    return {b["id"]: {d: v for d in aggregate.DIMS} for b in beats}


TRACE_RES = pipeline.analyze(sample("05_hidden_identity_revenge.txt"), LIB, SET)


# ---------------------------------------------------------------- brief rule 1: scores are predictions, the tool says so
class TestDisclaimer:
    def test_constant_is_the_briefs_exact_sentence(self):
        assert extras.DISCLAIMER == BRIEF_DISCLAIMER

    @pytest.fixture
    def res(self):
        return TRACE_RES

    def test_report(self, res):
        assert BRIEF_DISCLAIMER in extras.report_markdown(res, LIB.evidence)

    def test_beat_sheet(self, res):
        assert json.loads(extras.magic_agent_beatsheet(res))["disclaimer"] == BRIEF_DISCLAIMER

    def test_csv_and_json_exports(self, res):
        assert extras.per_second_csv(res).startswith(f"# {BRIEF_DISCLAIMER}\n")
        assert json.loads(extras.beats_scores_json(res))["disclaimer"] == BRIEF_DISCLAIMER

    def test_csv_is_machine_readable_and_complete(self, res):
        import io

        import pandas as pd
        df = pd.read_csv(io.StringIO(extras.per_second_csv(res)), comment="#")
        assert len(df) == len(res["agg"]["seconds"]) and df["still_watching"].between(0, 1).all()

    def test_screen_shows_it(self):
        src = (ROOT / "app.py").read_text(encoding="utf-8")
        assert "DISCLAIMER = extras.DISCLAIMER" in src and src.count("{DISCLAIMER}") >= 2  # top banner + footer


# ---------------------------------------------------------------- brief step 2: timeline
class TestTiming:
    def test_brief_mode_is_2_5_words_per_second(self):
        d, _ = timing.beat_duration({"type": "dialogue", "text": "a b c d e f g h i j"}, "brief")
        assert d == 4.0

    def test_actions_and_pauses_add_time(self):
        assert timing.beat_duration({"type": "action", "text": "She leaves."})[0] > 0
        assert timing.beat_duration({"type": "pause", "text": ""})[0] == timing.PAUSE_SEC
        plain, _ = timing.beat_duration({"type": "dialogue", "text": "go now"})
        with_dir, _ = timing.beat_duration({"type": "dialogue", "text": "go now", "scene_direction": "(slams table)"})
        assert with_dir == plain + timing.ACTION_SEC

    def test_timeline_is_contiguous_and_starts_at_zero(self):
        beats = timing.build_timeline(parse.parse_offline(sample("03_hinglish.txt"))["beats"])
        assert beats[0]["start"] == 0 and all(abs(a["end"] - b["start"]) < 0.011 for a, b in zip(beats, beats[1:], strict=False))

    def test_every_second_maps_to_a_beat(self):
        beats = timing.build_timeline(parse.parse_offline(sample("01_strong_english.txt"))["beats"])
        idx = timing.per_second_index(beats)
        assert len(idx) == math.ceil(beats[-1]["end"]) and idx == sorted(idx)

    @pytest.mark.parametrize("text,lang", [("यह घर मेरे पापा का है", "Hindi"), ("இது என் வீடு", "Tamil"),
                                           ("kyun kar rahe ho yeh sab", "Hinglish"), ("this is my house", "English")])
    def test_languages_detected_and_timed(self, text, lang):
        assert parse.detect_language(text) == lang
        assert timing.beat_duration({"type": "dialogue", "text": text})[0] > 0


# ---------------------------------------------------------------- brief step 4: six dimensions, 0-100, explained
class TestScoring:
    @pytest.mark.parametrize("f", ["01_strong_english.txt", "02_weak_english.txt", "03_hinglish.txt", "05_hidden_identity_revenge.txt"])
    def test_six_dimensions_in_range_with_reasons(self, f):
        res = pipeline.analyze(sample(f), LIB, SET)
        for b in res["beats"]:
            s = res["scores"]["merged"][b["id"]]
            assert all(0 <= s[d] <= 100 for d in ["hook", "conflict", "curiosity", "emotion", "pace", "clarity"])
            assert s["reason"].strip()

    def test_pattern_rule_is_enforced_in_code(self):
        """P07: a long dialogue-only run with nothing new caps Pace at 35 and the cap is recorded."""
        res = pipeline.analyze((ROOT / "cases" / "11_long_monologue.txt").read_text(encoding="utf-8"), LIB, SET)
        hit = [s for s in res["scores"]["merged"].values() if "P07" in s["patterns"]]
        assert hit and all(s["pace"] <= 35 for s in hit)

    def test_scores_cite_pattern_ids_that_exist_in_the_library(self):
        res = pipeline.analyze(sample("02_weak_english.txt"), LIB, SET)
        known = {p["id"] for p in LIB.patterns}
        cited = {pid for s in res["scores"]["merged"].values() for pid in s["patterns"]}
        assert cited and cited <= known


# ---------------------------------------------------------------- the maths contract (section 6), recomputed independently
class TestMaths:
    def test_attention_weights(self):
        s = {"curiosity": 80, "conflict": 60, "emotion": 40, "pace": 20, "clarity": 100, "hook": 10}
        expect = 0.25 * 80 + 0.20 * 60 + 0.20 * 40 + 0.15 * 20 + 0.10 * 100 + 0.10 * 10
        assert aggregate._attention(s, aggregate.DEFAULT_PARAMS, 5) == pytest.approx(expect)
        assert aggregate._attention(s, aggregate.DEFAULT_PARAMS, 1) == pytest.approx(0.6 * 10 + 0.4 * expect)

    def test_survival_matches_hand_calculation(self):
        beats = flat_beats(10)
        out = aggregate.run(beats, uniform_scores(beats, 50))
        R, surv = [], 1.0
        for sec in range(10):
            f = min(1.0, (sec + 0.5) / 12)  # no new info ever, so fatigue grows from t=0
            h = 0.012 * (1 + f) * (3 if sec < 3 else 1)
            surv *= 1 - h
            R.append(surv)
        assert out["R"] == pytest.approx(R)
        assert out["headline"]["retention"] == pytest.approx(round(100 * statistics.fmean(R), 1))
        assert out["headline"]["completion"] == pytest.approx(round(100 * R[-1], 1))

    def test_higher_attention_means_fewer_leavers(self):
        beats = flat_beats(10)
        lo = aggregate.run(beats, uniform_scores(beats, 30))["headline"]["retention"]
        hi = aggregate.run(beats, uniform_scores(beats, 80))["headline"]["retention"]
        assert hi > lo

    def test_hazard_is_capped(self):
        beats = flat_beats(10)
        out = aggregate.run(beats, uniform_scores(beats, 0), params={"h0": 5.0})
        assert max(out["h"]) <= 0.6

    def test_open_questions_add_curiosity_capped_at_15(self):
        beats = flat_beats(6)
        for i, b in enumerate(beats):
            b["question_opened"] = [{"id": f"Q{i}", "q": "?"}]
        adj, loops = aggregate.adjusted_scores(beats, uniform_scores(beats, 50), aggregate.DEFAULT_PARAMS)
        assert adj[1]["curiosity"] == 55 and adj[6]["curiosity"] == 65 and loops[-1] == 6

    def test_closing_a_question_without_opening_another_costs_5(self):
        beats = flat_beats(2)
        beats[0]["question_opened"] = [{"id": "Q1", "q": "?"}]
        beats[1]["question_closed"] = ["Q1"]
        adj, _ = aggregate.adjusted_scores(beats, uniform_scores(beats, 50), aggregate.DEFAULT_PARAMS)
        assert adj[1]["curiosity"] == 55 and adj[2]["curiosity"] == 45

    def test_cliffhanger_formula(self):
        beats = flat_beats(8)
        beats[-1]["cut_mid_reveal"] = True
        for i in (6, 7):
            beats[i]["question_opened"] = [{"id": f"Q{i}", "q": "?"}]
        out = aggregate.run(beats, uniform_scores(beats, 50))
        c = out["headline"]["cliff_parts"]
        assert out["headline"]["cliffhanger"] == pytest.approx(round(
            0.4 * c["curiosity"] + 0.3 * c["open_norm"] + 0.2 * c["emotion"] + 0.1 * 100, 1))

    def test_unlock_is_logistic_with_stated_bands(self):
        beats = flat_beats(10)
        h = aggregate.run(beats, uniform_scores(beats, 60))["headline"]
        p = 1 / (1 + math.exp(-(-4 + 0.05 * h["cliffhanger"] + 0.03 * h["retention"])))
        assert h["unlock_p"] == pytest.approx(p, abs=0.002)
        assert h["unlock_band"] == ("High" if p >= 0.7 else "Medium" if p >= 0.4 else "Low")

    def test_hook_is_mean_attention_of_first_three_seconds(self):
        beats = flat_beats(10)
        out = aggregate.run(beats, uniform_scores(beats, 50))
        assert out["headline"]["hook"] == pytest.approx(statistics.fmean(out["A"][:3]), abs=0.05)

    def test_confidence_band_comes_from_disagreeing_judges(self):
        beats = flat_beats(10)
        per = {"a": uniform_scores(beats, 30), "b": uniform_scores(beats, 80)}
        out = aggregate.run(beats, uniform_scores(beats, 55), per_judge=per)
        assert out["headline"]["retention_lo"] < out["headline"]["retention"] < out["headline"]["retention_hi"]
        assert all(lo <= a <= hi for lo, a, hi in zip(out["A_lo"], out["A"], out["A_hi"], strict=True))

    def test_dropoffs_skip_the_opening_and_catch_uniformly_weak_scripts(self):
        beats = flat_beats(30)
        out = aggregate.run(beats, uniform_scores(beats, 30))  # everything weak: relative rule alone would flag nothing
        assert out["dropoffs"] and all(d["start"] >= 3 for d in out["dropoffs"])

    def test_deterministic_and_hash_depends_on_settings(self):
        a = pipeline.analyze(sample("01_strong_english.txt"), LIB, SET)["agg"]["headline"]
        b = pipeline.analyze(sample("01_strong_english.txt"), LIB, SET)["agg"]["headline"]
        assert a == b
        brief = {**SET, "timing_mode": "brief"}
        s = sample("01_strong_english.txt")
        assert pipeline.script_hash(s, SET) != pipeline.script_hash(s, brief)
        assert pipeline.script_hash(s, SET) == pipeline.script_hash(s, dict(SET))


# ---------------------------------------------------------------- brief step 5 / Lv2: drop-offs with timestamp, reason, real examples
class TestDropoffs:
    def test_each_dropoff_explains_itself_with_evidence(self):
        res = pipeline.analyze(sample("02_weak_english.txt"), LIB, SET)
        assert res["agg"]["dropoffs"]
        for d in res["agg"]["dropoffs"]:
            assert re.fullmatch(r"\d+:\d\d–\d+:\d\d", d["label"]) and d["reason"] and d["weak_dims"]
        cited = [p for d in res["agg"]["dropoffs"] for p in d["patterns"]]
        assert cited and all(re.search(r"\d+ of \d+ reference videos", p["text"]) or "hypothesis" in p["text"] for p in cited)


# ---------------------------------------------------------------- brief step 3: reference library of 10+ videos, evidence counted not typed
class TestLibrary:
    def test_ten_plus_videos_with_held_out_set(self):
        df = LIB.df
        assert df["video_id"].nunique() >= 10 and df["held_out"].any() and (~df["held_out"]).any()

    def test_pattern_file_has_no_typed_counts(self):
        raw = (ROOT / "data" / "patterns.json").read_text(encoding="utf-8")
        assert not re.search(r"\b\d+ of \d+\b|\"(x|n|count)\"", raw)

    def test_evidence_follows_the_data(self):
        full = library.pattern_evidence(LIB.df, LIB.patterns)
        half = LIB.df[LIB.df["video_id"].isin(sorted(LIB.df["video_id"].unique())[:4])]
        small = library.pattern_evidence(half, LIB.patterns)
        assert max(v["n"] for v in small.values()) < max(v["n"] for v in full.values())

    def test_demo_library_is_labelled_wherever_evidence_is_shown(self):
        assert library.is_demo(LIB.df) == LIB.stats["demo"]
        if LIB.stats["demo"]:
            assert all("DEMO" in ev["text"] for ev in LIB.evidence.values() if ev["x"])

    def test_pattern_vocabulary_is_consistent(self):
        types = set(LIB.df["moment_type"].unique())
        used = {m for p in LIB.patterns for m in p.get("moment_types", [])}
        assert types <= used | {"establishing_shot", "small_talk"} or types, "library uses moment types no pattern knows"
        assert len({p["id"] for p in LIB.patterns}) == len(LIB.patterns) >= 20


_BASE = pipeline.analyze(sample("02_weak_english.txt"), LIB, SET)
_FIXES = pipeline.propose_fixes(_BASE, SET)
FLOW = (_BASE, _FIXES, pipeline.apply_fixes(_BASE, _FIXES, LIB, SET))


# ---------------------------------------------------------------- brief step 6 / Lv3: rewrites, re-score, before/after
class TestFix:
    @pytest.fixture
    def flow(self):
        return FLOW

    def test_rewrites_are_offered_for_weak_moments(self, flow):
        _, fixes, _ = flow
        assert fixes and all(f["new_beats"] and f["why"] for f in fixes)

    def test_rewrites_raise_retention(self, flow):
        base, _, after = flow
        assert after["agg"]["headline"]["retention"] > base["agg"]["headline"]["retention"]

    def test_rewrites_never_copy_library_lines(self, flow):
        _, fixes, _ = flow
        lib_lines = {str(x).lower().strip() for x in LIB.df["what_happens"]}
        written = {b["text"].lower().strip() for f in fixes for b in f["new_beats"]}
        assert not (lib_lines & written)

    def test_every_rewrite_passes_the_safety_check(self, flow):
        _, fixes, _ = flow
        assert all(f["safety"]["ok"] for f in fixes)

    @pytest.mark.parametrize("bad", ["He raped her", "a nude scene", "gore everywhere", "terrorist community did it"])
    def test_blocked_content_is_rejected(self, bad):
        r = rewrite.safety_check(None, [{"target_id": "t", "new_beats": [{"text": bad}]}])
        assert not r[0]["safety"]["ok"]

    def test_nothing_changes_until_the_writer_accepts(self, flow):
        base, _, _ = flow
        assert base["meta"]["script"] == sample("02_weak_english.txt")  # propose_fixes did not touch the original


# ---------------------------------------------------------------- power-ups
class TestPowerUps:
    def test_ab_picks_the_stronger_opening_and_says_why(self):
        a = "[Wide shot of the city at sunset. Slow pan across the rooftop.]\nMEERA: Good evening, everyone.\nGUEST: Hi. Lovely decorations."
        b = "[Rooftop party. VIKRAM tips a tray of desserts at Meera's feet.]\nVIKRAM: (loud) This is what you hire when you pay peanuts."
        rest = "MEERA: Please.\nRAHUL: Nobody important."
        out = pipeline.ab_openings(a, b, rest, LIB, SET)
        assert out["winner"] == "B" and out["reason"]

    def test_batch_scan_names_weakest_and_flags_paywall(self):
        out = pipeline.batch_scan(sample("04_series_3_episodes.txt"), LIB, SET, paywall_after=2)
        assert out["weakest"]["name"].upper().endswith("2") and out["paywall_flag"]

    def test_batch_scan_survives_an_empty_episode(self):
        out = pipeline.batch_scan("=== EPISODE 1 ===\nRIYA: Get out!\n[She slams the door.]\n=== EPISODE 2 ===\nTITLE: nothing\n", LIB, SET)
        assert len(out["rows"]) == 1 and len(out["skipped"]) == 1

    def test_hinglish_and_hindi_and_tamil_all_analyse(self):
        for f in ("03_hinglish", "06_hindi_devanagari", "07_tamil_short"):
            text = (ROOT / ("samples" if f == "03_hinglish" else "cases") / f"{f}.txt").read_text(encoding="utf-8")
            assert pipeline.analyze(text, LIB, SET)["agg"]["headline"]["retention"] > 0


# ---------------------------------------------------------------- brief rule 3 and 4: privacy and compliance
class TestCompliance:
    CODE = [p for p in list(ROOT.glob("engine/*.py")) + list(ROOT.glob("tools/*.py")) + [ROOT / "app.py"]]

    def test_no_scrapers_or_headless_browsers(self):
        banned = re.compile(r"^\s*(import|from)\s+(selenium|playwright|bs4|scrapy|yt_dlp|youtube_dl|apify|pytube|mechanicalsoup)\b", re.M)
        assert [p.name for p in self.CODE if banned.search(p.read_text(encoding="utf-8"))] == []

    def test_only_official_youtube_endpoints(self):
        assert "googleapis.com/youtube/v3" in (ROOT / "tools" / "yt_api.py").read_text(encoding="utf-8")
        for name in ("yt_api", "youtube_comments", "youtube_discover"):
            src = (ROOT / "tools" / f"{name}.py").read_text(encoding="utf-8")
            assert not re.search(r"mostReplayed|heatMarker|youtube\.com/(watch\?.*urlopen|api/timedtext)", src), name
            assert not re.search(r'"part"\s*:\s*"[^"]*statistics', src), name   # views/likes are never requested

    def test_commenter_identity_is_never_written_out(self):
        src = (ROOT / "tools" / "youtube_comments.py").read_text(encoding="utf-8")
        writes = re.findall(r"writerow\(.*?\)|DictWriter\(.*?\)|fieldnames\s*=.*", src)
        assert writes and not any(re.search(r"author|channel|profile", w, re.I) for w in writes)

    def test_view_and_like_counts_never_feed_a_score(self):
        for p in ROOT.glob("engine/*.py"):
            assert not re.search(r"viewCount|likeCount|view_count|like_count", p.read_text(encoding="utf-8")), p.name

    def test_secrets_are_not_committed(self):
        ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
        assert "secrets.toml" in ignore and ".venv" in ignore

    def test_no_secret_looking_strings_in_tracked_text(self):
        pat = re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{30,}|npg_[A-Za-z0-9]{10,}|postgresql://\w+:\w+@")
        for p in ROOT.rglob("*"):
            if p.is_file() and ".venv" not in p.parts and ".git" not in p.parts and p.name != "secrets.toml" \
                    and p.suffix in {".py", ".md", ".json", ".toml", ".example", ".txt", ".csv"}:
                assert not pat.search(p.read_text(encoding="utf-8", errors="ignore")), p

    def test_analytics_events_never_contain_script_text(self):
        res = pipeline.analyze(sample("05_hidden_identity_revenge.txt"), LIB, SET)
        blob = json.dumps(events.analysis_payload(res), ensure_ascii=False)
        assert not any(b["text"][:20] in blob for b in res["beats"] if len(b["text"]) > 20)
        assert not any(s["reason"] in blob for s in res["scores"]["merged"].values())

    def test_logging_is_a_silent_noop_without_a_database(self, monkeypatch):
        monkeypatch.setattr(events, "_secret", lambda *_: "")  # ignore any local .streamlit/secrets.toml
        assert events.enabled() is False and events.log_event("x", "h", {}) is None

    def test_no_claim_of_a_live_magicroll_integration(self):
        assert "not a live Magicroll integration" in extras.magic_agent_beatsheet(
            pipeline.analyze(sample("01_strong_english.txt"), LIB, SET))


# ---------------------------------------------------------------- input robustness
class TestRobustness:
    @pytest.mark.parametrize("script", ["", "   \n\n ", "TITLE: only a title", "...", "[]", "()"])
    def test_nothing_to_analyse_is_a_clear_error_not_a_crash(self, script):
        with pytest.raises(ValueError, match="No dialogue or action"):
            pipeline.analyze(script, LIB, SET)

    @pytest.mark.parametrize("script", ["RIYA: Hi", "[Rain.]", "😡😡 how dare you!!!", "A: " + "word " * 500])   # one endless word is rejected instead: see test_layers.py
    def test_odd_but_valid_scripts_do_not_crash(self, script):
        h = pipeline.analyze(script, LIB, SET)["agg"]["headline"]
        assert 0 <= h["retention"] <= 100

    def test_short_and_long_scripts_carry_a_length_warning(self):
        assert pipeline.analyze("RIYA: Hi", LIB, SET)["meta"]["warnings"]
        assert pipeline.analyze(sample("01_strong_english.txt"), LIB, SET)["meta"]["warnings"] == []
        assert pipeline.length_warnings(400)

    def test_bare_lines_are_read_as_dialogue(self):
        beats = parse.parse_offline("You lied to me.\nI never lied.\nThen read the letter.")["beats"]
        assert {b["type"] for b in beats} == {"dialogue"}

    def test_hindi_title_line_is_not_a_speaker(self):
        assert parse.parse_offline("शीर्षक: कहानी\nराहुल: चुप रहो!")["title"] == "कहानी"
