## Limitation

WITHIN TIME. 0 Blockers. Last day to file is 2027-06-15, 178 days after today (2026-12-19), so the filing is within Limitation.

### 1 Date of Default
- Status: PASS
- Found: 2024-06-15, the first missed instalment. Every document that gives a first-non-payment date agrees. The NPA date (2024-09-14) and the recall notice's "due since" wording were not used as a start date.
- Rule: R2
- Source: documents/account-statement.md ("First missed instalment: 2024-06-15"); documents/iu-record.md ("Date of default: 2024-06-15"); filing-details.md ("Date of Default stated: 2024-06-15", same date, read only)

### 2 Limitation period (R2)
- Status: PASS
- Found: 3 years from the Date of Default. Working: 2024-06-15 + 3 years = 2027-06-15, the last day to file. The date exists in the target year, so there is no 29 February issue.
- Rule: R2
- Source: ibc-demo/rules.md (R2)

### 3 Acknowledgement
- Status: PASS
- Found: no acknowledgement found. All 7 documents in `documents/` and `filing-details.md` were read. None is a written acknowledgement of the debt, so the period is not restarted.
- Rule: R2
- Source: documents/ (all 7 files); filing-details.md

### 4 Result against today's date
- Status: PASS
- Found: Date used: 2026-12-19. Last day 2027-06-15 is 178 days away. That is more than 90 days, so WITHIN TIME (not EXPIRING SOON).
- Rule: R2
- Source: ibc-demo/rules.md (R2); today's date given for this run (2026-12-19)

Known Defects: none.

The Report agent runs once both this and `/ibc-consistency` are done.


