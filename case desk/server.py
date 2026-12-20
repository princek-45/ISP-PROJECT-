"""Local web server for the PreFile site and the case desk.  Run:  py server.py   then open http://127.0.0.1:8000

Listens on 127.0.0.1 only, so no other computer can reach it. It makes no calls to the internet unless GEMINI_API_KEY is
set in its environment; then the agents send the uploaded (synthetic) documents to Gemini to read them.
Serves the pages in ../website design and a small JSON API for accounts, uploads and running the agents.
All case data is synthetic.
"""
import json
import sys
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import accounts
import cases
import run_case

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # the ibc agents

SITE = (Path(__file__).parent.parent / "website design").resolve()
PORT = 8000
COOKIE = "pf_session"
PUBLIC = {".pdf", ".html", ".css", ".js", ".webp", ".mp4", ".png", ".jpg", ".svg", ".ico"}
HIDDEN = {"index_before_fix1.html"}  # the untouched original is not part of the site
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}  # refuses other Host names (DNS rebinding)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(SITE), **kw)

    # ---------- helpers ----------
    def send_json(self, data, status=200, cookie=None):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if cookie is not None:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body)

    def token(self):
        c = SimpleCookie(self.headers.get("Cookie", ""))
        return c[COOKIE].value if COOKIE in c else None

    def user(self):
        return accounts.user_for(self.token())

    def session_cookie(self, token, max_age=accounts.SESSION_SECONDS):
        return f"{COOKIE}={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age={max_age}"

    def body_json(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 100_000:
            raise accounts.Refused("Request too large.")
        try:
            data = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            raise accounts.Refused("Bad request.")
        if not isinstance(data, dict):
            raise accounts.Refused("Bad request.")
        return data

    def host_ok(self):
        if self.headers.get("Host") in HOSTS:
            return True
        self.send_json({"error": "Not allowed."}, 403)
        return False

    def guard(self, fn):
        """Run an API handler: Refused becomes a 400 with its message; anything else is a plain 500."""
        try:
            fn()
        except accounts.Refused as e:
            self.send_json({"error": str(e)}, 400)
        except Exception as e:  # noqa: BLE001
            print("error:", repr(e), file=sys.stderr)
            self.send_json({"error": "Something went wrong on the server."}, 500)

    # ---------- routes ----------
    def do_GET(self):
        if not self.host_ok():
            return
        url = urlparse(self.path)
        if url.path == "/":
            self.send_response(302)
            self.send_header("Location", "/index.html")
            self.end_headers()
        elif url.path == "/api/me":
            u = self.user()
            self.send_json(u, 200) if u else self.send_json({"error": "Not signed in."}, 401)
        elif url.path == "/api/files":
            u = self.user()
            if not u:
                return self.send_json({"error": "Not signed in."}, 401)
            self.send_json({"uploads": accounts.list_files(u["username"], "uploads"),
                            "outputs": accounts.list_files(u["username"], "outputs")})
        elif url.path == "/api/file":
            self.serve_account_file(url)
        elif url.path == "/api/case":
            self.guard(lambda: self.send_json(cases.customer_view(self.require_customer())))
        elif url.path.startswith("/api/staff/"):
            self.guard(lambda: self.staff_get(url))
        elif url.path.startswith("/api/"):
            self.send_json({"error": "Not found."}, 404)
        else:
            self.serve_site(url.path)

    def do_POST(self):
        if not self.host_ok():
            return
        routes = {"/api/signup": self.api_signup, "/api/login": self.api_login, "/api/logout": self.api_logout,
                  "/api/upload": self.api_upload, "/api/run": self.api_run, "/api/staff/check1": self.api_check1,
                  "/api/staff/check2": self.api_check2, "/api/staff/check3": self.api_check3, "/api/staff/rerun": self.api_rerun}
        fn = routes.get(urlparse(self.path).path)
        self.guard(fn) if fn else self.send_json({"error": "Not found."}, 404)

    def serve_site(self, path):
        name = Path(path.lstrip("/"))
        target = (SITE / name).resolve()
        if (target.parent != SITE or target.suffix.lower() not in PUBLIC or name.name in HIDDEN
                or not target.is_file()):
            return self.send_error(HTTPStatus.NOT_FOUND)
        super().do_GET()

    def serve_account_file(self, url):
        u = self.user()
        if not u:
            return self.send_json({"error": "Not signed in."}, 401)
        q = parse_qs(url.query)
        owner = u["username"]
        if u["role"] != "customer":  # staff may open any customer's files
            owner = (q.get("u") or [owner])[0]
        kind_q, name_q = (q.get("kind") or [""])[0], (q.get("name") or [""])[0]
        if u["role"] == "customer" and kind_q == "outputs" and name_q != f"{owner} report.pdf":  # staff reports and agent results are staff only
            return self.send_json({"error": "No such file."}, 404)
        p = accounts.file_path(owner, kind_q, name_q)
        if not p:
            return self.send_json({"error": "No such file."}, 404)
        data = p.read_bytes()
        kind = {".pdf": "application/pdf", ".json": "application/json", ".png": "image/png"}.get(p.suffix.lower(), "application/octet-stream")
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Disposition", "inline")
        self.end_headers()
        self.wfile.write(data)

    def require_user(self):
        u = self.user()
        if not u:
            raise accounts.Refused("Please sign in again.")
        return u

    def require_customer(self):
        u = self.require_user()
        if u["role"] not in ("customer", "admin"):  # admin (the developer) may also use the customer pages, with its own case
            raise accounts.Refused("This page is for customers.")
        return u

    def require_staff(self):
        u = self.require_user()
        if u["role"] == "customer":
            raise accounts.Refused("This page is for bank staff.")
        return u

    def staff_get(self, url):
        self.require_staff()
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path == "/api/staff/cases":
            data = cases.listing()
        elif url.path == "/api/staff/case":
            data = cases.detail(q.get("u", ""))
        elif url.path == "/api/staff/customers":
            data = {"customers": cases.customers()}
        else:
            return self.send_json({"error": "Not found."}, 404)
        self.send_json(data)

    def api_check1(self):
        s, d = self.require_staff(), self.body_json()
        cases.check1(s, str(d.get("u", "")), str(d.get("action", "")), str(d.get("reason", "")), d.get("files"))
        self.send_json({"ok": True})

    def api_check2(self):
        s, d = self.require_staff(), self.body_json()
        cases.check2(s, str(d.get("u", "")), str(d.get("action", "")), str(d.get("reason", "")), d.get("files"))
        self.send_json({"ok": True})

    def api_rerun(self):
        s, d = self.require_staff(), self.body_json()
        cases.rerun(s, str(d.get("u", "")))
        self.send_json({"ok": True})

    def api_check3(self):
        s, d = self.require_staff(), self.body_json()
        cases.check3(s, str(d.get("u", "")))
        self.send_json({"ok": True})

    def api_signup(self):
        d = self.body_json()
        t = accounts.signup(str(d.get("username", "")), str(d.get("name", "")), str(d.get("email", "")), str(d.get("password", "")))
        self.send_json({"ok": True}, 200, self.session_cookie(t))

    def api_login(self):
        d = self.body_json()
        portal = d.get("portal") if d.get("portal") in ("customer", "staff") else None
        t, role = accounts.login(str(d.get("id", "")), str(d.get("password", "")), portal)
        self.send_json({"ok": True, "role": role}, 200, self.session_cookie(t))

    def api_logout(self):
        t = self.token()
        if t:
            accounts.logout(t)
        self.send_json({"ok": True}, 200, self.session_cookie("", 0))

    def api_upload(self):
        u = self.require_customer()
        n = int(self.headers.get("Content-Length") or 0)
        if n > accounts.MAX_UPLOAD:
            raise accounts.Refused("The file is larger than 20 MB.")
        name = accounts.save_upload(u["username"], unquote(self.headers.get("X-Filename", "")), self.rfile.read(n))
        cases.touch(u["username"], u["name"])
        cases.log(u["username"], u["name"], f"Customer uploaded {name}")
        self.send_json({"ok": True, "name": name})

    def api_run(self):
        u = self.require_customer()
        if not all(d["file"] for d in cases.docs(u["username"])):
            raise accounts.Refused("Upload all five documents first.")
        cases.check_resend(u["username"])  # a stopped case needs the corrected files first
        run_case.send(u["username"])  # Intake counts the files; the agents wait for the officer's Check 1
        cases.new_run(u["username"], u["name"])
        self.send_json({"ok": True})

    def log_message(self, fmt, *args):  # one short line per request, no personal data
        print(self.address_string(), fmt % args)


if __name__ == "__main__":
    from ibc.live import load_key
    print("Gemini key found: the agents will use AI to read and word their answers." if load_key() else
          "No GEMINI_API_KEY: the agents use the rule-based reader. Set one with setx in PowerShell, then restart.")
    accounts.UPLOADS.mkdir(exist_ok=True)
    accounts.OUTPUTS.mkdir(exist_ok=True)
    with ThreadingHTTPServer(("127.0.0.1", PORT), Handler) as srv:
        print(f"PreFile is running at http://127.0.0.1:{PORT}  (only this computer can open it). Ctrl+C to stop.")
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            print("Stopped.")
