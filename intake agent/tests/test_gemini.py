"""The Gemini adapter, with Gemini replaced by a recorded reply (a live run is `py report.py --model gemini`)."""
import json
import sys
from pathlib import Path

import pytest

AGENT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AGENT))
import intake  # noqa: E402
from fields import FIELDS  # noqa: E402

PAGES = {"form d.pdf": ["Date of default: 14 March 2024"]}
FACT = {"field": "default_date", "value": "2024-03-14", "document": "form d.pdf", "page": 1, "quote": "Date of default: 14 March 2024"}


def reply(text):
    return {"candidates": [{"content": {"parts": [{"text": text}]}, "finishReason": "STOP"}]}


def test_reply_becomes_facts_and_the_request_carries_the_case_but_not_the_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "secret-test-key")
    seen = {}

    def fake_post(key, body):
        seen.update(key=key, body=json.dumps(body))
        return reply(json.dumps({"facts": [FACT]}))

    assert intake.propose_facts_gemini(PAGES, fake_post) == [FACT]
    assert seen["key"] == "secret-test-key" and "secret-test-key" not in seen["body"]
    assert "=== form d.pdf page 1 ===" in seen["body"] and "Date of default: 14 March 2024" in seen["body"]
    assert intake.SYSTEM[:40] in seen["body"]


def test_schema_offers_exactly_our_fields_and_the_gemini_facts_pass_the_real_checks(monkeypatch):
    assert intake._gemini_schema()["properties"]["facts"]["items"]["properties"]["field"]["enum"] == list(FIELDS)
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    proposed = intake.propose_facts_gemini(PAGES, lambda k, b: reply(json.dumps({"facts": [FACT]})))
    sheet = intake.build_sheet(proposed, PAGES)
    got = next(f for f in sheet["facts"] if f["field"] == "default_date")
    assert got["confidence"] == "high"


def test_a_quote_gemini_invents_is_low_confidence(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    wrong = dict(FACT, quote="Date of default: 15 March 2024")
    sheet = intake.build_sheet(intake.propose_facts_gemini(PAGES, lambda k, b: reply(json.dumps({"facts": [wrong]}))), PAGES)
    assert next(f for f in sheet["facts"] if f["field"] == "default_date")["confidence"] == "low"


def test_no_usable_reply_is_an_error_not_a_guess(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    with pytest.raises(RuntimeError, match="SAFETY"):
        intake.propose_facts_gemini(PAGES, lambda k, b: {"candidates": [{"finishReason": "SAFETY"}]})
    with pytest.raises(RuntimeError):
        intake.propose_facts_gemini(PAGES, lambda k, b: reply("not json"))


def test_missing_key_stops_with_a_clear_message(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(SystemExit, match="GEMINI_API_KEY"):
        intake.propose_facts_gemini(PAGES, lambda k, b: reply("{}"))
