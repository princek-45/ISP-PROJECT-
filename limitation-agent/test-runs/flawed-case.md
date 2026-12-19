## Limitation

EXPIRED, 1 Blocker. Limitation ran out on 2024-02-10, long before today (2026-12-19).

### 1 Date of Default
Status: PASS. 2021-02-10, the first missed instalment. Source: documents/account-statement.md. No information utility record was found (the Report agent owns R3), so this rests on the account statement alone. `filing-details.md` gives "Date of Default" 2021-05-11, which is the NPA date (account-statement.md), not a first-non-payment date. I ignored it; Consistency owns that mismatch. The recall notice's "due since 2021-05-11" is a due date, also not used. Rule R2 (Date of Default, never the NPA date).

### 2 Limitation period (R2)
Status: PASS. R2 gives 3 years. Working: 2021-02-10 + 3 years = 2024-02-10 (last day to file). Source: ibc-demo/rules.md (R2); documents/account-statement.md.

### 3 Acknowledgement
Status: PASS. No acknowledgement found. The recall notice (2021-06-01) is a demand by the Bank, not a written acknowledgement of the debt by the Corporate Debtor. Documents read: loan-agreement.md, account-statement.md, recall-notice.md, filing-details.md. Rule R2.

### 4 Result against today's date
Status: BLOCKER. Today's date used: 2026-12-19. Last day 2024-02-10 is past by 2 years 10 months. EXPIRED. Even on the Bank's stated 2021-05-11, the last day would be 2024-05-11, also past. Rule R2. Source: account-statement.md.

### Known Defects

| Level | Rule | Defect | Source |
|-------|------|--------|--------|
| BLOCKER | R2 | Out of Limitation: last day 2024-02-10, today 2026-12-19, no acknowledgement found | documents/account-statement.md; ibc-demo/rules.md |

