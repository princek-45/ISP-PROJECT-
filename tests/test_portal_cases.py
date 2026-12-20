"""Case state for the portals: stages, who may do which check, and what the customer is allowed to see."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "case desk"))
import accounts  # noqa: E402
import cases  # noqa: E402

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


def send(u="meridian"):
    """What the customer's Send button does: Intake counts the files, and the case waits at Check 1."""
    out = accounts.OUTPUTS / u
    out.mkdir(parents=True, exist_ok=True)
    (out / "intake_check.json").write_text(json.dumps({"docs": [], "missing_required": [], "files": ["loan agreement.pdf", "recall notice.pdf"]}))
    cases.new_run(u, "Meridian Textiles")


@pytest.fixture
def agents(monkeypatch):
    """The officer's approval runs the agents; here a stand-in writes what run_case.py would write."""
    import run_case
    state = {"overall": "READY"}
    monkeypatch.setattr(cases, "print_pdf", lambda html, path: path.write_text(html, encoding="utf-8") or True)  # no browser here; keep the HTML

    def fake_main(number, name=None, user_label=None):
        out = accounts.OUTPUTS / name
        rows = [{"agent": "Intake", "result": "READY", "reason": "Intake. Illustrative extra."},
                {"agent": "Consistency", "result": state["overall"], "reason": "Figures. Illustrative extra."}]
        (out / "agent_results.json").write_text(json.dumps({"overall": state["overall"], "agents": rows, "path": state["overall"]}))
    monkeypatch.setattr(run_case, "main", fake_main)
    return state


def approve(staff=STAFF["officer"]):
    cases.check1(staff, "meridian", "approve")


def test_all_five_documents_are_needed_before_a_run():
    accounts.save_upload("meridian", "loan agreement.pdf", b"%PDF-1")
    assert [d["file"] is not None for d in cases.docs("meridian")] == [True, False, False, False, False]
    upload_all()
    assert all(d["file"] for d in cases.docs("meridian"))


def test_a_clean_case_walks_through_all_three_checks(agents):
    upload_all()
    send()
    d = cases.detail("meridian")
    assert d["stage"] == "check1" and d["agents"] == []  # the agents have not read anything yet
    approve()
    assert cases.detail("meridian")["stage"] == "check2"
    view = cases.customer_view({"username": "meridian"})
    assert view["report"] == {"state": "waiting"} and view["outputs"] == []  # the customer hears nothing until the legal officer decides
    cases.check2(STAFF["legal"], "meridian", "approve")
    view = cases.customer_view({"username": "meridian"})
    assert view["report"]["state"] == "ready" and view["report"]["files"] == ["loan agreement.pdf", "recall notice.pdf"]
    assert view["outputs"] == ["meridian report.pdf"] and view["banner"]["title"] == "Ready to file"
    page = (accounts.OUTPUTS / "meridian" / "meridian report.pdf").read_text(encoding="utf-8")
    assert "Ready to file" in page and "loan agreement.pdf" in page
    assert "Check 2: approved by A Desai" in (accounts.OUTPUTS / "meridian" / "meridian staff report.pdf").read_text(encoding="utf-8")
    cases.check3(STAFF["signatory"], "meridian")
    d = cases.detail("meridian")
    assert d["stage"] == "done" and d["c1"]["by"] == "R Kapoor" and d["handoff"]["by"] == "S Rao"
    assert "approved Check 1" in " ".join(a["text"] for a in d["activity"])


def test_the_agents_do_not_run_before_check_1_is_approved(agents, monkeypatch):
    import run_case
    called = []
    monkeypatch.setattr(run_case, "main", lambda *a, **k: called.append(1))
    upload_all()
    send()
    assert not called and not (accounts.OUTPUTS / "meridian" / "agent_results.json").exists()
    with pytest.raises(accounts.Refused, match="not at that step"):
        cases.check2(STAFF["legal"], "meridian", "approve")


def test_only_the_right_role_can_do_each_check(agents):
    upload_all()
    send()
    with pytest.raises(accounts.Refused, match="role"):
        cases.check1(STAFF["legal"], "meridian", "approve")
    approve()
    with pytest.raises(accounts.Refused, match="role"):
        cases.check2(STAFF["officer"], "meridian", "approve")
    with pytest.raises(accounts.Refused, match="not at that step"):
        cases.check3(STAFF["signatory"], "meridian")


def test_rejecting_a_document_needs_a_reason_and_sends_the_case_back_to_the_customer(agents):
    upload_all()
    send()
    with pytest.raises(accounts.Refused, match="which document"):
        cases.check1(STAFF["officer"], "meridian", "reject", " ")
    with pytest.raises(accounts.Refused, match="upload again"):
        cases.check1(STAFF["officer"], "meridian", "reject", "The sanction letter is a recipe, not a sanction letter")  # which file?
    cases.check1(STAFF["officer"], "meridian", "reject", "The sanction letter is a recipe, not a sanction letter", ["Sanction letter"])
    assert cases.detail("meridian")["stage"] == "denied"
    with pytest.raises(accounts.Refused, match="not at that step"):
        approve()
    report = cases.customer_view({"username": "meridian"})["report"]
    assert report["state"] == "stopped" and "recipe" in report["reason"] and report["reupload"] == ["Sanction letter"]
    with pytest.raises(accounts.Refused, match="not changed yet: Sanction letter"):
        cases.check_resend("meridian")  # sent again without changing the file
    accounts.save_upload("meridian", "loan agreement.pdf", b"%PDF-1 changed")  # a different file does not count
    with pytest.raises(accounts.Refused, match="not changed yet"):
        cases.check_resend("meridian")
    accounts.save_upload("meridian", "sanction letter.pdf", b"%PDF-1 the real sanction letter")
    cases.check_resend("meridian")  # now allowed
    send()
    assert cases.detail("meridian")["stage"] == "check1"


def test_a_blocker_needs_a_written_override_before_hand_off(agents):
    agents["overall"] = "BLOCKER"
    upload_all()
    send()
    approve()
    with pytest.raises(accounts.Refused, match="BLOCKER"):
        cases.check2(STAFF["legal"], "meridian", "approve")
    with pytest.raises(accounts.Refused, match="reason"):
        cases.check2(STAFF["legal"], "meridian", "override", "  ")
    cases.check2(STAFF["legal"], "meridian", "override", "Amount confirmed with the borrower by phone")
    assert cases.detail("meridian")["c2"]["mode"] == "overridden"
    assert cases.customer_view({"username": "meridian"})["report"]["state"] == "ready"  # the customer sees only the final answer
    staff = (accounts.OUTPUTS / "meridian" / "meridian staff report.pdf").read_text(encoding="utf-8")
    assert "overridden by A Desai" in staff and "Amount confirmed with the borrower by phone" in staff
    cases.check3(STAFF["signatory"], "meridian")


def test_deny_at_check_2_stops_the_case_and_tells_the_customer_why(agents):
    agents["overall"] = "BLOCKER"
    upload_all()
    send()
    approve()
    with pytest.raises(accounts.Refused, match="reason"):
        cases.check2(STAFF["legal"], "meridian", "deny", "")
    with pytest.raises(accounts.Refused, match="upload again"):
        cases.check2(STAFF["legal"], "meridian", "deny", "The borrower disputes the amount; do not file")
    cases.check2(STAFF["legal"], "meridian", "deny", "The borrower disputes the amount; do not file", ["Recall notice"])
    d = cases.detail("meridian")
    assert d["stage"] == "denied" and d["denied"]["check"] == 2
    with pytest.raises(accounts.Refused, match="not at that step"):
        cases.check3(STAFF["signatory"], "meridian")
    v = cases.customer_view({"username": "meridian"})
    assert v["report"]["state"] == "stopped" and "disputes the amount" in v["report"]["reason"] and v["banner"]["tone"] == "red"
    assert cases.listing()["cases"][0]["check1"] == "READY"  # Check 1 passed; it stopped at Check 2
    send()  # the customer fixes it and sends again
    assert cases.detail("meridian")["stage"] == "check1"


def test_a_new_send_starts_again_at_check_1(agents):
    upload_all()
    send()
    approve()
    send()
    assert cases.detail("meridian")["stage"] == "check1"


def test_the_listing_counts_and_the_customer_view_hides_staff_detail(agents):
    agents["overall"] = "WARNING"
    upload_all()
    send()
    approve()
    listing = cases.listing()
    assert listing["total"] == 1 and listing["wait2"] == 1 and listing["cases"][0]["case_no"].startswith("MT-")
    view = cases.customer_view({"username": "meridian"})
    assert "Illustrative" not in json.dumps(view) and "quote" not in json.dumps(view)


def test_staff_can_rerun_the_agents_at_check_2_and_check_3_and_a_check_2_decision_is_cleared(agents):
    upload_all()
    send()
    with pytest.raises(accounts.Refused):  # nothing to re-run before the agents have run
        cases.rerun(STAFF["legal"], "meridian")
    approve()
    agents["overall"] = "BLOCKER"  # the new run reads the files differently
    cases.rerun(STAFF["legal"], "meridian")
    d = cases.detail("meridian")
    assert d["stage"] == "check2" and d["overall"] == "BLOCKER"
    agents["overall"] = "READY"
    cases.rerun(STAFF["legal"], "meridian")
    cases.check2(STAFF["legal"], "meridian", "approve")
    assert (accounts.OUTPUTS / "meridian" / "meridian report.pdf").exists()
    with pytest.raises(accounts.Refused):
        cases.rerun(STAFF["officer"], "meridian")  # only the person at that check
    cases.rerun(STAFF["signatory"], "meridian")  # Check 3
    d = cases.detail("meridian")
    assert d["stage"] == "check2" and d["c2"] is None
    assert not (accounts.OUTPUTS / "meridian" / "meridian report.pdf").exists()  # the old customer report is gone
    assert any("Re-ran the agents at Check 3" in a["text"] and "cleared" in a["text"] for a in d["activity"])
