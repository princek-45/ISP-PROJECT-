"""Case state for the two portals: where each customer's case stands, what staff confirmed, and the activity log.

One case per customer account. The agents' output lives in outputs/<username>/ (run_case.py); this module
adds the human side: Check 1 (confirm facts), Check 2 (review, approve or override), Check 3 (hand-off).
Stored in accounts.db next to the accounts. All case data is synthetic. PreFile never files: Check 3 only
records that a person handed the case to the filing team.
"""
import json
import re
import sys
import time
from datetime import date
from pathlib import Path

import accounts

sys.path.insert(0, str(Path(__file__).parent.parent / "intake agent"))
from fields import AMOUNT_FIELDS, CRITICAL, DATE_FIELDS  # noqa: E402

# (label shown, word the file name must contain)
REQUIRED = [("Loan agreement", "loan"), ("Sanction letter", "sanction"), ("Account statement", "statement"),
            ("Recall notice", "recall"), ("NeSL record (Form D)", "nesl")]
# Not needed to run the check, but the agents (rules R4, R6, R7) mark the case CANNOT BE FILED without them
OPTIONAL = [("Form 2 consent (resolution professional)", "consent"), ("Fee receipt (Rs 25,000)", "fee"),
            ("Authority letter for the signatory", "authority")]
CHECK_ROLES = {"check1": {"officer", "admin"}, "check2": {"legal", "admin"}, "check3": {"signatory", "admin"}}
RANK = {"READY": 0, "WARNING": 1, "BLOCKER": 2}
DENIED = "DENIED AT CHECK 1"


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
        log(username, name, "Customer ran the check", con)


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


def _shown(field, value):
    if value is None:
        return None
    if field in DATE_FIELDS:
        try:
            return date.fromisoformat(value).strftime("%d %b %Y").lstrip("0")
        except ValueError:
            return value
    if field in AMOUNT_FIELDS and str(value).isdigit():
        s = str(int(value))
        head, tail = s[:-3], s[-3:]
        head = re.sub(r"(\d)(?=(\d\d)+$)", r"\1,", head)
        return "Rs " + (head + "," if head else "") + tail
    return value


def _facts(sheet, st):
    """The five critical facts: the best value found, its source, and what staff did with it."""
    out = []
    for field in CRITICAL:
        found = [f for f in (sheet or {}).get("facts", []) if f["field"] == field and f["value"] is not None]
        best = next((f for f in found if f["confidence"] == "high"), found[0] if found else None)
        mine = st.get("facts", {}).get(field)
        if mine and mine["status"] == "unknown":
            value = None
        else:
            value = mine["value"] if mine and mine.get("value") is not None else (best["value"] if best else None)
        status = mine["status"] if mine else ("to_confirm" if best else "missing")
        out.append({"field": field, "value": value, "shown": _shown(field, value), "status": status,
                    "document": best["document"] if best else None, "page": best["page"] if best else None,
                    "quote": best["quote"] if best else None})
    return out


def _stage(res, st):
    if not res:
        return "upload"
    if res["path"] == DENIED or st.get("denied"):
        return "denied"
    if "c1" not in st:
        return "check1"
    if "c2" not in st:
        return "check2"
    return "check3" if "handoff" not in st else "done"


def _unresolved_blocker(res, st):
    return bool(res) and res["overall"] == "BLOCKER" and st.get("c2", {}).get("mode") != "overridden"


def _later_agents(res):
    return [a for a in res["agents"] if a["agent"] in ("Routing (Eligibility)", "Consistency", "Limitation") and a["result"] in RANK]


def _check2_chip(res, st):
    if "c2" in st:
        return "READY" if st["c2"]["mode"] == "approved" else "OVERRIDDEN"
    if not res or _stage(res, st) in ("upload", "denied", "check1"):
        return None
    return max((a["result"] for a in _later_agents(res)), key=RANK.get, default=None)


def _overall_text(stage, res, st, ndocs):
    if stage == "upload":
        return "Documents incomplete" if ndocs < len(REQUIRED) else "Ready to run the check"
    if stage == "denied":
        if st.get("denied"):
            return "Denied by staff at Check 1"
        return "Denied: missing critical fact"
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
    stage = _stage(res, st)
    c1 = None if stage in ("upload", "check1") else ("BLOCKER" if stage == "denied" else "READY")
    return {"username": username, "case_no": case_no, "customer": name, "stage": stage, "check1": c1,
            "check2": _check2_chip(res, st), "overall": _overall_text(stage, res, st, nd), "updated": updated,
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
    res, sheet = _json(username, "agent_results.json"), _json(username, "fact_sheet.json")
    outputs = accounts.list_files(username, "outputs")
    stage = _stage(res, st)
    return {"username": username, "case_no": row["case_no"], "customer": row["name"], "updated": row["updated"], "stage": stage,
            "overall": res["overall"] if res else None, "path": res["path"] if res else None, "agents": res["agents"] if res else [],
            "facts": _facts(sheet, st), "c1": st.get("c1"), "c2": st.get("c2"), "handoff": st.get("handoff"),
            "denied": bool(st.get("denied")), "blocker_stands": _unresolved_blocker(res, st), "docs": docs(username), "extras": extras(username),
            "report": next((f for f in outputs if f.lower().endswith(".pdf")), None), "activity": activity(username)}


# ---------------- what the customer may see: their own case, in plain words ----------------
def plain(reason):
    return re.split(r" (?:Illustrative|Read by OCR|Not read:)", reason)[0]


def customer_view(user):
    username = user["username"]
    with _con() as con:
        row = con.execute("SELECT case_no, updated FROM case_state WHERE username=?", (username,)).fetchone()
        st = (_state(con, username) or {}) if row else {}
    res = _json(username, "agent_results.json")
    stage = _stage(res, st) if row else "upload"
    facts = _facts(_json(username, "fact_sheet.json"), st) if res else []
    outputs = accounts.list_files(username, "outputs")
    banner = None
    if stage == "denied":
        missing = [f["field"] for f in facts if f["value"] is None]
        banner = {"tone": "red", "title": "We could not find " + (", ".join(m.replace("_", " ") for m in missing) if missing else "a key fact"),
                  "text": "The case cannot move to legal review until this is supplied. Your bank team will contact you, or you can upload a corrected document."}
    elif res and res["overall"] == "BLOCKER":
        banner = {"tone": "red", "title": "A problem needs your bank team",
                  "text": "The agents found something that must be settled before the case can move on. Your bank team will contact you."}
    elif res and res["overall"] == "WARNING":
        banner = {"tone": "amber", "title": "A few points need a closer look", "text": "Your bank team will review them. You do not need to do anything."}
    elif res:
        waiting = {"check1": "waiting for the bank officer to confirm the facts", "check2": "waiting for legal review",
                   "check3": "ready for hand-off by the bank", "done": "handed to the filing team by the bank"}.get(stage, "")
        banner = {"tone": "green", "title": "No problems found so far", "text": f"Your case is {waiting}. You do not need to do anything."}
    return {"case_no": row["case_no"] if row else None, "updated": row["updated"] if row else None, "stage": stage,
            "docs": docs(username), "extras": extras(username),
            "agents": [{"agent": a["agent"].split(" (")[0], "result": a["result"], "text": plain(a["reason"])} for a in (res["agents"] if res else [])],
            "facts": [{"field": f["field"], "found": f["value"] is not None} for f in facts], "banner": banner,
            "outputs": outputs}


# ---------------- staff actions ----------------
def _need(staff, check):
    if staff["role"] not in CHECK_ROLES[check]:
        raise accounts.Refused("Your role cannot do this check.")


def _open(username, stage):
    with _con() as con:
        st = _state(con, username)
    if st is None:
        raise accounts.Refused("No such case.")
    res = _json(username, "agent_results.json")
    if _stage(res, st) != stage:
        raise accounts.Refused("This case is not at that step.")
    return st


def _clean_value(field, value):
    value = str(value).strip()
    ok = (re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) and _is_date(value)) if field in DATE_FIELDS else \
        value.isdigit() if field in AMOUNT_FIELDS else re.fullmatch(r"[A-Za-z0-9._/-]{1,40}", value)
    if not ok:
        raise accounts.Refused("Dates look like 2024-06-30, amounts are digits only (4280000), account numbers use letters, digits and - / .")
    return value


def _is_date(v):
    try:
        date.fromisoformat(v)
        return True
    except ValueError:
        return False


def check1(staff, username, field, action, value=None):
    _need(staff, "check1")
    st = _open(username, "check1")
    if field not in CRITICAL or action not in ("confirm", "edit", "unknown"):
        raise accounts.Refused("Bad request.")
    current = next(f for f in detail(username)["facts"] if f["field"] == field)
    facts = st.setdefault("facts", {})
    if action == "unknown":
        st["denied"] = True
        facts[field] = {"status": "unknown", "value": None}
        text = f"{staff['name']} left {field} UNKNOWN. Case denied at Check 1"
    elif action == "edit":
        facts[field] = {"status": "edited", "value": _clean_value(field, value)}
        text = f"{staff['name']} edited {field}"
    else:
        if current["value"] is None:
            raise accounts.Refused("There is nothing to confirm. Leave it UNKNOWN to deny the case.")
        facts[field] = {"status": "confirmed", "value": current["value"]}
        text = f"{staff['name']} confirmed {field}"
    if not st.get("denied") and all(facts.get(f, {}).get("status") in ("confirmed", "edited") for f in CRITICAL):
        st["c1"] = {"by": staff["name"], "at": time.time()}
        text += ". All five facts confirmed, Check 1 done"
    with _con() as con:
        _save(con, username, st)
        log(username, staff["name"], text, con)


def check2(staff, username, action, reason=""):
    _need(staff, "check2")
    st = _open(username, "check2")
    res = _json(username, "agent_results.json")
    reason = str(reason).strip()[:500]
    if action == "approve":
        if res["overall"] == "BLOCKER":
            raise accounts.Refused("A BLOCKER stands. Override it with a written reason, or leave the case.")
    elif action == "override":
        if len(reason) < 5:
            raise accounts.Refused("Write the reason for the override.")
    else:
        raise accounts.Refused("Bad request.")
    st["c2"] = {"by": staff["name"], "at": time.time(), "mode": "approved" if action == "approve" else "overridden", "reason": reason}
    with _con() as con:
        _save(con, username, st)
        log(username, staff["name"], "Approved at Check 2" if action == "approve" else f"Overrode at Check 2: {reason}", con)


def check3(staff, username):
    _need(staff, "check3")
    st = _open(username, "check3")
    if _unresolved_blocker(_json(username, "agent_results.json"), st):
        raise accounts.Refused("Hand-off is blocked while a BLOCKER stands.")
    st["handoff"] = {"by": staff["name"], "at": time.time()}
    with _con() as con:
        _save(con, username, st)
        log(username, staff["name"], "Marked as handed to the filing team", con)
