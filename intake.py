"""Intake Agent: read a Case file (text PDFs) and write a Fact sheet.

Usage: py intake.py <case_folder> [--out fact_sheet.json]

The model proposes Facts; code decides confidence. A quote must appear word for word on the stated
page and dates, amounts and presence flags must parse. A failed check keeps the Fact as low
confidence. A Critical field with no verified Fact becomes UNKNOWN. The model does no arithmetic and
applies no rules. ANTHROPIC_API_KEY is read from the environment only.
"""
import argparse
import json
import math
import os
import re
import sys
from datetime import date
from pathlib import Path

from pypdf import PdfReader

from fields import AMOUNT_FIELDS, CRITICAL, DATE_FIELDS, FIELDS, PRESENCE_FIELDS, UNKNOWN

MODEL = "claude-sonnet-5-5"

SYSTEM = """You read the documents of a bank's loan case and propose Facts for a fixed list of fields.
Rules:
- Return only what the documents state. If a field is not stated, omit it. Never guess or calculate.
- Copy each quote exactly as written in the document, on the page you name. Pages count from 1.
- If documents disagree on a field, return one Fact per value, each with its own document and quote.
- Dates are YYYY-MM-DD. Amounts are whole rupees as digits only. interest_rate is the number only (11.25).
- default_date is the date of default recorded in NeSL Form D. npa_date and recall_notice_date are separate fields.
- affidavit_present and nesl_form_c_present are "true" only when a document shows it; otherwise omit them.
- Apply no legal rules and cite no cases or sections."""

TOOL = {
    "name": "record_facts",
    "description": "Record the Facts found in the case documents.",
    "input_schema": {
        "type": "object",
        "properties": {"facts": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "field": {"type": "string", "enum": list(FIELDS)},
                "value": {"type": "string"},
                "document": {"type": "string"},
                "page": {"type": "integer"},
                "quote": {"type": "string"},
            },
            "required": ["field", "value", "document", "page", "quote"],
        }}},
        "required": ["facts"],
    },
}


def read_case(folder):
    """{document name: [text of each page]} for every PDF in the folder."""
    return {p.name: [pg.extract_text() or "" for pg in PdfReader(p).pages]
            for p in sorted(Path(folder).glob("*.pdf"))}


def propose_facts(pages):
    """Ask the model for Facts. Returns a list of {field, value, document, page, quote}."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("Set ANTHROPIC_API_KEY in your environment before running intake.")
    import anthropic

    text = "\n\n".join(f"=== {doc} page {i} ===\n{t}" for doc, ps in pages.items() for i, t in enumerate(ps, 1))
    reply = anthropic.Anthropic().messages.create(
        model=MODEL, max_tokens=8192, system=SYSTEM, tools=[TOOL],
        tool_choice={"type": "tool", "name": TOOL["name"]},
        messages=[{"role": "user", "content": text}],
    )
    return next((b.input["facts"] for b in reply.content if b.type == "tool_use"), [])


def _words(s):
    return " ".join(str(s).split())


MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December"]


def _parses(field, value):
    """The value is well formed for its field (strict ISO dates, ASCII digit amounts, finite rate)."""
    try:
        if field in DATE_FIELDS:
            return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)) and bool(date.fromisoformat(value))
        if field in AMOUNT_FIELDS:
            return value.isascii() and value.isdigit()
        if field == "interest_rate":
            return math.isfinite(float(value))
        if field in PRESENCE_FIELDS:
            return value == "true"
        return bool(value.strip())
    except (ValueError, AttributeError):
        return False


def _in_quote(field, value, quote):
    """The quote itself supports the value (a real quote cannot vouch for a different number or date)."""
    q = _words(quote)
    if field in DATE_FIELDS:
        d = date.fromisoformat(value)
        return any(f"{day} {MONTHS[d.month - 1]} {d.year}" in q for day in (f"{d.day:02d}", str(d.day)))
    if field in AMOUNT_FIELDS:
        return value in re.sub(r"(?<=\d),(?=\d)", "", q)
    if field in PRESENCE_FIELDS:
        return True
    return _words(value).lower() in q.lower()


def _verified(item, pages):
    """High confidence only if the quote is on the stated page, the value parses and the quote supports it."""
    doc, page, field, value = item.get("document"), item.get("page"), item["field"], item.get("value")
    try:
        on_page = page >= 1 and _words(item["quote"]) in _words(pages[doc][page - 1])
    except (KeyError, IndexError, TypeError):
        return False
    return on_page and _parses(field, value) and _in_quote(field, value, item["quote"])


def build_sheet(proposed, pages):
    seen, by_field = set(), {f: [] for f in FIELDS}
    for item in proposed:
        field, value = item.get("field"), item.get("value")
        key = (field, value, item.get("document"), item.get("page"), item.get("quote"))
        if field not in by_field or value is None or key in seen:
            continue
        seen.add(key)
        by_field[field].append({
            "field": field, "value": str(value), "document": item.get("document"), "page": item.get("page"),
            "quote": item.get("quote"), "confidence": "high" if _verified(item, pages) else "low",
        })
    sheet = []
    for field in FIELDS:
        found = by_field[field]
        if not found:
            found = [{"field": field, "value": None, "document": None, "page": None, "quote": None, "confidence": "high"}]
        if field in CRITICAL and not any(f["value"] is not None and f["confidence"] == "high" for f in found):
            for f in found:
                f["status"], f["confidence"] = UNKNOWN, "low"
        sheet.extend(found)
    return {"facts": sheet}


def run(folder, out=None, propose=propose_facts):
    pages = read_case(folder)
    sheet = build_sheet(propose(pages), pages)
    Path(out or Path(folder) / "fact_sheet.json").write_text(json.dumps(sheet, indent=2), encoding="utf-8")
    return sheet


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Write a Fact sheet for a Case file.")
    ap.add_argument("case_folder")
    ap.add_argument("--out")
    args = ap.parse_args()
    run(args.case_folder, args.out)
