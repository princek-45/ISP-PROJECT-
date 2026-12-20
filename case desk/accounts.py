"""Accounts, sessions and per-account files for the PreFile website. Local only, standard library only.

  py accounts.py reset <username>     set a new password (there is no email, so the team does this)
  py accounts.py list                 show usernames and roles
  py accounts.py staff <id> <role>    create a bank staff account (the bank admin does this; there is no staff sign-up)
                                      roles: officer, legal, signatory, admin

Stored in accounts.db (its own file, so rebuilding case-desk.db never wipes accounts).
Each account gets uploads/<username>/ and outputs/<username>/. All case data is synthetic.
"""
import getpass
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
DB = HERE / "accounts.db"
UPLOADS = HERE / "uploads"
OUTPUTS = HERE / "outputs"

ITERATIONS = 200_000
SESSION_SECONDS = 12 * 3600
MAX_FAILS, LOCK_SECONDS = 5, 300
MAX_UPLOAD = 20 * 1024 * 1024
USERNAME = re.compile(r"^[a-z0-9][a-z0-9_-]{2,29}$")
EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
MAGIC = {".pdf": b"%PDF", ".png": b"\x89PNG", ".jpg": b"\xff\xd8\xff", ".jpeg": b"\xff\xd8\xff"}


ROLES = {"officer": "Stressed-asset officer", "legal": "Legal officer", "signatory": "Authorised signatory", "admin": "Admin"}


class Refused(Exception):
    """A problem the user can fix. The message is safe to show."""


def connect():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, "
                "salt BLOB NOT NULL, pw_hash BLOB NOT NULL, created_on TEXT, fails INTEGER DEFAULT 0, locked_until REAL DEFAULT 0)")
    if "role" not in [r[1] for r in con.execute("PRAGMA table_info(users)")]:  # accounts made before staff existed are customers
        con.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'customer'")
    con.execute("CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, username TEXT NOT NULL, expires REAL NOT NULL)")
    return con


def _hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)


def _new_session(con, username):
    token = secrets.token_urlsafe(32)
    con.execute("DELETE FROM sessions WHERE expires < ?", (time.time(),))
    con.execute("INSERT INTO sessions VALUES (?,?,?)", (token, username, time.time() + SESSION_SECONDS))
    return token


def signup(username, name, email, password):
    """Create an account and its two folders. Returns a session token."""
    username, name, email = username.strip().lower(), name.strip(), email.strip().lower()
    if not USERNAME.match(username):
        raise Refused("Username must be 3 to 30 characters: lowercase letters, digits, - and _.")
    if not name or len(name) > 80:
        raise Refused("Enter your name.")
    if not EMAIL.match(email):
        raise Refused("Enter a valid email address.")
    if len(password) < 8:
        raise Refused("Use at least 8 characters for the password.")
    salt = os.urandom(16)
    with connect() as con:
        try:
            con.execute("INSERT INTO users (username,name,email,salt,pw_hash,created_on) VALUES (?,?,?,?,?,date('now'))",
                        (username, name, email, salt, _hash(password, salt)))
        except sqlite3.IntegrityError:
            raise Refused("That username or email is already in use.")
        token = _new_session(con, username)
    (UPLOADS / username).mkdir(parents=True, exist_ok=True)
    (OUTPUTS / username).mkdir(parents=True, exist_ok=True)
    return token


def create_staff(staff_id, name, role, password):
    """Bank staff accounts are made by the admin on this computer, never through the website."""
    staff_id, name = staff_id.strip().lower(), name.strip()
    if role not in ROLES:
        raise Refused("Role must be one of: " + ", ".join(ROLES) + ".")
    if not USERNAME.match(staff_id) or not name or len(password) < 8:
        raise Refused("Staff ID: 3 to 30 characters (letters, digits, - and _). Give a name and a password of 8+ characters.")
    salt = os.urandom(16)
    with connect() as con:
        try:
            con.execute("INSERT INTO users (username,name,email,salt,pw_hash,created_on,role) VALUES (?,?,?,?,?,date('now'),?)",
                        (staff_id, name, f"{staff_id}@staff.local", salt, _hash(password, salt), role))
        except sqlite3.IntegrityError:
            raise Refused("That staff ID is already in use.")


def login(identifier, password, portal=None):
    """identifier is a username or an email. portal is "customer" or "staff": the wrong door looks like a wrong password.
    Returns (session token, role)."""
    ident = identifier.strip().lower()
    bad = Refused("The username, email or password is incorrect.")
    with connect() as con:
        row = con.execute("SELECT * FROM users WHERE username=? OR email=?", (ident, ident)).fetchone()
        if not row:
            _hash(password, b"x" * 16)  # same time as a real check, so usernames cannot be guessed by speed
            raise bad
        if row["locked_until"] > time.time():
            raise Refused("Too many wrong attempts. Wait a few minutes and try again.")
        if not hmac.compare_digest(_hash(password, row["salt"]), row["pw_hash"]):
            fails = row["fails"] + 1
            lock = time.time() + LOCK_SECONDS if fails >= MAX_FAILS else 0
            con.execute("UPDATE users SET fails=?, locked_until=? WHERE username=?", (0 if lock else fails, lock, row["username"]))
            con.commit()  # an exception rolls the "with" back, so save the failed-attempt count first
            raise bad
        if portal and row["role"] != "admin" and (row["role"] == "customer") != (portal == "customer"):  # admin may use both doors
            raise bad
        con.execute("UPDATE users SET fails=0, locked_until=0 WHERE username=?", (row["username"],))
        return _new_session(con, row["username"]), row["role"]


def user_for(token):
    """The signed-in account for a session token, or None."""
    if not token:
        return None
    with connect() as con:
        row = con.execute("SELECT u.username, u.name, u.role FROM sessions s JOIN users u USING(username) "
                          "WHERE s.token=? AND s.expires > ?", (token, time.time())).fetchone()
    return dict(row) if row else None


def logout(token):
    with connect() as con:
        con.execute("DELETE FROM sessions WHERE token=?", (token,))


def reset_password(username, password):
    if len(password) < 8:
        raise Refused("Use at least 8 characters for the password.")
    salt = os.urandom(16)
    with connect() as con:
        done = con.execute("UPDATE users SET salt=?, pw_hash=?, fails=0, locked_until=0 WHERE username=?",
                           (salt, _hash(password, salt), username.strip().lower())).rowcount
        if not done:
            raise Refused(f"No account named {username}.")
        con.execute("DELETE FROM sessions WHERE username=?", (username.strip().lower(),))


# ---------------- files ----------------
def clean_name(filename):
    """A safe file name, or Refused. Only the last path part is kept; only pdf and images are allowed."""
    base = re.sub(r"[^A-Za-z0-9._ -]", "_", Path(str(filename).replace("\\", "/")).name).strip(" .")
    if Path(base).suffix.lower() not in MAGIC or len(base) > 100:
        raise Refused("Upload a PDF, PNG or JPG file.")
    return base


def save_upload(username, filename, data):
    name = clean_name(filename)
    if not data or len(data) > MAX_UPLOAD:
        raise Refused("The file is empty or larger than 20 MB.")
    if not data.startswith(MAGIC[Path(name).suffix.lower()]):
        raise Refused("That file's contents do not match its type.")
    folder = UPLOADS / username
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(data)
    return name


def list_files(username, kind):
    folder = (UPLOADS if kind == "uploads" else OUTPUTS) / username
    return sorted(p.name for p in folder.iterdir() if p.is_file()) if folder.is_dir() else []


def file_path(username, kind, name):
    """Path of one of this account's files, or None. Only names that are in the folder listing are served."""
    if kind not in ("uploads", "outputs") or name not in list_files(username, kind):
        return None
    return (UPLOADS if kind == "uploads" else OUTPUTS) / username / name


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "reset":
        try:
            reset_password(sys.argv[2], getpass.getpass("New password: "))
            print("Password changed. Their sessions were signed out.")
        except Refused as e:
            sys.exit(str(e))
    elif sys.argv[1:] == ["list"]:
        with connect() as con:
            for r in con.execute("SELECT username, name, role, created_on FROM users ORDER BY username"):
                print(f"{r['username']:<20} {r['name']:<24} {r['role']:<10} {r['created_on']}")
    elif len(sys.argv) == 4 and sys.argv[1] == "staff":
        try:
            create_staff(sys.argv[2], input("Full name: "), sys.argv[3], getpass.getpass("Password: "))
            print("Staff account created.")
        except Refused as e:
            sys.exit(str(e))
    else:
        sys.exit(__doc__)
