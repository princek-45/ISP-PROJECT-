# Limitation agent: spec

**Job:** decide whether a Section 7 application is still within Limitation (rule R2).

**Runs:** after Route, in parallel with Consistency. It never reads Consistency's result. The Report agent collects both.

**Steps:** gate (Checkpoint 1 passed, Route has a verdict) -> find the Date of Default (first non-payment, never the NPA date) -> add the R2 period -> look for a written acknowledgement -> compare with today.

**Fail closed:** a date that cannot be found, or that documents disagree on, is UNKNOWN: a Blocker, never a guess. Rules come only from the Rules File (ADR 0001). If Route is NOT ELIGIBLE or UNKNOWN, Limitation writes NOT CHECKED and stops.

**Verdicts:** WITHIN TIME, EXPIRING SOON (90 days or fewer, a Warning), EXPIRED (Blocker), BLOCKED (UNKNOWN), NOT CHECKED.

**Does not:** stop for a human checkpoint, edit source documents, or judge mismatches between documents (Consistency owns those).
