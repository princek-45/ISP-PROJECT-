# Engineering

## Stack

- Python 3, run as `py` on Windows (plain `python` is shadowed by a Store stub).
- `pypdf` reads PDFs. `reportlab` makes the synthetic PDFs. `anthropic` calls the model. `pytest` runs tests.
- Model: `claude-sonnet-5-5`, called with a forced tool (`record_facts`) so the reply is structured.

## Where the code lives

The Intake agent is in the group's agent folder `intake agent/` (`intake.py`, `score.py`, `report.py`, `run.py`, `read_any.py`, `cases/`, `tests/`). The four other agents are in `ibc/`; the live site runs them from `supabase/`. Each new agent is one module that reads the fact sheet and returns a check result.

## How we build

1. Test first, at the public interface: red, then green.
2. One slice at a time. One agent, one test, minimal code.
3. Run single test files while working and the full suite once at the end.
4. A pre-commit hook runs `py -m pytest tests "intake agent/tests"`. A commit fails if a test fails.
5. Review each change twice: against our standards, and against the spec.

## Testing

- Tests use recorded model replies, so they run offline and cost nothing.
- Expected values come from the answer key of each synthetic case, never recomputed by the code.
- The live model test is skipped unless the key is set.
- Ten cases: one clean, five missing a critical field, four with conflicting values.

## Safety rules

- Synthetic data only. No real bank file, name or number enters the repo.
- The API key stays in the environment of the person running the live report.
- The model does no arithmetic, applies no legal rule and cites no case or section.
- Output labels itself "synthetic test set, not real bank files".

## Commands

| Task | Command |
|---|---|
| Run the tests | `py -m pytest tests "intake agent/tests"` |
| Intake on one case | `py "intake agent/intake.py" <case_folder> [--out path]` (any file format: `py "intake agent/run.py" <case_folder>`) |
| Score a fact sheet | `py "intake agent/score.py" <sheet> <key>` |
| Report over all cases | `py "intake agent/report.py"` (`--no-run` to reuse saved sheets) |
| Whole chain on one case | `py prefile.py <case_folder>` (to be built) |

## Known gaps

No OCR. A critical field with conflicting values is not yet forced to UNKNOWN. No case yet plants an absent affidavit or Form C.
