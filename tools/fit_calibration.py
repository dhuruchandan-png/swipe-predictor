"""Fit data/calibration.json from the REAL backtest (data/backtest_real.json: 3 held-out videos, 20 segments + 20 hand-noted readings each).

Refuses to run on the synthetic demo file. Usage:  python tools/fit_calibration.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine import calibration, extras, library, pipeline  # noqa: E402


def main() -> None:
    src = ROOT / "data" / "backtest_real.json"
    if not src.exists():
        sys.exit("data/backtest_real.json not found. Calibration needs the 3 real held-out videos; nothing was written.")
    data = json.loads(src.read_text(encoding="utf-8"))
    lib = pipeline.Library(library.load_observations(), library.load_patterns())
    settings = pipeline.settings_default()
    bt = extras.backtest_segments(data["videos"], lambda lines: extras.score_segment_lines(lines, lib, settings))
    c = calibration.fit(bt["pred"], bt["obs"], len(bt["per_video"]), source="real held-out")
    ok, msg = calibration.usable(c)
    calibration.PATH.write_text(json.dumps(c, indent=1), encoding="utf-8")
    print(f"Fitted a={c['a']} b={c['b']} rho={c['rho']} on {c['n_videos']} videos. {msg}")


if __name__ == "__main__":
    main()
