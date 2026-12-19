Status: ready-for-agent

# Spec: Intake Agent

## Problem Statement

A **Stressed-asset officer** preparing a Section 7 filing must read a **Case file** (loan agreement, sanction letter, account statement, recall notice, NeSL records) and pull out the key facts by hand. This is slow, and a misread date or amount can later produce a false **READY**. Downstream agents (Eligibility, Consistency, Limitation, Report) need those facts in a reliable, traceable form.

## Solution

The **Intake Agent** reads a **Case file** and produces a **Fact sheet**: 16 fixed **Facts**, each tied to a document, page and exact quote. It never guesses, never merges conflicting values, and marks anything it cannot back up with a quote as low confidence so the officer sees it in **Check 1**.

## User Stories

1. As a Stressed-asset officer, I want the case's key facts extracted automatically, so that I do not read every document by hand.
2. As a Stressed-asset officer, I want each **Fact** shown with its document, page and exact quote, so that I can verify it in seconds.
3. As a Stressed-asset officer, I want the **Critical fields** always shown in **Check 1**, so that no key date or amount goes unconfirmed.
4. As a Stressed-asset officer, I want low-confidence **Facts** flagged, so that I spend attention only where the agent is unsure.
5. As a Stressed-asset officer, I want a missing field shown as empty, not guessed, so that I do not trust an invented value.
6. As a Legal officer, I want conflicting values from different documents all kept with their sources, so that a mismatch is never hidden.
7. As a Legal officer, I want `default_date` to mean the NeSL Form D date, kept apart from `npa_date` and `recall_notice_date`, so that limitation is counted from the right date.
8. As the **Consistency Agent**, I want every value found, not one chosen, so that I can judge disagreements myself.
9. As the **Limitation Agent**, I want `default_date`, `last_part_payment_date` and `last_acknowledgment_date` as separate **Facts**, so that I can compute limitation in code.
10. As a **Report Agent**, I want a **Critical field** that is missing or unverified to be **UNKNOWN**, so that it can never become **READY**.
11. As a project member, I want one command to process a case folder, so that running and demoing it is simple.
12. As a project member, I want a score against a known answer key, so that I can report real extraction accuracy on synthetic cases.

## Implementation Decisions

- One module, the **Intake Agent**, exposed as a command-line tool: `intake <case_folder>` writes `fact_sheet.json`.
- Input is clean text PDFs; scans and OCR come later.
- Fixed fields. **Critical:** `default_date`, `claim_amount`, `loan_account_number`, `nesl_record_date`, `npa_date`. **Other:** `recall_notice_date`, `borrower_name`, `lender_name`, `sanctioned_amount`, `disbursal_date`, `interest_rate`, `last_part_payment_date`, `last_acknowledgment_date`, `security_or_guarantor`, `affidavit_present`, `nesl_form_c_present`.
- Each **Fact** is `field, value, document, page, exact quote`. A value the documents do not state is null.
- If documents disagree, every value is kept as its own **Fact**.
- A Claude model (`claude-sonnet-5-5`, set in one constant) reads the text and proposes **Facts**.
- Code, not the model, decides confidence. The quote must appear word for word on the stated page, and dates and amounts must parse. A failed check keeps the **Fact**, marks it low confidence and sends it to **Check 1**. A **Critical field** that is missing or fails becomes **UNKNOWN**.
- The model does no arithmetic and applies no rules. No generated case or section citations.
- `ANTHROPIC_API_KEY` is read from the environment only.
- Packages: `anthropic`, `pypdf`, `reportlab`, `pytest`.

## Testing Decisions

- **One seam:** the `intake` command on a case folder, compared to an answer key by a scoring script. Tests check only external behaviour: the Fact sheet's values, sources and flags.
- Good tests never inspect prompts or internals.
- Write first: one synthetic case ("Meridian Textiles Pvt Ltd", "Western Plains Bank"; five documents; the NeSL default date differs from the recall notice date by a few days) plus its answer key covering all 16 **Facts**. Build until the score is right.
- Then add nine more cases with planted defects, each in a clean and a scanned form.
- Report per case: fields correct, quotes verified, **Critical fields** marked **UNKNOWN** correctly. Label results "synthetic test set, not real bank files".
- Prior art: none; this is the first code in the repo.

## Out of Scope

- The other four agents, the **Readiness checklist** and the human checks' screens.
- OCR and scanned input (second step).
- Real bank files, deployment, security hardening and the CIIRP route.
- Editing the presentation deck.

## Further Notes

- Vocabulary is in `GLOSSARY.md`; use it as written.
- Check 1 screen (prototype verdict): variant B, source-first split view. The document text sits beside the **Fact** list, and selecting a **Fact** jumps to its exact quote, highlighted. Chosen because it makes the officer's verification step fastest. The ledger table and one-at-a-time review were rejected. The screen itself is a later ticket, not part of the `intake` command. The three-variant prototype stays at `.scratch/intake-agent/prototype/` as the primary source (the folder is not a git repo, so no throwaway branch).
- Local tracker: this spec lives at `.scratch/intake-agent/spec.md`. Tickets would go in `.scratch/intake-agent/issues/`.
