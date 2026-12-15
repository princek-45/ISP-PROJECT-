"""Write the synthetic Meridian Case file (five text PDFs). All names and numbers are fictional.

Usage: py tools/make_meridian.py [output_folder]   (default: cases/meridian)
Exits non-zero if a quote in answer_key.json is not on its stated page.
"""
import json
import sys
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

HERE = Path(__file__).resolve().parent.parent / "cases" / "meridian"

# document -> list of pages -> list of lines
DOCS = {
    "sanction_letter.pdf": [[
        "WESTERN PLAINS BANK",
        "Western Plains Bank, Corporate Banking Branch, Ahmedabad",
        "SANCTION LETTER",
        "Date: 12 June 2019",
        "To: Meridian Textiles Pvt Ltd",
        "We are pleased to sanction a term loan of Rs. 50,00,00,000 (Rupees fifty crore only).",
        "Rate of interest: 11.25% per annum",
        "Loan account number: WPB-TL-2019-0457",
    ]],
    "loan_agreement.pdf": [
        [
            "LOAN AGREEMENT",
            "Between Western Plains Bank (the Lender) and Meridian Textiles Pvt Ltd (the Borrower).",
            "The loan was disbursed on 20 June 2019.",
            "Repayment is in quarterly instalments as set out in Schedule A.",
        ],
        [
            "SCHEDULE B - SECURITY",
            "Security: first charge on the plant and machinery at Surat; personal guarantee of Mr R. Mehta.",
        ],
    ],
    "account_statement.pdf": [[
        "ACCOUNT STATEMENT - WPB-TL-2019-0457",
        "Part payment received on 30 June 2022",
        "No credit entries after 30 June 2022.",
    ]],
    "recall_notice.pdf": [[
        "WESTERN PLAINS BANK - RECALL NOTICE",
        "Date: 09 March 2024",
        "To: Meridian Textiles Pvt Ltd",
        "The above account was classified as a Non-Performing Asset on 31 December 2023.",
        "We recall the facility and demand immediate repayment of all dues.",
    ]],
    "nesl_form_d.pdf": [[
        "NeSL RECORD OF DEFAULT (FORM D)",
        "Debtor: Meridian Textiles Pvt Ltd",
        "Form C submitted by Western Plains Bank on 02 February 2024",
        "Date of default: 14 March 2024",
        "Amount in default: Rs. 41,85,00,000",
        "Record date on NeSL: 18 March 2024",
    ]],
}


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for name, pages in DOCS.items():
        c = canvas.Canvas(str(out / name), pagesize=A4)
        for lines in pages:
            y = 780
            for line in lines:
                c.drawString(60, y, line)
                y -= 24
            c.showPage()
        c.save()
    key = json.loads((HERE / "answer_key.json").read_text(encoding="utf-8"))
    bad = [
        f["field"] for f in key["facts"] if f["quote"]
        and f["quote"] not in "\n".join(DOCS[f["document"]][f["page"] - 1])
    ]
    if bad:
        sys.exit(f"Quote not on its stated page for: {', '.join(bad)}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE)
