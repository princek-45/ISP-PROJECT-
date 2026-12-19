# 03: Nine more cases and a results report

**What to build:** Nine more synthetic **Case files** with planted defects (for example a missing **Critical field**, conflicting dates, a wrong amount, an absent affidavit or Form C), each with its own answer key. One command runs `intake` on all ten cases and prints a report per case: fields correct, quotes verified, **Critical fields** correctly **UNKNOWN**. The report is labelled "synthetic test set, not real bank files". Scanned versions and OCR stay out of this ticket (second step).

**Blocked by:** 02: Intake Agent on one case, end to end.

**Status:** ready-for-human

**Note:** built and tested with recorded model proposals and the real PDFs. The live model run (`py "intake agent/report.py"`, or the live test in `intake agent/tests/test_intake.py`) still needs the user's ANTHROPIC_API_KEY, so the scores on a live model are not yet measured.

- [x] Ten cases exist, each with a planted defect and an answer key.
- [x] The report shows per-case and overall results, including every case where a **Critical field** came out wrong.
- [x] No planted missing **Critical field** is ever reported as filled and verified.
- [x] The report carries the "synthetic test set, not real bank files" label.
- [x] All data is fictional.
