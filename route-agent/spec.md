# Spec: Route Agent picks the filing route

Status: ready-for-agent

## Problem Statement

The Route Agent was built for one filing kind. It "confirmed" a **Section 7 Application** that no document named, so it checked nothing. It also reported R1 (minimum amount) and R5 (**Bench**) a second time after Intake had already raised them. When it could not decide, it said "not found" with no level, so a case could slip through as if nothing was wrong. The **Recovery Officer** also got a plain table that did not show where Route stopped.

## Solution

Route decides the **Route** from who is filing and what kind of debt it is, using the route table (R9) in the **Rules File**. It stops with NOT ELIGIBLE if the Rules File has no rules for that section. For a Section 7 case it checks the **Bench** (R5) and the **Amount in Default** (R1). Anything it cannot decide is an UNKNOWN **Blocker**. Route is the only agent that reports R1 and R5. Its result is written as the path walked: numbered checks in order, a verdict line, and a stop line where it halted.

## User Stories

1. As a Recovery Officer, I want the verdict first (PASSED, BLOCKED, NOT ELIGIBLE or BLOCKED (UNKNOWN)), so that I see the outcome at a glance.
2. As a Recovery Officer, I want the checks listed in the order Route ran them, so that I can follow its reasoning.
3. As a Recovery Officer, I want a stop line where Route halted and the later checks marked NOT CHECKED, so that I know what was never looked at.
4. As an Advocate, I want every check to cite a rule id and a source document, so that I can verify it myself.
5. As an Advocate, I want Route to refuse any section the Rules File has no rules for, so that no legal rule is ever taken from memory (ADR 0001).
6. As an Advocate, I want to add Section 9 or Section 10 rows to the Rules File and have Route use them with no agent change, so that scope grows by editing rules only.
7. As a Bank, I want an NBFC or asset reconstruction company lender to be routed as a **Financial Creditor**, so that non-bank lenders are not wrongly turned away.
8. As a Recovery Officer, I want a supplier's claim to return NOT ELIGIBLE with one clear Blocker, so that I do not chase Section 7 defects that do not apply.
9. As a Recovery Officer, I want a city that is not in R5 to give an UNKNOWN Blocker, so that Route never picks the nearest bench.
10. As a Recovery Officer, I want every amount the documents give as owed to be tested against R1, so that one favourable figure cannot hide a shortfall.
11. As a Recovery Officer, I want amounts that fall on both sides of the minimum to give an UNKNOWN Blocker, so that the doubt is visible.
12. As a Recovery Officer, I want the sanctioned facility excluded from the amount test, so that the loan size is not mistaken for the debt.
13. As an Advocate, I want R1 and R5 reported once, by Route only, so that the same defect does not appear twice.
14. As an Advocate, I want Route to run even when Intake has open Blockers, so that I see every defect in one pass.
15. As an Advocate, I want only myself to be able to override a Blocker, with a written reason in the audit log, so that no one clicks through defects.
16. As an Advocate, I want one audit-log line per Route run, so that every decision can be traced.

## Implementation Decisions

- **Route table (R9)** in the Rules File maps filer and debt kind to a section and says whether rules are loaded. Today only Section 7 is loaded; Sections 9 and 10 are listed as not loaded.
- **Order of checks:** who is filing, kind of debt, route and rules loaded, bench, minimum amount. If rules are not loaded, Route stops after check 3.
- **UNKNOWN is a Blocker.** A missing or unclear lender type, a city not in R5, different cities across documents, no bench named, or amounts on both sides of R1 all fail closed.
- **Ownership:** Route owns R1 and R5. Intake only extracts facts. Required annexures (R3, R4, R6, R7) are checked by Review against the chosen route's list.
- **Handoff:** Route writes `## Route` in the **Case File**; later agents read it from there. Slide 7 should say so instead of "passes to the Report Agent".
- **Checkpoints:** while any Blocker is open the Recovery Officer cannot approve; only the Advocate can override, with a reason.
- **Glossary** terms used: Route, Bench, Registered Office, Amount in Default, Bank (widened to include NBFCs and ARCs).
- The path-walked output format came from a throwaway prototype (variant B); the prototype file is kept only as a reference.

## Testing Decisions

- **One seam:** run the Route Agent on a case folder and check the `## Route` section of `case.md` and the new audit-log line. Nothing about how the agent reads files is tested.
- A good test checks only what an officer would see: the verdict, each check's status, the Blockers raised, and that skipped checks say NOT CHECKED.
- **Existing fixtures** are the prior art: `flawed` (wrong bench, amount below R1: two Blockers, reported once), `supplier` (Section 9: NOT ELIGIBLE, no R1 or R5 applied) and `pune` (UNKNOWN bench, R1 passes).
- **New fixtures needed:** amounts on both sides of Rs 1 crore (UNKNOWN R1); a lender that is an NBFC (routes to Section 7); no lender type stated (UNKNOWN route); different cities in two documents (UNKNOWN bench).
- `clean` must still pass with no Blockers from Route.

## Out of Scope

- Rules for Sections 9 and 10, and CIIRP (not yet notified). Those are for an Advocate to add to the Rules File.
- Changes to the Consistency, Limitation or Review agents beyond what is listed above.
- Any real legal advice; the Rules File values are demo values.

## Further Notes

- Existing `## Route` sections in the three cases use the old table format and will change on the next run.
- The `flawed` case's Checkpoint 1 was passed by an Advocate override logged for this test.
