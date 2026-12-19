## Report

Run: 2026-12-19. FAIL, 10 distinct BLOCKERs open, 0 WARNINGs. Filing Package NOT drafted.

Preconditions: Checkpoint 1 passed by Advocate override (all 7 Intake BLOCKERs stay open). `## Limitation` and `## Consistency` both present. Rules File "Last verified" 2026-12-14, 5 days before today (2026-12-19), within 90 days: PASS.

### Route and annexure table
Route: Section 7 (Financial Creditor, rules loaded). Annexures for Section 7 per R6, R3, R4, R7:

| Item | Rule | Status | Document |
|------|------|--------|----------|
| Loan agreement | R6 | Present | documents/loan-agreement.md |
| Account statement | R6 | Present | documents/account-statement.md |
| Recall notice | R6 | Present (name and amount differ, see R8) | documents/recall-notice.md |
| Information utility record | R6, R3 | MISSING | not found |
| Form 2 consent (resolution professional) | R6, R4 | MISSING | not found |
| Fee receipt (Rs 25,000) | R6, R7 | MISSING | not found |
| Authority letter for signatory | R6 | MISSING | not found |

### Seven Known Defects (re-checked by Report against the source documents)

| # | Known Defect | Rule | Result | Evidence |
|---|--------------|------|--------|----------|
| 1 | Below threshold | R1 | FAIL | Rs 85,00,000 (filing-details.md, account-statement.md) and Rs 88,00,000 (recall-notice.md) are both below Rs 1,00,00,000. The Rs 1,00,00,000 in loan-agreement.md is the sanctioned facility, not an amount owed. |
| 2 | Out of Limitation | R2 | FAIL | Date of Default 2021-02-10 (account-statement.md, first missed instalment) + 3 years = 2024-02-10. Today 2026-12-19. No acknowledgement found. Expired even on the Bank's 2021-05-11. Agrees with Limitation. |
| 3 | Missing proof of Default | R3 | FAIL | No information utility record in the case folder. |
| 4 | Missing Form 2 consent | R4 | FAIL | No Form 2 consent in the case folder. |
| 5 | Wrong bench | R5 | FAIL | Registered Office Ahmedabad (filing-details.md, loan-agreement.md) so Ahmedabad Bench; Bank names Mumbai Bench. |
| 6 | Missing annexure or fee | R6, R7 | FAIL | Fee receipt, authority letter missing (information utility record and Form 2 counted under 3 and 4). |
| 7 | Mismatched facts | R8 | FAIL | Name: recall notice "Moonrise Export Pvt Ltd". Amount: Rs 88,00,000 vs Rs 85,00,000. Date of Default: 2021-05-11 in filing-details.md vs 2021-02-10. Agrees with Consistency. |

My results match Limitation, Consistency and Route; no disagreement to raise.

### Merged BLOCKER and WARNING list

| # | Level | Rule | Defect | Source agent |
|---|-------|------|--------|--------------|
| 1 | BLOCKER | R1 | Amount in Default below minimum (Rs 85,00,000 and Rs 88,00,000 vs Rs 1,00,00,000) | Route; Report |
| 2 | BLOCKER | R2 | Out of Limitation: last day 2024-02-10 | Limitation; Report (Intake raised it as R8 / R2 on the Date of Default) |
| 3 | BLOCKER | R3 | Information utility record missing | Intake; Report |
| 4 | BLOCKER | R4 | Form 2 consent missing | Intake; Report |
| 5 | BLOCKER | R5 | Wrong bench: Mumbai named, Ahmedabad required | Route; Report |
| 6 | BLOCKER | R6 / R7 | Fee receipt missing (Rs 25,000) | Intake; Report |
| 7 | BLOCKER | R6 | Authority letter for signatory missing | Intake; Report |
| 8 | BLOCKER | R8 | Name mismatch: "Moonrise Export Pvt Ltd" in recall-notice.md | Intake; Consistency; Report |
| 9 | BLOCKER | R8 | Amount mismatch: Rs 88,00,000 vs Rs 85,00,000 | Intake; Consistency; Report |
| 10 | BLOCKER | R8 / R2 | Date of Default stated 2021-05-11 (NPA date); first missed instalment 2021-02-10 | Intake; Consistency; Report |

(Duplicates across agents are merged. Rows 2 and 10 are related but separate: one is the expiry, one is the wrong date.)

### Must be fixed
Add the information utility record, Form 2 consent, fee receipt and authority letter; correct filing-details.md to the Ahmedabad Bench and Date of Default 2021-02-10; reissue the recall notice with the exact name and the agreed amount; the Bank must confirm one Amount in Default. R1 (below minimum) and R2 (expired) cannot be fixed by paperwork, since the facts themselves fail the rule; the Advocate must decide whether to proceed at all.

Loop back to Intake.

Filing Package: NOT drafted (BLOCKERs open).

### Checkpoints (not run)
BLOCKERs are open, so the Recovery Officer cannot approve Checkpoint 2. Only the Advocate can override, with a written reason appended to `audit-log.md`. No approval recorded. Question for Checkpoint 2 once BLOCKERs clear: "Are the facts, Date of Default and limitation in this report correct? Approve or reject with a reason." Checkpoint 3 only after Checkpoint 2.
