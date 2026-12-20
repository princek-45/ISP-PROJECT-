"""The four converted agents, checked against the friend's recorded runs (route-agent/results-by-case.md and
the test-runs folders) and against the skills' rules."""
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "intake agent"))
from ibc.agents import add_years, consistency, inr, limitation, limitation_core, report, route  # noqa: E402
from ibc.pipeline import run  # noqa: E402

TODAY = date(2026, 12, 19)


def case(name):
    return json.loads((Path(__file__).resolve().parent.parent / "ibc" / "cases" / f"{name}.json").read_text(encoding="utf-8"))


def go(name, today=TODAY):
    return run(case(name), today)


def test_inr_uses_indian_grouping():
    assert inr(8500000) == "Rs 85,00,000" and inr(10000000) == "Rs 1,00,00,000" and inr(25000) == "Rs 25,000"


def test_clean_case_passes_everything_and_drafts_the_package():
    r = go("clean")
    assert [r[a]["verdict"] for a in ("route", "consistency", "limitation", "report")] == ["PASSED", "CONSISTENT", "WITHIN TIME", "CAN BE FILED"]
    assert "178 days left" in r["limitation"]["checks"][3]["found"] and "2027-06-15" in r["limitation"]["checks"][1]["found"]
    assert r["report"]["filing_package"].count("DRAFT - NOT FILED") == 1
    assert [c["name"] for c in r["report"]["checkpoints"]] == ["Human Checkpoint 2", "Human Checkpoint 3"]
    assert all(c["decision"] == "PENDING" for c in r["report"]["checkpoints"])


def test_flawed_case_matches_the_friends_recorded_agent_runs():
    c = case("flawed")  # each agent run alone, as in their test-runs folders
    assert (route(c)["verdict"], route(c)["blockers"]) == ("PASSED", 0)  # Route only decides the section; bench and minimum are Consistency's
    assert (consistency(c)["verdict"], consistency(c)["blockers"]) == ("BLOCKED", 5)
    lim = limitation(c, TODAY)
    assert (lim["verdict"], lim["blockers"]) == ("EXPIRED", 1) and "2024-02-10" in lim["checks"][1]["found"]


def test_route_says_no_so_nothing_is_passed_on_and_report_explains_why():
    r = go("unstated")
    assert r["route"]["verdict"] == "BLOCKED (UNKNOWN)" and r["route"]["sends"] == {}
    assert r["consistency"]["verdict"] == "NOT CHECKED" and r["limitation"]["verdict"] == "NOT CHECKED"
    rep = r["report"]
    assert (rep["verdict"], rep["blockers"]) == ("CANNOT BE FILED", 1) and rep["filing_package"] is None
    assert {f["n"]: f["result"] for f in rep["known_defects"]}["2"] == "NOT CHECKED"


def test_route_passes_the_right_files_to_the_right_agents_and_every_flag_is_in_plain_words():
    sends = go("clean")["route"]["sends"]
    assert "fee-receipt" in sends["consistency"] and "fee-receipt" not in sends["limitation"] and "loan-agreement" in sends["limitation"]
    rep = go("flawed")["report"]
    assert (rep["verdict"], rep["blockers"]) == ("CANNOT BE FILED", 10)  # 5 consistency, 1 limitation, 4 missing annexures
    assert rep["checkpoints"][0]["who"] == "Advocate"  # the Recovery Officer cannot approve with Blockers open
    assert {e["rule"] for e in rep["advocate_must_decide"]} == {"R1", "R2"}
    said = " ".join(d["defect"] for d in rep["merged"])
    assert "is not the same in every document" in said and "UNKNOWN" not in said and "Blocker" not in said


def test_flawed_date_of_default_names_the_npa_date():
    d = consistency(case("flawed"))["defects"][2]["defect"]
    assert "2021-05-11" in d and "NPA date" in d and "2021-02-10" in d


def test_demo_rules_raise_a_warning_the_friends_run_missed():
    assert go("clean")["report"]["warnings"] == 1


def test_nbfc_is_a_financial_creditor():
    r = go("nbfc")["route"]
    assert (r["verdict"], r["section"], r["creditor"]) == ("PASSED", 7, "Financial Creditor")


def test_supplier_is_not_eligible_and_later_checks_are_not_checked():
    r = go("supplier")
    assert r["route"]["verdict"] == "NOT ELIGIBLE"
    assert r["consistency"]["verdict"] == "NOT CHECKED"
    assert r["limitation"]["verdict"] == "NOT CHECKED"
    assert r["report"]["annexures"] == []  # the Section 7 list is not applied


def test_unstated_filer_is_unknown_never_guessed():
    r = go("unstated")["route"]
    assert r["verdict"] == "BLOCKED (UNKNOWN)" and r["blockers"] == 1
    assert go("unstated")["limitation"]["verdict"] == "NOT CHECKED"


def test_pune_bench_is_unknown_and_the_nearest_bench_is_not_used():
    r = go("pune")["consistency"]
    assert r["verdict"] == "BLOCKED (UNKNOWN)" and r["checks"][4]["status"] == "UNKNOWN"
    assert "Pune" in r["checks"][4]["found"] and r["checks"][3]["status"] == "PASS"
    assert "Mumbai" not in r["checks"][4]["found"]  # the Bank's Mumbai Bench is not accepted


def test_amounts_on_both_sides_of_the_minimum_are_unknown():
    c = case("nbfc")
    c["docs"]["recall-notice"]["amount_owed"] = 9000000
    assert consistency(c)["checks"][3]["status"] == "UNKNOWN"


def test_sanctioned_amount_is_never_tested_against_the_minimum():
    c = case("flawed")  # sanctioned Rs 1 crore sits in the loan agreement and must not rescue the case
    assert consistency(c)["checks"][3]["status"] == "BLOCKER"


def test_checkpoint_1_missing_stops_every_agent():
    c = case("clean")
    c["checkpoint1"] = None
    assert route(c)["verdict"] == "STOPPED" and consistency(c)["verdict"] == "STOPPED"
    assert go_c(c)["report"]["verdict"] == "STOPPED"


def go_c(c):
    return run(c, TODAY)


def test_limitation_boundaries_and_expiry():
    c = case("clean")  # last day 2027-06-15
    verdicts = {}
    for label, today in {"last": date(2027, 6, 15), "after": date(2027, 6, 16), "d90": date(2027, 3, 17),
                         "d91": date(2027, 3, 16)}.items():
        verdicts[label] = limitation_core(c, today)[1]
    assert verdicts == {"last": "EXPIRING SOON", "after": "EXPIRED", "d90": "EXPIRING SOON", "d91": "WITHIN TIME"}


def test_acknowledgement_restarts_the_period_and_29_february_uses_the_day_before():
    c = case("flawed")
    c["acknowledgements"] = [{"doc": "letter", "date": "2024-01-05", "quote": "we admit the debt"}]
    checks, v, last = limitation_core(c, TODAY)
    assert str(last) == "2027-01-05" and v == "EXPIRING SOON"
    assert add_years(date(2024, 2, 29), 3) == (date(2027, 2, 28), True)


def test_conflicting_first_payment_dates_are_unknown_but_expired_wins_when_all_are_past():
    c = case("flawed")
    c["docs"]["iu-record"] = {"date_of_default": "2021-03-01"}
    _, v, _ = limitation_core(c, TODAY)
    assert v == "EXPIRED"  # past on every date given; the conflict is listed as its own Blocker
    assert limitation(c, TODAY)["blockers"] == 2
    c["docs"]["iu-record"] = {"date_of_default": "2024-06-01"}  # now the outcome depends on which date is right
    assert limitation_core(c, TODAY)[1] == "BLOCKED (UNKNOWN)"


def test_report_flags_a_result_that_no_longer_matches_the_documents():
    c = case("clean")
    res = run(c, TODAY)
    c["docs"]["recall-notice"]["amount_owed"] = 41000000  # documents edited after the agents ran
    rep = report(c, res, TODAY)
    assert rep["verdict"] == "CANNOT BE FILED" and any("differs from consistency" in e["defect"] for e in rep["merged"])


def test_report_makes_a_stale_rules_file_a_blocker():
    rep = report(case("clean"), run(case("clean"), date(2027, 3, 20)), date(2027, 3, 20))  # 96 days after 2026-12-14
    assert any(e["key"] == "rules-stale" for e in rep["merged"]) and rep["verdict"] == "CANNOT BE FILED"


def test_every_agent_audit_line_is_written():
    from ibc.pipeline import audit_lines
    lines = audit_lines(go("clean"), TODAY)
    assert [l.split(" | ")[1] for l in lines] == ["ibc-route", "ibc-consistency", "ibc-limitation", "ibc-report"]
    assert lines[0].startswith("2026-12-19 | ibc-route | read:") and lines[0].endswith("found: PASSED, 0 Blockers")


# ---- Intake -> agents bridge
def _bridge(details=None, cp="approved"):
    from ibc.bridge import case_from_intake
    from run import check_folder
    sheet = check_folder(str(Path(__file__).resolve().parent.parent / "intake agent" / "cases" / "meridian"))
    return case_from_intake(sheet, details, cp)


def test_bridge_carries_only_verified_intake_facts_and_leaves_the_rest_unknown():
    c = _bridge()
    assert c["docs"]["iu-record"] == {"debtor_name": "Meridian Textiles Pvt Ltd", "amount_owed": 418500000, "date_of_default": "2024-03-14"}
    r = run(c, TODAY)
    assert r["route"]["verdict"] == "BLOCKED (UNKNOWN)" and r["limitation"]["verdict"] == "NOT CHECKED"  # Intake does not read the filer


def test_bridge_with_officer_details_lets_route_decide():
    c = _bridge({"loan-agreement": {"lender_type": "bank", "debt_kind": "financial", "registered_office_city": "Ahmedabad"},
                 "filing-details": {"bench_named": "Ahmedabad Bench"}})
    r = run(c, TODAY)
    assert r["route"]["verdict"] == "PASSED" and r["route"]["section"] == 7
    assert r["report"]["verdict"] == "CANNOT BE FILED"  # Form 2, fee receipt, authority letter and the first missed instalment are not in the case file


def test_bridge_without_checkpoint_1_stops_the_agents():
    assert run(_bridge(cp=None), TODAY)["route"]["verdict"] == "STOPPED"


# ---- AI reader: the model proposes, code verifies
from ibc.reader import add_to_case, explain_gemini, propose_gemini, verify  # noqa: E402

PAGES = {"loan agreement.pdf": ["Between Demo National Bank (the Lender) and Moonrise Exports Pvt Ltd.\nRegistered office: Ahmedabad.\nBench: Ahmedabad Bench."],
         "account statement.pdf": ["The instalment due on 10 February 2021 was not paid."]}


def item(field, value, doc, quote, page=1):
    return dict(field=field, value=value, document=doc, page=page, quote=quote)


def test_reader_keeps_only_facts_whose_quote_is_on_the_page_and_supports_the_value():
    good = [item("lender_type", "bank", "loan agreement.pdf", "Between Demo National Bank (the Lender)"),
            item("registered_office_city", "Ahmedabad", "loan agreement.pdf", "Registered office: Ahmedabad."),
            item("first_missed_instalment", "2021-02-10", "account statement.pdf", "The instalment due on 10 February 2021 was not paid.")]
    bad = [item("lender_type", "bank", "loan agreement.pdf", "Between Demo National Bank (the Lender) and Someone Else"),  # quote not on page
           item("registered_office_city", "Mumbai", "loan agreement.pdf", "Registered office: Ahmedabad."),  # quote says another city
           item("first_missed_instalment", "2021-05-11", "account statement.pdf", "The instalment due on 10 February 2021 was not paid."),
           item("lender_type", "supplier", "loan agreement.pdf", "Between Demo National Bank (the Lender)"),  # wrong kind for the quote
           item("lender_type", "bank", "loan agreement.pdf", "Between Demo National Bank (the Lender)", page=2),
           item("bench_named", "Mumbai Bench", "nope.pdf", "Bench: Mumbai Bench")]
    assert all(verify("route" if i["field"] != "first_missed_instalment" else "consistency", i, PAGES) for i in good)
    assert not any(verify("route" if i["field"] != "first_missed_instalment" else "consistency", i, PAGES) for i in bad)


def test_reader_fills_the_case_sheet_and_acknowledgements():
    c = {"docs": {}}
    pages = {"letter.pdf": ["We acknowledge the debt as on 05 January 2024."]}
    kept, dropped = add_to_case("limitation", [item("acknowledgement", "2024-01-05", "letter.pdf", "We acknowledge the debt as on 05 January 2024.")], pages, c)
    assert (kept, dropped) == (1, 0) and c["acknowledgements"][0]["date"] == "2024-01-05"


def test_full_pipeline_with_a_fake_model_and_gating(monkeypatch):
    from ibc.reader import make_reader
    answers = {"route": [item("lender_type", "bank", "loan agreement.pdf", "Between Demo National Bank (the Lender)"),
                         item("debt_kind", "financial", "loan agreement.pdf", "Between Demo National Bank (the Lender)")],
               "consistency": [], "limitation": []}
    c = {"checkpoint1": "approved", "docs": {"filing-details": {"amount_owed": 20000000}}}
    r = run(c, TODAY, make_reader(PAGES, lambda agent, pages: answers[agent], c))
    assert r["route"]["checks"][0]["status"] == "PASS"  # filer read by the "model", verified by code
    assert r["route"]["verdict"] == "BLOCKED (UNKNOWN)"  # no registered office city was read
    assert r["consistency"]["verdict"] == "NOT CHECKED"


def test_report_wording_with_a_number_not_in_the_findings_is_dropped():
    c = case("flawed")
    res = run(c, TODAY, explain=lambda v, f: "Fix the 5 problems and the amount of Rs 9,99,999.")
    assert res["report"]["explanation"] is None
    ok = run(c, TODAY, explain=lambda v, f: "The case cannot be filed: the bench is wrong and the amount is below Rs 1,00,00,000. People decide.")
    assert ok["report"]["explanation"].startswith("The case cannot be filed")


def test_gemini_adapters_send_the_text_and_return_only_what_the_model_said():
    sent = {}

    def post(key, body):
        sent["body"] = body
        return {"candidates": [{"content": {"parts": [{"text": json.dumps({"facts": [item("bench_named", "Ahmedabad Bench", "loan agreement.pdf", "Bench: Ahmedabad Bench")]})}]}}]}
    monkeypatch_env = __import__("os").environ
    monkeypatch_env["GEMINI_API_KEY"] = "test-key-not-real"
    try:
        facts = propose_gemini("route", PAGES, post)
        assert facts[0]["field"] == "bench_named" and "Moonrise" in json.dumps(sent["body"])
        assert "test-key-not-real" not in json.dumps(sent["body"])  # the key goes in a header, never in the request body
    finally:
        del monkeypatch_env["GEMINI_API_KEY"]


def test_case_desk_runs_the_ibc_agents_and_keeps_the_portal_shape(monkeypatch):
    from datetime import date as d
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)  # no live model in tests
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "case desk"))
    import run_case
    folder = Path(__file__).resolve().parent.parent / "case desk" / "uploads" / "case 1"
    sheet, results, overall, path, ibc = run_case.process(folder, d(2026, 12, 19))
    assert [r["agent"] for r in results] == ["Intake", "Routing (Eligibility)", "Consistency", "Limitation", "Report"]
    assert set(r["result"] for r in results) <= {"READY", "WARNING", "BLOCKER", "NOT RUN"}
    assert results[2]["result"] == "NOT RUN" and "Route says" in results[2]["reason"]  # Route did not pass the case on
    assert ibc["report"]["verdict"] == "CANNOT BE FILED" and overall == "BLOCKER"


def test_a_document_the_reader_could_not_read_still_counts_as_supplied():
    from ibc.bridge import case_from_intake
    c = case_from_intake({"files_read": {"loan agreement.pdf": 1}, "unreadable": {"fee receipt.pdf": "no text"}, "facts": []}, None, "approved")
    assert "fee-receipt" in c["docs"] and "loan-agreement" in c["docs"]


def test_load_key_uses_the_environment_and_never_returns_the_value(monkeypatch):
    from ibc.live import load_key
    monkeypatch.setenv("GEMINI_API_KEY", "not-a-real-key")
    assert load_key() is True  # a bool, never the key itself


def test_staff_report_shows_the_ai_summary_and_every_problem_in_plain_words():
    from datetime import date as d
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "case desk"))
    import reports
    res = run(case("flawed"), TODAY, explain=lambda v, f: "The case cannot be filed because the bench is wrong. People decide.")
    check = {"docs": [{"label": "Loan agreement", "required": True, "file": "loan agreement.pdf"}]}
    html = reports.staff_html("case x", "a user", {"ibc": res, "agents": []}, check, ["Check 1: approved by R."], d(2026, 12, 19))
    assert "The case cannot be filed because the bench is wrong" in html and "Problems to fix" in html and "Who fixes it" in html
    assert "loan agreement.pdf" in html and "Check 1: approved by R." in html
    res["report"]["explanation"] = None
    assert "Worded by the AI" not in reports.staff_html("case x", "a user", {"ibc": res, "agents": []}, check, [], d(2026, 12, 19))


def test_customer_report_has_only_why_and_what_to_do_or_the_file_names():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "case desk"))
    import reports
    from datetime import date as d
    doc = {"ibc": run(case("flawed"), TODAY), "agents": []}
    probs = reports.problems(doc)
    assert len(probs) == 10 and all(p["what"] and p["fix"] for p in probs)
    stopped = reports.customer_html("case x", {"state": "stopped", "problems": probs, "reason": "", "todo": "t", "files": []}, d(2026, 12, 19))
    assert "Your case cannot go ahead yet" in stopped and "What to do now" in stopped
    for jargon in ("R1", "R8", "DEMO", "Route", "Consistency", "Limitation", "agent", "Intake"):
        assert jargon not in stopped
    ready = reports.customer_html("case x", {"state": "ready", "files": ["loan agreement.pdf", "recall notice.pdf"], "problems": [], "reason": ""}, d(2026, 12, 19))
    assert "Ready to file" in ready and "loan agreement.pdf" in ready and "recall notice.pdf" in ready and "Problem" not in ready


def test_intake_checks_only_that_files_exist_and_never_reads_them(tmp_path):
    from ibc.files import files_check
    for n in ["loan agreement.pdf", "sanction letter.pdf", "fee receipt.pdf"]:
        (tmp_path / n).write_bytes(b"not a pdf at all, nobody opens it")
    (tmp_path / "recall notice.pdf").write_bytes(b"")  # empty = not supplied
    (tmp_path / "answer_key.json").write_text("{}")
    c = files_check(tmp_path)
    assert c["missing_required"] == ["Account statement", "Recall notice", "NeSL record (Form D)"]
    assert c["missing_optional"] == ["Form 2 consent (resolution professional)", "Authority letter for the signatory"]
    assert "answer_key.json" not in c["files"]


def test_amount_owed_must_be_stated_as_owed_never_as_the_sanctioned_amount():
    pages = {"recall notice.pdf": ["Rs 4,18,50,000 is outstanding.", "The facility sanctioned was Rs 5,00,00,000."]}
    owed = item("amount_owed", "41850000", "recall notice.pdf", "Rs 4,18,50,000 is outstanding.")
    sanctioned = item("amount_owed", "50000000", "recall notice.pdf", "The facility sanctioned was Rs 5,00,00,000.", page=2)
    assert verify("consistency", owed, pages) and not verify("consistency", sanctioned, pages)
    c = {"docs": {}}
    add_to_case("consistency", [owed], pages, c)
    assert c["docs"]["recall-notice"]["amount_owed"] == 41850000  # kept as a number


def test_each_agent_reads_inside_only_the_files_route_sent_it():
    from ibc.reader import make_reader
    seen = {}
    c = {"checkpoint1": "approved", "docs": {"loan-agreement": {}, "fee-receipt": {}},
         "sends": {"consistency": ["loan-agreement", "fee-receipt"], "limitation": ["loan-agreement"]}}
    make_reader({"loan agreement.pdf": [""], "fee receipt.pdf": [""]}, lambda a, p: seen.setdefault(a, sorted(p)) and [], c)("limitation", c)
    make_reader({"loan agreement.pdf": [""], "fee receipt.pdf": [""]}, lambda a, p: seen.setdefault(a, sorted(p)) and [], c)("consistency", c)
    assert seen == {"limitation": ["loan agreement.pdf"], "consistency": ["fee receipt.pdf", "loan agreement.pdf"]}


def test_consistency_reads_every_document_so_a_typo_in_one_is_caught():
    c = {"checkpoint1": "approved", "docs": {"loan-agreement": {"debtor_name": "Moonrise Textiles Ltd"},
                                              "recall-notice": {"debtor_name": "Moonrise Textile Ltd"}}}
    chk = consistency(c)["checks"][0]
    assert chk["status"] == "BLOCKER" and "not the same in every document" in chk["defect"] and "Moonrise Textile Ltd" in chk["defect"]


def test_reader_asks_once_more_when_a_core_field_is_missing():
    from ibc.reader import make_reader
    calls = []
    good = [item("lender_type", "bank", "loan agreement.pdf", "Between Demo National Bank (the Lender)"),
            item("debt_kind", "financial", "loan agreement.pdf", "Between Demo National Bank (the Lender)")]

    def propose(agent, pages):
        calls.append(agent)
        return [] if len(calls) == 1 else good  # the model misses the fields the first time
    c = {"docs": {}}
    make_reader(PAGES, propose, c)("route", c)
    assert calls == ["route", "route"] and c["docs"]["loan-agreement"]["lender_type"] == "bank"


def test_names_ignore_capitals_and_extra_spaces_but_not_spelling():
    docs = {"loan-agreement": {"debtor_name": "Moonrise Exports Pvt Ltd"}, "recall-notice": {"debtor_name": "MOONRISE  EXPORTS  PVT LTD"}}
    assert consistency({"checkpoint1": "approved", "docs": docs})["checks"][0]["status"] == "PASS"
    docs["fee-receipt"] = {"debtor_name": "Moonrise Export Pvt Ltd"}  # a real spelling difference is still flagged
    c = consistency({"checkpoint1": "approved", "docs": docs})["checks"][0]
    assert c["status"] == "BLOCKER" and "Moonrise Export Pvt Ltd" in c["defect"]


def test_bench_named_without_the_word_bench_is_the_same_bench():
    docs = {"loan-agreement": {"registered_office_city": "Ahmedabad", "bench_named": "Ahmedabad"}, "recall-notice": {"bench_named": "AHMEDABAD  Bench"}}
    assert consistency({"checkpoint1": "approved", "docs": docs})["checks"][4]["status"] == "PASS"
    docs["recall-notice"]["bench_named"] = "Mumbai Bench"  # a real difference is still flagged
    assert consistency({"checkpoint1": "approved", "docs": docs})["checks"][4]["status"] == "UNKNOWN"
    docs["recall-notice"]["bench_named"] = docs["loan-agreement"]["bench_named"] = "Mumbai"
    assert consistency({"checkpoint1": "approved", "docs": docs})["checks"][4]["status"] == "BLOCKER"


def test_findings_sent_to_the_ai_summary_use_document_names_people_know():
    sent = []
    docs = {"iu-record": {"date_of_default": "2026-11-13"}, "account-statement": {"date_of_default": "2026-08-15"}}
    run({"checkpoint1": "approved", "docs": docs}, date(2026, 12, 20), None, lambda v, facts: sent.append(facts))
    assert sent and "iu-record" not in sent[0] and "account-statement" not in sent[0]
