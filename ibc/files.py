"""Intake: are the files there? It checks only that each document is present (and not empty). It never reads inside a file."""
from pathlib import Path

# (label shown, word the file name must contain)
REQUIRED = [("Loan agreement", "loan"), ("Sanction letter", "sanction"), ("Account statement", "statement"),
            ("Recall notice", "recall"), ("NeSL record (Form D)", "nesl")]
# Not needed to send the case for checking; Report marks the case CANNOT BE FILED without them (rules R3, R4, R6, R7)
OPTIONAL = [("Form 2 consent (resolution professional)", "consent"), ("Fee receipt (Rs 25,000)", "fee"),
            ("Authority letter for the signatory", "authority")]
SKIP = {"fact_sheet.json", "answer_key.json", "intake_check.json", "agent_results.json"}


def case_files(folder):
    """Names of the non-empty files in a case folder."""
    return sorted(p.name for p in Path(folder).iterdir() if p.is_file() and p.stat().st_size > 0 and p.name not in SKIP)


def files_check(folder):
    names = case_files(folder)
    find = lambda key: next((n for n in names if key in n.lower()), None)  # noqa: E731
    docs = [{"label": label, "file": find(key), "required": req} for req, group in ((True, REQUIRED), (False, OPTIONAL)) for label, key in group]
    return {"docs": docs, "files": names, "missing_required": [d["label"] for d in docs if d["required"] and not d["file"]],
            "missing_optional": [d["label"] for d in docs if not d["required"] and not d["file"]]}
