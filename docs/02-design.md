# Design

## Design rules

1. **Source first.** The officer sees the document text beside the facts. Selecting a fact jumps to its highlighted quote.
2. **Unknown is loud.** A critical field with no verified quote is UNKNOWN and sits at the top of the list.
3. **No false comfort.** The top of every screen shows the overall result. There is no "ready to file" label.
4. **Humans decide.** Every screen ends in an officer action: confirm, edit, or leave UNKNOWN.

## Product layout (chosen: wireframe B, guided steps)

Three whole-product wireframes were compared: A (case queue and evidence drawer), B (guided steps), C (agent lanes and source). B was picked because each human check gets its own screen, which matches "agents prepare, people decide".

Four steps with Back and Next:

1. **Upload case file.** Pick or drop the documents. Next runs the five agents.
2. **Check 1: confirm facts.** The stressed-asset officer works on several cases. Each case is a clickable button in a list on the left, with a status tag and a search or filter. Clicking a case shows its fact sheet on the right, in the split view below. The officer confirms the critical fields case by case. **A case with any missing critical field is denied at Check 1 and does not go to Check 2.** It can only be moved on after the bank team supplies the missing document; the officer can request it but cannot fill the field by hand. A case passes Check 1 when all five critical fields are confirmed or edited.
3. **Check 2: review checklist.** The legal officer sees the same case buttons as Check 1. Only cases that passed Check 1 can be opened; denied cases are greyed out with "denied at Check 1". Passed cases carry a review tag (pending review, approved or overridden). Check 2 shows a different kind of error than Check 1: legal and consistency issues (Eligibility, Consistency, Limitation), for example a missing draft affidavit or two conflicting claim amounts, never missing data. The officer approves or overrides each case with a reason.
4. **Check 3: hand off.** The authorised signatory sees a summary and downloads the report. PreFile does not file.

Working website mockup of the same four steps (confirm, edit and leave-UNKNOWN in Check 1, approve or override in Check 2, hand-off blocked until the case is allowed through in Check 3), with sample synthetic cases: [prefile-website-mockup.html](wireframes/prefile-website-mockup.html). Screenshots are in `docs/wireframes/` (`website-mockup-step-*.png`).

Known cost: evidence is one step away from the checklist, so each checklist row must link back to its source quote.

Wireframes: [PreFile wireframes (A, B, C)](wireframes/prefile-wireframes.html). Download the file and open it in a browser. Press 1, 2 or 3 to switch between the three layouts. B is the chosen one.

## Check 1 screen (chosen: variant B, source-first split view)

Three layouts were prototyped and variant B was picked.

- **Left:** tabs for each document. The page text shows with the selected quote highlighted.
- **Right:** the fact list. Critical fields come first, then the others. Each shows value, a verified or low-confidence tag, and the page.
- **Header:** the case picker and a one-line summary, for example "1 blocker, 0 conflict, 1 low confidence".
- **Banner:** states whether the data is a recorded reply or a live model run.
- **Version one** was a read-only offline page (now replaced by the case desk and the website portal). Confirm, edit and leave-UNKNOWN actions come later.

## Readiness checklist (Report output)

One page, three parts:

1. **Overall result** at the top: READY FOR OFFICER REVIEW, WARNING or BLOCKER.
2. **Check list** in a fixed order: Intake, Eligibility, Consistency, Limitation. Each row shows READY, WARNING or BLOCKER, a one-line reason, and a link to its evidence quote.
3. **Open items:** every UNKNOWN and every conflict, named by field.

## Result words

- Per check: **READY**, **WARNING**, **BLOCKER**. UNKNOWN counts as BLOCKER.
- Overall: BLOCKER if any check is a BLOCKER. WARNING if any is a WARNING. Otherwise READY FOR OFFICER REVIEW.

## Tone

Plain English, short sentences. Say what was found and where. State a limit before a claim.
