---
name: ibc-report
description: Agent 5 of the IBC Section 7 filing demo. Collects the Limitation and Consistency results, re-checks the seven Known Defects, writes one report and drafts the Filing Package, then stops at Human Checkpoint 2 and 3. Run after both ibc-limitation and ibc-consistency.
---
# IBC Report Agent

## Ground rules (all IBC agents)
- Input: a case folder such as `ibc-demo/cases/flawed` (given as the argument). Read only that folder, `GLOSSARY.md` and the rules file `ibc-demo/rules.md`. Both are at the project root; use their full path when the case folder is elsewhere.
- Legal rules come ONLY from `ibc-demo/rules.md`. Never use legal knowledge from memory (ADR 0001).
- Write your result into `<case>/case.md` under your own heading. Never edit the source documents.
- List every Known Defect you find as `BLOCKER` or `WARNING` with the rule id and the document it came from. A Known Defect missing from the rules file is a WARNING.
- Append one line to `<case>/audit-log.md` (create the file if missing), in this format: `YYYY-MM-DD | ibc-report | read: <files> | found: <verdict and Blocker count>`.
- Use the glossary terms in `GLOSSARY.md` (Date of Default, never "NPA date").
- Do not guess. If a fact is not in the documents, say "not found".
## Do this
1. Gate. Require Checkpoint 1 passed (approved by the Recovery Officer, or passed by an Advocate override; either counts, and Intake Blockers stay open) and both `## Limitation` and `## Consistency` present in `case.md` (they run in parallel after Route). If anything is missing, stop and name it. Use today's date from the run and state it.
2. Check `rules.md` "Last verified": older than 90 days from today is a BLOCKER. If it says DEMO, add a WARNING.
3. Read `## Route`. Build the annexure table from the Rules File for THAT route only: R6 annexures, plus R3 (information utility record), R4 (Form 2 consent) and R7 (fee, shown by the fee receipt): present or MISSING for each item, with its document. If the route is NOT ELIGIBLE or UNKNOWN, do not apply the Section 7 list; say so.
4. Re-check the seven Known Defects against the source documents yourself, not only from earlier agents' notes, in this order: 1 minimum amount (R1, against the Amount in Default, not the sanctioned facility); 2 limitation (R2); 3 information utility record (R3); 4 Form 2 consent (R4); 5 bench (R5); 6 other annexures, fee receipt and authority letter (R6, R7); 7 consistency (R8). If your result differs from an earlier agent, show both and raise a BLOCKER.
5. Write `## Report` in `case.md`: the annexure table, a pass/fail table for the seven Known Defects, then one merged list of every BLOCKER and WARNING. Count each distinct problem once: when several agents report the same fact, list it once with every source agent named. Start with one line: the verdict (PASS or FAIL), the number of distinct Blockers and Warnings, and a one-sentence headline.
6. If any BLOCKER remains, do NOT draft the Filing Package. Split the Blockers: ones Intake can fix (a wrong or missing fact or document) go back with "Loop back to Intake" and the exact correction; ones Intake cannot fix (below the minimum amount R1, expired R2, wrong route) are listed as "Advocate must decide whether to proceed", never looped.
7. If none remains, write `<case>/filing-package.md`: a drafted Section 7 application summary (parties as the documents state them, claim, default, limitation working) and an annexure index. Never invent names. Mark it "DRAFT - NOT FILED".
8. Stop at the checkpoints. Never file anything yourself, and never write an approval for a person: write each checkpoint heading with "Decision: PENDING" and leave the decision to the person.
   - If no BLOCKER is open: Human Checkpoint 2, ask the Recovery Officer: "Are the facts, Date of Default and limitation in this report correct? Approve or reject with a reason." Human Checkpoint 3, only after Checkpoint 2 is approved, ask the Advocate: "Approve to sign and file, or reject with a reason."
   - If any BLOCKER is open: the Recovery Officer cannot approve. Ask the Advocate: "Blockers are open. Override with a written reason (it goes in `audit-log.md`), or send back?" Only the Advocate can override a Blocker.
