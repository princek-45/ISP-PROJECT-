"""Run the PreFile agents on one uploaded case and write the outputs.

  py run_case.py 1        reads uploads/case 1, writes outputs/case 1

Writes into outputs/case N:  fact_sheet.json, agent_results.json, "case N report.pdf".
Records the report in case-desk.db when the case is registered there.

HONEST LABELS (they are repeated inside every output):
  * Intake and the four ibc agents (Routing, Consistency, Limitation, Report) are the built agents. Code decides;
    a model, when GEMINI_API_KEY is set, only proposes facts that code then verifies. Without a key a rule-based
    reader is used and fields it cannot read stay UNKNOWN.
  * The rules R1 to R9 are DEMO values, not verified by an advocate, and not legal advice.
All case data is synthetic.
"""
import html
import json
import os
import sqlite3
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))  # the ibc agents
sys.path.insert(0, str(HERE.parent / "intake agent"))  # the Intake agent: intake.py, fields.py, and the reader for every file format
from fields import CRITICAL, FIELDS  # noqa: E402
from make_db import print_pdf  # noqa: E402
import accounts  # noqa: E402
from ibc.live import read_sheet, run_folder  # noqa: E402

DB = HERE / "case-desk.db"
RANK = {"READY": 0, "WARNING": 1, "BLOCKER": 2}


# ---------------- the other four agents: the demo's illustrative logic, in Python ----------------
def is_unknown(f):
    return f.get("status") == "UNKNOWN"


def run_intake(facts):
    unknown = sorted({f["field"] for f in facts if is_unknown(f)}, key=FIELDS.index)
    if unknown:
        return "BLOCKER", "Missing or unverified critical field: " + ", ".join(unknown) + "."
    low = [f for f in facts if f["confidence"] == "low" and f["value"] is not None]
    if low:
        return "WARNING", f"{len(low)} fact(s) need the officer to confirm in Check 1."
    return "READY", "All five critical fields have a verified source quote."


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
    model = "gemini" if os.environ.get("GEMINI_API_KEY") else "rules"
    sheet = read_sheet(folder, model)
    facts = sheet["facts"]
    results = []
    outcome = run_intake(facts)
    note = ""
    if sheet["unreadable"]:
        note += " Not read: " + "; ".join(f"{n} ({why})" for n, why in sheet["unreadable"].items()) + "."
    if sheet["ocr_files"]:
        note += " Read by OCR, which can misread, so the officer checks the original: " + ", ".join(sheet["ocr_files"]) + "."
    results.append({"agent": "Intake", "result": outcome[0], "reason": outcome[1] + note, "status": "real verification code; " + sheet["reader"]})
    if results[0]["result"] == "BLOCKER":  # missing critical data: the officer denies the case at Check 1
        for a in ("Routing (Eligibility)", "Consistency", "Limitation"):
            results.append({"agent": a, "result": "NOT RUN", "reason": "Case denied at Check 1, so it is not passed on.", "status": ""})
        results.append({"agent": "Report", "result": "BLOCKER", "reason": "Collected the results above. Adds no facts.", "status": ""})
        return sheet, results, "BLOCKER", "DENIED AT CHECK 1", None
    # Check 1 is confirmed by the officer in the portal; the agents run ahead of it on the unconfirmed sheet
    _, _, ibc, log = run_folder(folder, today, "approved", model, sheet=sheet)
    basis = ("built agent (rules R1 to R9, DEMO values); code decides" +
             ("; AI reader verified by code" if model == "gemini" else "; no AI reader here (no key), unstated fields are UNKNOWN"))
    for key, label in ROWS:
        a = ibc[key]
        results.append({"agent": label, "result": row_result(a), "reason": row_reason(a), "status": basis})
    overall = worst(r["result"] for r in results if r["result"] != "NOT RUN")
    path = {"READY": "READY FOR OFFICER REVIEW"}.get(overall, overall)
    return sheet, results, overall, path, ibc


# ---------------- the report PDF ----------------
def esc(s):
    return html.escape(str(s))


def chip(v):
    cls = {"BLOCKER": "r", "WARNING": "a", "READY": "g", "high": "g", "low": "a", "NOT RUN": "n"}.get(v, "n")
    return f'<span class="chip {cls}">{esc(v)}</span>'


NEXT_STEP = {
    "Intake": "Ask the user for the missing or unclear document. The case waits at Check 1 until every critical field is found.",
    "Routing (Eligibility)": "Ask the user for the missing item named above (for example the registered office city, the bench, or a Form 2 consent), or have the legal officer confirm it.",
    "Report": "Ask the user for the missing documents named above. An Advocate decides anything the paperwork cannot fix.",
    "Consistency": "Ask the user which value is correct. The legal officer records the answer in Check 2, or overrides with a written reason.",
    "Limitation": "Have the legal officer confirm the date and the rule that applies. No filing should rely on this illustrative date.",
}


def report_html(case_name, user, results, sheet, overall, path, today, ibc=None):
    said = (ibc or {}).get("report", {}).get("explanation")
    summary = (f'<h2>In plain words</h2><p>{esc(said)}</p><p class="small">Worded by the AI. Code checked that every number in it is in the findings below. '
               'It decides nothing.</p>') if said else ""
    rows = "".join(f"<tr><td><b>{esc(r['agent'])}</b></td><td>{chip(r['result'])}</td><td>{esc(r['reason'])}</td>"
                   f"<td class='small'>{esc(r['status'])}</td></tr>" for r in results)
    facts = [f for f in sheet["facts"] if f["value"] is not None or f["field"] in CRITICAL]
    frows = "".join(
        f"<tr><td>{esc(f['field'])}{' <span class=crit>critical</span>' if f['field'] in CRITICAL else ''}</td>"
        f"<td>{esc(f['value'] if f['value'] is not None else 'UNKNOWN')}</td><td>{esc(f['document'] or '')}</td>"
        f"<td>{esc(f['page'] or '')}</td><td>{esc(f['quote'] or '')}</td><td>{chip(f['confidence'])}</td></tr>" for f in facts)
    todo = [f"<li><b>{esc(r['agent'])}.</b> {esc(NEXT_STEP[r['agent']])}</li>"
            for r in results if r["agent"] in NEXT_STEP and r["result"] in ("BLOCKER", "WARNING")]
    todo = "".join(todo) or "<li>Nothing to fix. The officers still do Check 1 to Check 3.</li>"
    tone = {"BLOCKER": "r", "WARNING": "a"}.get(overall, "g")
    checks = {
        "Check 1": "Officer confirms the five critical facts." if path != "DENIED AT CHECK 1" else "DENIED. The case stops here.",
        "Check 2": "Legal officer approves or overrides." if path != "DENIED AT CHECK 1" else "Not reached.",
        "Check 3": ("Not reached." if path == "DENIED AT CHECK 1" else
                    "Authorised signatory. Hand-off is blocked while a BLOCKER stands, unless overridden with a reason." if overall == "BLOCKER"
                    else "Authorised signatory hands the case to the filing team."),
    }
    files_note = ""
    if sheet.get("unreadable") or sheet.get("ocr_files"):
        li = [f"<li><b>Read by OCR (may contain misreads):</b> {esc(n)}</li>" for n in sheet.get("ocr_files", [])]
        li += [f"<li><b>Not read:</b> {esc(n)}. {esc(why)}.</li>" for n, why in sheet.get("unreadable", {}).items()]
        files_note = f'<div class="warn" style="margin-top:8px"><b>Files that need a person.</b><ul>{"".join(li)}</ul></div>'
    crow = "".join(f"<tr><td><b>{k}</b></td><td>{esc(v)}</td></tr>" for k, v in checks.items())
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{esc(case_name)} report</title><style>
@page{{size:A4;margin:16mm}}body{{font:13px/1.45 system-ui,"Segoe UI",sans-serif;color:#1b2333}}
.tag{{display:inline-block;background:#fff1cf;color:#9a6200;font-weight:700;padding:3px 12px;border-radius:999px;font-size:12px}}
h1{{font-size:26px;margin:10px 0 2px}}h2{{font-size:15px;margin:18px 0 6px;color:#2457d6}}.sub{{color:#667085;margin:0 0 8px}}
table{{border-collapse:collapse;width:100%}}th{{text-align:left;background:#eef1f6;font-size:11px;text-transform:uppercase}}
th,td{{border:1px solid #dfe5f0;padding:5px 8px;vertical-align:top}}.small{{font-size:11px;color:#667085}}
.chip{{display:inline-block;padding:1px 9px;border-radius:999px;font-weight:700;font-size:11px}}
.g{{background:#e3f5e9;color:#17803d}}.a{{background:#fff1cf;color:#9a6200}}.r{{background:#fde4e1;color:#b42318}}.n{{background:#eef1f6;color:#667085}}
.crit{{background:#1b2333;color:#fff;border-radius:6px;padding:0 6px;font-size:10px}}
.overall{{border-radius:10px;padding:12px 16px;font-size:20px;font-weight:800;margin:8px 0}}.overall small{{display:block;font-weight:400;font-size:12px}}
.overall.r{{background:#fde4e1;color:#b42318}}.overall.a{{background:#fff1cf;color:#9a6200}}.overall.g{{background:#e3f5e9;color:#17803d}}
.warn{{border:2px solid #f1d28a;background:#fffaf0;border-radius:10px;padding:8px 12px;font-size:12px}}
ul{{margin:4px 0 0 18px;padding:0}}li{{margin-bottom:4px}}
</style></head><body>
<span class="tag">SYNTHETIC TEST CASE. NOT A REAL BANK FILE.</span>
<h1>Readiness report: {esc(case_name)}</h1>
<p class="sub">Prepared for {esc(user)} &middot; checked on {today}</p>
<div class="warn"><b>How this report was made.</b> Reader: {esc(sheet['reader'])}. Every fact the reader proposes is checked by code against a word-for-word quote. Routing, Consistency, Limitation and Report decide in code using the group's rules R1 to R9, which are DEMO values, not verified by an advocate and not legal advice. The agents ran ahead of Check 1, so the officer must confirm the facts.</div>
{files_note}<div class="overall {tone}">{esc(path)}<small>This is not a decision to file. People decide and file.</small></div>
<h2>Where the case stands</h2><table>{crow}</table>
{summary}<h2>Result of each agent</h2><table><tr><th>Agent</th><th>Result</th><th>Reason</th><th>Basis</th></tr>{rows}</table>
<h2>What to do next</h2><ul>{todo}</ul>
<h2>Facts found, with their source quotes</h2>
<table><tr><th>Field</th><th>Value</th><th>Document</th><th>Page</th><th>Source quote</th><th>Confidence</th></tr>{frows}</table>
</body></html>"""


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
    (out / "fact_sheet.json").write_text(json.dumps(sheet, indent=2), encoding="utf-8")
    doc = {"case": name, "checked_on": str(today), "overall": overall, "path": path, "reader": sheet["reader"],
           "agents": results, "ibc": ibc, "synthetic": True}
    (out / "agent_results.json").write_text(json.dumps(doc, indent=2, default=str), encoding="utf-8")

    user, case_id = user_label or "the user", None
    con = sqlite3.connect(DB) if DB.exists() else None
    if con:
        row = con.execute("SELECT c.case_id, u.name, u.organisation FROM cases c JOIN users u USING(user_id) WHERE c.folder=?", (name,)).fetchone()
        if row:
            case_id, user = row[0], f"{row[1]}, {row[2]}"
    pdf = out / f"{name} report.pdf"
    ok = print_pdf(report_html(name, user, results, sheet, overall, path, today, ibc), pdf)
    if con and case_id:
        con.execute("DELETE FROM reports WHERE case_id=?", (case_id,))  # a re-run replaces the old record
        con.execute("INSERT INTO reports (case_id,generated_on,overall_result,reader,report_path,fact_sheet_path,results_path) VALUES (?,?,?,?,?,?,?)",
                    (case_id, str(today), path, sheet["reader"], f"outputs/{name}/{pdf.name}", f"outputs/{name}/fact_sheet.json", f"outputs/{name}/agent_results.json"))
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
