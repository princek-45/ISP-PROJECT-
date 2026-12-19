## Project

- Run Python as `py`, not `python` (a Windows Store stub shadows it). Tests: `py -m pytest tests "intake agent/tests"`; a pre-commit hook runs them. The Intake agent lives in `intake agent/`.
- Orientation: `GLOSSARY.md` for vocabulary, `.scratch/intake-agent/spec.md` for the spec, `.scratch/intake-agent/issues/` for tickets.
- All case data is synthetic. `ANTHROPIC_API_KEY` is read from the environment only, never written to a file or chat.

## Agent skills

### Issue tracker

Issues and specs are local markdown files under `.scratch/<feature>/`. See `docs/agents/issue-tracker.md`.

### Triage labels

Default five-role vocabulary: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` + `docs/adr/` at the repo root. See `docs/agents/domain.md`.
