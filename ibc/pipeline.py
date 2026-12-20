"""Run the four agents in the friend's order: Route -> (Consistency || Limitation) -> Report."""
import json
import sys
from datetime import date
from pathlib import Path

from .agents import consistency, limitation, not_checked, report, route


def run(case, today, read=None, explain=None):
    """Route decides first. Only a PASSED Route passes the documents on to Consistency and Limitation.
    read(agent, case) lets an AI reader add that agent's verified facts to the case just before it runs."""
    read = read or (lambda agent, case: None)
    read("route", case)
    r = route(case, today)
    res = dict(route=r)
    case["sends"] = r.get("sends", {})  # which files go to whom
    if r["verdict"] == "PASSED":
        read("consistency", case)
        res["consistency"] = consistency(case, today)
        read("limitation", case)
        res["limitation"] = limitation(case, today)
    else:
        res["consistency"], res["limitation"] = (not_checked(a, case, r) for a in ("ibc-consistency", "ibc-limitation"))
    res["report"] = report(case, res, today, explain)
    return res


def audit_lines(res, today):
    return [f"{today} | {a['agent']} | read: {', '.join(a['read'])} | found: {a['verdict']}, {a['blockers']} Blockers"
            for a in res.values()]


def render(a):
    out = [f"## {a['agent']}", f"{a['verdict']}, {a['blockers']} Blockers, {a['warnings']} Warnings. {a['headline']}"]
    out += [f"{c['n']}. {c['name']}: {c['status']}. {c['found']} ({c['rule']}; {c['source']})" for c in a["checks"]]
    out += [f"- {d['level']} {d['rule']}: {d['defect']}" for d in a["defects"]]
    if a.get("explanation"):
        out.append("In plain words (AI wording, every number checked against the findings): " + a["explanation"])
    for d in a.get("merged", []):
        out.append(f"- {d['level']} {d['rule']}: {d['defect']} [{', '.join(d['agents'])}]")
    out += [f"{c['name']} ({c['who']}): {c['question']} Decision: {c['decision']}" for c in a.get("checkpoints", [])]
    return "\n".join(out + ([a["filing_package"]] if a.get("filing_package") else []))


if __name__ == "__main__":
    case = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    today = date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else date.today()
    res = run(case, today)
    print("\n\n".join(render(a) for a in res.values()), "\n\n" + "\n".join(audit_lines(res, today)))
