# Route results from each sample case (copied from case.md)

---
## Case: clean
## Route

Run: 2026-12-14. Checkpoint 1 approved. Sources: Intake, filing-details.md, loan-agreement.md, `ibc-demo/rules.md`.

| Check | Result | Source |
|-------|--------|--------|
| Filing kind | Section 7 Application by a Financial Creditor (Demo National Bank, the lender). Filing kind not named in filing-details.md: not found; Section 7 is the only kind in scope. | loan-agreement.md |
| Registered office city | Ahmedabad | filing-details.md; loan-agreement.md |
| Correct bench (R5) | Ahmedabad Bench | rules.md R5 |
| Bench named | Ahmedabad Bench: MATCH | filing-details.md |
| Minimum amount (R1) | Rs 4,20,00,000 claimed, at or above Rs 1,00,00,000: PASS | filing-details.md; rules.md R1 |

### Known Defects found

None.

Next: run `/ibc-consistency ibc-demo/cases/clean`.


---
## Case: flawed
## Route

Run: 2026-12-15. Checkpoint 1 passed by Advocate override (7 Intake BLOCKERs still open). Sources: Intake section, filing-details.md, loan-agreement.md, `ibc-demo/rules.md` (R1, R5, R9).

| Check | Result | Source |
|-------|--------|--------|
| Who is filing | Demo National Bank, the lender | loan-agreement.md ("Lender: Demo National Bank") |
| Kind of debt | Financial debt: a Rs 1,00,00,000 term loan | loan-agreement.md ("Facility: ... term loan") |
| Route (R9) | Section 7: Financial Creditor. Rules loaded: Yes | rules.md R9 |
| Filing kind named by the Bank | not found (Route decided from the loan agreement) | filing-details.md |
| Registered Office city | Ahmedabad (same in both documents) | filing-details.md; loan-agreement.md |
| Bench (R5) | Ahmedabad Bench | rules.md R5 |
| Bench named by the Bank | Mumbai Bench: NO MATCH | filing-details.md |

### Minimum amount (R1): Rs 1,00,00,000

| Amount in Default | Value | Source | Result |
|-------------------|-------|--------|--------|
| Stated by the Bank | Rs 85,00,000 | filing-details.md | Rs 15,00,000 below |
| Outstanding | Rs 85,00,000 | account-statement.md | Rs 15,00,000 below |
| Demanded | Rs 88,00,000 | recall-notice.md | Rs 12,00,000 below |

The Rs 1,00,00,000 in the loan agreement is the sanctioned facility, not an amount owed, so it is not tested. Every amount is below the minimum, so the result is not UNKNOWN.

### Known Defects found

| Level | Rule | Defect | Source |
|-------|------|--------|--------|
| BLOCKER | R5 | Wrong bench: Mumbai named, Ahmedabad required | filing-details.md |
| BLOCKER | R1 | Amount in Default is below Rs 1,00,00,000 on every figure (Rs 85,00,000 to Rs 88,00,000) | filing-details.md; account-statement.md; recall-notice.md |

These two are reported here only; Intake did not raise them.

Next: run `/ibc-consistency ibc-demo/cases/flawed`.

---
## Case: nbfc
## Route

**PASSED.** Demo Finserv Ltd, an NBFC, is a lender owed a financial debt, so Section 7 applies; bench Ahmedabad is correct and every amount is above the minimum.

Run: 2026-12-15. Checkpoint 1 approved (test fixture). Sources: Intake section, `ibc-demo/rules.md` (R1, R5, R9).

1. **Who is filing: PASS.** Demo Finserv Ltd, a non-banking finance company (NBFC) that lent the money. Rule: R9. Source: loan-agreement.md.
2. **Kind of debt: PASS.** Financial debt: a Rs 2,00,00,000 term loan. Rule: R9. Source: loan-agreement.md.
3. **Route and rules loaded: PASS.** R9 gives Section 7 (Financial Creditor) for a lender owed a financial debt; rules loaded: Yes. Rule: R9. Source: rules.md.
4. **Bench: PASS.** Registered Office city Ahmedabad (filing-details.md and loan-agreement.md agree). R5 gives the Ahmedabad Bench; the lender named the Ahmedabad Bench. Rule: R5. Source: filing-details.md; loan-agreement.md.
5. **Minimum amount: PASS.** R1 minimum is Rs 1,00,00,000. Every amount owed is above it: Rs 1,80,00,000 stated (filing-details.md), outstanding (account-statement.md), demanded (recall-notice.md). The Rs 2,00,00,000 sanctioned facility is not an amount owed, so it is not tested. Rule: R1. Source: filing-details.md; account-statement.md; recall-notice.md.

### Known Defects found

| Level | Rule | Defect | Source |
|-------|------|--------|--------|
| none | | No Route Blockers or Warnings. | |

Next: run `/ibc-consistency ibc-demo/cases/nbfc`.

---
## Case: pune
## Route

Run: 2026-12-15. Checkpoint 1 approved. Sources: Intake section, filing-details.md, loan-agreement.md, account-statement.md, recall-notice.md, `ibc-demo/rules.md` (R1, R5, R9).

| Check | Result | Source |
|-------|--------|--------|
| Who is filing | Demo National Bank, the lender | loan-agreement.md |
| Kind of debt | Financial debt: a Rs 3,00,00,000 term loan | loan-agreement.md |
| Route (R9) | Section 7: Financial Creditor. Rules loaded: Yes | rules.md R9 |
| Registered Office city | Pune (same in both documents) | filing-details.md; loan-agreement.md |
| Bench (R5) | UNKNOWN. R5 lists only Ahmedabad, Mumbai and Delhi; Pune is not listed. | rules.md R5 |
| Bench named by the Bank | Mumbai Bench. Not accepted: R5 gives no bench for Pune, and the nearest bench is not used. | filing-details.md |

### Minimum amount (R1): Rs 1,00,00,000

| Amount in Default | Value | Source | Result |
|-------------------|-------|--------|--------|
| Stated by the Bank | Rs 2,50,00,000 | filing-details.md | At or above the minimum |
| Outstanding | Rs 2,50,00,000 | account-statement.md | At or above the minimum |
| Demanded | Rs 2,50,00,000 | recall-notice.md | At or above the minimum |

The Rs 3,00,00,000 sanctioned facility is not an amount owed, so it is not tested. R1 passes on every figure.

### Known Defects found

| Level | Rule | Defect | Source |
|-------|------|--------|--------|
| BLOCKER | R5 | Bench UNKNOWN: Registered Office city Pune is not in R5. An Advocate must add the correct bench for Pune to the Rules File. | rules.md R5; filing-details.md |

Next: run `/ibc-consistency ibc-demo/cases/pune`.

---
## Case: supplier
## Route

**NOT ELIGIBLE.** Sunrise Packaging LLP is a supplier owed an operational debt (Section 9), and the Rules File has no Section 9 rules.

Run: 2026-12-15 (re-run in the path-walked format). Checkpoint 1 approved. Sources: Intake section, `ibc-demo/rules.md` (R9).

1. **Who is filing: PASS.** Sunrise Packaging LLP, a supplier of packaging material. Rule: R9. Source: supply-agreement.md.
2. **Kind of debt: PASS.** Operational debt: unpaid invoices for goods supplied, not a loan. Rule: R9. Source: invoice-statement.md; demand-notice.md.
3. **Route and rules loaded: BLOCKER.** R9 gives Section 9 (Operational Creditor), rules loaded: No. Rule: R9. Source: rules.md.

**Route stopped here. Later checks were not run.**

4. **Bench: NOT CHECKED.** R5 is a Section 7 rule and no rules are loaded for Section 9.
5. **Minimum amount: NOT CHECKED.** R1 is a Section 7 rule and no rules are loaded for Section 9.

No rule was taken from memory (ADR 0001).

### Known Defects found

| Level | Rule | Defect | Source |
|-------|------|--------|--------|
| BLOCKER | R9 | No rules in the Rules File for this section (Section 9). An Advocate must add them before this case can be checked. | rules.md R9 |

The case cannot move on until an Advocate fixes the Blocker.

---
## Case: unstated
## Route

**BLOCKED (UNKNOWN).** The documents do not say whether the Claimant is a lender or a supplier, or what kind of debt this is, so the Route cannot be decided.

Run: 2026-12-15. Checkpoint 1 approved (test fixture). Sources: Intake section, `ibc-demo/rules.md` (R9).

1. **Who is filing: UNKNOWN.** Cobalt Holdings is named only as "the Claimant". No document says whether it is a lender, a supplier or the debtor itself. Rule: R9. Source: agreement.md.
2. **Kind of debt: UNKNOWN.** agreement.md says "amounts were advanced" and does not say whether this is a loan or payment for goods or services. Rule: R9. Source: agreement.md; statement.md.
3. **Route and rules loaded: UNKNOWN.** R9 needs the filer and the debt kind; neither is stated, so no section is picked. No guess was made. Rule: R9. Source: rules.md.

**Route stopped here. Later checks were not run.**

4. **Bench: NOT CHECKED.** No route, so it is not known which rules apply.
5. **Minimum amount: NOT CHECKED.** No route, so it is not known which rules apply.

### Known Defects found

| Level | Rule | Defect | Source |
|-------|------|--------|--------|
| BLOCKER | R9 | Route UNKNOWN: the documents do not state who is filing or the kind of debt. The Bank or Advocate must supply a document that does. | agreement.md; statement.md; filing-details.md |

The case cannot move on until an Advocate fixes the Blocker.
