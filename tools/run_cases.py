"""Run the script test cases in cases/.  Offline by default (rule judge, no API keys, deterministic).

  python tools/run_cases.py                      run every case, print a table, exit 1 on any failure
  python tools/run_cases.py --only 12_cold_open  run cases whose name contains the text
  python tools/run_cases.py --judges auto        use the AI judges too (checks structure only, not number ranges)
  python tools/run_cases.py --verbose            show every individual check
  python tools/run_cases.py --scaffold my.txt    copy a new script into cases/ and write a starter expectations file
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import cases, pipeline  # noqa: E402


def scaffold(path: Path) -> None:
    dest = cases.CASES_DIR / path.name
    shutil.copy(path, dest)
    case = {"name": dest.stem, "script": dest.read_text(encoding="utf-8"), "expect": {}}
    run = cases.run_case(case, pipeline.Library())
    exp = cases.starter_expectations(run["summary"])
    out = dest.with_suffix(".json")
    out.write_text(json.dumps(exp, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {dest.relative_to(ROOT)} and {out.relative_to(ROOT)}.\nThe ranges are +/-10 around what the model gives today. "
          "Edit them to what you EXPECT, not what it did, then run: python tools/run_cases.py")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", default="")
    ap.add_argument("--judges", choices=["rules", "auto"], default="rules")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--scaffold", type=Path)
    a = ap.parse_args()
    if a.scaffold:
        scaffold(a.scaffold)
        return 0
    lib = pipeline.Library()
    settings = cases.rules_settings() if a.judges == "rules" else pipeline.settings_default()
    todo = [c for c in cases.load_cases() if a.only in c["name"]]
    runs = [cases.run_case(c, lib, settings, ranges=a.judges == "rules") for c in todo]
    print(f"{'':4}{'case':30}{'lang':9}{'beats':>5}{'sec':>5}{'ret':>6}{'hook':>6}{'cliff':>6}  {'unlock':7}top drop-off")
    for r in runs:
        s = r["summary"]
        row = (f"{s['language']:9}{s['beats']:>5}{s['seconds']:>5}{s['retention']:>6.0f}{s['hook']:>6.0f}{s['cliffhanger']:>6.0f}  "
               f"{s['unlock_band']:7}{s['top_dropoff']}") if s else "rejected with a message" if r["status"] == "PASS" else ""
        print(f"{'ok' if r['status'] == 'PASS' else 'FAIL':4}{r['name']:30}{row}")
        for c in r["checks"]:
            if a.verbose or not c["ok"]:
                print(f"      {'✓' if c['ok'] else '✗'} {c['check']}  {c['detail']}")
    comps = cases.run_comparisons({r["name"]: r for r in runs}, cases.load_comparisons()) if a.judges == "rules" and not a.only else []
    for c in comps:
        print(f"{'ok' if c['ok'] else 'FAIL':4}{c['check']}  ({c['detail']})")
    failed = sum(r["status"] != "PASS" for r in runs) + sum(not c["ok"] for c in comps)
    print(f"\n{len(runs) + len(comps) - failed}/{len(runs) + len(comps)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
