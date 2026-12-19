---
name: ibc-consistency
description: Agent 3 of the IBC Section 7 filing demo. Cross-checks names, amounts and dates across all documents. Runs in parallel with ibc-limitation after ibc-route; the Report agent collects both.
---
# IBC Consistency Agent

## Ground rules (all IBC agents)
- Input: a case folder such as `ibc-demo/cases/flawed` (given as the argument). Read only that folder, `GLOSSARY.md` and the rules file `ibc-demo/rules.md`. Both are at the project root; use their full path when the case folder is elsewhere.
- Legal rules come ONLY from `ibc-demo/rules.md`. Never use legal knowledge from memory (ADR 0001).
- Write your result into `<case>/case.md` under your own heading. Never edit the source documents (read them only). Limitation and Consistency run at the same time, so only append to `case.md` and `audit-log.md`; never rewrite them.
- List every Known Defect you find as `BLOCKER` or `WARNING` with the rule id and the document it came from. A Known Defect missing from the rules file is a WARNING.
- Append one line to `<case>/audit-log.md` (create the file if missing), in this format: `YYYY-MM-DD | ibc-consistency | read: <files> | found: <verdict and Blocker count>`.
- Read `GLOSSARY.md` first and use its terms (Amount in Default, Date of Default, never "NPA date").
- Do not guess. If a fact is not in the documents, say "not found".

## Do this
1. Gate. Require Checkpoint 1 passed (approved by the Recovery Officer, or passed by an Advocate override; either counts) in `case.md`. If missing, stop and say so. You do not depend on Route. You may read the whole file but ignore `## Limitation`: you run in parallel with it.
2. Apply rule R8 to three fields: Corporate Debtor name, Amount in Default, Date of Default. For each field, list the value stated in every document and in `filing-details.md`, with the document name, in one comparison table. "Borrower", "Debtor" and "Customer" all mean the Corporate Debtor. Compare character by character: any difference, even one letter or one digit, is a BLOCKER; show both values side by side. A document that does not state the field is a "not stated" row, not a mismatch. Compare only amounts stated as owed: a sanctioned facility amount, a fee or any other figure is not an Amount in Default.
3. The Date of Default is the first date the debt went unpaid. Check the date stated in `filing-details.md` against the first date of non-payment in the account statement, the information utility record and the recall notice. If the filing uses the NPA date or a recall notice due date ("due since ...") instead, name which one and raise a BLOCKER. A missing information utility record is not your Blocker (the Report agent owns R3): check against the account statement alone and say so.
4. If a field cannot be found in any document, or the documents are too unclear to compare, the result for that field is UNKNOWN: a BLOCKER, never a guess.
5. Write `## Consistency` in `case.md` as the path walked (it is the handoff to the Report agent). Start with one line: the verdict (CONSISTENT, BLOCKED or BLOCKED (UNKNOWN)), the number of Blockers, and a one-sentence headline. Then number the checks: 1 Debtor name, 2 Amount in Default, 3 Date of Default. Give each its own block: status (PASS, BLOCKER or UNKNOWN), the comparison table rows, the rule id (R8), and the source documents. End with the Known Defects table; if there are none, write one line: "Known Defects: none."
6. For each BLOCKER, name the exact correction needed (if there are none, write "No correction needed") (do not make it: source documents are read-only). You do not decide the loop back to Intake: the Report agent does. Tell the user the Report agent runs once both this and `/ibc-limitation` are done.
