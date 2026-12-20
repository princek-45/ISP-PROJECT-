# PreFile

Agents that check a bank's defaulted-loan case before it is filed at the NCLT under Section 7 of the IBC. The agents prepare and flag; the bank's people decide and file.

## Language

**Pre-filing check**:
The review of a **Case file** for a Section 7 filing, ending in a clear answer, **CAN BE FILED** or **CANNOT BE FILED**, with the reasons. It never files; people decide.
_Avoid_: Compliance check, audit

**Case file**:
The bank's documents for one defaulted loan: loan agreement, sanction letter, account statement, recall notice, NeSL records and draft affidavit.
_Avoid_: Case, borrower file

**Fact sheet**:
The **Facts** read from a **Case file**, each tied to its source. The first Intake reader built one; the **Intake Agent** no longer does (that code is kept, unused). Now Route, Consistency and Limitation each read the facts they need.
_Avoid_: Extraction, summary

**Fact**:
One value for one **Critical field** or other fixed field, with the document, page and exact quote it came from. A field the documents do not state has no value rather than a guess.
_Avoid_: Entry, data point

**Critical field**:
A field whose error could cause a false **READY**: default date, claim amount, loan account number, NeSL record date, NPA date. The old Intake reader found these; the officer no longer confirms them at **Check 1**.
_Avoid_: Key field

**Default date**:
The date of default recorded in NeSL Form D; the **Limitation Agent** counts from it. The NPA date and the recall notice date are separate **Facts**, and the **Consistency Agent** flags any mismatch.
_Avoid_: Date of default (unqualified), NPA date as a synonym

**Staff report**:
The **Report Agent**'s detailed output for bank staff, in plain words: every problem, who fixes it, what each agent checked, and the decisions so far. Customers never see it.

**Customer report**:
The short output for the customer, written after **Check 2**: why the case cannot go ahead and what to do now, or the uploaded file names and "Ready to file". No agent names, rules or warnings.

**READY / WARNING / BLOCKER**:
The three results of a check. **READY** needs every check passed with none **UNKNOWN**; **WARNING** needs human attention; **BLOCKER** means do not file yet.

**UNKNOWN**:
The result when an agent cannot decide or fails. It is shown as a **BLOCKER**, never **READY**.
_Avoid_: Error, pending

## Agents

**Intake Agent**:
Checks that each document of the **Case file** is present (an empty file counts as missing). It reads nothing inside the files.

**Eligibility Agent**:
Decides whether the case can be filed under Section 7 (applicant, debt) and which files go to the Consistency and Limitation agents. It flags nothing else. It replaces the earlier Route Agent, because the **Pre-filing check** covers Section 7 only.
_Avoid_: Route Agent

**Consistency Agent**:
Reads every document and finds names, amounts and dates that disagree (names ignore capitals and extra spaces), an amount below the minimum, and a wrong bench.

**Limitation Agent**:
Computes time limits from dates in code.

**Report Agent**:
Rolls up the other agents' results into one answer, and writes the **Staff report** and the **Customer report**; it adds no facts.

## Human checks

**Stressed-asset officer**:
The bank person who knows the loan and performs **Check 1**.
_Avoid_: Officer, bank officer

**Legal officer**:
The bank lawyer who performs **Check 2**.

**Authorised signatory**:
The person empowered to sign the filing, who performs **Check 3**.

**Check 1**:
The **Stressed-asset officer** checks that each uploaded file is the right document. Approve starts the agents; Reject names the files the customer must upload again, with a reason. The agents read inside the files only after approval.

**Check 2**:
The **Legal officer** reads the **Staff report** and chooses: **Approve** (no problem stands), **Override** a problem with a written reason (the customer is told the case is ready), or **Deny** with a reason (the case stops; the customer uploads the named files again).

**Check 3**:
The **Authorised signatory** files. This is the only step that files.

## Agents 2 to 5 (the group's vocabulary, built as code in `ibc/`)

The Route, Consistency, Limitation and Report agents use these terms, taken from the group's skills. Where they differ from the terms above, these win for those four agents.

**Corporate Debtor**: The borrower. "Borrower", "Debtor" and "Customer" all mean it.

**Financial Creditor**: A lender owed a financial debt (bank, NBFC, asset reconstruction company). Route sends it to Section 7.

**Amount in Default**: The amount the documents state as owed. A sanctioned facility amount or a fee is not one.
_Avoid_: Claim amount (for these four agents)

**Date of Default**: The first date the debt went unpaid (first missed instalment, information utility record). Never the NPA date or a recall notice "due since" date.
_Avoid_: NPA date as a synonym

**Rules File**: The one sheet of legal rules R1 to R9 (`ibc/rules.py`). Agents never use a rule from memory. Its values are DEMO until an Advocate verifies them; Report raises a Blocker if "Last verified" is over 90 days old.

**Route**: The filing section picked by rule R9 from who is filing and the kind of debt. Only Section 7 has rules loaded; any other section is NOT ELIGIBLE.

**Bench**: The NCLT bench for the debtor's registered office city (R5). A city not in R5 is UNKNOWN; the nearest bench is never used.

**Known Defects**: The seven checks Report repeats: minimum amount, limitation, information utility record, Form 2 consent, bench, other annexures and fee, consistency.

**Recovery Officer / Advocate**: The people at the checkpoints. Only the Advocate can override a Blocker, with a written reason.

**Filing Package**: A draft Section 7 summary, written only when no Blocker is open. Always marked "DRAFT - NOT FILED".
