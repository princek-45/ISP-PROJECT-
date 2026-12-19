"""Write the ten synthetic Case files (five text PDFs and an answer key each). All names and numbers are fictional.

Usage: py tools/make_cases.py [output_folder]   (default: cases/)
Each case starts from the Meridian base and plants one defect: a missing Critical field or two documents that disagree.
A line tagged with a field is the quote for that Fact; a field with no tagged line is not stated (null, and UNKNOWN if Critical).
"""
import json
import sys
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fields import CRITICAL, FIELDS, UNKNOWN  # noqa: E402

DEFAULT_OUT = Path(__file__).resolve().parent.parent / "cases"
DOC_ORDER = ["sanction_letter.pdf", "loan_agreement.pdf", "account_statement.pdf", "recall_notice.pdf", "nesl_form_d.pdf"]

# (document, page, line, field, value); field/value None for filler lines
BASE = [
    ("sanction_letter.pdf", 1, "WESTERN PLAINS BANK", None, None),
    ("sanction_letter.pdf", 1, "Western Plains Bank, Corporate Banking Branch, Ahmedabad", "lender_name", "Western Plains Bank"),
    ("sanction_letter.pdf", 1, "SANCTION LETTER", None, None),
    ("sanction_letter.pdf", 1, "Date: 12 June 2019", None, None),
    ("sanction_letter.pdf", 1, "To: Meridian Textiles Pvt Ltd", "borrower_name", "Meridian Textiles Pvt Ltd"),
    ("sanction_letter.pdf", 1, "We are pleased to sanction a term loan of Rs. 50,00,00,000 (Rupees fifty crore only).", "sanctioned_amount", "500000000"),
    ("sanction_letter.pdf", 1, "Rate of interest: 11.25% per annum", "interest_rate", "11.25"),
    ("sanction_letter.pdf", 1, "Loan account number: WPB-TL-2019-0457", "loan_account_number", "WPB-TL-2019-0457"),
    ("loan_agreement.pdf", 1, "LOAN AGREEMENT", None, None),
    ("loan_agreement.pdf", 1, "Between Western Plains Bank (the Lender) and Meridian Textiles Pvt Ltd (the Borrower).", None, None),
    ("loan_agreement.pdf", 1, "The loan was disbursed on 20 June 2019.", "disbursal_date", "2019-06-20"),
    ("loan_agreement.pdf", 1, "Repayment is in quarterly instalments as set out in Schedule A.", None, None),
    ("loan_agreement.pdf", 2, "SCHEDULE B - SECURITY", None, None),
    ("loan_agreement.pdf", 2, "Security: first charge on the plant and machinery at Surat; personal guarantee of Mr R. Mehta.", "security_or_guarantor",
     "first charge on the plant and machinery at Surat; personal guarantee of Mr R. Mehta"),
    ("account_statement.pdf", 1, "ACCOUNT STATEMENT", None, None),
    ("account_statement.pdf", 1, "Part payment received on 30 June 2022", "last_part_payment_date", "2022-06-30"),
    ("account_statement.pdf", 1, "No credit entries after 30 June 2022.", None, None),
    ("recall_notice.pdf", 1, "WESTERN PLAINS BANK - RECALL NOTICE", None, None),
    ("recall_notice.pdf", 1, "Date: 09 March 2024", "recall_notice_date", "2024-03-09"),
    ("recall_notice.pdf", 1, "To: Meridian Textiles Pvt Ltd", None, None),
    ("recall_notice.pdf", 1, "The above account was classified as a Non-Performing Asset on 31 December 2023.", "npa_date", "2023-12-31"),
    ("recall_notice.pdf", 1, "We recall the facility and demand immediate repayment of all dues.", None, None),
    ("nesl_form_d.pdf", 1, "NeSL RECORD OF DEFAULT (FORM D)", None, None),
    ("nesl_form_d.pdf", 1, "Debtor: Meridian Textiles Pvt Ltd", None, None),
    ("nesl_form_d.pdf", 1, "Form C submitted by Western Plains Bank on 02 February 2024", "nesl_form_c_present", "true"),
    ("nesl_form_d.pdf", 1, "Date of default: 14 March 2024", "default_date", "2024-03-14"),
    ("nesl_form_d.pdf", 1, "Amount in default: Rs. 41,85,00,000", "claim_amount", "418500000"),
    ("nesl_form_d.pdf", 1, "Record date on NeSL: 18 March 2024", "nesl_record_date", "2024-03-18"),
]


def without(field):
    return lambda lines: [ln for ln in lines if ln[3] != field]


def plus(*extra):
    return lambda lines: lines + list(extra)


CASES = {
    "meridian": lambda lines: lines,
    "missing_nesl_record_date": without("nesl_record_date"),
    "missing_default_date": without("default_date"),
    "missing_npa_date": without("npa_date"),
    "missing_loan_account_number": without("loan_account_number"),
    "missing_claim_amount": without("claim_amount"),
    "conflicting_claim_amount": plus(("recall_notice.pdf", 1, "We demand immediate payment of Rs. 41,20,00,000 with interest.", "claim_amount", "412000000")),
    "conflicting_sanctioned_amount": plus(("loan_agreement.pdf", 1, "The Lender agrees to lend Rs. 48,00,00,000 to the Borrower.", "sanctioned_amount", "480000000")),
    "conflicting_npa_date": plus(("account_statement.pdf", 1, "Account marked NPA on 31 March 2024.", "npa_date", "2024-03-31")),
    "conflicting_disbursal_date": plus(("sanction_letter.pdf", 1, "Disbursed on 25 June 2019.", "disbursal_date", "2019-06-25")),
}


def write_case(folder: Path, lines) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for doc in DOC_ORDER:
        c = canvas.Canvas(str(folder / doc), pagesize=A4)
        pages = sorted({pg for d, pg, *_ in lines if d == doc})
        for pg in pages:
            y = 780
            for d, p, text, *_ in lines:
                if (d, p) == (doc, pg):
                    c.drawString(60, y, text)
                    y -= 24
            c.showPage()
        c.save()
    facts = []
    for field in FIELDS:
        tagged = [ln for ln in lines if ln[3] == field]
        for d, pg, text, _, value in tagged:
            facts.append({"field": field, "value": value, "document": d, "page": pg, "quote": text})
        if not tagged:
            empty = {"field": field, "value": None, "document": None, "page": None, "quote": None}
            facts.append({**empty, "status": UNKNOWN} if field in CRITICAL else empty)
    key = {"case": folder.name, "note": "synthetic test set, not real bank files. Dates ISO, amounts in rupees as digits.", "facts": facts}
    (folder / "answer_key.json").write_text(json.dumps(key, indent=2), encoding="utf-8")


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    for name, edit in CASES.items():
        write_case(out / name, edit(list(BASE)))
