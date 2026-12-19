"""Run the PreFile agents on one uploaded case and write the outputs.

  py run_case.py 1        reads uploads/case 1, writes outputs/case 1

Writes into outputs/case N:  fact_sheet.json, agent_results.json, "case N report.pdf".
Records the report in case-desk.db when the case is registered there.

HONEST LABELS (they are repeated inside every output):
  * Intake uses the project's real verification code (intake.build_sheet) but a rule-based stand-in
    reader instead of the model, because no ANTHROPIC_API_KEY is set. It is NOT live AI output.
  * Routing, Consistency, Limitation and Report are the demo's illustrative logic, not built agents
    and not legal advice. The sourced rules sheet is still pending.
All case data is synthetic.
"""
import html
import json
import re
import sqlite3
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))  # the project root holds intake.py and fields.py
import intake  # noqa: E402
from fields import CRITICAL, FIELDS  # noqa: E402
from make_db import print_pdf  # noqa: E402

DB = HERE / "case-desk.db"
RANK = {"READY": 0, "WARNING": 1, "BLOCKER": 2}
READER = "rule-based stand-in for the model (not live AI output); real verification code"
NOTE_ILLUSTRATIVE = "illustrative demo logic, not a built agent, not legal advice"
MONTHS = intake.MONTHS


# ---------------- Intake: stand-in reader + the project's real verification ----------------
def iso(text):
    d, m, y = text.split()
    return f"{int(y):04d}-{MONTHS.index(m) + 1:02d}-{int(d):02d}"


DATE = r"(\d{1,2} [A-Z][a-z]+ \d{4})"
# (field, regex on a page's text, value of a match, only for documents whose name contains)
PATTERNS = [
    ("loan_account_number", r"Loan account number: (\S+)", lambda m: m.group(1), ""),
    ("default_date", rf"Date of default: {DATE}", lambda m: iso(m.group(1)), ""),
    ("claim_amount", r"Amount in default(?: as on \d{1,2} [A-Z][a-z]+ \d{4})?: Rs\. ([\d,]+)", lambda m: m.group(1).replace(",", ""), ""),
    ("nesl_record_date", rf"Record date on NeSL: {DATE}", lambda m: iso(m.group(1)), ""),
    ("npa_date", rf"classified as NPA on {DATE}", lambda m: iso(m.group(1)), ""),
    ("recall_notice_date", rf"Date: {DATE}", lambda m: iso(m.group(1)), "recall"),
    ("borrower_name", r"Debtor: ([^\n]+)", lambda m: m.group(1).strip(), ""),
    ("lender_name", r"Creditor: ([^\n]+)", lambda m: m.group(1).strip(), ""),
    ("sanctioned_amount", r"term loan of Rs\. ([\d,]+)", lambda m: m.group(1).replace(",", ""), "sanction"),
    ("nesl_form_c_present", r"Form C submitted by[^\n]+", lambda m: "true", ""),
    ("affidavit_present", r"(?i)draft affidavit[^\n]*", lambda m: "true", ""),
]


def stand_in_reader(pages):
    found = []
    for doc, texts in pages.items():
        for n, text in enumerate(texts, 1):
            for field, rx, value, only in PATTERNS:
                if only and only not in doc.lower():
                    continue
                for m in re.finditer(rx, text, re.I if rx.startswith("(?i)") else 0):
                    found.append({"field": field, "value": value(m), "document": doc, "page": n,
                                  "quote": " ".join(m.group(0).split())})
    return found


# ---------------- the other four agents: the demo's illustrative logic, in Python ----------------
def is_unknown(f):
    return f.get("status") == "UNKNOWN"


def good(facts, field):
    return [f for f in facts if f["field"] == field and f["value"] is not None
            and f["confidence"] == "high" and not is_unknown(f)]


def conflicts(facts):
    seen = {}
    for f in facts:
        if f["value"] is not None:
            seen.setdefault(f["field"], set()).add(f["value"])
    return [k for k, v in seen.items() if len(v) > 1]


def run_intake(facts):
    unknown = sorted({f["field"] for f in facts if is_unknown(f)}, key=FIELDS.index)
    if unknown:
        return "BLOCKER", "Missing or unverified critical field: " + ", ".join(unknown) + "."
    low = [f for f in facts if f["confidence"] == "low" and f["value"] is not None]
    if low:
        return "WARNING", f"{len(low)} fact(s) need the officer to confirm in Check 1."
    return "READY", "All five critical fields have a verified source quote."


def run_routing(facts):
    need = ["lender_name", "borrower_name", "nesl_form_c_present"]
    miss = [n for n in need if not good(facts, n)]
    if miss:
        return "BLOCKER", "Not found or not verified: " + ", ".join(miss) + "."
    if not good(facts, "affidavit_present"):
        return "WARNING", "No draft affidavit found in the file. Officer to confirm it exists."
    return "READY", "Applicant, debtor, draft affidavit and NeSL Form C are present."


def run_consistency(facts):
    c = conflicts(facts)
    crit = [k for k in c if k in CRITICAL]
    if crit:
        return "BLOCKER", "Critical field has conflicting values across documents: " + ", ".join(crit) + "."
    if c:
        return "WARNING", "Conflicting values: " + ", ".join(c) + "."
    claim, sanc = good(facts, "claim_amount"), good(facts, "sanctioned_amount")
    if claim and sanc and int(claim[0]["value"]) > int(sanc[0]["value"]):
        return "WARNING", "Claim amount is larger than the sanctioned amount. Officer to confirm."
    return "READY", "No conflicts found between documents."


def run_limitation(facts, today):
    if "default_date" in conflicts(facts):
        return "BLOCKER", "Default date has conflicting values. Cannot count from it."
    d = good(facts, "default_date")
    if not d:
        return "BLOCKER", "No verified default date, so no limitation date can be worked out."
    start = date.fromisoformat(d[0]["value"])
    try:
        end = start.replace(year=start.year + 3)
    except ValueError:  # 29 February
        end = start.replace(year=start.year + 3, day=28)
    note = " Illustrative 3-year rule from the NeSL default date. Acknowledgments are not applied. The sourced rules sheet is pending."
    left = (end - today).days
    if left < 0:
        return "BLOCKER", f"Period would have ended on {end} ({-left} days ago)." + note
    return "READY", f"Period ends {end} ({left} days left)." + note


def worst(results):
    return max((r for r in results), key=RANK.get)


# ---------------- the whole process for one case ----------------
def process(folder, today):
    pages = intake.read_case(folder)
    assert pages, f"no PDFs in {folder}"
    sheet = intake.build_sheet(stand_in_reader(pages), pages)
    facts = sheet["facts"]
    results = []

    def add(agent, built, outcome):
        results.append({"agent": agent, "result": outcome[0], "reason": outcome[1],
                        "status": "real verification code, stand-in reader" if built else NOTE_ILLUSTRATIVE})

    add("Intake", True, run_intake(facts))
    if results[0]["result"] == "BLOCKER":  # missing critical data: the officer denies the case at Check 1
        path = "DENIED AT CHECK 1"
        overall = "BLOCKER"
        for a in ("Routing (Eligibility)", "Consistency", "Limitation"):
            results.append({"agent": a, "result": "NOT RUN", "reason": "Case denied at Check 1, so it is not passed on.", "status": ""})
    else:
        add("Routing (Eligibility)", False, run_routing(facts))
        add("Consistency", False, run_consistency(facts))
        add("Limitation", False, run_limitation(facts, today))
        overall = worst(r["result"] for r in results)
        path = {"READY": "READY FOR OFFICER REVIEW"}.get(overall, overall)
    results.append({"agent": "Report", "result": overall, "reason": "Collected the results above. Adds no facts.",
                    "status": NOTE_ILLUSTRATIVE})
    return sheet, results, overall, path


# ---------------- the report PDF ----------------
def esc(s):
    return html.escape(str(s))


def chip(v):
    cls = {"BLOCKER": "r", "WARNING": "a", "READY": "g", "high": "g", "low": "a", "NOT RUN": "n"}.get(v, "n")
    return f'<span class="chip {cls}">{esc(v)}</span>'


NEXT_STEP = {
    "Intake": "Ask the user for the missing or unclear document. The case waits at Check 1 until every critical field is found.",
    "Routing (Eligibility)": "Ask the user for the missing item named above (for example the draft affidavit) or have the legal officer confirm it is not needed.",
    "Consistency": "Ask the user which value is correct. The legal officer records the answer in Check 2, or overrides with a written reason.",
    "Limitation": "Have the legal officer confirm the date and the rule that applies. No filing should rely on this illustrative date.",
}


def report_html(case_name, user, results, sheet, overall, path, today):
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
<div class="warn"><b>How this report was made.</b> Intake used the project's real verification code, but a rule-based stand-in reader replaced the model (no API key was set), so this is not live AI output. Routing, Consistency, Limitation and Report are illustrative demo logic, not built agents, and not legal advice. The sourced rules sheet is pending.</div>
<div class="overall {tone}">{esc(path)}<small>This is not a decision to file. People decide and file.</small></div>
<h2>Where the case stands</h2><table>{crow}</table>
<h2>Result of each agent</h2><table><tr><th>Agent</th><th>Result</th><th>Reason</th><th>Basis</th></tr>{rows}</table>
<h2>What to do next</h2><ul>{todo}</ul>
<h2>Facts found, with their source quotes</h2>
<table><tr><th>Field</th><th>Value</th><th>Document</th><th>Page</th><th>Source quote</th><th>Confidence</th></tr>{frows}</table>
</body></html>"""


# ---------------- main ----------------
def main(number, name=None, user_label=None):
    """name: folder under uploads/ and outputs/ (an account's username); default is 'case <number>'."""
    name = name or f"case {number}"
    src, out = HERE / "uploads" / name, HERE / "outputs" / name
    if not src.is_dir():
        return f"No folder {src}. Uploads are named 'case 1', 'case 2', ..."
    today = date.today()
    sheet, results, overall, path = process(src, today)
    out.mkdir(parents=True, exist_ok=True)  # never emptied
    (out / "fact_sheet.json").write_text(json.dumps(sheet, indent=2), encoding="utf-8")
    doc = {"case": name, "checked_on": str(today), "overall": overall, "path": path, "reader": READER,
           "agents": results, "synthetic": True}
    (out / "agent_results.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")

    user, case_id = user_label or "the user", None
    con = sqlite3.connect(DB) if DB.exists() else None
    if con:
        row = con.execute("SELECT c.case_id, u.name, u.organisation FROM cases c JOIN users u USING(user_id) WHERE c.folder=?", (name,)).fetchone()
        if row:
            case_id, user = row[0], f"{row[1]}, {row[2]}"
    pdf = out / f"{name} report.pdf"
    ok = print_pdf(report_html(name, user, results, sheet, overall, path, today), pdf)
    if con and case_id:
        con.execute("DELETE FROM reports WHERE case_id=?", (case_id,))  # a re-run replaces the old record
        con.execute("INSERT INTO reports (case_id,generated_on,overall_result,reader,report_path,fact_sheet_path,results_path) VALUES (?,?,?,?,?,?,?)",
                    (case_id, str(today), path, READER, f"outputs/{name}/{pdf.name}", f"outputs/{name}/fact_sheet.json", f"outputs/{name}/agent_results.json"))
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
