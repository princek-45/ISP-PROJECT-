# Planning

**Deadline: Wednesday 23 December 2026.** Today is Wednesday 16 December: 7 days. GitHub milestone: **Final 23 Dec**.

## Owners

| Person | Lane |
|---|---|
| Mohit | Live Intake run, Report Agent, `prefile.py` wiring |
| Prince | Limitation Agent and its tests |
| Lakshmi | Eligibility and Consistency Agents |
| Ravi | Legal rules sheet (with sources), deck fixes, docs review, reflection |

## Day by day

| Day | Who | Work | Done when |
|---|---|---|---|
| Wed 16 | All | Six docs written. Repo and milestone set up. Roles agreed | Docs are in the repo |
| Thu 17 | Mohit | Live Intake run on ten cases | Accuracy numbers recorded |
| Thu 17 | Prince, Lakshmi | Start Limitation, Eligibility. Test first, from the fact sheet contract | First red-then-green test passes for each |
| Thu 17 | Ravi | Rules sheet draft: limitation and Section 7 requirements, each with a source | Every rule has a source line |
| Fri 18 | Prince | Limitation done: default date, acknowledgment, expiry | Tests pass on ten cases |
| Fri 18 | Lakshmi | Consistency: date and amount conflicts across documents | Tests catch the four planted conflicts |
| Fri 18 | Mohit | Report Agent roll-up and the three result words | Roll-up tests pass |
| Sat 19 | Lakshmi | Eligibility done against the rules sheet | Tests pass |
| Sat 19 | Mohit | `prefile.py` runs all five on the clean case | One page printed |
| Sun 20 | All | All ten cases run end to end. Fix what fails | No crash. Each planted defect is flagged |
| Sun 20 | Ravi | Deck edits: slides 2, 5, 6, 7, 8. Remove the unsupported case citation. Rename Route to Eligibility | Deck matches the docs |
| Mon 21 | Mohit | Final live report with numbers | Results table in the deck |
| Mon 21 | Ravi | Rules sheet reviewed against sources | Marked "to be checked" |
| Tue 22 | All | Freeze code. Rehearse the demo. Reflection note | Demo runs twice without a fix |
| Wed 23 | All | Submit | Submitted |

## Risks

| Risk | What we do |
|---|---|
| Four agents in 7 days | Smallest version first. Cut the Report model wording before cutting an agent |
| Live run blocked by the key | Mohit sets the key in his own environment. Others use recorded replies |
| Legal rules wrong | One sourced rules sheet, marked unchecked. No rule from model memory |
| Integration slips to the last day | Contract fixed on day one. `prefile.py` runs by Saturday |
| Unproven demand | The deck says "tested on synthetic cases, demand not yet validated" |

## Cut order if time runs out

1. Model wording in the Report.
2. Eligibility checks beyond the three core ones.
3. Extra planted defects.

Never cut: tests, source quotes, UNKNOWN as BLOCKER.
