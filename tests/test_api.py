"""Vercel API (api/index.py): the same flows as the web page, called directly."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("api_index", ROOT / "api" / "index.py")
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)
S = ROOT / "samples"


def test_analyze_returns_json_with_every_dashboard_field():
    out = api.handle({"script": (S / "01_strong_english.txt").read_text(), "action": "analyze"})["result"]
    json.dumps(out)
    for k in ("headline", "A", "R", "beats", "dropoffs", "dims", "summary", "report", "markdown"):
        assert k in out
    assert out["report"]["disclaimer"].startswith("Attention scores are AI estimates")
    assert all(b["reason"] is not None for b in out["beats"])


def test_fix_improves_a_weak_script_and_rewrites_are_safe():
    out = api.handle({"script": (S / "02_weak_english.txt").read_text(), "action": "fix"})
    assert out["fixes"] and all(f["safe"] for f in out["fixes"])
    assert out["after"]["headline"]["retention"] > out["result"]["headline"]["retention"]


def test_ab_and_series_actions():
    ab = api.handle({"action": "ab", "opening_a": "VIKRAM: Good evening.", "opening_b": "[Glass shatters.] MEERA: You dare touch my ring?",
                     "rest": "VIKRAM: Explain.\nMEERA: Ask your father."})["ab"]
    assert ab["winner"] in ("A", "B") and ab["B"]["hook"] > ab["A"]["hook"]
    ser = api.handle({"action": "series", "script": (S / "04_series_3_episodes.txt").read_text(), "paywall_after": 2})["series"]
    assert len(ser["rows"]) == 3 and ser["weakest"] in (1, 2, 3)


def test_bad_input_is_rejected_with_a_plain_message():
    for body, msg in (({"script": ""}, "Paste a script"), ({"script": "x" * (api.MAX_CHARS + 1)}, "too long"),
                      ({"action": "ab", "opening_a": "", "opening_b": "x"}, "both openings")):
        with pytest.raises(ValueError, match=msg):
            api.handle(body)
    with pytest.raises(ValueError, match="up to 5"):
        api.handle({"action": "series", "script": "\n".join(f"EPISODE {i}\nA: hi there friend\nB: hello" for i in range(1, 8))})
