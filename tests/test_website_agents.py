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


def test_upload_and_run_goes_through_the_agents_and_shows_on_the_case(site):
    port, tmp = site
    cl = Client(port)
    assert cl.call("POST", "/api/signup", {"username": "kaveri", "name": "Kaveri Mills", "email": "k@example.com", "password": "longenough1"})[0] == 200
    upload(cl, ["loan agreement.pdf", "sanction letter.pdf", "account statement.pdf", "recall notice.pdf", "nesl record (form d).pdf"])
    status, out = cl.call("POST", "/api/run")
    assert status == 200 and [a["agent"] for a in out["agents"]] == ["Intake", "Routing (Eligibility)", "Consistency", "Limitation", "Report"]
    saved = json.loads((tmp / "outputs" / "kaveri" / "agent_results.json").read_text(encoding="utf-8"))
    assert saved["ibc"]["report"]["verdict"] == "CANNOT BE FILED"  # no filer, office city or Form 2 etc. in these five files
    assert (tmp / "outputs" / "kaveri" / "kaveri report.pdf").is_file()
    status, view = cl.call("GET", "/api/case")
    assert status == 200 and view["agents"][-1]["agent"] == "Report" and "CANNOT BE FILED" in view["agents"][-1]["text"]
    assert [e["file"] for e in view["extras"]] == [None, None, None]


def test_optional_documents_reach_the_agents_and_show_as_uploaded(site):
    port, tmp = site
    cl = Client(port)
    cl.call("POST", "/api/signup", {"username": "kaveri", "name": "Kaveri Mills", "email": "k@example.com", "password": "longenough1"})
    upload(cl, ["loan agreement.pdf", "sanction letter.pdf", "account statement.pdf", "recall notice.pdf", "nesl record (form d).pdf",
                "form 2 consent.pdf", "fee receipt.pdf", "authority letter.pdf"])
    cl.call("POST", "/api/run")
    sheet = json.loads((tmp / "outputs" / "kaveri" / "fact_sheet.json").read_text(encoding="utf-8"))
    seen = set(sheet["files_read"]) | set(sheet["unreadable"])  # the agents were given all eight files
    assert {"form 2 consent.pdf", "fee receipt.pdf", "authority letter.pdf"} <= seen
    _, view = cl.call("GET", "/api/case")
    assert all(e["file"] for e in view["extras"])
