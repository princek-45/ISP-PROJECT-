"""Case state for the two portals: where each customer's case stands, what staff confirmed, and the activity log.

One case per customer account. The customer sends the case (Intake counts the files: outputs/<username>/intake_check.json).
Check 1: the officer looks at the documents and approves (the agents then run: run_case.py) or rejects with a reason.
Then Check 2 (review, approve or override) and Check 3 (hand-off).
Stored in accounts.db next to the accounts. All case data is synthetic. PreFile never files: Check 3 only
records that a person handed the case to the filing team.
"""
import json
import hashlib
import re
import sys
import time
from datetime import date
from pathlib import Path

import accounts
import reports
from make_db import print_pdf

sys.path.insert(0, str(Path(__file__).parent.parent))
from ibc.files import OPTIONAL, REQUIRED  # noqa: E402
CHECK_ROLES = {"check1": {"officer", "admin"}, "check2": {"legal", "admin"}, "check3": {"signatory", "admin"}}
RANK = {"READY": 0, "WARNING": 1, "BLOCKER": 2}


def _con():
    con = accounts.connect()
    con.execute("CREATE TABLE IF NOT EXISTS case_state (username TEXT PRIMARY KEY, case_no TEXT NOT NULL, data TEXT NOT NULL, updated REAL)")
    con.execute("CREATE TABLE IF NOT EXISTS activity (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL, at REAL, who TEXT, text TEXT)")
    return con


def _state(con, username):
    row = con.execute("SELECT data FROM case_state WHERE username=?", (username,)).fetchone()
    return json.loads(row["data"]) if row else None


def _save(con, username, st):
    con.execute("UPDATE case_state SET data=?, updated=? WHERE username=?", (json.dumps(st), time.time(), username))


def log(username, who, text, con=None):
    own = con is None
    con = con or _con()
    con.execute("INSERT INTO activity (username,at,who,text) VALUES (?,?,?,?)", (username, time.time(), who, text))
    if own:
        con.commit()
        con.close()


def touch(username, name):
    """Make sure this customer has a case record. Returns the case number."""
    with _con() as con:
        row = con.execute("SELECT case_no FROM case_state WHERE username=?", (username,)).fetchone()
        if row:
            return row["case_no"]
        initials = "".join(w[0] for w in re.findall(r"[A-Za-z]+", name)[:2]).upper() or "XX"
        n = con.execute("SELECT COUNT(*) FROM case_state").fetchone()[0] + 1
        case_no = f"{initials}-{date.today().year}-{n:03d}"
        con.execute("INSERT INTO case_state (username,case_no,data,updated) VALUES (?,?,?,?)", (username, case_no, "{}", time.time()))
        return case_no


def new_run(username, name):
    """The customer ran the check: staff work starts again from Check 1."""
    touch(username, name)
    with _con() as con:
        con.execute("UPDATE case_state SET data='{}', updated=? WHERE username=?", (time.time(), username))
        log(username, name, "Customer sent the case for checking", con)


# ---------------- reading the case ----------------
def docs(username):
    files = accounts.list_files(username, "uploads")
    return [{"label": label, "file": next((f for f in files if key in f.lower()), None)} for label, key in REQUIRED]


def extras(username):
    files = accounts.list_files(username, "uploads")
    return [{"label": label, "file": next((f for f in files if key in f.lower()), None)} for label, key in OPTIONAL]


def _json(username, name):
    p = accounts.OUTPUTS / username / name
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


def _stage(sent, res, st):
    """upload -> check1 (officer looks at the documents) -> check2 -> check3 -> done; 'denied' = the officer rejected a document."""
    if not sent:
        return "upload"
    if st.get("denied"):
        return "denied"
    if "c1" not in st or not res:
        return "check1"
    if "c2" not in st:
        return "check2"
    return "check3" if "handoff" not in st else "done"


def _unresolved_blocker(res, st):
    return bool(res) and res["overall"] == "BLOCKER" and st.get("c2", {}).get("mode") != "overridden"


def _later_agents(res):
    return [a for a in res["agents"] if a["agent"] in ("Routing (Eligibility)", "Consistency", "Limitation") and a["result"] in RANK]


def _check2_chip(res, st, stage):
    if "c2" in st:
        return "READY" if st["c2"]["mode"] == "approved" else "OVERRIDDEN"
    if not res or stage in ("upload", "denied", "check1"):
        return None
    return max((a["result"] for a in _later_agents(res)), key=RANK.get, default=None)


def _overall_text(stage, res, st, ndocs):
    if stage == "upload":
        return "Documents incomplete" if ndocs < len(REQUIRED) else "Ready to send for checking"
    if stage == "denied":
        return f"Stopped at Check {st['denied']['check']}"
    if stage == "check1":
        return "Waiting for officer"
    if stage == "done":
        return "Handed to the filing team"
    bad = [a for a in _later_agents(res) if a["result"] != "READY"]
    if stage == "check3":
        return "Blocked: BLOCKER stands" if _unresolved_blocker(res, st) else "Ready to hand off"
    if not bad:
        return "Ready for officer review"
    worst = max(bad, key=lambda a: RANK[a["result"]])
    return f"{worst['result'].title()}: {worst['agent'].split(' (')[0]}"


def _row(username, name, case_no, updated):
    with _con() as con:
        st = _state(con, username) or {}
    res = _json(username, "agent_results.json")
    nd = sum(1 for d in docs(username) if d["file"])
    stage = _stage(_json(username, "intake_check.json"), res, st)
    c1 = None if stage in ("upload", "check1") else ("BLOCKER" if st.get("denied", {}).get("check") == 1 else "READY")
    return {"username": username, "case_no": case_no, "customer": name, "stage": stage, "check1": c1,
            "check2": _check2_chip(res, st, stage), "overall": _overall_text(stage, res, st, nd), "updated": updated,
            "stopped": stage == "denied" or (stage in ("check2", "check3") and _unresolved_blocker(res, st))}


def listing():
    with _con() as con:
        rows = con.execute("SELECT s.username, u.name, s.case_no, s.updated FROM case_state s JOIN users u USING(username) "
                           "ORDER BY s.updated DESC").fetchall()
    cases = [_row(r["username"], r["name"], r["case_no"], r["updated"]) for r in rows]
    count = lambda *stages: sum(1 for c in cases if c["stage"] in stages)  # noqa: E731
    return {"cases": cases, "total": len(cases), "wait1": count("check1"), "wait2": count("check2"),
            "stopped": sum(1 for c in cases if c["stopped"])}


def customers():
    with _con() as con:
        return [dict(r) for r in con.execute("SELECT username, name, created_on FROM users WHERE role='customer' ORDER BY name")]


def activity(username):
    with _con() as con:
        return [dict(r) for r in con.execute("SELECT at, who, text FROM activity WHERE username=? ORDER BY id DESC LIMIT 50", (username,))]


def detail(username):
    """Everything staff see about one case."""
    with _con() as con:
        row = con.execute("SELECT s.case_no, s.updated, u.name FROM case_state s JOIN users u USING(username) WHERE s.username=?", (username,)).fetchone()
        if not row:
            raise accounts.Refused("No such case.")
        st = _state(con, username) or {}
    res = _json(username, "agent_results.json")
    outputs = accounts.list_files(username, "outputs")
    stage = _stage(_json(username, "intake_check.json"), res, st)
    return {"username": username, "case_no": row["case_no"], "customer": row["name"], "updated": row["updated"], "stage": stage,
            "overall": res["overall"] if res else None, "path": res["path"] if res else None, "agents": res["agents"] if res else [],
            "c1": st.get("c1"), "c2": st.get("c2"), "handoff": st.get("handoff"),
            "denied": st.get("denied"), "blocker_stands": _unresolved_blocker(res, st), "docs": docs(username), "extras": extras(username),
            "report": next((f for f in outputs if f.endswith(" staff report.pdf")), None), "activity": activity(username)}


# ---------------- the two reports ----------------
def customer_report(username, st, res, check):
    """What the customer is told, once the legal officer has decided. None while the case is still being checked."""
    d = st.get("denied")
    if d:
        probs = reports.problems(res) if d.get("check") == 2 and res else []
        return {"state": "stopped", "reason": d["reason"], "problems": probs, "files": [],
                "reupload": d.get("reupload", []), "todo": "Upload the files listed again, then send the case again."}
    if "c2" in st:
        return {"state": "ready", "files": check["files"] if check else [], "problems": [], "reason": ""}
    return {"state": "waiting"} if res else None


def write_reports(username):
    """Staff report (with the decisions so far) and, once the legal officer has decided, the customer's short report."""
    with _con() as con:
        st = _state(con, username) or {}
        name = con.execute("SELECT name FROM users WHERE username=?", (username,)).fetchone()["name"]
    res, check = _json(username, "agent_results.json"), _json(username, "intake_check.json")
    if not res or not check:
        return
    out, today = accounts.OUTPUTS / username, date.today()
    dec = ([f"Check 1: approved by {st['c1']['by']}."] if "c1" in st else []) + (
        [f"Check 2: {st['c2']['mode']} by {st['c2']['by']}." + (f" Reason: {st['c2']['reason']}" if st["c2"]["reason"] else "")] if "c2" in st else []) + (
        [f"Denied at Check {st['denied']['check']} by {st['denied']['by']}. Reason: {st['denied']['reason']}"] if st.get("denied") else [])
    print_pdf(reports.staff_html(username, name, res, check, dec, today), out / f"{username} staff report.pdf")
    rep = customer_report(username, st, res, check)
    if rep and rep["state"] != "waiting":
        print_pdf(reports.customer_html(username, rep, today), out / f"{username} report.pdf")


# ---------------- what the customer may see: their own case, in plain words ----------------
def plain(reason):
    return re.split(r" (?:Illustrative|Read by OCR|Not read:)", reason)[0]


def customer_view(user):
    username = user["username"]
    with _con() as con:
        row = con.execute("SELECT case_no, updated FROM case_state WHERE username=?", (username,)).fetchone()
        st = (_state(con, username) or {}) if row else {}
    res, check = _json(username, "agent_results.json"), _json(username, "intake_check.json")
    stage = _stage(check, res, st) if row else "upload"
    rep = customer_report(username, st, res, check) if row and check else None
    banner = None
    if stage == "check1":
        banner = {"tone": "amber", "title": "Your documents are with the bank officer",
                  "text": "The officer checks that each file is the right document. You do not need to do anything."}
    elif rep and rep["state"] == "waiting":
        banner = {"tone": "amber", "title": "Your case is with the legal officer", "text": "You do not need to do anything. The result will appear here."}
    elif rep and rep["state"] == "ready":
        banner = {"tone": "green", "title": "Ready to file", "text": "The bank makes the final decision."}
    elif rep:
        banner = {"tone": "red", "title": "Your case cannot go ahead yet", "text": ""}
    mine = f"{username} report.pdf"
    return {"case_no": row["case_no"] if row else None, "updated": row["updated"] if row else None, "stage": stage,
            "docs": docs(username), "extras": extras(username), "report": rep, "banner": banner,
            "denied_at": st.get("denied", {}).get("check"), "reupload": st.get("denied", {}).get("reupload", []),
            "outputs": [f for f in accounts.list_files(username, "outputs") if f == mine]}


# ---------------- staff actions ----------------
def _need(staff, check):
    if staff["role"] not in CHECK_ROLES[check]:
        raise accounts.Refused("Your role cannot do this check.")


def _open(username, stage):
    with _con() as con:
        st = _state(con, username)
    if st is None:
        raise accounts.Refused("No such case.")
    if _stage(_json(username, "intake_check.json"), _json(username, "agent_results.json"), st) != stage:
        raise accounts.Refused("This case is not at that step.")
    return st


SLOTS = REQUIRED + OPTIONAL


def _fingerprint(username, label):
    """Hash of the uploaded file for one document slot, or None if nothing is uploaded there."""
    key = dict(SLOTS)[label]
    name = next((f for f in accounts.list_files(username, "uploads") if key in f.lower()), None)
    return hashlib.sha256((accounts.UPLOADS / username / name).read_bytes()).hexdigest() if name else None


def _sent_back(staff, username, st, check, reason, files):
    """Record that a case stopped and which documents the customer must upload again (needs at least one)."""
    reason, files = str(reason).strip()[:500], [f for f in (files or []) if f in dict(SLOTS)]
    if not files:
        raise accounts.Refused("Choose which files the customer must upload again.")
    st["denied"] = {"by": staff["name"], "at": time.time(), "reason": reason, "check": check, "reupload": files,
                    "was": {f: _fingerprint(username, f) for f in files}}


def check_resend(username):
    """A stopped case can be sent again only when every file the officer asked for has changed."""
    with _con() as con:
        d = (_state(con, username) or {}).get("denied")
    same = [f for f in (d or {}).get("reupload", []) if _fingerprint(username, f) == d["was"][f]]
    if same:
        raise accounts.Refused("The files are not changed yet: " + ", ".join(same) + ". Upload the corrected files, then send the case again.")


def check1(staff, username, action, reason="", files=None):
    """The officer has looked at the documents. approve: the agents run now. reject: the customer must upload the right file."""
    _need(staff, "check1")
    st = _open(username, "check1")
    reason = str(reason).strip()[:500]
    if action == "reject":
        if len(reason) < 5:
            raise accounts.Refused("Say which document is wrong and why.")
        _sent_back(staff, username, st, 1, reason, files)
        text = f"{staff['name']} rejected a document at Check 1: {reason}"
    elif action == "approve":
        import run_case  # the agents read inside the files only after this approval
        run_case.main(None, name=username, user_label=customer_name(username))
        st["c1"] = {"by": staff["name"], "at": time.time()}
        text = f"{staff['name']} approved Check 1. The agents ran"
    else:
        raise accounts.Refused("Bad request.")
    with _con() as con:
        _save(con, username, st)
        log(username, staff["name"], text, con)


def customer_name(username):
    with _con() as con:
        return con.execute("SELECT name FROM users WHERE username=?", (username,)).fetchone()["name"]


def check2(staff, username, action, reason="", files=None):
    """The legal officer: approve (only with no BLOCKER), override a BLOCKER with a written reason, or deny (the case stops)."""
    _need(staff, "check2")
    st = _open(username, "check2")
    res = _json(username, "agent_results.json")
    reason = str(reason).strip()[:500]
    if action == "approve":
        if res["overall"] == "BLOCKER":
            raise accounts.Refused("A BLOCKER stands. Override it with a written reason, or deny the case.")
    elif action in ("override", "deny"):
        if len(reason) < 5:
            raise accounts.Refused("Write the reason for the " + action + ".")
    else:
        raise accounts.Refused("Bad request.")
    if action == "deny":
        _sent_back(staff, username, st, 2, reason, files)
        text = f"Denied at Check 2: {reason}"
    else:
        st["c2"] = {"by": staff["name"], "at": time.time(), "mode": "approved" if action == "approve" else "overridden", "reason": reason}
        text = "Approved at Check 2" if action == "approve" else f"Overrode at Check 2: {reason}"
    with _con() as con:
        _save(con, username, st)
        log(username, staff["name"], text, con)
    write_reports(username)


def rerun(staff, username):
    """Read the same files again at Check 2 or Check 3 and replace the report. A Check 2 decision was made on the old report, so it is cleared and the case waits at Check 2."""
    with _con() as con:
        st = _state(con, username)
    if st is None:
        raise accounts.Refused("No such case.")
    stage = _stage(_json(username, "intake_check.json"), _json(username, "agent_results.json"), st)
    if stage not in ("check2", "check3"):
        raise accounts.Refused("The agents can be re-run at Check 2 or Check 3 only.")
    _need(staff, stage)
    import run_case
    run_case.main(None, name=username, user_label=customer_name(username))
    cleared = st.pop("c2", None) is not None
    (accounts.OUTPUTS / username / f"{username} report.pdf").unlink(missing_ok=True)  # the customer's report was based on the old result
    with _con() as con:
        _save(con, username, st)
        log(username, staff["name"], f"Re-ran the agents at {stage.replace('check', 'Check ')}" + ("; the Check 2 decision was cleared" if cleared else ""), con)
    write_reports(username)


def check3(staff, username):
    _need(staff, "check3")
    st = _open(username, "check3")
    if _unresolved_blocker(_json(username, "agent_results.json"), st):
        raise accounts.Refused("Hand-off is blocked while a BLOCKER stands.")
    st["handoff"] = {"by": staff["name"], "at": time.time()}
    with _con() as con:
        _save(con, username, st)
        log(username, staff["name"], "Marked as handed to the filing team", con)
