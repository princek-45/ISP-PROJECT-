# Decision log

Newest last. One line of why for each.

| Date | Decision | Why |
|---|---|---|
| Earlier | Pick the IBC compliance idea over loan disbursement and SWIFT verification | Chosen from the three ideas in the README. The case problem is concrete and checkable |
| Dec 2026 | Five agents: Intake, Eligibility, Consistency, Limitation, Report | Each has one job. Rules and dates stay in code |
| Dec 2026 | Rename Route Agent to Eligibility Agent. Section 7 checks only | The check covers Section 7 only |
| Dec 2026 | Remove the Deepak Raheja v Omkara citation from slide 5. Keep the Form D checkpoint as a design choice | The cited paragraph could not be supported |
| Dec 2026 | Reword slides 2 and 5 to match what the DAKSH figures measured | The 526-day average comes from a narrow sample under the old rule |
| Dec 2026 | Label the Rs 3 crore a year value untested | It rests on a guessed 10% defect rate |
| Dec 2026 | The model reads text only. Dates, limitation and rules are code | Dates must be exact and testable. A model must not apply law |
| Dec 2026 | Every fact carries document, page and exact quote. Code decides confidence | The officer must verify against the source |
| Dec 2026 | Missing critical field is UNKNOWN, shown as BLOCKER, never READY | A false READY is the worst failure |
| Dec 2026 | Check 1 screen is variant B, source-first split view | Chosen from three prototypes. Fastest to verify |
| Dec 2026 | All data is synthetic. Ten cases with planted defects | No real bank file is available |
| Dec 2026 | The API key stays in the environment, never in a file or chat | Secret handling |
| 15 Dec 2026 | A Roast Room council advised validating before building. The group considered it and set it aside | The group chose to build everything by the deadline. The council's warning stays true: demand is untested |
| 16 Dec 2026 | Build all five agents this week and submit 23 December | The whole project is due this week |
| 16 Dec 2026 | Overall result words: READY FOR OFFICER REVIEW, WARNING, BLOCKER. Never "ready to file" | The officer files. The product only prepares |
| 16 Dec 2026 | Legal rules come from one sourced rules sheet, marked unchecked | Avoids invented citations |
| 16 Dec 2026 | Product layout is wireframe B, guided steps: upload, Check 1, Check 2, Check 3 | Each human check gets its own screen. Chosen from three wireframes |
| 16 Dec 2026 | Work in the existing repo `ISP-PROJECT-` using its six doc files | The group's chosen repo |

## Open

- Should a critical field with conflicting values always become UNKNOWN?
- Should `affidavit_present` be "No" when no affidavit is in the file?
- Who checks the rules sheet: faculty or a lawyer?
