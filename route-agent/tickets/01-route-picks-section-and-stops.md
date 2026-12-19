# 01: Route picks the section and stops when there are no rules

**What to build:** Run the Route Agent on a case and it names the **Route** (Section 7, 9, 10 or not eligible) from who is filing and what kind of debt it is, using the route table in the **Rules File**. If the Rules File has no rules for that section, Route says NOT ELIGIBLE, raises one **Blocker**, and marks every later check NOT CHECKED. The result is written to the **Case File** as the path walked: a verdict line, numbered checks in order, a stop line where it halted, and a Known Defects table.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [x] `supplier` returns NOT ELIGIBLE with exactly one Blocker, no bench or amount rule applied, and the stop line shown
- [x] A new fixture with an NBFC lender routes to Section 7 as a Financial Creditor
- [x] A new fixture that never states the lender or debt kind returns an UNKNOWN Blocker, not a guess
- [x] Every check cites a rule id and a source document; one audit-log line is written per run
- [x] Section 9 and 10 rows added to the Rules File later are picked up with no change to the agent
