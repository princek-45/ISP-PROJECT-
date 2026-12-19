"""Connect Intake to the four agents: a verified Fact sheet becomes the per-document case sheet.

Only verified Facts cross over. What Intake does not read (who is filing, the kind of debt, registered office
city, the bench the Bank named, the first missed instalment) is read by each agent's own AI reader (ibc/reader.py),
or supplied by an officer in a details file {document: {field: value}}; otherwise it stays UNKNOWN.
Run it end to end with py -m ibc.live.
"""
from pathlib import Path

FIELD = {"borrower_name": "debtor_name", "claim_amount": "amount_owed", "default_date": "date_of_default",
         "npa_date": "npa_date", "lender_name": "lender_name", "sanctioned_amount": "sanctioned_amount"}
# file-name words -> document key used by the agents (R6 annexures); any other file keeps its own name
DOC = (("loan agreement", "loan-agreement"), ("account statement", "account-statement"), ("recall", "recall-notice"),
       ("nesl", "iu-record"), ("form d", "iu-record"), ("fee", "fee-receipt"), ("authority", "authority-letter"),
       ("form 2", "rp-consent"), ("consent", "rp-consent"))


def doc_key(filename):
    name = Path(filename).stem.replace("_", " ").lower()
    return next((k for w, k in DOC if w in name), name.replace(" ", "-"))


def case_from_intake(sheet, details=None, checkpoint1=None):
    # a file the reader could not read is still a document the customer supplied (annexure present, no facts from it)
    docs = {doc_key(f): {} for f in [*sheet["files_read"], *sheet.get("unreadable", {})]}
    for f in sheet["facts"]:
        if f["field"] in FIELD and f["value"] is not None and f.get("status") != "UNKNOWN":
            v = int(f["value"]) if f["field"] in ("claim_amount", "sanctioned_amount") else f["value"]
            docs[doc_key(f["document"])][FIELD[f["field"]]] = v
    for d, fields in (details or {}).items():
        docs.setdefault(d, {}).update(fields)
    return dict(checkpoint1=checkpoint1, docs=docs)


def critical_unknown(sheet):
    return [f["field"] for f in sheet["facts"] if f.get("status") == "UNKNOWN"]
