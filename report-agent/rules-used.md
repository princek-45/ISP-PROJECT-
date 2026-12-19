# Rules File (DEMO VALUES)

Last verified: 2026-12-14 by: DEMO (not a real advocate; replace before real use)

The agents read legal rules only from this file (ADR 0001). If "Last verified" is older than 90 days, Report raises a Blocker.

| Id | Rule | Value |
|----|------|-------|
| R1 | Minimum default amount | Rs 1,00,00,000 (1 crore) |
| R2 | Limitation | 3 years from the Date of Default (first date of non-payment, never the NPA date). A written acknowledgement of the debt before expiry restarts it. |
| R3 | Proof of default | Information utility default record is required |
| R4 | Consents | Written consent of the proposed resolution professional (Form 2) |
| R5 | Bench | The bench covering the Corporate Debtor's registered office city. Ahmedabad -> Ahmedabad Bench; Mumbai -> Mumbai Bench; Delhi -> New Delhi Bench |
| R6 | Required annexures | Loan agreement; account statement; recall notice; information utility record; Form 2 consent; fee receipt; authority letter for signatory |
| R7 | Filing fee | Rs 25,000 |
| R8 | Consistency | Debtor name, Amount in Default and Date of Default must match in every document |

## Route table (R9, DEMO VALUES)

Route picks the filing kind from who is filing. A kind may be picked only if its row says rules are loaded. Otherwise the result is NOT ELIGIBLE, with a Blocker "no rules in the Rules File for this section".

| Filer and debt | Section | Rules loaded |
|----------------|---------|--------------|
| Lender owed a financial debt (bank, NBFC, ARC): Financial Creditor | Section 7 | Yes (R1 to R8 above) |
| Supplier or employee owed an operational debt: Operational Creditor | Section 9 | No |
| The Corporate Debtor itself: Corporate Applicant | Section 10 | No |
