# Architecture

## Flow

```
Case file (PDFs)
      |
  Intake Agent  --(model reads text)-->  Fact sheet (JSON)
      |
      +--> Eligibility Agent  --+
      +--> Consistency Agent  --+--> Report Agent --> Readiness checklist
      +--> Limitation Agent   --+
```

One command runs the whole chain: `py prefile.py <case_folder>`. It prints the checklist and writes a JSON file.

## The shared contract: the Fact sheet

Every agent after Intake reads the same fact sheet and nothing else. Each fact has:

`field`, `value`, `document`, `page`, `quote`, `confidence` (high or low), and an optional `status` of UNKNOWN.

Sixteen fixed fields. Five are critical: default date, claim amount, loan account number, NeSL record date, NPA date.

Each later agent returns a result with: `check` name, `result` (READY, WARNING, BLOCKER), `reason`, and `evidence` (the facts it used). The Report Agent only collects these. It adds no facts.

## Where the model is used

| Agent | Model? | Why |
|---|---|---|
| Intake | Yes | Reads document text. Code then checks every quote against the page and decides confidence |
| Eligibility | No | Fixed checklist run on facts |
| Consistency | No | Compares facts across documents |
| Limitation | No | Date arithmetic must be exact and testable |
| Report | Optional | Roll-up is code. Model wording is optional and adds no facts |

## Trust rules in code

- A fact is high confidence only if its quote appears word for word on the stated page, the value parses, and the quote supports the value.
- A critical field without a high-confidence fact becomes UNKNOWN, shown as a BLOCKER.
- Conflicting values stay as separate facts. Nothing is merged or guessed.
- Invented fields are dropped.

## Rules sheet

Eligibility and Limitation read one rules file, a list of rules each with its source. It is marked "to be checked by faculty or a lawyer". No rule comes from model memory.

## Data and secrets

- All case data is synthetic.
- `ANTHROPIC_API_KEY` is read from the environment only and is never written to a file or chat.

## Status (16 Dec)

| Part | State |
|---|---|
| Intake Agent | Built, tested on recorded replies. Live run not yet done |
| Ten synthetic cases and scorer | Built |
| Offline viewer | Built |
| Eligibility, Consistency, Limitation, Report, `prefile.py` | Not started |
