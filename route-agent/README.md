# Route agent: everything in one place

Route is Agent 2. It runs after Human Checkpoint 1, decides the filing route (rule R9), checks the bench (R5) and the minimum amount (R1), then hands over to Limitation and Consistency, which run in parallel.

These are COPIES. The working skill must stay at `.claude/skills/ibc-route/SKILL.md` or the agent will not load. Edit that one, then copy it here again.

| File | What it is |
|------|-----------|
| `ibc-route-SKILL.md` | The agent's instructions (copy of the live skill) |
| `spec.md` | What Route must do and why |
| `tickets/` | The three build tickets (01 section and stop, 02 bench and amount, 03 override and handoff wording) |
| `rules-used.md` | R1, R5 and the R9 route table from the rules file |
| `results-by-case.md` | The Route section from each sample case |
| `prototype/` | The throwaway route-options prototype and its screenshot |

Workflow: Intake -> Checkpoint 1 -> **Route** -> (Limitation || Consistency) -> Report -> Checkpoint 2 -> Checkpoint 3.

Status: skill committed and updated for the new workflow; a test run on a scratch copy of the clean case passed. The parallel step and Report are still untested. The last wording fixes to the skill are not committed yet.
