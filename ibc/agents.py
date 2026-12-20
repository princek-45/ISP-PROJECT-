"""Route, Consistency, Limitation and Report as plain code (rules and wording from the friend's skills).

A case is a dict (see ibc/cases/*.json):
  checkpoint1: "approved" | "override" | null
  docs: {document name: {field: value}}; "filing-details" is the Bank's own filing sheet.
    fields: debtor_name, amount_owed (int Rs), date_of_default, first_missed_instalment, npa_date,
            due_since, lender_type, debt_kind, registered_office_city, bench_named, lender_name
  acknowledgements: [{"doc", "date", "quote"}]
A field that is missing is "not stated" and never guessed. Every result is a dict:
  agent, verdict, blockers, warnings, headline, checks[], defects[], read.
"""
import re
from collections import Counter
from datetime import date, timedelta

from .rules import ANNEXURES, R9, RULES, STALE_DAYS

FILING = "filing-details"
SOON_DAYS = 90


def inr(n):
    s = str(int(n))
    head, tail, parts = s[:-3], s[-3:], []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    return "Rs " + ",".join(([head] if head else []) + parts + [tail]) if len(s) > 3 else "Rs " + s


def stated(case, *fields, skip=()):
    """[(document, value)] for every document that states one of the fields."""
    return [(d, v[f]) for d, v in case["docs"].items() if d not in skip
            for f in fields if v.get(f) not in (None, "")]


def cp1_ok(case):
    return case.get("checkpoint1") in ("approved", "override")


def check(n, name, status, found, rule, source, defect=None, key=None, fix=None, fix_by="intake"):
    return dict(n=n, name=name, status=status, found=found, rule=rule, source=source,
                defect=defect, key=key, fix=fix, fix_by=fix_by)


def finish(agent, case, checks, verdict, headline=None, **extra):
    defects = [dict(level="WARNING" if c["status"] == "WARNING" else "BLOCKER", rule=c["rule"],
                    defect=c["defect"], source=c["source"], key=c["key"], fix=c["fix"],
                    fix_by=c["fix_by"], agent=agent)
               for c in checks if c["defect"]]
    b = sum(d["level"] == "BLOCKER" for d in defects)
    w = len(defects) - b
    return dict(agent=agent, verdict=verdict, blockers=b, warnings=w, checks=checks, defects=defects,
                headline=headline or (defects[0]["defect"] if defects else "No Blockers or Warnings."),
                read=sorted(case["docs"]), **extra)


def stopped(agent, case, reason):
    return finish(agent, case, [], "STOPPED", reason)


def verdict_of(checks, ok, blocked="BLOCKED", unknown="BLOCKED (UNKNOWN)"):
    if any(c["status"] == "BLOCKER" for c in checks):
        return blocked
    return unknown if any(c["status"] == "UNKNOWN" for c in checks) else ok


# ---------------------------------------------------------------- shared checks (Report re-runs these)
def _one(case, field, label, n, name, rule):
    """The single value every document agrees on, or an UNKNOWN check."""
    vals = stated(case, field)
    distinct = sorted({v for _, v in vals})
    if len(distinct) == 1:
        return distinct[0], ", ".join(d for d, _ in vals), None
    why = "not found in any document" if not distinct else "the documents disagree: " + " vs ".join(map(str, distinct))
    return None, ", ".join(d for d, _ in vals) or "not found", check(
        n, name, "UNKNOWN", why, rule, "not found" if not vals else ", ".join(d for d, _ in vals))


def _bench(s):
    """'Ahmedabad' and 'Ahmedabad Bench' name the same bench; capital letters and extra spaces do not matter."""
    return re.sub(r"\s*bench$", "", " ".join(s.lower().split()))


def bench_check(case, n=5):
    cities = sorted({v for _, v in stated(case, "registered_office_city")})
    src = ", ".join(d for d, _ in stated(case, "registered_office_city")) or "not found"

    def unk(why):
        return check(n, "Bench", "UNKNOWN", why, "R5", src, defect=f"We cannot tell which bench applies: {why}.",
                     key="R5", fix="Add a document that states the company's registered office city and the bench the Bank will file before.")
    if len(cities) != 1:
        return unk("we could not find the company's registered office city" if not cities else "the documents give different registered office cities (" + ", ".join(cities) + ")")
    city = cities[0]
    right = RULES["R5_bench"].get(city)
    if not right:
        return unk(f"the registered office city {city} is not on the bench list, and the nearest bench is never used")
    named = sorted({v for _, v in stated(case, "bench_named")})
    if len({_bench(v) for v in named}) != 1:
        return unk("no document says which bench the Bank will file before" if not named else "the documents name different benches (" + ", ".join(named) + ")")
    if _bench(named[0]) != _bench(right):
        return check(n, "Bench", "BLOCKER", f"Registered office {city}, so {right}; the Bank names {named[0]}.", "R5",
                     src + ", " + ", ".join(d for d, _ in stated(case, "bench_named")),
                     f"The Bank names the {named[0]}, but the company's registered office is in {city}, so the case belongs to the {right}.", "R5",
                     f"Change the bench in the filing to the {right}.")
    return check(n, "Bench", "PASS", f"Registered office {city}; {right} is correct and the Bank named it.", "R5", src)


def amount_check(case, n=4):
    amts = stated(case, "amount_owed")  # a sanctioned amount is never an Amount in Default
    mn = RULES["R1_minimum_default"]
    src = ", ".join(d for d, _ in amts) or "not found"
    if not amts:
        return check(n, "Minimum amount", "UNKNOWN", "no Amount in Default found", "R1", src,
                     defect="We could not check the minimum amount because no document states the amount owed.", key="R1",
                     fix="Add a document that states the amount owed.", fix_by="intake")
    above = [v >= mn for _, v in amts]
    listing = "; ".join(f"{inr(v)} ({d})" for d, v in amts)
    if all(above):
        return check(n, "Minimum amount", "PASS", f"Every amount owed is at or above {inr(mn)}: {listing}.", "R1", src)
    if not any(above):
        return check(n, "Minimum amount", "BLOCKER", f"Every amount owed is below {inr(mn)}: {listing}.", "R1", src,
                     f"The amount owed is below the {inr(mn)} minimum for a Section 7 case ({listing}).", "R1",
                     "Paperwork cannot fix this. An Advocate must decide whether to go ahead.", "advocate")
    return check(n, "Minimum amount", "UNKNOWN", f"Amounts fall on both sides of {inr(mn)}: {listing}.", "R1", src,
                 f"The documents give different amounts owed, some above and some below the {inr(mn)} minimum ({listing}).", "R1",
                 "The Bank must confirm the one amount owed.")


def route_section(case):
    """(who, kind, section, creditor, loaded, checks) for steps 1-3."""
    who, wsrc, c1 = _one(case, "lender_type", "Who is filing", 1, "Who is filing", "R9")
    kind, ksrc, c2 = _one(case, "debt_kind", "Kind of debt", 2, "Kind of debt", "R9")
    checks = [c1 or check(1, "Who is filing", "PASS", f"{who} (the filer lends or supplies).", "R9", wsrc),
              c2 or check(2, "Kind of debt", "PASS", f"{kind} debt.", "R9", ksrc)]
    if c1 or c2:
        checks.append(check(3, "Route and rules loaded", "UNKNOWN", "Route cannot be decided; no guess was made.", "R9",
                            "rules file", "We could not tell who is filing or what kind of debt this is, so we cannot say which section applies",
                            "R9", "Add a document that says who is lending or supplying and what kind of debt it is."))
        return None, None, checks
    row = R9.get(who)
    if not row or (row[3] and row[3] != kind):
        checks.append(check(3, "Route and rules loaded", "UNKNOWN", f"{who} with a {kind} debt matches no R9 row.", "R9",
                            "rules file", f"The filer ({who}) and the kind of debt ({kind}) do not fit any filing route", "R9",
                            "An Advocate must decide the route."))
        return None, None, checks
    sec, creditor, loaded = row[:3]
    if not loaded:
        checks.append(check(3, "Route and rules loaded", "BLOCKER", f"R9 gives Section {sec} ({creditor}); rules loaded: No.",
                            "R9", "rules file", f"This is a Section {sec} case ({creditor}). PreFile only checks Section 7 cases", "R9",
                            "An Advocate must decide how to proceed.", "advocate"))
        return sec, creditor, checks
    checks.append(check(3, "Route and rules loaded", "PASS", f"R9 gives Section {sec} ({creditor}); rules loaded: Yes.", "R9", "rules file"))
    return sec, creditor, checks


# ---------------------------------------------------------------- Route
LIMIT_SKIP = {"fee-receipt", "authority-letter", "rp-consent"}  # annexures carry no debt dates


def route(case, today=None):
    """Decides the filing section and which file goes to whom. It verifies and flags nothing else."""
    if not cp1_ok(case):
        return stopped("ibc-route", case, "Checkpoint 1 approval is missing; Route stopped.")
    sec, creditor, checks = route_section(case)
    v = "NOT ELIGIBLE" if sec and sec != 7 else verdict_of(checks, "PASSED")
    keys = sorted(case["docs"])
    sends = {"consistency": keys, "limitation": [k for k in keys if k not in LIMIT_SKIP]} if v == "PASSED" else {}
    head = f"Section 7 case ({creditor}). Files passed to Consistency and Limitation." if v == "PASSED" else None
    return finish("ibc-route", case, checks, v, head, section=sec, creditor=creditor, sends=sends)


# ---------------------------------------------------------------- Consistency
def consistency(case, today=None):
    if not cp1_ok(case):
        return stopped("ibc-consistency", case, "Checkpoint 1 approval is missing; Consistency stopped.")
    checks = []

    def compare(n, name, vals, fmt, label, same=lambda v: v):
        """same(v) is what is compared: names ignore capital letters and extra spaces; amounts and dates are exact."""
        src = ", ".join(d for d, _ in vals) or "not found"
        if not vals:
            return check(n, name, "UNKNOWN", f"{label} not found in any document", "R8", src,
                         f"We could not find the {label} in any document.", f"R8:{name}", "Add a document that states it.")
        group, _ = Counter(same(v) for _, v in vals).most_common(1)[0]
        top = Counter(v for _, v in vals if same(v) == group).most_common(1)[0][0]
        bad = sorted({v for _, v in vals if same(v) != group})
        if not bad:
            return check(n, name, "PASS", f"{fmt(top)} in every document that states it.", "R8", src)
        odd = ", ".join(d for d, v in vals if same(v) != group)
        return check(n, name, "BLOCKER", "; ".join(f"{d}: {fmt(v)}" for d, v in vals), "R8", src,
                     f"The {label} is not the same in every document: {fmt(bad[0])} in {odd}, but {fmt(top)} in the others.", f"R8:{name}",
                     f"Correct {odd} to {fmt(top)}, or the Bank confirms which is right.")
    checks.append(compare(1, "Debtor name", stated(case, "debtor_name"), str, "company name", lambda v: " ".join(v.lower().split())))
    checks.append(compare(2, "Amount in Default", stated(case, "amount_owed"), inr, "amount owed"))
    fnp = stated(case, "first_missed_instalment", "date_of_default", skip=(FILING,))
    filed = [(FILING, v)] if (v := case["docs"].get(FILING, {}).get("date_of_default")) else []
    c = compare(3, "Date of Default", fnp + filed, str, "Date of Default")
    if c["status"] == "BLOCKER" and filed:
        f = filed[0][1]
        which = ("the NPA date" if f in {v for _, v in stated(case, "npa_date")} else
                 "the recall notice due date" if f in {v for _, v in stated(case, "due_since")} else None)
        if which and fnp:
            first = min(v for _, v in fnp)
            c.update(defect=f"The filing gives {f} as the Date of Default, but that is {which}. The first missed payment was {first}.",
                     fix=f"State the Date of Default as {first} in {FILING}.")
    checks.append(c)
    checks += [amount_check(case, 4), bench_check(case, 5)]  # R1 and R5 are checked here, against what the documents say
    v = verdict_of(checks, "CONSISTENT")
    return finish("ibc-consistency", case, checks, v)


# ---------------------------------------------------------------- Limitation
def add_years(d, years):
    try:
        return d.replace(year=d.year + years), False
    except ValueError:  # 29 February
        return d.replace(year=d.year + years, day=28), True


def _status(last, today):
    days = (last - today).days
    return days, "EXPIRED" if days < 0 else "EXPIRING SOON" if days <= SOON_DAYS else "WITHIN TIME"


def limitation_core(case, today):
    """Checks 1-4 and the verdict, without the gate."""
    years, acks = RULES["R2_years"], sorted(date.fromisoformat(a["date"]) for a in case.get("acknowledgements", []))
    cands = sorted({date.fromisoformat(v) for _, v in stated(case, "first_missed_instalment", "date_of_default", skip=(FILING,))})
    src = ", ".join(d for d, _ in stated(case, "first_missed_instalment", "date_of_default", skip=(FILING,))) or "not found"
    unknown = len(cands) != 1
    c1 = (check(1, "Date of Default", "UNKNOWN", "no first non-payment date found" if not cands else
                "documents give different first non-payment dates: " + ", ".join(map(str, cands)), "R2", src,
                "We could not tell which date the time limit starts from", "R2:date", "State one first non-payment date in a document.")
          if unknown else check(1, "Date of Default", "PASS", f"{cands[0]}, the first non-payment date.", "R2", src))
    warns, ends = [], {}
    for start in cands:
        end, leap = add_years(start, years)
        warns += ["The start date is 29 February, so the day before was used to count the time limit. An Advocate should confirm."] * leap
        for a in acks:  # a written acknowledgement before the last day restarts the period
            if start <= a < end:
                start, (end, _) = a, add_years(a, years)
        ends[start] = end
    last = min(ends.values()) if ends else None  # working uses the earliest date given
    working = "; ".join(f"{s} + {years} years = {e}" for s, e in ends.items()) or "no date to count from"
    c2 = (check(2, "Limitation period (R2)", "PASS", f"{years} years. {working}.", "R2", "rules file")
          if ends else check(2, "Limitation period (R2)", "NOT CHECKED", working, "R2", "rules file"))
    if warns:
        c2.update(status="WARNING", defect=warns[0], key="R2:leap")
    c3 = check(3, "Acknowledgement", "PASS", "no acknowledgement found" if not acks else
               "acknowledgement(s) dated " + ", ".join(map(str, acks)) + " considered", "R2", "all documents")
    outcomes = {_status(e, today)[1] for e in ends.values()}
    if not ends:
        v, c4 = "BLOCKED (UNKNOWN)", check(4, "Result against today's date", "UNKNOWN", "nothing to count from", "R2", "rules file")
    else:
        days, st = _status(last, today)
        # EXPIRED on every date wins; otherwise doubt about the date makes it UNKNOWN
        v = "EXPIRED" if outcomes == {"EXPIRED"} else "BLOCKED (UNKNOWN)" if unknown else st
        c4 = check(4, "Result against today's date", "BLOCKER" if v == "EXPIRED" else "WARNING" if v == "EXPIRING SOON" else "UNKNOWN" if unknown else "PASS",
                   f"Date used: {today}. Last day {last}: " + (f"{-days} days past" if days < 0 else f"{days} days left") + f". {v}.",
                   "R2", "rules file; account statement",
                   f"The time limit for filing has passed. The last day was {last} and today is {today}. No written acknowledgement of the debt was found." if v == "EXPIRED" else
                   f"The time limit for filing ends soon: the last day is {last}, {days} days left." if v == "EXPIRING SOON" else None,
                   "R2" if v in ("EXPIRED", "EXPIRING SOON") else None,
                   "Paperwork cannot fix this. An Advocate must decide whether to go ahead." if v == "EXPIRED" else None, "advocate")
    return [c1, c2, c3, c4], v, last


def not_checked(agent, case, route_result):
    return finish(agent, case, [], "NOT CHECKED",
                  f"Route says the case cannot go under Section 7 yet ({route_result['verdict']}), so no documents were passed on.")


def limitation(case, today):
    if not cp1_ok(case):
        return stopped("ibc-limitation", case, "Checkpoint 1 approval is missing; Limitation stopped.")
    checks, v, last = limitation_core(case, today)
    return finish("ibc-limitation", case, checks, v, last_day=last)


# ---------------------------------------------------------------- Report
FRIENDLY = {"recall-notice": "recall notice", "loan-agreement": "loan agreement", "account-statement": "account statement", "iu-record": "NeSL record (Form D)",
            "filing-details": "the bank's filing details", "rp-consent": "Form 2 consent", "fee-receipt": "fee receipt", "authority-letter": "authority letter", "sanction-letter": "sanction letter"}


def plain(text):
    """Document keys in the agents' findings, as the names people use."""
    for k, v in FRIENDLY.items():
        text = text.replace(k, v)
    return text


def report(case, results, today, explain=None):
    if not cp1_ok(case):
        return stopped("ibc-report", case, "Checkpoint 1 approval is missing; Report stopped.")
    missing = [a for a in ("route", "consistency", "limitation") if not results.get(a) or results[a]["verdict"] == "STOPPED"]
    if missing:
        return stopped("ibc-report", case, "Missing results: " + ", ".join(missing) + "; Report stopped.")
    # re-check from the source documents with the same code; a stale or edited result shows up as a difference
    ran = lambda a: results[a]["verdict"] != "NOT CHECKED"
    fresh = dict(route=route(case), consistency=consistency(case) if ran("consistency") else results["consistency"],
                 limitation=limitation(case, today) if ran("limitation") else results["limitation"])
    own, warn = [], []
    for a, f in fresh.items():
        if f["verdict"] != results[a]["verdict"]:
            own.append(dict(level="BLOCKER", rule="R-recheck", key=f"diff:{a}", source=f"ibc-{a}", agent="ibc-report", fix_by="intake",
                            defect=f"Report result differs from {a}: {f['verdict']} vs {results[a]['verdict']}",
                            fix="Re-run the earlier agent on the current documents."))
    age = (today - RULES["last_verified"]).days
    if age > STALE_DAYS:
        own.append(dict(level="BLOCKER", rule="Rules File", key="rules-stale", source="rules.md", agent="ibc-report", fix_by="advocate",
                        defect=f"Rules File last verified {age} days ago (more than {STALE_DAYS})", fix="An Advocate must re-verify the rules."))
    if "DEMO" in RULES["verified_by"]:
        own.append(dict(level="WARNING", rule="Rules File", key="rules-demo", source="rules.md", agent="ibc-report", fix_by="advocate",
                        defect="Rules File holds DEMO values, not verified by a real advocate", fix="Replace before real use."))
    s7 = fresh["route"]["section"] == 7
    annex = []
    if s7:
        for k, (label, rule) in ANNEXURES.items():
            ok = k in case["docs"]
            annex.append(dict(item=label, rule=rule, status="Present" if ok else "MISSING", document=k if ok else "not found"))
            if not ok:
                own.append(dict(level="BLOCKER", rule=rule.split(", ")[-1] if rule != "R6" else "R6", key=f"annex:{k}", agent="ibc-report", fix_by="intake",
                                source="not found", defect=f"{label} missing", fix=f"Upload the {label}."))
    merged = {}
    for d in [d for f in fresh.values() for d in f["defects"]] + own:
        e = merged.setdefault(d["key"], dict(d, agents=[]))
        if d["agent"] not in e["agents"]:
            e["agents"].append(d["agent"])
    for e in merged.values():
        if e["level"] == "BLOCKER" and "ibc-report" not in e["agents"]:
            e["agents"].append("ibc-report")
    items = list(merged.values())
    blockers = [e for e in items if e["level"] == "BLOCKER"]
    warnings = [e for e in items if e["level"] == "WARNING"]
    known = [("1", "Below threshold", "R1", ["R1"]), ("2", "Out of Limitation", "R2", ["R2", "R2:date"]),
             ("3", "Missing proof of Default", "R3", ["annex:iu-record"]), ("4", "Missing Form 2 consent", "R4", ["annex:rp-consent"]),
             ("5", "Wrong bench", "R5", ["R5"]),
             ("6", "Missing annexure or fee", "R6, R7", [f"annex:{k}" for k in ("loan-agreement", "account-statement", "recall-notice", "fee-receipt", "authority-letter")]),
             ("7", "Mismatched facts", "R8", ["R8:Debtor name", "R8:Amount in Default", "R8:Date of Default"])]
    skipped = {"2": not ran("limitation"), "7": not ran("consistency")}
    table = [dict(n=n, defect=nm, rule=r, result="FAIL" if any(k in merged and merged[k]["level"] == "BLOCKER" for k in keys)
                  else "NOT CHECKED" if skipped.get(n) or not s7 else "PASS") for n, nm, r, keys in known]
    loop = [e for e in blockers if e["fix_by"] == "intake"]
    advocate = [e for e in blockers if e["fix_by"] == "advocate"]
    v = "CANNOT BE FILED" if blockers else "CAN BE FILED"
    facts = f"Section 7 filing check. {v}.\n" + "\n".join(f"{e['level']} {e['rule']}: {plain(e['defect'])}" for e in items)
    text = None
    if explain:  # the wording may be AI's; every number in it must already be in the findings, else it is dropped
        try:
            t = explain(v, facts)
            num = lambda x: set(re.findall(r"\d[\d,.\-]*\d|\d", x))
            text = t if t and num(t) <= num(facts + str(today)) else None
        except Exception:
            text = None
    cps = ([dict(name="Human Checkpoint 2", who="Advocate", decision="PENDING",
                 question="Blockers are open. Override with a written reason (it goes in audit-log.md), or send back?")] if blockers else
           [dict(name="Human Checkpoint 2", who="Recovery Officer", decision="PENDING",
                 question="Are the facts, Date of Default and limitation in this report correct? Approve or reject with a reason."),
            dict(name="Human Checkpoint 3", who="Advocate", decision="PENDING", question="Approve to sign and file, or reject with a reason.")])
    res = dict(agent="ibc-report", verdict=v, blockers=len(blockers), warnings=len(warnings), annexures=annex, known_defects=table,
               merged=items, loop_back_to_intake=loop, advocate_must_decide=advocate, checkpoints=cps, today=today,
               headline=f"{v}: {len(blockers)} distinct Blockers and {len(warnings)} Warnings." + ("" if blockers else " Filing Package drafted. People still decide and file."),
               explanation=text,
               read=sorted(case["docs"]), defects=[], checks=[],
               filing_package=None if blockers else package(case, fresh, annex, today))
    return res


def package(case, fresh, annex, today):
    one = lambda f: next(iter({v for _, v in stated(case, f)}), "not found")
    last = fresh["limitation"].get("last_day")
    lines = ["# Filing Package (Section 7 application summary)", "", "DRAFT - NOT FILED", "",
             f"Drafted {today}.", "", f"- Financial Creditor (lender): {one('lender_name')}", f"- Corporate Debtor: {one('debtor_name')}",
             f"- Amount in Default: {inr(one('amount_owed')) if one('amount_owed') != 'not found' else 'not found'}",
             f"- Date of Default: {one('first_missed_instalment')}", f"- Bench: {one('bench_named')}",
             f"- Limitation: last day to file {last}", "", "## Annexure index"]
    return "\n".join(lines + [f"- {a['item']}: {a['document']}" for a in annex])
