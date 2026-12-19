# Consistency agent: everything in one place

Workflow: Intake -> Checkpoint 1 -> Route -> (Limitation || Consistency) -> Report -> Checkpoint 2 -> Checkpoint 3.

These are COPIES. The working skill must stay at `.claude/skills/ibc-consistency/SKILL.md` or the agent will not load. Edit that one, then copy it here again.

| File | What it is |
|------|-----------|
| `ibc-consistency-SKILL.md` | The agent's instructions (copy of the live skill) |
| `spec.md` | What it must do and why |
| `rules-used.md` | The rule it applies, copied from the Rules File |
| `test-runs/` | Its result and audit line on a clean and a flawed scratch case |

Status: skill rewritten to the Route standard and tested on a clean and a flawed scratch case; the test agents' wording gaps were fixed and the final wording re-run (clean and flawed both behaved as expected). Only the last tiny wording edits (verdict names and day counting) were made after the final run.
