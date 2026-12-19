"""Rule-based stand-in for the model: fixed text patterns that fit our synthetic documents.
Not AI. A real model replaces `stand_in_reader`; it takes {file: [page texts]} and returns a list of
{field, value, document, page, quote}. The project's real checking (intake.build_sheet) then verifies it.
"""
import re

import intake

MONTHS = intake.MONTHS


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
