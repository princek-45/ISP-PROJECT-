# Consistency agent: spec

**Job:** check that the Corporate Debtor name, Amount in Default and Date of Default are the same in every document (rule R8).

**Runs:** after Route, in parallel with Limitation. It does not depend on Route and never reads Limitation's result. The Report agent collects both.

**Steps:** gate (Checkpoint 1 passed) -> build one comparison table per field -> compare character by character -> check the filing's Date of Default against the first non-payment date.

**Fail closed:** any difference is a Blocker with both values shown; a field that cannot be found is UNKNOWN: a Blocker. A sanctioned facility amount is not an Amount in Default. Using the NPA date or a recall notice due date as the Date of Default is a Blocker.

**Verdicts:** CONSISTENT, BLOCKED, BLOCKED (UNKNOWN).

**Does not:** stop for a human checkpoint, edit source documents, decide the loop back to Intake (Report does), or check for a missing information utility record (Report owns R3).
