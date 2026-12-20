"""Run the PreFile agents on one uploaded case and write the outputs.

  py run_case.py 1        reads uploads/case 1, writes outputs/case 1

Writes into outputs/case N:  intake_check.json, agent_results.json, "case N staff report.pdf" (staff only).
Records the report in case-desk.db when the case is registered there.

Flow: the customer sends the case (send() writes intake_check.json: are the files there?). The officer approves
Check 1 in the portal; only then main() runs Route, Consistency, Limitation and Report.

HONEST LABELS (they are repeated inside every output):
  * Intake only checks that the files are there; it never reads inside them. Route, Consistency and Limitation read
    inside the files. Code decides; a model, when GEMINI_API_KEY is set, only proposes facts that code then verifies.
    Without a key a rule-based reader is used and fields it cannot read stay UNKNOWN.
  * The rules R1 to R9 are DEMO values, not verified by an advocate, and not legal advice.
All case data is synthetic.
"""
import json
import os
import sqlite3
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))  # the ibc agents
sys.path.insert(0, str(HERE.parent / "intake agent"))  # the Intake agent: intake.py, fields.py, and the reader for every file format
from make_db import print_pdf  # noqa: E402
import accounts  # noqa: E402
import reports  # noqa: E402
from ibc.files import files_check  # noqa: E402
from ibc.live import run_folder  # noqa: E402

DB = HERE / "case-desk.db"
RANK = {"READY": 0, "WARNING": 1, "BLOCKER": 2}


# ---------------- Intake: are the files there? ----------------
def intake_row(check):
    miss, opt = check["missing_required"], check["missing_optional"]
    if miss:
        return {"agent": "Intake", "result": "BLOCKER", "reason": "Missing documents: " + ", ".join(miss) + ".", "status": "file check only; reads nothing inside the files"}
    note = f" Not supplied (the case cannot be filed without them): {', '.join(opt)}." if opt else ""
    return {"agent": "Intake", "result": "WARNING" if opt else "READY", "status": "file check only; reads nothing inside the files",
            "reason": f"All {sum(1 for d in check['docs'] if d['required'])} required documents are present.{note}"}


def send(name):
    """The customer sends the case for checking: Intake counts the files. Nothing is read. Returns the file check."""
    src, out = accounts.UPLOADS / name, accounts.OUTPUTS / name
    check = files_check(src)
    out.mkdir(parents=True, exist_ok=True)
    for stale in ("agent_results.json", "fact_sheet.json", *[p.name for p in out.glob("* report.pdf")]):  # an earlier run's results
        (out / stale).unlink(missing_ok=True)
    (out / "intake_check.json").write_text(json.dumps({**check, "checked_on": str(date.today())}, indent=2), encoding="utf-8")
    return check


def worst(results):
    return max((r for r in results), key=RANK.get)


# ---------------- the whole process for one case ----------------
ROWS = (("route", "Routing (Eligibility)"), ("consistency", "Consistency"), ("limitation", "Limitation"), ("report", "Report"))


def row_result(a):
    if a["verdict"] == "NOT CHECKED":
        return "NOT RUN"
    return "BLOCKER" if a["blockers"] else "WARNING" if a["warnings"] else "READY"


def row_reason(a):
    if a["verdict"] == "NOT CHECKED":
        return a["headline"]
    text = "; ".join(d["defect"] for d in (a.get("merged") or a["defects"]) if d["level"] == "BLOCKER") or a["headline"]
    return f"{a['verdict']}. {a.get('explanation') or text}"


def process(folder, today):
    """Intake's file check, then (once the files are all there) the four agents. Called after the officer approves Check 1."""
    model = "gemini" if os.environ.get("GEMINI_API_KEY") else "rules"
    check = files_check(folder)
    results = [intake_row(check)]
    if check["missing_required"]:
        for a in ("Routing (Eligibility)", "Consistency", "Limitation"):
            results.append({"agent": a, "result": "NOT RUN", "reason": "Required documents are missing, so nothing is passed on.", "status": ""})
        results.append({"agent": "Report", "result": "BLOCKER", "reason": "Collected the results above. Adds no facts.", "status": ""})
        return {**check, "reader": "none"}, results, "BLOCKER", "DOCUMENTS MISSING", None
    _, _, ibc, log = run_folder(folder, today, "approved", model)
    reader = "AI reader (Gemini) inside each agent, checked by code" if model == "gemini" else "rule-based reader (no AI key), unstated fields stay UNKNOWN"
    basis = "built agent (rules R1 to R9, DEMO values); code decides; " + reader
    for key, label in ROWS:
        a = ibc[key]
        results.append({"agent": label, "result": row_result(a), "reason": row_reason(a), "status": basis})
    overall = worst(r["result"] for r in results if r["result"] != "NOT RUN")
    path = {"READY": "READY FOR OFFICER REVIEW"}.get(overall, overall)
    return {**check, "reader": reader}, results, overall, path, ibc


# ---------------- main ----------------
def main(number, name=None, user_label=None):
    """name: folder under uploads/ and outputs/ (an account's username); default is 'case <number>'."""
    name = name or f"case {number}"
    src, out = accounts.UPLOADS / name, accounts.OUTPUTS / name
    if not src.is_dir():
        return f"No folder {src}. Uploads are named 'case 1', 'case 2', ..."
    today = date.today()
    sheet, results, overall, path, ibc = process(src, today)
    out.mkdir(parents=True, exist_ok=True)  # never emptied
    (out / "intake_check.json").write_text(json.dumps({**sheet, "checked_on": str(today)}, indent=2), encoding="utf-8")
    doc = {"case": name, "checked_on": str(today), "overall": overall, "path": path, "reader": sheet["reader"],
           "agents": results, "ibc": ibc, "synthetic": True}
    (out / "agent_results.json").write_text(json.dumps(doc, indent=2, default=str), encoding="utf-8")

    user, case_id = user_label or "the user", None
    con = sqlite3.connect(DB) if DB.exists() else None
    if con:
        row = con.execute("SELECT c.case_id, u.name, u.organisation FROM cases c JOIN users u USING(user_id) WHERE c.folder=?", (name,)).fetchone()
        if row:
            case_id, user = row[0], f"{row[1]}, {row[2]}"
    pdf = out / f"{name} staff report.pdf"  # staff only; the customer's short report is written after Check 2 (cases.write_reports)
    ok = print_pdf(reports.staff_html(name, user, doc, sheet, [], today), pdf)
    if con and case_id:
        con.execute("DELETE FROM reports WHERE case_id=?", (case_id,))  # a re-run replaces the old record
        con.execute("INSERT INTO reports (case_id,generated_on,overall_result,reader,report_path,fact_sheet_path,results_path) VALUES (?,?,?,?,?,?,?)",
                    (case_id, str(today), path, sheet["reader"], f"outputs/{name}/{pdf.name}", f"outputs/{name}/intake_check.json", f"outputs/{name}/agent_results.json"))
        con.execute("UPDATE cases SET status='checked' WHERE case_id=?", (case_id,))
        con.commit()
    if con:
        con.close()
    lines = [f"{name}: {path}"] + [f"  {r['agent']:<22} {r['result']:<8} {r['reason'][:70]}" for r in results]
    lines.append(f"  outputs written to {out} (report pdf: {'ok' if ok else 'FAILED'})")
    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].isdigit():
        sys.exit("Usage: py run_case.py <case number>   e.g. py run_case.py 1")
    print(main(sys.argv[1]))
