"""Run intake on every case and print a results report.

Usage: py report.py [--model claude|gemini] [--cases cases] [--results results] [--no-run]
--no-run scores the fact_sheet.json files already in the results folder; without it each case is first run
through the Intake Agent (live model: needs ANTHROPIC_API_KEY or GEMINI_API_KEY, costs a small API charge per case).
Results are kept per model: results/claude, results/gemini.
"""
import argparse
import json
import os
import sys
from pathlib import Path

import intake
from score import score

ROOT = Path(__file__).resolve().parent


def pct(n, d):
    return 100 * n // d if d else 100


def main(cases, results, no_run, model="claude"):
    key = {"claude": "ANTHROPIC_API_KEY", "gemini": "GEMINI_API_KEY"}[model]
    if not no_run and not os.environ.get(key):
        sys.exit(f"Set {key} in your environment before running the report.")
    total, filled = {}, 0
    print("Results: synthetic test set, not real bank files")
    print(f"Model: {intake.MODEL_IDS[model]}\n")
    for case in sorted(p for p in Path(cases).iterdir() if p.is_dir()):
        sheet_path = Path(results) / case.name / "fact_sheet.json"
        if not no_run:
            sheet_path.parent.mkdir(parents=True, exist_ok=True)
            intake.run(case, sheet_path, intake.propose_for(model))
        scored, problems, wrong = score(json.loads(sheet_path.read_text(encoding="utf-8")),
                                 json.loads((case / "answer_key.json").read_text(encoding="utf-8")))
        filled += wrong
        for label, (n, d) in scored.items():
            a, b = total.get(label, (0, 0))
            total[label] = (a + n, b + d)
        f, q, c = (scored[k] for k in ("Fields correct", "Quotes verified", "Critical fields handled correctly"))
        print(f"Case {case.name}: fields {f[0]}/{f[1]}, quotes {q[0]}/{q[1]}, critical {c[0]}/{c[1]}, wrongly filled {wrong}")
        for line in problems:
            print(f"  - {line}")
    print("\nOverall")
    for label, (n, d) in total.items():
        print(f"{label}: {n}/{d} ({pct(n, d)}%)")
    print(f"Missing Critical fields wrongly filled: {filled}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=["claude", "gemini"], default="claude")
    ap.add_argument("--cases", default=ROOT / "cases")
    ap.add_argument("--results")
    ap.add_argument("--no-run", action="store_true")
    a = ap.parse_args()
    main(a.cases, a.results or ROOT / "results" / a.model, a.no_run, a.model)
