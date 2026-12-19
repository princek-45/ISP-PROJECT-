# 02: Route owns the bench and amount checks and fails closed

**What to build:** For a Section 7 case, Route checks the **Bench** and the **Amount in Default** and is the only agent that reports them. Anything it cannot decide is an UNKNOWN Blocker, never a guess. Intake only extracts these facts.

**Blocked by:** 01: Route picks the section and stops when there are no rules

**Status:** ready-for-agent

- [ ] `flawed` shows the wrong-bench and below-minimum Blockers once each, in Route only, and Intake no longer lists them
- [ ] `pune` gives an UNKNOWN bench Blocker (city not in the Rules File), does not accept the Mumbai Bench, and passes the amount check
- [ ] A new fixture with amounts on both sides of Rs 1 crore gives an UNKNOWN amount Blocker
- [ ] A new fixture with two different registered office cities in two documents gives an UNKNOWN bench Blocker
- [ ] Every amount the documents give as owed is tested; the sanctioned facility is not
- [ ] `clean` still gets no Blockers from Route
