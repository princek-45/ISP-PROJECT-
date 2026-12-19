# Rules the Route agent uses (copied from ibc-demo/rules.md)

| Id | Rule | Value |
|----|------|-------|
| R1 | Minimum default amount | Rs 1,00,00,000 (1 crore) |
| R5 | Bench | The bench covering the Corporate Debtor's registered office city. Ahmedabad -> Ahmedabad Bench; Mumbai -> Mumbai Bench; Delhi -> New Delhi Bench |

## Route table (R9, DEMO VALUES)

Route picks the filing kind from who is filing. A kind may be picked only if its row says rules are loaded. Otherwise the result is NOT ELIGIBLE, with a Blocker "no rules in the Rules File for this section".

| Filer and debt | Section | Rules loaded |
|----------------|---------|--------------|
| Lender owed a financial debt (bank, NBFC, ARC): Financial Creditor | Section 7 | Yes (R1 to R8 above) |
| Supplier or employee owed an operational debt: Operational Creditor | Section 9 | No |
| The Corporate Debtor itself: Corporate Applicant | Section 10 | No |
