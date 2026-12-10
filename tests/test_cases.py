"""Every script in cases/ is a test. Add a .txt (and optionally a .json) and it is picked up here, in the CLI and in the app."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from engine import cases, pipeline  # noqa: E402

LIB = pipeline.Library()
CASES = cases.load_cases()
RUNS = {c["name"]: cases.run_case(c, LIB) for c in CASES}


@pytest.mark.parametrize("name", [c["name"] for c in CASES])
def test_case(name):
    failed = [f"{c['check']} ({c['detail']})" for c in RUNS[name]["checks"] if not c["ok"]]
    assert not failed, failed


@pytest.mark.parametrize("cmp", cases.load_comparisons(), ids=lambda c: f"{c['higher']}>{c['lower']}:{c['metric']}")
def test_comparison(cmp):
    (res,) = cases.run_comparisons(RUNS, [cmp])
    assert res["ok"], res["detail"]


def test_harness_can_fail():
    """A harness that cannot fail proves nothing: an impossible expectation must be reported as FAIL."""
    bad = {"name": "x", "script": CASES[0]["script"], "expect": {"ranges": {"retention": [0, 1]}, "language": "Klingon"}}
    r = cases.run_case(bad, LIB)
    assert r["status"] == "FAIL" and sum(not c["ok"] for c in r["checks"]) == 2
    ok_script_marked_error = {"name": "y", "script": CASES[0]["script"], "expect": {"error": "anything"}}
    assert cases.run_case(ok_script_marked_error, LIB)["status"] == "FAIL"


def test_every_case_has_a_stated_purpose():
    missing = [c["name"] for c in CASES if not c["expect"].get("why")]
    assert not missing, f"add a 'why' to: {missing}"


def test_case_files_are_valid_json():
    for p in cases.CASES_DIR.glob("*.json"):
        json.loads(p.read_text(encoding="utf-8"))
