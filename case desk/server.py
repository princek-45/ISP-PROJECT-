"""Local web server for the PreFile site and the case desk.  Run:  py server.py   then open http://127.0.0.1:8000

Listens on 127.0.0.1 only, so no other computer can reach it, and it makes no calls to the internet.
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
import run_case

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
            self.send_header("Location", "/original_version2.html")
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
        elif url.path.startswith("/api/"):
            self.send_json({"error": "Not found."}, 404)
        else:
            self.serve_site(url.path)

    def do_POST(self):
        if not self.host_ok():
            return
        routes = {"/api/signup": self.api_signup, "/api/login": self.api_login, "/api/logout": self.api_logout,
                  "/api/upload": self.api_upload, "/api/run": self.api_run}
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
        p = accounts.file_path(u["username"], (q.get("kind") or [""])[0], (q.get("name") or [""])[0])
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

    def api_signup(self):
        d = self.body_json()
        t = accounts.signup(str(d.get("username", "")), str(d.get("name", "")), str(d.get("email", "")), str(d.get("password", "")))
        self.send_json({"ok": True}, 200, self.session_cookie(t))

    def api_login(self):
        d = self.body_json()
        t = accounts.login(str(d.get("id", "")), str(d.get("password", "")))
        self.send_json({"ok": True}, 200, self.session_cookie(t))

    def api_logout(self):
        t = self.token()
        if t:
            accounts.logout(t)
        self.send_json({"ok": True}, 200, self.session_cookie("", 0))

    def api_upload(self):
        u = self.require_user()
        n = int(self.headers.get("Content-Length") or 0)
        if n > accounts.MAX_UPLOAD:
            raise accounts.Refused("The file is larger than 20 MB.")
        name = accounts.save_upload(u["username"], unquote(self.headers.get("X-Filename", "")), self.rfile.read(n))
        self.send_json({"ok": True, "name": name})

    def api_run(self):
        u = self.require_user()
        if not any(f.lower().endswith(".pdf") for f in accounts.list_files(u["username"], "uploads")):
            raise accounts.Refused("Upload at least one PDF first.")
        run_case.main(None, name=u["username"], user_label=u["name"])
        doc = json.loads((accounts.OUTPUTS / u["username"] / "agent_results.json").read_text(encoding="utf-8"))
        self.send_json({"path": doc["path"], "overall": doc["overall"], "agents": doc["agents"]})

    def log_message(self, fmt, *args):  # one short line per request, no personal data
        print(self.address_string(), fmt % args)


if __name__ == "__main__":
    accounts.UPLOADS.mkdir(exist_ok=True)
    accounts.OUTPUTS.mkdir(exist_ok=True)
    with ThreadingHTTPServer(("127.0.0.1", PORT), Handler) as srv:
        print(f"PreFile is running at http://127.0.0.1:{PORT}  (only this computer can open it). Ctrl+C to stop.")
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            print("Stopped.")
