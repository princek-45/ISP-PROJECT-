"""The website upload -> run -> agents path, through the real HTTP server, in a temporary folder."""
import http.client
import json
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "case desk"))
sys.path.insert(0, str(ROOT))
import accounts  # noqa: E402
import run_case  # noqa: E402
import server  # noqa: E402

CASE1 = ROOT / "case desk" / "uploads" / "case 1"


@pytest.fixture()
def site(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)  # no live model in tests
    monkeypatch.setattr(accounts, "DB", tmp_path / "accounts.db")
    monkeypatch.setattr(accounts, "UPLOADS", tmp_path / "uploads")
    monkeypatch.setattr(accounts, "OUTPUTS", tmp_path / "outputs")
    monkeypatch.setattr(accounts, "ITERATIONS", 1000)
    monkeypatch.setattr(run_case, "DB", tmp_path / "none.db")  # never touch the real case-desk database
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    monkeypatch.setattr(server, "HOSTS", {f"127.0.0.1:{srv.server_port}"})
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_port, tmp_path
    srv.shutdown()


class Client:
    def __init__(self, port):
        self.port, self.cookie = port, ""

    def call(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port)
        raw = body if isinstance(body, bytes) else json.dumps(body or {}).encode()
        c.request(method, path, raw if method == "POST" else None, {"Cookie": self.cookie, **(headers or {})})
        r = c.getresponse()
        if r.getheader("Set-Cookie"):
            self.cookie = r.getheader("Set-Cookie").split(";")[0]
        return r.status, json.loads(r.read() or b"{}")


def upload(cl, names):
    for name in names:
        data = (CASE1 / name).read_bytes() if (CASE1 / name).exists() else b"%PDF-1.4 synthetic"
        assert cl.call("POST", "/api/upload", data, {"X-Filename": quote(name)})[0] == 200


FIVE = ["loan agreement.pdf", "sanction letter.pdf", "account statement.pdf", "recall notice.pdf", "nesl record (form d).pdf"]
SIGNUP = {"username": "kaveri", "name": "Kaveri Mills", "email": "k@example.com", "password": "longenough1"}


def officer(port):
    accounts.create_staff("off-1", "R Kapoor", "officer", "longenough1")
    cl = Client(port)
    assert cl.call("POST", "/api/login", {"id": "off-1", "password": "longenough1", "portal": "staff"})[0] == 200
    return cl


def test_send_only_counts_the_files_and_the_agents_wait_for_the_officer(site):
    port, tmp = site
    cl = Client(port)
    assert cl.call("POST", "/api/signup", SIGNUP)[0] == 200
    assert cl.call("POST", "/api/run")[0] == 400  # five documents are needed first
    upload(cl, FIVE)
    assert cl.call("POST", "/api/run") == (200, {"ok": True})
    out = tmp / "outputs" / "kaveri"
    assert json.loads((out / "intake_check.json").read_text(encoding="utf-8"))["missing_required"] == []
    assert not (out / "agent_results.json").exists()  # nothing was read inside the files
    status, view = cl.call("GET", "/api/case")
    assert view["stage"] == "check1" and view["report"] is None and "officer" in view["banner"]["text"]


def test_officer_approval_runs_the_agents_and_the_customer_then_sees_the_report(site):
    port, tmp = site
    cl = Client(port)
    cl.call("POST", "/api/signup", SIGNUP)
    upload(cl, FIVE)
    cl.call("POST", "/api/run")
    off = officer(port)
    assert off.call("POST", "/api/staff/check1", {"u": "kaveri", "action": "approve"})[0] == 200
    saved = json.loads((tmp / "outputs" / "kaveri" / "agent_results.json").read_text(encoding="utf-8"))
    assert [a["agent"] for a in saved["agents"]] == ["Intake", "Routing (Eligibility)", "Consistency", "Limitation", "Report"]
    assert saved["ibc"]["report"]["verdict"] == "CANNOT BE FILED"  # no filer, office city or Form 2 etc. in these five files
    assert not (tmp / "outputs" / "kaveri" / "kaveri report.pdf").exists()  # the customer report is written only after Check 2
    assert (tmp / "outputs" / "kaveri" / "kaveri staff report.pdf").is_file()
    assert cl.call("GET", "/api/case")[1]["report"] == {"state": "waiting"}  # the customer waits for the legal officer
    accounts.create_staff("leg-1", "A Desai", "legal", "longenough1")
    leg = Client(port)
    leg.call("POST", "/api/login", {"id": "leg-1", "password": "longenough1", "portal": "staff"})
    assert leg.call("POST", "/api/staff/check2", {"u": "kaveri", "action": "deny", "reason": "The borrower disputes the amount", "files": ["Recall notice"]})[0] == 200
    view = cl.call("GET", "/api/case")[1]
    assert view["report"]["state"] == "stopped" and view["report"]["problems"] and "disputes" in view["report"]["reason"]
    assert view["outputs"] == ["kaveri report.pdf"] and (tmp / "outputs" / "kaveri" / "kaveri report.pdf").is_file()
    # a customer can open only their own short report, never the staff report or the agents' results
    for name in ("kaveri staff report.pdf", "agent_results.json", "intake_check.json"):
        assert cl.call("GET", "/api/file?kind=outputs&name=" + quote(name))[0] == 404
    raw = http.client.HTTPConnection("127.0.0.1", port)
    raw.request("GET", "/api/file?kind=outputs&name=" + quote("kaveri report.pdf"), headers={"Cookie": cl.cookie})
    assert raw.getresponse().status == 200
    assert [e["file"] for e in view["extras"]] == [None, None, None]


def test_a_new_send_clears_the_old_results_and_a_rejected_document_goes_back_to_the_customer(site):
    port, tmp = site
    cl = Client(port)
    cl.call("POST", "/api/signup", SIGNUP)
    upload(cl, FIVE)
    cl.call("POST", "/api/run")
    off = officer(port)
    off.call("POST", "/api/staff/check1", {"u": "kaveri", "action": "approve"})
    cl.call("POST", "/api/run")  # sent again: the earlier run's results are removed
    assert not (tmp / "outputs" / "kaveri" / "agent_results.json").exists() and not list((tmp / "outputs" / "kaveri").glob("*.pdf"))
    assert off.call("POST", "/api/staff/check1", {"u": "kaveri", "action": "reject", "reason": "x"})[0] == 400
    assert off.call("POST", "/api/staff/check1", {"u": "kaveri", "action": "reject", "reason": "The recall notice is the wrong file", "files": ["Recall notice"]})[0] == 200
    view = cl.call("GET", "/api/case")[1]
    assert view["stage"] == "denied" and view["reupload"] == ["Recall notice"]
    status, err = cl.call("POST", "/api/run")  # sent again without changing anything: refused, nothing proceeds
    assert status == 400 and "not changed yet: Recall notice" in err["error"]
    assert cl.call("GET", "/api/case")[1]["stage"] == "denied"
    cl.call("POST", "/api/upload", b"%PDF-1.4 the corrected recall notice", {"X-Filename": quote("recall notice.pdf")})
    assert cl.call("POST", "/api/run")[0] == 200 and cl.call("GET", "/api/case")[1]["stage"] == "check1"


def test_optional_documents_show_as_uploaded_and_are_not_missing(site):
    port, tmp = site
    cl = Client(port)
    cl.call("POST", "/api/signup", SIGNUP)
    upload(cl, FIVE + ["form 2 consent.pdf", "fee receipt.pdf", "authority letter.pdf"])
    cl.call("POST", "/api/run")
    check = json.loads((tmp / "outputs" / "kaveri" / "intake_check.json").read_text(encoding="utf-8"))
    assert check["missing_optional"] == [] and len(check["files"]) == 8
    _, view = cl.call("GET", "/api/case")
    assert all(e["file"] for e in view["extras"])
