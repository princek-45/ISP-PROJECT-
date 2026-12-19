## Consistency

CONSISTENT, 0 Blockers: Debtor name, Amount in Default and Date of Default match in every document that states them.

### 1 Debtor name
- Status: PASS
- Rule: R8

| Document | Value |
|----------|-------|
| filing-details.md | Sunrise Textiles Pvt Ltd |
| documents/account-statement.md (Borrower) | Sunrise Textiles Pvt Ltd |
| documents/iu-record.md (Debtor) | Sunrise Textiles Pvt Ltd |
| documents/loan-agreement.md (Borrower) | Sunrise Textiles Pvt Ltd |
| documents/recall-notice.md (To) | Sunrise Textiles Pvt Ltd |
| documents/authority-letter.md, fee-receipt.md, rp-consent.md | not stated |

- Source: filing-details.md; documents/ as listed.

### 2 Amount in Default
- Status: PASS
- Rule: R8

| Document | Value |
|----------|-------|
| filing-details.md | Rs 4,20,00,000 |
| documents/account-statement.md (outstanding principal and interest) | Rs 4,20,00,000 |
| documents/iu-record.md | Rs 4,20,00,000 |
| documents/recall-notice.md (demand) | Rs 4,20,00,000 |
| documents/loan-agreement.md | not stated (Rs 5,00,00,000 is the sanctioned facility, not an amount owed; not compared) |
| other documents | not stated (fee Rs 25,000 is a filing fee, not a debt) |

- Source: filing-details.md; documents/ as listed.

### 3 Date of Default
- Status: PASS
- Rule: R8

| Document | Value |
|----------|-------|
| filing-details.md | 2024-06-15 |
| documents/account-statement.md (first missed instalment) | 2024-06-15 |
| documents/iu-record.md (date of default) | 2024-06-15 |
| documents/recall-notice.md (due since) | 2024-06-15 |
| documents/account-statement.md (NPA classification) | 2024-09-14 (NPA date, not used; filing does not use it) |

The filing uses the first date of non-payment (matches the account statement and the information utility record), not the NPA date or the recall notice date (2024-09-01).
- Source: filing-details.md; documents/account-statement.md; documents/iu-record.md; documents/recall-notice.md.

Known Defects: none.

No correction needed. The Report agent runs once both this and `/ibc-limitation` are done.

