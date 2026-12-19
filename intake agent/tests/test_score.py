"""Seam: the scoring command, `py score.py <fact_sheet.json> <answer_key.json>`.

Tests check only what the command prints, never its internals.
"""
import copy
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEY = ROOT / "cases" / "meridian" / "answer_key.json"


def run_score(sheet: dict, tmp_path: Path, key_path: Path = KEY) -> str:
    sheet_path = tmp_path / "fact_sheet.json"
    sheet_path.write_text(json.dumps(sheet), encoding="utf-8")
    out = subprocess.run(
        [sys.executable, str(ROOT / "score.py"), str(sheet_path), str(key_path)],
        capture_output=True, text=True, check=True,
    )
    return out.stdout


def pct(output: str, label: str) -> int:
    return int(re.search(rf"{label}:\s+\d+/\d+\s+\((\d+)%\)", output).group(1))


def load_key() -> dict:
    return json.loads(KEY.read_text(encoding="utf-8"))


def test_key_scores_100_percent_against_itself(tmp_path):
    out = run_score(load_key(), tmp_path)
    assert pct(out, "Fields correct") == 100
    assert pct(out, "Quotes verified") == 100
    assert pct(out, "Critical fields handled correctly") == 100
    assert "synthetic test set, not real bank files" in out


def test_changed_value_scores_lower(tmp_path):
    sheet = copy.deepcopy(load_key())
    next(f for f in sheet["facts"] if f["field"] == "claim_amount")["value"] = "1"
    assert pct(run_score(sheet, tmp_path), "Fields correct") < 100


def test_missing_field_and_extra_conflicting_fact_score_lower(tmp_path):
    missing = copy.deepcopy(load_key())
    missing["facts"] = [f for f in missing["facts"] if f["field"] != "claim_amount"]
    assert pct(run_score(missing, tmp_path), "Fields correct") < 100

    extra = copy.deepcopy(load_key())
    extra["facts"].append({**next(f for f in extra["facts"] if f["field"] == "claim_amount"), "value": "1"})
    assert pct(run_score(extra, tmp_path), "Fields correct") < 100


def test_wrong_quote_scores_lower_on_quotes_only(tmp_path):
    sheet = copy.deepcopy(load_key())
    next(f for f in sheet["facts"] if f["field"] == "npa_date")["quote"] = "made up"
    out = run_score(sheet, tmp_path)
    assert pct(out, "Quotes verified") < 100
    assert pct(out, "Fields correct") == 100


def test_critical_field_filled_when_key_says_unknown_scores_lower(tmp_path):
    key = load_key()
    for f in key["facts"]:
        if f["field"] == "npa_date":
            f.update(value=None, document=None, page=None, quote=None, status="UNKNOWN")
    key_path = tmp_path / "key.json"
    key_path.write_text(json.dumps(key), encoding="utf-8")

    right = copy.deepcopy(key)
    assert pct(run_score(right, tmp_path, key_path), "Critical fields handled correctly") == 100

    wrong = copy.deepcopy(key)
    next(f for f in wrong["facts"] if f["field"] == "npa_date").update(
        value="2023-12-31", status=None
    )
    out = run_score(wrong, tmp_path, key_path)
    assert pct(out, "Critical fields handled correctly") < 100
    assert pct(out, "Fields correct") < 100
