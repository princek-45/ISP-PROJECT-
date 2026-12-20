"""The AI reader every agent uses, built like Intake: the model PROPOSES facts with a quote, code VERIFIES them.

A fact is kept only if its quote is word for word on the stated page, the value is well formed, and the quote
itself supports the value. Anything else is dropped, so the agent sees the field as "not stated" (UNKNOWN).
The model never decides a verdict; Route, Consistency, Limitation and Report decide in code.
"""
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "intake agent"))
import intake  # noqa: E402

from .bridge import doc_key  # noqa: E402

# field -> (kind, words one of which the quote must contain, what to look for)
LENDER = {"bank": ("bank",), "nbfc": ("nbfc", "non-banking", "non banking", "finance", "finserv"),
          "arc": ("asset reconstruction",), "supplier": ("supplier", "supply", "supplied"),
          "employee": ("employee", "salary", "wages"), "debtor": ("corporate debtor", "corporate applicant")}
DEBT = {"financial": ("loan", "facility", "advance", "credit", "debenture"),
        "operational": ("invoice", "goods", "supplied", "services", "salary", "wages")}
OWED = ("outstanding", "owed", "due", "default", "claim", "overdue", "payable", "recall")  # a sanctioned amount is never the amount owed
DEFAULT_WORDS = ("default", "not paid", "unpaid", "missed", "overdue", "not received")
NPA_WORDS = ("npa", "non-performing", "non performing")
SHARED = {  # read by both Consistency and Limitation
    "date_of_default": ("date", DEFAULT_WORDS, "the Date of Default as the document states it"),
    "npa_date": ("date", NPA_WORDS, "the date the account was classified a non-performing asset (NPA)"),
    "first_missed_instalment": ("date", DEFAULT_WORDS, "first date an instalment went unpaid"),
}
FIELDS = {
    "route": {
        "lender_type": ("enum", LENDER, "who is filing: bank, nbfc, arc, supplier, employee or debtor (the lender or supplier named)"),
        "debt_kind": ("enum", DEBT, "kind of debt: financial (a loan or credit) or operational (goods, services, wages)"),
        "registered_office_city": ("text", None, "city of the Corporate Debtor's registered office, only if a document says so"),
        "bench_named": ("text", None, "the NCLT bench the Bank names for the filing, e.g. Ahmedabad Bench"),
        "lender_name": ("text", None, "name of the lender or creditor"),
    },
    "consistency": {
        "debtor_name": ("text", None, "the borrower company's full name (written as Borrower, Corporate Debtor or Applicant), copied exactly, one Fact per document that names it"),
        "amount_owed": ("amount", OWED, "the amount owed or outstanding in rupees (digits only, not the sanctioned amount)"),
        "due_since": ("date", ("due since",), "the date after 'due since' in a recall notice"),
        "registered_office_city": ("text", None, "city of the Corporate Debtor's registered office, only if a document says so"),
        "bench_named": ("text", None, "the NCLT bench the Bank names for the filing, e.g. Ahmedabad Bench"),
        **SHARED,
    },
    "limitation": {
        "acknowledgement": ("date", ("acknowledge", "admit", "confirm"), "date of a written acknowledgement of the debt by the borrower"),
        **SHARED,
    },
}
CORE = {"route": ("lender_type", "debt_kind"), "consistency": ("debtor_name", "amount_owed")}  # without these the agent can say nothing
SYSTEM = """You read the documents of a bank's loan case and propose Facts for the fields listed.
Rules:
- Return only what the documents state. If a field is not stated, omit it. Never guess or calculate.
- Copy each quote exactly as written, on the page you name. Pages count from 1.
- Return one Fact for EVERY document that states the field, even when documents agree or disagree. Do not merge documents.
- Go through every document and every field in the list. Do not stop after the first document.
- Dates are YYYY-MM-DD. Text values copy the document's words. Apply no legal rules.
Fields:
"""


def _value(item):
    """The value as text; an amount may come back as 41,85,00,000, so commas and spaces are dropped (the quote is still checked)."""
    v = str(item.get("value", "")).strip()
    return re.sub(r"[,\s]", "", v) if item.get("field") == "amount_owed" else v


def verify(agent, item, pages):
    spec = FIELDS[agent].get(item.get("field"))
    if not spec:
        return False
    kind, words, _ = spec
    try:
        quote, value = intake._words(item["quote"]), _value(item)
        if not (item["page"] >= 1 and quote in intake._words(pages[item["document"]][item["page"] - 1])) or not value:
            return False
    except (KeyError, IndexError, TypeError):
        return False
    q = quote.lower()
    if kind == "enum":
        return value in words and any(w in q for w in words[value])
    if kind == "text":
        return value.lower() in q
    if kind == "amount":  # digits, written out in the quote, and the quote says it is owed (not sanctioned)
        return value.isascii() and value.isdigit() and value in re.sub(r"(?<=\d),(?=\d)", "", q) and any(w in q for w in words)
    try:  # date: well formed, written out in the quote, and the quote says what kind of date it is
        d = date.fromisoformat(value)
    except ValueError:
        return False
    named = any(f"{day} {intake.MONTHS[d.month - 1]} {d.year}".lower() in q for day in (f"{d.day:02d}", str(d.day)))
    return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)) and named and any(w in q for w in words)


def add_to_case(agent, proposed, pages, case):
    """Put the verified facts into the case sheet. Returns how many were kept and dropped."""
    kept = 0
    for item in proposed:
        if not verify(agent, item, pages):
            continue
        kept += 1
        doc = doc_key(item["document"])
        if item["field"] == "acknowledgement":
            case.setdefault("acknowledgements", []).append({"doc": doc, "date": item["value"], "quote": item["quote"]})
        else:
            v = _value(item)
            case["docs"].setdefault(doc, {})[item["field"]] = int(v) if item["field"] == "amount_owed" else v
    return kept, len(proposed) - kept


# ---- Gemini adapter (same key rules as Intake: environment only, header, never printed)
def _schema(agent):
    s = {"type": "OBJECT", "properties": {
        "field": {"type": "STRING", "enum": list(FIELDS[agent])}, "value": {"type": "STRING"},
        "document": {"type": "STRING"}, "page": {"type": "INTEGER"}, "quote": {"type": "STRING"}},
        "required": ["field", "value", "document", "page", "quote"]}
    return {"type": "OBJECT", "required": ["facts"], "properties": {"facts": {"type": "ARRAY", "items": s}}}


def _generate(system, text, config, post):
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        sys.exit("Set GEMINI_API_KEY in your environment before running with Gemini.")
    reply = post(key, {"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": [{"text": text}]}],
                       "generationConfig": {"temperature": 0, "maxOutputTokens": 8192, **config}})
    try:
        return reply["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError):
        raise RuntimeError("Gemini gave no usable answer") from None


def propose_gemini(agent, pages, post=intake._gemini_post):
    system = SYSTEM + "\n".join(f"- {f}: {spec[2]}" for f, spec in FIELDS[agent].items())
    out = _generate(system, intake._case_text(pages),
                    {"responseMimeType": "application/json", "responseSchema": _schema(agent)}, post)
    return json.loads(out).get("facts", [])


def explain_gemini(verdict, facts, post=intake._gemini_post):
    system = ("You write for a bank officer. In 3 to 5 plain sentences say whether the case can be filed and, if not, why, "
              "using only the findings given. Add no facts, numbers, dates or law. End with the sentence: People decide and file.")
    return _generate(system, facts, {}, post).strip()


def make_reader(pages, propose, case, log=None):
    """The `read(agent, case)` hook the pipeline calls before each agent."""
    def read(agent, c):
        if agent in FIELDS:
            sent = c.get("sends", {}).get(agent)  # Route decided which files this agent gets
            mine = {n: p for n, p in pages.items() if sent is None or doc_key(n) in sent}
            kept, dropped = add_to_case(agent, propose(agent, mine), mine, c)
            if any(not any(f in d for d in c["docs"].values()) for f in CORE.get(agent, ())):  # a model can miss a field: ask once more
                k, d2 = add_to_case(agent, propose(agent, mine), mine, c)
                kept, dropped = kept + k, dropped + d2
            if log is not None:
                log[agent] = {"kept": kept, "dropped": dropped}
    return read
