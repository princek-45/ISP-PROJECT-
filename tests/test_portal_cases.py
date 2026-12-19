"""Case state for the portals: stages, who may do which check, and what the customer is allowed to see."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "case desk"))
import accounts  # noqa: E402
import cases  # noqa: E402

FACTS = [("default_date", "2024-06-30"), ("claim_amount", "428000000"), ("loan_account_number", "LA-77-40291"),
         ("nesl_record_date", "2025-01-12"), ("npa_date", "2025-03-31")]
STAFF = {"officer": {"name": "R Kapoor", "role": "officer"}, "legal": {"name": "A Desai", "role": "legal"},
         "signatory": {"name": "S Rao", "role": "signatory"}}


@pytest.fixture(autouse=True)
def desk(tmp_path, monkeypatch):
    monkeypatch.setattr(accounts, "DB", tmp_path / "accounts.db")
    monkeypatch.setattr(accounts, "UPLOADS", tmp_path / "uploads")
    monkeypatch.setattr(accounts, "OUTPUTS", tmp_path / "outputs")
    monkeypatch.setattr(accounts, "ITERATIONS", 1000)
    accounts.signup("meridian", "Meridian Textiles", "m@example.com", "longenough1")
    return tmp_path


def upload_all(u="meridian"):
    for name in ["loan agreement.pdf", "sanction letter.pdf", "account statement.pdf", "recall notice.pdf", "nesl record (form d).pdf"]:
        accounts.save_upload(u, name, b"%PDF-1")
    cases.touch(u, "Meridian Textiles")


def fake_run(overall="READY", missing=None, u="meridian"):
    """Write what run_case.py would write, then record the run."""
    out = accounts.OUTPUTS / u
    out.mkdir(parents=True, exist_ok=True)
    facts = [{"field": f, "value": None if f == missing else v, "document": "recall notice.pdf", "page": 1,
              "quote": f"{f} {v}", "confidence": "high"} for f, v in FACTS]
    denied = missing is not None
    agents = [{"agent": "Intake", "result": "BLOCKER" if denied else "READY", "reason": "Intake. Illustrative extra."},
              {"agent": "Consistency", "result": "NOT RUN" if denied else overall, "reason": "Figures. Illustrative extra."}]
    (out / "fact_sheet.json").write_text(json.dumps({"facts": facts}))
    (out / "agent_results.json").write_text(json.dumps({"overall": "BLOCKER" if denied else overall, "agents": agents,
                                                        "path": cases.DENIED if denied else overall}))
    cases.new_run(u, "Meridian Textiles")


def confirm_all(staff=STAFF["officer"]):
    for f, _ in FACTS:
        cases.check1(staff, "meridian", f, "confirm")


def test_all_five_documents_are_needed_before_a_run():
    accounts.save_upload("meridian", "loan agreement.pdf", b"%PDF-1")
    assert [d["file"] is not None for d in cases.docs("meridian")] == [True, False, False, False, False]
    upload_all()
    assert all(d["file"] for d in cases.docs("meridian"))


def test_a_clean_case_walks_through_all_three_checks():
    upload_all()
    fake_run()
    assert cases.detail("meridian")["stage"] == "check1"
    confirm_all()
    assert cases.detail("meridian")["stage"] == "check2"
    cases.check2(STAFF["legal"], "meridian", "approve")
    cases.check3(STAFF["signatory"], "meridian")
    d = cases.detail("meridian")
    assert d["stage"] == "done" and d["c1"]["by"] == "R Kapoor" and d["handoff"]["by"] == "S Rao"
    assert "confirmed default_date" in " ".join(a["text"] for a in d["activity"])


def test_only_the_right_role_can_do_each_check():
    upload_all()
    fake_run()
    with pytest.raises(accounts.Refused, match="role"):
        cases.check1(STAFF["legal"], "meridian", "default_date", "confirm")
    confirm_all()
    with pytest.raises(accounts.Refused, match="role"):
        cases.check2(STAFF["officer"], "meridian", "approve")
    with pytest.raises(accounts.Refused, match="not at that step"):
        cases.check3(STAFF["signatory"], "meridian")


def test_a_missing_critical_fact_denies_the_case_and_it_cannot_be_confirmed():
    upload_all()
    fake_run(missing="default_date")
    assert cases.detail("meridian")["stage"] == "denied"
    with pytest.raises(accounts.Refused, match="not at that step"):
        cases.check1(STAFF["officer"], "meridian", "claim_amount", "confirm")
    assert cases.customer_view({"username": "meridian"})["banner"]["tone"] == "red"


def test_leaving_a_fact_unknown_denies_the_case():
    upload_all()
    fake_run()
    cases.check1(STAFF["officer"], "meridian", "default_date", "unknown")
    assert cases.detail("meridian")["stage"] == "denied"


def test_a_blocker_needs_a_written_override_before_hand_off():
    upload_all()
    fake_run("BLOCKER")
    confirm_all()
    with pytest.raises(accounts.Refused, match="BLOCKER"):
        cases.check2(STAFF["legal"], "meridian", "approve")
    with pytest.raises(accounts.Refused, match="reason"):
        cases.check2(STAFF["legal"], "meridian", "override", "  ")
    cases.check2(STAFF["legal"], "meridian", "override", "Amount confirmed with the borrower by phone")
    assert cases.detail("meridian")["c2"]["mode"] == "overridden"
    cases.check3(STAFF["signatory"], "meridian")


def test_edit_checks_the_format():
    upload_all()
    fake_run()
    with pytest.raises(accounts.Refused):
        cases.check1(STAFF["officer"], "meridian", "default_date", "edit", "30 June")
    cases.check1(STAFF["officer"], "meridian", "default_date", "edit", "2024-06-29")
    assert next(f for f in cases.detail("meridian")["facts"] if f["field"] == "default_date")["shown"] == "29 Jun 2024"


def test_amounts_are_shown_in_indian_grouping():
    assert cases._shown("claim_amount", "428000000") == "Rs 42,80,00,000"


def test_a_new_run_sends_the_case_back_to_check_1():
    upload_all()
    fake_run()
    confirm_all()
    fake_run()
    assert cases.detail("meridian")["stage"] == "check1"


def test_the_listing_counts_and_the_customer_view_hides_staff_detail():
    upload_all()
    fake_run("WARNING")
    listing = cases.listing()
    assert listing["total"] == 1 and listing["wait1"] == 1 and listing["cases"][0]["case_no"].startswith("MT-")
    view = cases.customer_view({"username": "meridian"})
    assert "Illustrative" not in json.dumps(view) and "quote" not in json.dumps(view)
