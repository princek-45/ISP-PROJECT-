"""The ten synthetic Case files and their answer keys (ticket 03)."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import intake  # noqa: E402
from fields import CRITICAL, FIELDS  # noqa: E402

CASES = sorted(p for p in (ROOT / "cases").iterdir() if p.is_dir())


def key_of(case):
    return json.loads((case / "answer_key.json").read_text(encoding="utf-8"))["facts"]


def test_there_are_ten_cases_including_meridian():
    assert len(CASES) == 10 and "meridian" in {c.name for c in CASES}


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.name)
def test_case_has_five_pdfs_and_a_complete_key(case):
    assert len(list(case.glob("*.pdf"))) == 5
    key = key_of(case)
    assert {f["field"] for f in key} == set(FIELDS)
    for f in key:
        if f["field"] in CRITICAL and f["value"] is None:
            assert f["status"] == "UNKNOWN"


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.name)
def test_every_key_quote_is_in_the_real_pdf_text(case):
    pages = intake.read_case(case)
    for f in key_of(case):
        if f["value"] is not None:
            assert intake._words(f["quote"]) in intake._words(pages[f["document"]][f["page"] - 1]), f["field"]


def test_planted_defects():
    by = {c.name: key_of(c) for c in CASES}

    def vals(case, field):
        return {f["value"] for f in by[case] if f["field"] == field}

    for case, field in [("missing_nesl_record_date", "nesl_record_date"), ("missing_default_date", "default_date"),
                        ("missing_npa_date", "npa_date"), ("missing_loan_account_number", "loan_account_number"),
                        ("missing_claim_amount", "claim_amount")]:
        assert vals(case, field) == {None}
    for case, field in [("conflicting_claim_amount", "claim_amount"), ("conflicting_sanctioned_amount", "sanctioned_amount"),
                        ("conflicting_npa_date", "npa_date"), ("conflicting_disbursal_date", "disbursal_date")]:
        assert len(vals(case, field)) == 2
    m = {f["field"]: f["value"] for f in by["meridian"]}
    assert m["default_date"] != m["recall_notice_date"]
