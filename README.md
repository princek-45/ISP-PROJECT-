# PreFile

**Five AI agents that check a bank's defaulted-loan case before it is filed at the NCLT under Section 7 of the IBC.**
The agents prepare and flag. People decide and file.

Group 2, ISP Project 2026, Ahmedabad University.

![PreFile poster](docs/poster/prefile-workflow-poster.png)

## The problem

When a borrower stops repaying, a bank can ask the National Company Law Tribunal (NCLT) to start insolvency proceedings under Section 7 of the Insolvency and Bankruptcy Code (IBC). Before it does, a person checks the whole case by hand, across five or more documents: the loan agreement, sanction letter, account statement, recall notice and the NeSL record.

One mistake can cost months. Three kinds of mistake matter most:

| What goes wrong | Why it hurts |
|---|---|
| **Wrong or missing dates** | With no verified default date, no time limit can be worked out |
| **Amounts that disagree** | The claim amount differs between documents in the same file |
| **Claims filed out of time** | A claim outside the limitation period can be rejected |

## How PreFile solves it

One agent for each part of the problem. A case moves through them in order, and people approve at three points.

```
Intake -> Check 1 -> Routing -> Consistency + Limitation -> Report -> Check 2 -> Check 3
             |
             +-- missing data: the case stops here
```

| Agent | Job |
|---|---|
| **1. Intake** | Reads the documents into a fact sheet. Every fact cites its document, page and exact quote. A fact it cannot find is marked UNKNOWN and shown as a BLOCKER |
| **2. Routing** | Checks that the case can be filed under Section 7, then sends it on |
| **3. Consistency** | Finds gaps and contradictions between documents, such as two different claim amounts |
| **4. Limitation** | Works out time limits from the verified dates, in plain tested code. The model only reads text |
| **5. Report** | Rolls every result into one readiness checklist: READY FOR OFFICER REVIEW, WARNING or BLOCKER |

| Human check | Who | Decides |
|---|---|---|
| **Check 1** | Stressed-asset officer | Confirms the facts. A case with a missing critical fact is held here |
| **Check 2** | Legal officer | Approves the case, or overrides a result with a written reason |
| **Check 3** | Authorised signatory | Files the case |

## Principles

- **Agents prepare and flag. People decide and file.**
- **Every fact has a source.** A fact is kept only if its quote supports its value.
- **No guessing.** A critical fact that is not found stays UNKNOWN and blocks the case.
- **The maths is plain code.** Time limits are counted by ordinary code, not by the language model, so the same dates always give the same answer.
- **PreFile never says "ready to file".** The most it says is "ready for officer review".

## The website and case desk

The `website design/` folder is the PreFile site: a home page, a page and an animation for each agent and for the human checks, how it works, our demo work, and an about page.

The `case desk/` folder runs the five agents on an uploaded case and writes a report PDF. A small local server provides sign-up and sign-in. Accounts, uploaded cases and reports are stored in folders on the local computer, one per username. Nothing is sent to the internet.

## Run it

Needs Python 3 with `pypdf`, and the Edge browser for the report PDF. The code is on the [`agent-work`](https://github.com/princek-45/ISP-PROJECT-/tree/agent-work) branch.

```
cd "case desk"
py server.py
```

Then open http://127.0.0.1:8000, create an account, upload a case as PDFs and press "Run the agents". The server only listens on the local computer. Tests: `py -m pytest tests` from the project root.

## Repository

| Folder | What is in it |
|---|---|
| `intake agent/` (`intake.py`, `fields.py`, `score.py`, `report.py`, `run.py`, `read_any.py`) | The Intake agent, the list of fields, the scorer and the results report |
| `intake agent/cases/` | Ten synthetic cases, each with five PDFs and an answer key |
| `case desk/` | Runs all five agents on an uploaded case; accounts and the local server |
| `website design/` | The website, with the animations and the poster |
| `demo/` | The offline viewer and the demo page |
| `tests/` | The automated tests |
| `docs/` | Product, design, architecture, engineering, planning and decisions; the wireframes and the workflow poster |

## Docs

1. [Product](docs/01-product.md)
2. [Design](docs/02-design.md)
3. [Architecture](docs/03-architecture.md)
4. [Engineering](docs/04-engineering.md)
5. [Planning](docs/05-planning.md)
6. [Decision log](docs/06-decision.md)

Wireframes: [docs/wireframes/README.md](docs/wireframes/README.md). Poster: [PDF](docs/poster/prefile-workflow-poster.pdf).

## Team

| Name | Role |
|---|---|
| Mohit Khatri | Agent building, website design |
| Lakshmi Nepali | Agent building, wireframing |
| Ravi Kishan | Agent building, planning |
| Prince Kumar | Agent building, website design |

Contact: Room 003, GICT Building, Ahmedabad University, Ahmedabad, 380006.

## Good to know

- All case data is synthetic. No real bank, borrower or loan is used. Never enter real account details.
- PreFile is a student project. It is not financial or legal advice. The three-year time limit used in the demo is an example, not the legal rule.
- Website Link-https://prefile-isp-project.vercel.app/
