# 03: Advocate-only override and handoff wording across the pipeline

**What to build:** While any Blocker is open, only the **Advocate** can let a run pass a **Human Checkpoint**, with a written reason in the audit log. The Recovery Officer cannot. The wording is the same in every agent that stops at a checkpoint, Review reads the route from the Case File, and the demo README and slide 7 describe the same handoffs the agents actually use.

**Blocked by:** 01: Route picks the section and stops when there are no rules, 02: Route owns the bench and amount checks and fails closed

**Status:** ready-for-agent

- [ ] Run `clean` end to end: no Blockers, all three checkpoints reachable, Review drafts the Filing Package
- [ ] Run `flawed` from Intake: the Recovery Officer cannot approve Checkpoint 1 or 2 with Blockers open; an Advocate override with a reason is logged and the Blockers stay listed
- [ ] Review builds its annexure table from the chosen route only, and does not apply the Section 7 list to a NOT ELIGIBLE case
- [ ] The demo README and slide 7 say Intake extracts facts, Route writes its result to the Case File, and Review checks annexures
