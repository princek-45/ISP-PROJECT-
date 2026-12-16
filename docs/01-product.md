# Product

Group 2, ISP project, due **23 December 2026**.

## Problem

A bank files a defaulted-loan case at the NCLT under Section 7 of the IBC. A wrong or missing date, a claim amount that differs between documents, or a claim filed out of time can cost months. Today a person checks this by hand across five or more documents.

## Product: PreFile

Five AI agents read one **case file** and produce one **readiness checklist** before the bank files. The agents prepare and flag. The bank's people decide and file.

| Agent | Job |
|---|---|
| Intake | Reads the documents and builds a fact sheet. Every fact cites document, page and exact quote |
| Eligibility | Checks that the case can be filed under Section 7 |
| Consistency | Finds gaps and contradictions between documents |
| Limitation | Works out time limits from dates, in code |
| Report | Rolls every result into one readiness checklist |

## Users

| User | Role in PreFile |
|---|---|
| Stressed-asset officer | Check 1: confirms the critical fields |
| Legal officer | Check 2: approves or overrides the checklist |
| Authorised signatory | Check 3: files. The only step that files |

## Promises

1. Every fact is tied to a source quote.
2. The model reads text only. Dates, limitation and checks are plain tested code.
3. A missing or unverified critical field is UNKNOWN. It shows as a BLOCKER, never READY.
4. The overall result is **READY FOR OFFICER REVIEW**, **WARNING** or **BLOCKER**. It never says "ready to file".
5. No model writes a legal citation. Rules come from one sourced rules sheet.

## In scope this week

All five agents, built minimally and run end to end on ten synthetic cases.

## Out of scope

Scanned documents (OCR), real bank files, any actual filing, cases other than Section 7, the CIIRP route, a production user interface.

## What we do not claim

- Results are from a synthetic test set, not real bank files.
- Demand is untested: no officer has been interviewed.
- The deck's Rs 3 crore a year value rests on a guessed 10% defect rate and is labelled untested.
- The competitor claim "no pre-filing check" is not yet verified.
