## Consistency

BLOCKED, 3 Blockers. The Debtor name, Amount in Default and Date of Default each differ between documents. Checkpoint 1: passed by Advocate override (see Human Checkpoint 1).

### 1 Debtor name
Status: BLOCKER. Rule R8.

| Document | Value |
|----------|-------|
| filing-details.md | Moonrise Exports Pvt Ltd |
| documents/loan-agreement.md (Borrower) | Moonrise Exports Pvt Ltd |
| documents/account-statement.md (Borrower) | Moonrise Exports Pvt Ltd |
| documents/recall-notice.md | Moonrise Export Pvt Ltd (differs: "Export" vs "Exports") |

Correction needed: the recall notice must carry the exact name "Moonrise Exports Pvt Ltd" (reissue or correct it).

### 2 Amount in Default
Status: BLOCKER. Rule R8.

| Document | Value |
|----------|-------|
| filing-details.md ("Amount claimed") | Rs 85,00,000 |
| documents/account-statement.md (outstanding principal and interest) | Rs 85,00,000 |
| documents/recall-notice.md (demanded) | Rs 88,00,000 (differs) |
| documents/loan-agreement.md | not stated (Rs 1,00,00,000 is the sanctioned facility, not an amount owed; not compared) |

Correction needed: the Bank must confirm the one amount owed and make the recall notice and filing agree (Rs 85,00,000 or Rs 88,00,000, not both).

### 3 Date of Default
Status: BLOCKER. Rule R8 (and R2: Limitation counts from the Date of Default).

| Document | Value |
|----------|-------|
| filing-details.md | 2021-05-11 |
| documents/account-statement.md (first missed instalment) | 2021-02-10 |
| documents/account-statement.md (account classified NPA) | 2021-05-11 (NPA date, not the Date of Default) |
| documents/recall-notice.md ("due since") | 2021-05-11 (recall notice due date, not the Date of Default) |
| documents/loan-agreement.md | not stated |
| Information utility record | not found (R3 is the Report agent's; checked against the account statement alone) |

The filing uses 2021-05-11, which is the NPA date and the recall notice due date, instead of the first date of non-payment, 2021-02-10.
Correction needed: filing-details.md must state the Date of Default as 2021-02-10.

### Known Defects

| Level | Rule | Defect | Source |
|-------|------|--------|--------|
| BLOCKER | R8 | Name mismatch: "Moonrise Export Pvt Ltd" vs "Moonrise Exports Pvt Ltd" | recall-notice.md vs filing-details.md, loan-agreement.md, account-statement.md |
| BLOCKER | R8 | Amount mismatch: Rs 88,00,000 vs Rs 85,00,000 | recall-notice.md vs filing-details.md, account-statement.md |
| BLOCKER | R8 | Date of Default stated 2021-05-11 (NPA date / recall due date); first missed instalment is 2021-02-10 | filing-details.md vs account-statement.md |

The Report agent runs once both this and `/ibc-limitation` are done.

