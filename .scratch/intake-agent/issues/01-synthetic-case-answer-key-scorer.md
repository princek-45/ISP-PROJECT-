# 01: Synthetic case, answer key and scorer

**What to build:** One fictional **Case file** ("Meridian Textiles Pvt Ltd" / "Western Plains Bank") of five clean text PDFs, in which the NeSL default date (Form D) differs by a few days from the recall notice date. An answer key covers all 16 **Facts** (value, document, page, quote). A scoring command compares any `fact_sheet.json` to the key and reports fields correct, quotes verified, and **Critical fields** correctly marked **UNKNOWN**. Results are labelled "synthetic test set, not real bank files".

**Blocked by:** None (can start immediately).

**Status:** done

- [x] The Case file holds five PDFs and uses only fictional names and numbers.
- [x] The answer key lists all 16 **Facts**, with null where the documents do not state the value.
- [x] The answer key scores 100% against itself.
- [x] A sheet with a changed value, a wrong quote or a wrongly filled **Critical field** scores lower.
- [x] `default_date` in the key is the NeSL Form D date, kept apart from `npa_date` and `recall_notice_date`.
