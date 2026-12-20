"""The two reports, in simple words.
Customer report: only why the case cannot go ahead and what to do now; or the file names and "Ready to file".
Staff report: everything the agents checked, still in plain words. Staff only (the server never serves it to a customer).
All case data is synthetic."""
import html

e = html.escape
STYLE = """@page{size:A4;margin:16mm}body{font:14px/1.5 system-ui,"Segoe UI",sans-serif;color:#1b2333}
.tag{display:inline-block;background:#fff1cf;color:#9a6200;font-weight:700;padding:3px 12px;border-radius:999px;font-size:12px}
h1{font-size:26px;margin:10px 0 2px}h2{font-size:16px;margin:20px 0 6px;color:#2457d6}.sub{color:#667085;margin:0 0 10px}
table{border-collapse:collapse;width:100%}th{text-align:left;background:#eef1f6;font-size:11px;text-transform:uppercase}
th,td{border:1px solid #dfe5f0;padding:6px 8px;vertical-align:top}.small{font-size:12px;color:#667085}
.big{border-radius:10px;padding:14px 18px;font-size:22px;font-weight:800;margin:10px 0}
.r{background:#fde4e1;color:#b42318}.a{background:#fff1cf;color:#9a6200}.g{background:#e3f5e9;color:#17803d}
pre{white-space:pre-wrap;background:#f6f8fb;padding:10px;border-radius:8px;font-size:12px}li{margin-bottom:5px}"""
WORD = {"PASS": "OK", "BLOCKER": "Problem", "WARNING": "Warning", "UNKNOWN": "Could not tell", "NOT CHECKED": "Not checked"}
AGENT = {"route": "Route: which section applies and which files go to whom", "consistency": "Consistency: do the documents agree, amount, bench",
         "limitation": "Limitation: is the case still within time", "report": "Report"}


FRIENDLY = {"recall-notice": "recall notice", "loan-agreement": "loan agreement", "account-statement": "account statement", "iu-record": "NeSL record (Form D)",
            "filing-details": "the bank's filing details", "rp-consent": "Form 2 consent", "fee-receipt": "fee receipt", "authority-letter": "authority letter"}


def _plain(text):
    for k, v in FRIENDLY.items():
        text = text.replace(k, v)
    return text


def problems(doc):
    """The things that stop the case, as {what, fix, who}, from an agent_results document. Plain words only."""
    ibc = doc.get("ibc")
    if not ibc:
        return [dict(what=a["reason"], fix="Upload the missing documents and send the case again.", who="Customer")
                for a in doc["agents"] if a["agent"] == "Intake" and a["result"] == "BLOCKER"]
    out = []
    for d in ibc["report"]["merged"]:
        if d["level"] != "BLOCKER":
            continue
        if d["fix_by"] == "advocate":
            out.append(dict(what=_plain(d["defect"]), fix="The bank's legal team will decide how to go ahead.", who="Bank's advocate"))
        else:
            out.append(dict(what=_plain(d["defect"]), fix=_plain(d["fix"]), who="Customer or bank"))
    return out


def _page(title, body):
    return (f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{e(title)}</title><style>{STYLE}</style></head><body>'
            f'<span class="tag">SYNTHETIC TEST CASE. NOT A REAL BANK FILE.</span>{body}</body></html>')


def customer_html(name, rep, today):
    """rep: {state: ready|stopped, files, problems, reason, todo}"""
    head = f'<h1>Case report: {e(name)}</h1><p class="sub">{today}</p>'
    if rep["state"] == "ready":
        files = "".join(f"<li>{e(f)}</li>" for f in rep["files"])
        return _page(name, head + f'<div class="big g">Ready to file</div><h2>Documents uploaded</h2><ul>{files}</ul>'
                     '<p class="small">The bank makes the final decision.</p>')
    probs = "".join(f"<li>{e(p['what'])}</li>" for p in rep["problems"]) or "<li>The bank officer sent the case back.</li>"
    again = f"<li>Upload these files again: {e(', '.join(rep['reupload']))}.</li>" if rep.get("reupload") else ""
    todo = "".join(f"<li>{e(p['fix'])}</li>" for p in rep["problems"]) + again or f"<li>{e(rep['todo'])}</li>"
    said = f'<h2>What the bank officer said</h2><p>{e(rep["reason"])}</p>' if rep.get("reason") else ""
    return _page(name, head + f'<div class="big r">Your case cannot go ahead yet</div><h2>Why</h2><ul>{probs}</ul>{said}'
                 f'<h2>What to do now</h2><ul>{todo}</ul>')


def staff_html(name, user, doc, check, decisions, today):
    ibc, ok = doc.get("ibc"), None
    if ibc:
        rep = ibc["report"]
        ok = rep["verdict"] == "CAN BE FILED"
        verdict = "Can be filed" if ok else "Cannot be filed yet"
        said = f'<p>{e(rep["explanation"])}</p><p class="small">Worded by the AI. Code checked every number in it.</p>' if rep.get("explanation") else ""
    else:
        verdict, said = "Cannot be filed yet: documents are missing", ""
    probs = problems(doc)
    ptab = ("<table><tr><th>What is wrong</th><th>Who fixes it</th><th>What to do</th></tr>" +
            "".join(f"<tr><td>{e(p['what'])}</td><td>{e(p['who'])}</td><td>{e(p['fix'])}</td></tr>" for p in probs) + "</table>") if probs else "<p>None.</p>"
    warns = "".join(f"<li>{e(d['defect'])}</li>" for d in (ibc["report"]["merged"] if ibc else []) if d["level"] == "WARNING") or "<li>None.</li>"
    sections = ""
    for key in ("route", "consistency", "limitation"):
        a = (ibc or {}).get(key)
        if not a:
            sections += f"<h2>{e(AGENT[key])}</h2><p>Did not run: the documents are missing.</p>"
        elif not a["checks"]:
            sections += f"<h2>{e(AGENT[key])}</h2><p>{e(_plain(a['headline']))}</p>"
        else:
            rows = "".join(f"<tr><td>{e(c['name'])}</td><td>{e(WORD.get(c['status'], c['status']))}</td><td>{e(_plain(c['found']))} <span class='small'>({e(c['rule'])})</span></td></tr>"
                           for c in a["checks"])
            sections += f"<h2>{e(AGENT[key])}</h2><p>{e(_plain(a['headline']))}</p><table><tr><th>Check</th><th>Result</th><th>What was found</th></tr>{rows}</table>"
    docs = "".join(f"<tr><td>{e(d['label'])}</td><td>{'Needed to send' if d['required'] else 'Needed for filing'}</td><td>{e(d['file'] or 'MISSING')}</td></tr>" for d in check["docs"])
    dec = "".join(f"<li>{e(x)}</li>" for x in decisions) or "<li>No decision yet.</li>"
    pkg = f"<h2>Draft filing package</h2><pre>{e(ibc['report']['filing_package'])}</pre>" if ibc and ibc["report"].get("filing_package") else ""
    tone = "g" if ok else "r"
    body = (f'<h1>Staff report: {e(name)}</h1><p class="sub">Prepared for {e(user)}. Checked on {today}. For bank staff only.</p>'
            f'<div class="big {tone}">{e(verdict)}</div>{said}<h2>Problems to fix</h2>{ptab}<h2>Warnings</h2><ul>{warns}</ul>{sections}'
            f'<h2>Documents received</h2><table><tr><th>Document</th><th>Kind</th><th>File</th></tr>{docs}</table>'
            f'<h2>Decisions so far</h2><ul>{dec}</ul>{pkg}'
            '<p class="small">The rules used are DEMO values, not checked by a real advocate, and this is not legal advice. '
            'The agents prepare and flag. People decide and file.</p>')
    return _page(name + " staff report", body)
