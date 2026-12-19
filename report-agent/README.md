# Report agent: everything in one place

Workflow: Intake -> Checkpoint 1 -> Route -> (Limitation || Consistency) -> **Report** -> Checkpoint 2 -> Checkpoint 3.

These are COPIES. The working skill must stay at `.claude/skills/ibc-report/SKILL.md` or the agent will not load. Edit that one, then copy it here again.

| File | What it is |
|------|-----------|
| `ibc-report-SKILL.md` | The agent's instructions (copy of the live skill) |
| `spec.md` | What it must do and why |
| `rules-used.md` | The whole Rules File (Report re-checks all seven Known Defects) |
| `test-runs/` | Its report on a clean case (PASS, with a draft Filing Package) and a flawed case (FAIL, no package) |
