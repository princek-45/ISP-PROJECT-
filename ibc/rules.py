"""The Rules File as data (ADR 0001: legal rules come only from here, never from memory).

Copied from the friend's report-agent/rules-used.md. DEMO VALUES: not verified by a real advocate.
"""
from datetime import date

RULES = {
    "last_verified": date(2026, 12, 14),
    "verified_by": "DEMO (not a real advocate; replace before real use)",
    "R1_minimum_default": 1_00_00_000,
    "R2_years": 3,
    "R5_bench": {"Ahmedabad": "Ahmedabad Bench", "Mumbai": "Mumbai Bench", "Delhi": "New Delhi Bench"},
    "R7_fee": 25_000,
}
STALE_DAYS = 90

# R6 required annexures: document key -> (label, rules)
ANNEXURES = {
    "loan-agreement": ("Loan agreement", "R6"),
    "account-statement": ("Account statement", "R6"),
    "recall-notice": ("Recall notice", "R6"),
    "iu-record": ("Information utility record", "R6, R3"),
    "rp-consent": ("Form 2 consent (resolution professional)", "R6, R4"),
    "fee-receipt": ("Fee receipt (Rs 25,000)", "R6, R7"),
    "authority-letter": ("Authority letter for signatory", "R6"),
}

# R9 route table: filer type -> (section, creditor, rules loaded, debt kind it must hold)
LENDERS = ("bank", "nbfc", "arc")
R9 = {
    **{t: (7, "Financial Creditor", True, "financial") for t in LENDERS},
    "supplier": (9, "Operational Creditor", False, "operational"),
    "employee": (9, "Operational Creditor", False, "operational"),
    "debtor": (10, "Corporate Applicant", False, None),
}
