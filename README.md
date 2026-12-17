# ISP-PROJECT-
Creating Viable AI agents in the field of Finance with the help of vibe coding.

## PreFile: IBC pre-filing check (our chosen project)

Group 2, ISP project, due **23 December 2026**.

PreFile is five AI agents that check a bank's defaulted-loan case before it is filed at the NCLT under Section 7 of the IBC. The agents prepare and flag. The bank's people decide and file.

| Agent | Job |
|---|---|
| Intake | Reads the documents and builds a fact sheet. Every fact cites document, page and exact quote |
| Eligibility | Checks that the case can be filed under Section 7 |
| Consistency | Finds gaps and contradictions between documents |
| Limitation | Works out time limits from dates, in code |
| Report | Rolls every result into one readiness checklist |

### Progress (updated 16 December 2026)

| Part | State |
|---|---|
| Project docs (product, design, architecture, engineering, planning, decisions) | Written, in `docs/` |
| Intake Agent | Built and tested on recorded model replies. **Live model run not done yet** |
| Ten synthetic cases with planted defects, and a scorer | Built |
| Offline Check 1 viewer (source-first split view) | Built |
| Demo page of the whole flow | Built. Only Intake is real; the other four agents run illustrative demo logic |
| Eligibility, Consistency, Limitation, Report agents | **Not built yet** |
| Single command that runs all five | Not built yet |
| Sourced legal rules sheet | Not started |
| Deck fixes | Not done |

The agent code, cases and demo are in the group's local agent folder and are not in this repository yet.

### What to know

- All case data is synthetic. Results are from a synthetic test set, not real bank files.
- No accuracy numbers exist yet, because the live model has not been run.
- Demand is untested. No bank officer has been interviewed.
- The result never says "ready to file". It says READY FOR OFFICER REVIEW, WARNING or BLOCKER.

### Plan

Seven days to 23 December, with the day-by-day table and owners in [docs/05-planning.md](docs/05-planning.md).

### Docs

1. [Product](docs/01-product.md)
2. [Design](docs/02-design.md)
3. [Architecture](docs/03-architecture.md)
4. [Engineering](docs/04-engineering.md)
5. [Planning](docs/05-planning.md)
6. [Decision log](docs/06-decision.md)

### Wireframes

**See all screens at once: [docs/wireframes/README.md](docs/wireframes/README.md)**

[PreFile wireframes (A, B, C)](docs/wireframes/prefile-wireframes.html): three whole-product layouts. **B, guided steps, is chosen.** GitHub shows the file as code, so download it and open it in a browser.

Blank version of the chosen layout, to fill in: [PreFile wireframe B (empty)](docs/wireframes/prefile-wireframe-b-empty.html).

---

## Original project ideas

IBC compliance AI agent 

Problem statement - So it's a very lengthy process that makes banks face problems regarding default cases and complying with the provisions of the insolvency and bankruptcy.

Reason for choosing- This process is very complex in nature and also involves complex legal requirements and lots of documentation process and as I learned about this recently and  I am very curious about how AI agents can make this work simplify that will reduce the compliance errors and will probably improve efficiency.

Loan Disbursement AI agent 

Problem- Often loan appraisal gets delayed due to incomplete documentation, requires verification and so many processes makes it difficult.

Reason for choosing- As lending is an asset for the bank that earns them interest and it is one of the  major functions of the bank, I want to explore how AI agents can work in this process and make it an easy and fast process by identifying missing information and preparing reports for the bank officials to refer.


SWIFT Payment verification AI agent 

Problem- As this process involves international remittances that involve multiple procedures for the verification and requires regulatory compliance and also carry a risk of incorrect payment instructions.

Reason to choose- I am interested in exploring this opportunity that I have learned in theory like how AI can reduce transaction failure and error and at the same time helps in identifying misconduct and discrepancies.
