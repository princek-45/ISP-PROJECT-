"""Seam: `intake <case_folder>` -> fact_sheet.json.

The model call is replaced by a recorded list of proposed Facts, so these tests check what the code
does with a proposal (read the real PDFs, verify quotes, flag, UNKNOWN). A live run needs the user's
ANTHROPIC_API_KEY and is the last test here.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import intake  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CASE = ROOT / "cases" / "meridian"
KEY = json.loads((CASE / "answer_key.json").read_text(encoding="utf-8"))


def proposal(*, drop=(), change=None):
    """What a faithful model would return for Meridian, minus `drop`, with per-field overrides."""
    out = []
    for f in KEY["facts"]:
        if f["value"] is None or f["field"] in drop:
            continue
        item = {k: f[k] for k in ("field", "value", "document", "page", "quote")}
        item.update((change or {}).get(f["field"], {}))
        out.append(item)
    return out


def sheet_for(items, tmp_path):
    out = tmp_path / "fact_sheet.json"
    intake.run(CASE, out, propose=lambda pages: items)
    return json.loads(out.read_text(encoding="utf-8"))["facts"]


def facts(sheet, field):
    return [f for f in sheet if f["field"] == field]


def test_faithful_proposal_scores_100_percent(tmp_path):
    sheet_for(proposal(), tmp_path)
    out = subprocess.run(
        [sys.executable, str(ROOT / "score.py"), str(tmp_path / "fact_sheet.json"), str(CASE / "answer_key.json")],
        capture_output=True, text=True, check=True,
    ).stdout
    assert "Fields correct: 16/16" in out and "Quotes verified: 14/14" in out


def test_every_fact_has_source_and_sheet_covers_all_sixteen_fields(tmp_path):
    sheet = sheet_for(proposal(), tmp_path)
    assert {f["field"] for f in sheet} == {f["field"] for f in KEY["facts"]}
    for f in sheet:
        if f["value"] is not None:
            assert f["document"] and f["page"] and f["quote"] and f["confidence"] == "high"


def test_quote_not_on_its_page_is_kept_as_low_confidence(tmp_path):
    sheet = sheet_for(proposal(change={"disbursal_date": {"quote": "The loan was disbursed on 21 June 2019."}}), tmp_path)
    (fact,) = facts(sheet, "disbursal_date")
    assert fact["value"] == "2019-06-20" and fact["confidence"] == "low"


def test_quote_on_wrong_page_is_low_confidence(tmp_path):
    sheet = sheet_for(proposal(change={"security_or_guarantor": {"page": 1}}), tmp_path)
    assert facts(sheet, "security_or_guarantor")[0]["confidence"] == "low"


def test_date_that_does_not_parse_is_low_confidence(tmp_path):
    sheet = sheet_for(proposal(change={"recall_notice_date": {"value": "09 March 2024"}}), tmp_path)
    assert facts(sheet, "recall_notice_date")[0]["confidence"] == "low"


def test_value_that_the_quote_does_not_support_is_low_confidence(tmp_path):
    sheet = sheet_for(proposal(change={"default_date": {"value": "2024-03-15"}, "claim_amount": {"value": "418500001"},
                                      "borrower_name": {"value": "Meridian Textiles Ltd"}}), tmp_path)
    for field in ("default_date", "claim_amount", "borrower_name"):
        assert facts(sheet, field)[0]["confidence"] == "low"


def test_loose_values_and_page_zero_are_low_confidence(tmp_path):
    sheet = sheet_for(proposal(change={"disbursal_date": {"value": "20190620"}, "interest_rate": {"value": "nan"},
                                      "recall_notice_date": {"page": 0}}), tmp_path)
    for field in ("disbursal_date", "interest_rate", "recall_notice_date"):
        assert facts(sheet, field)[0]["confidence"] == "low"


def test_critical_field_with_failed_quote_is_unknown(tmp_path):
    sheet = sheet_for(proposal(change={"default_date": {"quote": "Date of default: 15 March 2024"}}), tmp_path)
    assert all(f["status"] == "UNKNOWN" and f["confidence"] == "low" for f in facts(sheet, "default_date"))


def test_missing_critical_field_is_unknown_with_empty_value(tmp_path):
    sheet = sheet_for(proposal(drop={"nesl_record_date"}), tmp_path)
    (fact,) = facts(sheet, "nesl_record_date")
    assert fact["value"] is None and fact["status"] == "UNKNOWN"


def test_missing_other_field_is_empty_not_unknown(tmp_path):
    sheet = sheet_for(proposal(drop={"interest_rate"}), tmp_path)
    (fact,) = facts(sheet, "interest_rate")
    assert fact["value"] is None and "status" not in fact


def test_conflicting_values_are_all_kept(tmp_path):
    case = ROOT / "cases" / "conflicting_claim_amount"
    key = json.loads((case / "answer_key.json").read_text(encoding="utf-8"))["facts"]
    items = [{k: f[k] for k in ("field", "value", "document", "page", "quote")} for f in key if f["value"]]
    out = tmp_path / "fact_sheet.json"
    intake.run(case, out, propose=lambda pages: items)
    sheet = json.loads(out.read_text(encoding="utf-8"))["facts"]
    assert sorted((f["value"], f["confidence"]) for f in facts(sheet, "claim_amount")) == [
        ("412000000", "high"), ("418500000", "high")]


def test_model_cannot_invent_a_field(tmp_path):
    bogus = {"field": "case_citation", "value": "X v Y", "document": "recall_notice.pdf", "page": 1,
             "quote": "Date: 09 March 2024"}
    assert not facts(sheet_for(proposal() + [bogus], tmp_path), "case_citation")


def test_command_without_api_key_stops_and_writes_nothing(tmp_path):
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    done = subprocess.run([sys.executable, str(ROOT / "intake.py"), str(CASE), "--out", str(tmp_path / "s.json")],
                          capture_output=True, text=True, env=env)
    assert done.returncode != 0 and "ANTHROPIC_API_KEY" in done.stderr
    assert not (tmp_path / "s.json").exists()


@pytest.mark.skipif(not os.environ.get("ANTHROPIC_API_KEY"), reason="live run: needs ANTHROPIC_API_KEY, costs a small API charge")
def test_live_model_on_meridian(tmp_path):
    out = tmp_path / "fact_sheet.json"
    subprocess.run([sys.executable, str(ROOT / "intake.py"), str(CASE), "--out", str(out)], check=True)
    score = subprocess.run([sys.executable, str(ROOT / "score.py"), str(out), str(CASE / "answer_key.json")],
                           capture_output=True, text=True, check=True).stdout
    print(score)
    assert "Critical fields handled correctly: 5/5" in score


def test_a_critical_date_whose_quote_is_about_something_else_is_not_trusted():
    """Gemini once filled nesl_record_date with the Form C date: a real date, quoted from the wrong sentence."""
    pages = {"form d.pdf": ["Form C submitted by Western Plains Bank on 02 February 2024\nRecord date on NeSL: 18 March 2024"]}
    wrong = {"field": "nesl_record_date", "value": "2024-02-02", "document": "form d.pdf", "page": 1,
             "quote": "Form C submitted by Western Plains Bank on 02 February 2024"}
    right = dict(wrong, value="2024-03-18", quote="Record date on NeSL: 18 March 2024")
    sheet = intake.build_sheet([wrong], pages)
    row = next(f for f in sheet["facts"] if f["field"] == "nesl_record_date")
    assert row["confidence"] == "low" and row["status"] == "UNKNOWN"
    sheet = intake.build_sheet([wrong, right], pages)
    assert any(f["field"] == "nesl_record_date" and f["value"] == "2024-03-18" and f["confidence"] == "high" for f in sheet["facts"])
