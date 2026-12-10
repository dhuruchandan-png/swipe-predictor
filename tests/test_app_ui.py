"""Headless UI smoke tests (streamlit.testing.AppTest): the real app.py runs, buttons are clicked, no exception may surface."""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
for k in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "DATABASE_URL"):
    os.environ.pop(k, None)

from streamlit.testing.v1 import AppTest  # noqa: E402


def fresh() -> AppTest:
    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=90).run()


def click(at: AppTest, label_part: str) -> AppTest:
    btn = next(b for b in at.button if label_part in b.label)
    return btn.click().run()


def no_errors(at: AppTest):
    assert not at.exception, [e.value for e in at.exception]


def test_home_loads_with_disclaimer():
    at = fresh()
    no_errors(at)
    assert any("Attention scores are AI estimates, not real audience data for this script." in m.value for m in at.markdown)


@pytest.mark.parametrize("sample", ["Hidden identity", "Strong draft", "Weak draft", "Hinglish"])
def test_each_sample_analyses_and_shows_headline_numbers(sample):
    at = click(fresh(), sample)
    at = click(at, "Predict swipes")
    no_errors(at)
    assert at.session_state["result"] is not None
    assert len(at.metric) >= 1 or any("Retention" in m.value or "RETENTION" in m.value for m in at.markdown)


def test_empty_script_cannot_be_submitted():
    at = fresh()
    assert next(b for b in at.button if "Predict swipes" in b.label).disabled


def test_script_with_no_dialogue_shows_a_message_not_a_traceback():
    at = fresh()
    at.text_area(key="script").set_value("TITLE: just a title").run()
    at = click(at, "Predict swipes")
    no_errors(at)
    assert any("No dialogue or action" in e.value for e in at.error)


def test_fix_lab_generate_apply_undo_cycle():
    at = click(click(fresh(), "Weak draft"), "Predict swipes")
    at = click(at, "Generate fixes")
    no_errors(at)
    assert at.session_state["fixes"]
    before = at.session_state["result"]["agg"]["headline"]["retention"]
    at = click(at, "Apply")
    no_errors(at)
    assert at.session_state["result"]["agg"]["headline"]["retention"] > before
    at = click(at, "Undo")
    no_errors(at)
    assert at.session_state["result"]["agg"]["headline"]["retention"] == before


def test_test_lab_runs_every_case():
    at = click(fresh(), "Run all cases")
    no_errors(at)
    assert any("checks passed" in s.value for s in at.success), [e.value for e in at.error]


def test_advanced_layer_badges_and_deep_dive_render():
    at = click(click(fresh(), "Weak draft"), "Predict swipes")
    no_errors(at)
    res = at.session_state["result"]
    assert res["panel"]["mode"] == "rules" and res["agreement"]["available"] and res["verification"]["checked"] == len(res["beats"])
    texts = " ".join(m.value for m in at.markdown)
    assert "Detected:" in texts and "Verified ✓" in texts and "Model agreement" in texts
    assert "Simulated viewers" in texts or "not real people" in texts


def test_fast_demo_mode_runs_with_fewer_layers():
    at = fresh()
    next(t for t in at.toggle if "Fast demo" in t.label).set_value(True).run()
    at = click(click(at, "Strong draft"), "Predict swipes")
    no_errors(at)
    cfg = at.session_state["result"]["layer_cfg"]
    assert cfg["FAST_DEMO"] and cfg["USE_BEAT_CHECKER"] is False and cfg["JUDGE_RUNS"] == 1


def test_demo_button_runs_the_whole_flow_and_steps_render():
    at = click(fresh(), "Run the demo on a weak sample script")
    no_errors(at)
    d = at.session_state["demo"]
    assert d["fixes"] and d["after"]["agg"]["headline"]["retention"] >= d["before"]["agg"]["headline"]["retention"]
