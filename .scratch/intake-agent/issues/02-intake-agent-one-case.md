# 02: Intake Agent on one case, end to end

**What to build:** `intake <case_folder>` reads a **Case file**, has the Claude model (`claude-sonnet-5-5`, set in one constant) propose **Facts**, and writes `fact_sheet.json`. Code, not the model, decides confidence: the quote must appear word for word on the stated page and dates and amounts must parse. A failed check keeps the **Fact** as low confidence for Check 1. Conflicting values across documents stay as separate **Facts**. A **Critical field** that is missing or fails becomes **UNKNOWN**. The model does no arithmetic, applies no rules and generates no citations. Needs `ANTHROPIC_API_KEY` set by the user in their environment; each run costs a small API charge. Installs `anthropic`, `pypdf`, `reportlab` and `pytest` (ask the user first).

**Blocked by:** 01: Synthetic case, answer key and scorer.

**Status:** ready-for-human

**Note:** built and tested with recorded model proposals and the real PDFs. The live model run (`py "intake agent/report.py"`, or the live test in `intake agent/tests/test_intake.py`) still needs the user's ANTHROPIC_API_KEY, so the scores on a live model are not yet measured.

- [x] Running `intake` on the ticket 01 case writes a `fact_sheet.json` that scores correctly against the key.
- [x] Every **Fact** carries field, value, document, page and exact quote.
- [x] A quote that does not appear on its page is marked low confidence, not dropped.
- [x] Differing values for one field appear as separate **Facts**.
- [x] A missing or failed **Critical field** is **UNKNOWN**, never filled by a guess.
- [x] The API key is read from the environment only and never written to a file.
- [x] Tests check only the `intake` command's output, not prompts or internals.
