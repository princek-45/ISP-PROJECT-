# PreFile

Agents that check a bank's defaulted-loan case before it is filed at the NCLT under Section 7 of the IBC. The agents prepare and flag; the bank's people decide and file.

## Language

**Pre-filing check**:
The review of a **Case file** for a Section 7 filing, ending in a **Readiness checklist**. It never decides whether to file.
_Avoid_: Compliance check, audit

**Case file**:
The bank's documents for one defaulted loan: loan agreement, sanction letter, account statement, recall notice, NeSL records and draft affidavit.
_Avoid_: Case, borrower file

**Fact sheet**:
The **Intake Agent**'s output: the **Facts** read from a **Case file**, with every **Fact** tied to its source.
_Avoid_: Extraction, summary

**Fact**:
One value for one **Critical field** or other fixed field, with the document, page and exact quote it came from. A field the documents do not state has no value rather than a guess.
_Avoid_: Entry, data point

**Critical field**:
A field whose error could cause a false **READY**: default date, claim amount, loan and account number, NeSL record date. The officer always sees these in **Check 1**.
_Avoid_: Key field

**Default date**:
The date of default recorded in NeSL Form D; the **Limitation Agent** counts from it. The NPA date (account statement) and the recall notice date are separate **Facts**, and the **Consistency Agent** flags any mismatch.
_Avoid_: Date of default (unqualified), NPA date as a synonym

**Readiness checklist**:
The **Report Agent**'s output: a fixed list of checks, each marked **READY**, **WARNING** or **BLOCKER** with a link to its evidence.
_Avoid_: Report, score

**READY / WARNING / BLOCKER**:
The three results of a check. **READY** needs every check passed with none **UNKNOWN**; **WARNING** needs human attention; **BLOCKER** means do not file yet.

**UNKNOWN**:
The result when an agent cannot decide or fails. It is shown as a **BLOCKER**, never **READY**.
_Avoid_: Error, pending

## Agents

**Intake Agent**:
Reads a **Case file** and builds the **Fact sheet**.

**Eligibility Agent**:
Checks whether the case can be filed under Section 7 (applicant, debt, default). It replaces the earlier Route Agent, because the **Pre-filing check** covers Section 7 only.
_Avoid_: Route Agent

**Consistency Agent**:
Finds gaps and contradictions between documents and the **Fact sheet**.

**Limitation Agent**:
Computes time limits from dates in code.

**Report Agent**:
Rolls up the other agents' results into the **Readiness checklist**; it adds no facts.

## Human checks

**Stressed-asset officer**:
The bank person who knows the loan and performs **Check 1**.
_Avoid_: Officer, bank officer

**Legal officer**:
The bank lawyer who performs **Check 2**.

**Authorised signatory**:
The person empowered to sign the filing, who performs **Check 3**.

**Check 1**:
The **Stressed-asset officer** confirms the **Critical fields** (and any low-confidence **Fact**) on the **Fact sheet**.

**Check 2**:
The **Legal officer** approves or overrides the **Readiness checklist**.

**Check 3**:
The **Authorised signatory** files. This is the only step that files.
