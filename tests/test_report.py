"""Seam: `py report.py --no-run --results <folder>` scores each case's fact_sheet.json and prints a report.

Without --no-run the command first runs `intake` on every case (live model, needs ANTHROPIC_API_KEY).
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "cases"


def make_results(tmp_path, mutate=None):
    for case in CASES.iterdir():
        sheet = json.loads((case / "answer_key.json").read_text(encoding="utf-8"))
        if mutate:
            mutate(case.name, sheet)
        (tmp_path / case.name).mkdir()
        (tmp_path / case.name / "fact_sheet.json").write_text(json.dumps(sheet), encoding="utf-8")


def report(tmp_path):
    return subprocess.run([sys.executable, str(ROOT / "report.py"), "--no-run", "--results", str(tmp_path)],
                          capture_output=True, text=True, check=True).stdout


def test_report_covers_all_ten_cases_and_carries_the_label(tmp_path):
    make_results(tmp_path)
    out = report(tmp_path)
    assert "synthetic test set, not real bank files" in out
    assert len(re.findall(r"^Case ", out, re.M)) == 10
    assert re.search(r"Overall.*Fields correct: 160/160", out, re.S)
    assert "Missing Critical fields wrongly filled: 0" in out


def test_a_planted_missing_critical_field_that_gets_filled_is_reported(tmp_path):
    def fill(case, sheet):
        if case == "missing_npa_date":
            for f in sheet["facts"]:
                if f["field"] == "npa_date":
                    f.update(value="2023-12-31", document="recall_notice.pdf", page=1, quote="x", status=None)
    make_results(tmp_path, fill)
    out = report(tmp_path)
    assert "Missing Critical fields wrongly filled: 1" in out
    assert "missing_npa_date" in re.search(r"^Case missing_npa_date.*$", out, re.M).group(0)


def test_report_without_no_run_stops_without_api_key(tmp_path):
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    done = subprocess.run([sys.executable, str(ROOT / "report.py"), "--results", str(tmp_path)],
                          capture_output=True, text=True, env=env)
    assert done.returncode != 0 and "ANTHROPIC_API_KEY" in done.stderr


def test_report_names_the_fields_that_came_out_wrong(tmp_path):
    def wrong(case, sheet):
        if case == "meridian":
            next(f for f in sheet["facts"] if f["field"] == "default_date")["value"] = "2024-03-15"
    make_results(tmp_path, wrong)
    assert "default_date" in re.search(r"^Case meridian.*\n(  - .*\n)+", report(tmp_path), re.M).group(0)
