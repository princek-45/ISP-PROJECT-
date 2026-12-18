"""Build the case desk: case-desk.db, one folder per case in uploads/, and an answer-key PDF per case.

Standard library only. All data is invented: no real bank, person, borrower or loan.
PDFs are printed by the Edge browser already installed on Windows.

Layout:
  case-desk.db               users, categories, cases, case_files, facts, problems, reports
  uploads/case N/            the documents the user handed in
  synthetic case N.pdf       answer key for testing. Not a user document, so it sits outside uploads.
Add a case: add a spec to SPECS and run this file. It never empties uploads/ or outputs/.
"""
import html
import os
import shutil
import sqlite3
import subprocess
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).parent
DB = HERE / "case-desk.db"
UPLOADS = HERE / "uploads"
TODAY = "2026-12-18"
CATEGORY = (1, "Section 7: term loan", "Bank case for a defaulted term loan, to be filed under Section 7 of the IBC.")

# One entry per case. "default" is the Form D line; None means Form D has no date of default.
SPECS = [
    dict(n=1, case_id="SYN-001",
         user=(1, "Rohan Mehta", "Recovery officer", "Synthetic Western Bank", "rohan.mehta@example.com"),
         borrower="Kaveri Spinning Mills Pvt Ltd", lender="Synthetic Western Bank", acct="SYN-TL-2021-0001",
         sanction="40,00,00,000", words="Rupees forty crore", facility="Term loan, Rs 40 crore sanctioned",
         agreement=("10 June 2021", "2021-06-10"), sanction_letter=("28 May 2021", "2021-05-28"),
         repayment="28 quarterly instalments beginning 30 September 2021.",
         due="14 March 2024", default="14 March 2024", form_c="17 March 2024", record=("18 March 2024", "2024-03-18"),
         recall=("16 March 2024", "2024-03-16"), stmt=("30 June 2024", "2024-06-30"),
         claim_formd="41,85,00,000", claim_stmt="41,58,00,000", asof="18 March 2024", npa=("12 June 2024", "2024-06-12"),
         default_iso="2024-03-14",
         expected="Passes Check 1. BLOCKER at Check 2. Hand-off blocked until the legal officer overrides.",
         problems=[
             ("Consistency", "BLOCKER", "claim_amount",
              "The claim amount differs between two documents, both as on 18 March 2024. The digits look swapped.",
              "Form D p.1: Rs. 41,85,00,000. Account statement p.1: Rs. 41,58,00,000.",
              "Check 2", "Bank confirms the right figure; legal officer overrides with a reason"),
             ("Routing (Eligibility)", "WARNING", "draft_affidavit", "No draft affidavit is in the case file.",
              "The five documents in the folder contain no affidavit.",
              "Check 2", "Legal officer confirms whether one is needed and asks the bank for it"),
             ("Limitation", "READY", "default_date",
              "No problem. Time limit worked from the verified default date (illustrative 3-year period, not a checked legal rule).",
              "Default date 14 March 2024, so the illustrative period ends 14 March 2027.",
              "Check 2", "Nobody. Shown so the checklist is complete")],
         notes=["Check 1 passes: all five critical fields were found, so nothing is missing. "
                "A missing field would have denied the case at Check 1 and it would never reach Check 2.",
                "The claim-amount conflict is the planted defect. Check 2 shows it as a BLOCKER.",
                "The overall result is BLOCKER. Even if it were READY, PreFile only says \"ready for officer review\", never \"ready to file\".",
                "The three-year limitation period is the demo's illustration. Real limitation rules would come from the sourced rules sheet, which is not built yet."]),
    dict(n=2, case_id="SYN-002",
         user=(2, "Meera Iyer", "Legal manager", "Synthetic Eastern Finance", "meera.iyer@example.com"),
         borrower="Sundar Agro Foods Pvt Ltd", lender="Synthetic Eastern Finance", acct="SYN-TL-2022-0002",
         sanction="25,00,00,000", words="Rupees twenty-five crore", facility="Term loan, Rs 25 crore sanctioned",
         agreement=("15 March 2022", "2022-03-15"), sanction_letter=("20 February 2022", "2022-02-20"),
         repayment="20 quarterly instalments beginning 30 June 2022.",
         due="10 May 2024", default=None, form_c="12 May 2024", record=("14 May 2024", "2024-05-14"),
         recall=("12 May 2024", "2024-05-12"), stmt=("31 August 2024", "2024-08-31"),
         claim_formd="26,40,00,000", claim_stmt="26,40,00,000", asof="14 May 2024", npa=("8 August 2024", "2024-08-08"),
         default_iso=None,
         expected="DENIED at Check 1: default_date is missing from Form D. Never reaches Check 2 or Check 3.",
         problems=[
             ("Intake", "BLOCKER", "default_date",
              "Form D has no 'Date of default' line, so the default date cannot be verified. The rule takes default_date from Form D only.",
              "Form D p.1 lists debtor, creditor, Form C, amount and record date, but no date of default. "
              "The recall notice mentions an instalment due on 10 May 2024; that is not the NeSL-recorded default date.",
              "Check 1", "Bank asks NeSL for a corrected Form D that states the date of default")],
         notes=["Check 1 denies this case because a critical field is missing. The other agents do not run on it.",
                "Everything else in the file is consistent: one claim amount, a draft Form C, matching account numbers. The missing date is the only planted defect.",
                "Once the bank supplies a corrected Form D, the case can be uploaded again and checked from the start.",
                "A missing field cannot be filled in by hand at Check 1. The officer can only request the document."]),
]

SCHEMA = """
CREATE TABLE categories (category_id INTEGER PRIMARY KEY, name TEXT, description TEXT);
CREATE TABLE users (user_id INTEGER PRIMARY KEY, name TEXT, role TEXT, organisation TEXT, email TEXT);
CREATE TABLE cases (
  case_id TEXT PRIMARY KEY, user_id INTEGER REFERENCES users, category_id INTEGER REFERENCES categories,
  folder TEXT, borrower TEXT, lender TEXT, loan_account TEXT, facility TEXT,
  status TEXT, received_on TEXT, report_sent_on TEXT, expected_path TEXT, note TEXT);
CREATE TABLE case_files (
  file_id INTEGER PRIMARY KEY, case_id TEXT REFERENCES cases, file_name TEXT, doc_type TEXT,
  doc_date TEXT, pages INTEGER, path TEXT);
CREATE TABLE facts (
  fact_id INTEGER PRIMARY KEY, case_id TEXT REFERENCES cases, field TEXT, value TEXT,
  source_doc TEXT, page INTEGER, quote TEXT, status TEXT);
CREATE TABLE reports (
  report_id INTEGER PRIMARY KEY, case_id TEXT REFERENCES cases, generated_on TEXT, overall_result TEXT,
  reader TEXT, report_path TEXT, fact_sheet_path TEXT, results_path TEXT);
CREATE TABLE problems (
  problem_id INTEGER PRIMARY KEY, case_id TEXT REFERENCES cases, agent TEXT, severity TEXT,
  field TEXT, what TEXT, evidence TEXT, caught_at TEXT, who_fixes TEXT);
"""


def esc(s):
    return html.escape("" if s is None else str(s))


# ---------------- printing PDFs with Edge ----------------
def find_edge():
    for p in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"):
        if os.path.exists(p):
            return p
    return shutil.which("msedge")


def print_pdf(page_html, out):
    edge = find_edge()
    if not edge:
        return False
    out.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "page.html"
        page.write_text(page_html, encoding="utf-8")
        subprocess.run([edge, "--headless=new", "--disable-gpu", "--no-first-run",
                        f"--user-data-dir={Path(tmp) / 'profile'}", "--no-pdf-header-footer",
                        f"--print-to-pdf={out}", page.as_uri()], capture_output=True, timeout=90)
        for _ in range(30):  # Edge can finish writing after the command returns
            if out.exists() and out.stat().st_size > 1000:
                return True
            time.sleep(0.5)
    return out.exists()


# ---------------- the documents a spec produces ----------------
def documents(s):
    """[(file name, doc type, ISO date, title, pages)], each page a list of lines."""
    formd = [f"Debtor: {s['borrower']}", f"Creditor: {s['lender']}", f"Form C submitted by {s['lender']} on {s['form_c']}"]
    if s["default"]:
        formd.append(f"Date of default: {s['default']}")
    formd += [f"Amount in default: Rs. {s['claim_formd']}", f"Record date on NeSL: {s['record'][0]}"]
    return [
        ("loan agreement.pdf", "Loan agreement", s["agreement"][1], "LOAN AGREEMENT", [[
            f"This agreement is made on {s['agreement'][0]} between {s['lender']} (the Lender) and {s['borrower']} (the Borrower).",
            f"Loan account number: {s['acct']}",
            f"Facility: Term loan of Rs. {s['sanction']} ({s['words']}).",
            f"Repayment: {s['repayment']}",
            "Event of default: failure to pay any instalment when it falls due.",
            "Signed for the Lender: Authorised signatory (synthetic).",
            "Signed for the Borrower: Director (synthetic)."]]),
        ("sanction letter.pdf", "Sanction letter", s["sanction_letter"][1], "SANCTION LETTER", [[
            f"Date: {s['sanction_letter'][0]}",
            f"To: {s['borrower']}",
            f"We are pleased to sanction a term loan of Rs. {s['sanction']} for the purchase of plant and machinery.",
            "Security: hypothecation of the machinery financed (synthetic).",
            f"Loan account number: {s['acct']}"]]),
        ("account statement.pdf", "Account statement", s["stmt"][1], "ACCOUNT STATEMENT", [
            [f"Account: {s['acct']}",
             f"Statement date: {s['stmt'][0]}",
             f"The instalment due on {s['due']} was not paid.",
             f"Amount in default as on {s['asof']}: Rs. {s['claim_stmt']}",
             "Interest is charged at the contracted rate until payment."],
            ["Account classification",
             f"Account classified as NPA on {s['npa'][0]}",
             "No payment has been received since the date of default."]]),
        ("recall notice.pdf", "Recall notice", s["recall"][1], "RECALL NOTICE", [[
            f"Date: {s['recall'][0]}",
            f"To: {s['borrower']}",
            f"You failed to pay the instalment due on {s['due']}.",
            "Under the loan agreement the Lender recalls the facility and demands payment of the full outstanding amount within 7 days of this notice."]]),
        ("nesl record (form d).pdf", "NeSL record of default (Form D)", s["record"][1], "NeSL RECORD OF DEFAULT (FORM D)", [formd]),
    ]


def facts(s):
    """(field, value, document type, page, quote, status). A missing default date is UNKNOWN with no quote."""
    D = "NeSL record of default (Form D)"
    dd = (("default_date", s["default_iso"], D, 1, f"Date of default: {s['default']}", "verified") if s["default"]
          else ("default_date", "UNKNOWN", None, None, None, "missing"))
    same = s["claim_formd"] == s["claim_stmt"]
    claim = ("claim_amount", s["claim_formd"].replace(",", "") if same else "two values", D, 1,
             f"Amount in default: Rs. {s['claim_formd']}", "verified" if same else "conflict")
    return [("loan_account_number", s["acct"], "Loan agreement", 1, f"Loan account number: {s['acct']}", "verified"), dd, claim,
            ("nesl_record_date", s["record"][1], D, 1, f"Record date on NeSL: {s['record'][0]}", "verified"),
            ("npa_date", s["npa"][1], "Account statement", 2, f"Account classified as NPA on {s['npa'][0]}", "verified")]


def document_html(title, pages):
    body = "".join(
        f'<section class="pg"><h1>{esc(title)}</h1>' + "".join(f"<p>{esc(l)}</p>" for l in lines) +
        '<div class="foot">SYNTHETIC DOCUMENT. Invented for testing. Not a real bank record.</div></section>'
        for lines in pages)
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{esc(title)}</title><style>
@page{{size:A4;margin:20mm}}body{{font:15px/1.7 Georgia,serif;color:#111;margin:0}}
.pg{{page-break-after:always;min-height:240mm;position:relative}}.pg:last-child{{page-break-after:auto}}
h1{{font-size:22px;border-bottom:2px solid #111;padding-bottom:6px;margin:0 0 20px}}
.foot{{position:absolute;bottom:0;left:0;right:0;font:11px system-ui,sans-serif;color:#777;border-top:1px solid #ccc;padding-top:6px}}
</style></head><body>{body}</body></html>"""


def build_documents(s):
    d = UPLOADS / f"case {s['n']}"
    d.mkdir(parents=True, exist_ok=True)  # never emptied: extra files stay put
    docs = documents(s)
    for file_name, _, _, title, pages in docs:
        assert print_pdf(document_html(title, pages), d / file_name), f"could not print {file_name}"
    return {f: len(p) for f, _, _, _, p in docs}


# ---------------- the database ----------------
def build_db(page_counts):
    for s in SPECS:  # every fact quote must really be on its page of its document
        docs = {d[1]: d[4] for d in documents(s)}
        for field, value, doc_type, page, quote, status in facts(s):
            if quote:
                assert quote in docs[doc_type][page - 1], (s["case_id"], field, quote)
    DB.unlink(missing_ok=True)  # generated data, rebuilt each run
    con = sqlite3.connect(DB)
    con.executescript(SCHEMA)
    con.execute("INSERT INTO categories VALUES (?,?,?)", CATEGORY)
    for s in SPECS:
        cid = s["case_id"]
        con.execute("INSERT INTO users VALUES (?,?,?,?,?)", s["user"])
        con.execute("INSERT INTO cases VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (cid, s["user"][0], CATEGORY[0], f"case {s['n']}", s["borrower"], s["lender"], s["acct"], s["facility"],
                     "received", TODAY, None, s["expected"], "Synthetic test case. Defects were planted on purpose. Not a real bank file."))
        con.executemany("INSERT INTO case_files (case_id,file_name,doc_type,doc_date,pages,path) VALUES (?,?,?,?,?,?)",
                        [(cid, f, t, d, page_counts[s["n"]][f], f"uploads/case {s['n']}/{f}") for f, t, d, _, _ in documents(s)])
        con.executemany("INSERT INTO facts (case_id,field,value,source_doc,page,quote,status) VALUES (?,?,?,?,?,?,?)",
                        [(cid, *f) for f in facts(s)])
        con.executemany("INSERT INTO problems (case_id,agent,severity,field,what,evidence,caught_at,who_fixes) VALUES (?,?,?,?,?,?,?,?)",
                        [(cid, *p) for p in s["problems"]])
    con.commit()
    counts = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("users", "cases", "case_files", "facts", "problems")}
    assert counts == {"users": len(SPECS), "cases": len(SPECS), "case_files": 5 * len(SPECS), "facts": 5 * len(SPECS),
                      "problems": sum(len(s["problems"]) for s in SPECS)}, counts
    con.close()
    return counts


# ---------------- the answer-key PDFs ----------------
def table_html(headers, rows):
    head = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{cell(c)}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table><tr>{head}</tr>{body}</table>"


def cell(v):
    s = esc(v)
    chips = {"BLOCKER": "r", "conflict": "r", "missing": "r", "WARNING": "a", "READY": "g", "verified": "g"}
    return f'<span class="chip {chips[s]}">{s}</span>' if s in chips else s


def key_html(s):
    con = sqlite3.connect(DB)
    cid = s["case_id"]
    case = con.execute("SELECT c.case_id, c.borrower, c.lender, c.loan_account, c.facility, c.folder, c.status, c.received_on, c.expected_path, "
                       "u.name, u.role, u.organisation, k.name FROM cases c JOIN users u USING(user_id) JOIN categories k USING(category_id) "
                       "WHERE c.case_id=?", (cid,)).fetchone()
    files = con.execute("SELECT file_name, doc_type, doc_date, pages FROM case_files WHERE case_id=? ORDER BY file_id", (cid,)).fetchall()
    fx = con.execute("SELECT field, value, source_doc, page, quote, status FROM facts WHERE case_id=? ORDER BY fact_id", (cid,)).fetchall()
    probs = con.execute("SELECT severity, agent, field, what, evidence, caught_at, who_fixes FROM problems WHERE case_id=? ORDER BY problem_id", (cid,)).fetchall()
    con.close()
    notes = "".join(f"<li>{esc(n)}</li>" for n in s["notes"] + [
        "Every name, number and date here is invented. There is no real bank, borrower, person or loan.",
        f"This sheet is the answer key. The user only hands in the five files in the uploads/case {s['n']} folder."])
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Synthetic case {s['n']}</title><style>
@page{{size:A4;margin:16mm}}
body{{font:13px/1.45 system-ui,"Segoe UI",sans-serif;color:#1b2333}}
.tag{{display:inline-block;background:#fff1cf;color:#9a6200;font-weight:700;padding:3px 12px;border-radius:999px;font-size:12px}}
h1{{font-size:28px;margin:10px 0 2px}}h2{{font-size:16px;margin:20px 0 6px;color:#2457d6}}
.sub{{color:#667085;margin:0 0 10px}}
table{{border-collapse:collapse;width:100%;margin-top:4px}}
th{{text-align:left;background:#eef1f6;font-size:11px;text-transform:uppercase;letter-spacing:.04em}}
th,td{{border:1px solid #dfe5f0;padding:5px 8px;vertical-align:top}}
.chip{{display:inline-block;padding:1px 9px;border-radius:999px;font-weight:700;font-size:11px}}
.g{{background:#e3f5e9;color:#17803d}}.a{{background:#fff1cf;color:#9a6200}}.r{{background:#fde4e1;color:#b42318}}
.box{{border:2px solid #f1b8b2;background:#fffafa;border-radius:10px;padding:10px 14px;margin-top:8px}}
ul{{margin:4px 0 0 18px;padding:0}}li{{margin-bottom:3px}}
</style></head><body>
<span class="tag">SYNTHETIC TEST CASE. NOT A REAL BANK FILE.</span>
<h1>Synthetic case {s['n']}</h1><p class="sub">{esc(case[0])} &middot; made for PreFile (Group 2, ISP 2026) &middot; answer key for the checker</p>
<h2>Who handed it in</h2>
{table_html(["User","Role","Organisation","Category","Received","Status","Folder"],[(case[9],case[10],case[11],case[12],case[7],case[6],case[5])])}
<h2>The case</h2>
{table_html(["Borrower","Lender","Loan account","Facility"],[case[1:5]])}
<div class="box"><b>Expected path:</b> {esc(case[8])}</div>
<h2>Files in the folder "uploads/{esc(case[5])}"</h2>{table_html(["File","Document","Dated","Pages"],files)}
<h2>Facts the Intake agent should find</h2>{table_html(["Field","Value","Source document","Page","Source quote","Status"],fx)}
<h2>Problems in this case</h2>{table_html(["Severity","Agent","Field","What is wrong","Evidence","Caught at","Who fixes it"],probs)}
<h2>Other things to know</h2><ul>{notes}</ul>
</body></html>"""


if __name__ == "__main__":
    counts = {s["n"]: build_documents(s) for s in SPECS}
    for n, c in counts.items():
        print(f"uploads/case {n}:", {f: f"{p} page(s)" for f, p in c.items()})
    print("database:", DB.name, build_db(counts))
    for s in SPECS:
        key = HERE / f"synthetic case {s['n']}.pdf"
        print("answer key:", key.name, "written" if print_pdf(key_html(s), key) else "failed")
