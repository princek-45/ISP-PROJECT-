"""One HTML page for a pipeline run: py -m ibc.view <case_folder> [--model gemini] [--details d.json] -> ibc/out/run.html"""
import argparse
import html
import json
from datetime import date
from pathlib import Path

from .bridge import critical_unknown
from .live import run_folder
from .pipeline import audit_lines

COLOUR = {"PASS": "#1a7f37", "CAN BE FILED": "#1a7f37", "PASSED": "#1a7f37", "CONSISTENT": "#1a7f37", "WITHIN TIME": "#1a7f37", "Present": "#1a7f37",
          "WARNING": "#b08800", "EXPIRING SOON": "#b08800", "NOT CHECKED": "#6e7781", "STOPPED": "#6e7781"}
e = html.escape


def chip(t):
    return f'<span class="chip" style="background:{COLOUR.get(t, "#cf222e")}">{e(str(t))}</span>'


def page(sheet, case, res, today, folder, log):
    unk = critical_unknown(sheet) if 'facts' in sheet else []
    out = [f"<h1>PreFile live run</h1><p class=m>Case folder <b>{e(folder)}</b> &middot; Intake reader: <b>{e(sheet.get('reader', 'files only (no reading)'))}</b> &middot; date used {today}. AI reads per agent (kept/dropped after code verification): {e(str(log))}. Synthetic test set, not real bank files.</p>",
           "<h2>1. Intake</h2><table><tr><th>Field<th>Value<th>Document<th>Quote"]
    out += [f"<tr><td>{e(f['field'])}<td>{e(str(f['value']))}<td>{e(str(f['document']))} p.{f['page']}<td><i>{e(str(f['quote']))}</i>"
            for f in sheet.get("facts", []) if f["value"] is not None]
    out += ["</table>", "<p>Critical field not found (UNKNOWN): " + (", ".join(unk) if unk else "none") + "</p>",
            "<h2>2. Case sheet handed to the agents</h2><pre>" + e(json.dumps(case, indent=1)) + "</pre>"]
    for i, (name, a) in enumerate(res.items(), 3):
        out.append(f"<h2>{i}. {e(a['agent'])} {chip(a['verdict'])}</h2><p>{a['blockers']} Blockers, {a['warnings']} Warnings. {e(a['headline'])}</p>")
        if a["checks"]:
            out.append("<table><tr><th>#<th>Check<th>Status<th>Found<th>Rule<th>Source")
            out += [f"<tr><td>{c['n']}<td>{e(c['name'])}<td>{chip(c['status'])}<td>{e(c['found'])}<td>{e(c['rule'])}<td>{e(c['source'])}" for c in a["checks"]]
            out.append("</table>")
        if name == "report":
            out.append("<table><tr><th>Level<th>Rule<th>Defect<th>Raised by")
            out += [f"<tr><td>{chip(d['level'])}<td>{e(d['rule'])}<td>{e(d['defect'])}<td>{e(', '.join(d['agents']))}" for d in a["merged"]]
            out.append("</table>")
            if a.get("explanation"):
                out.append(f"<p class=cp><b>In plain words</b> (AI wording; every number checked against the findings): {e(a['explanation'])}</p>")
            out += [f"<p class=cp><b>{e(c['name'])}</b> ({e(c['who'])}): {e(c['question'])} <b>Decision: {c['decision']}</b></p>" for c in a["checkpoints"]]
    out.append("<h2>Audit log</h2><pre>" + e("\n".join(audit_lines(res, today))) + "</pre>")
    css = ("body{font:15px system-ui;max-width:1000px;margin:24px auto;padding:0 16px;color:#1f2328}h1{margin-bottom:4px}.m{color:#59636e}"
           "table{border-collapse:collapse;width:100%;margin:8px 0}td,th{border:1px solid #d0d7de;padding:5px 8px;text-align:left;vertical-align:top;font-size:13px}"
           "th{background:#f6f8fa}.chip{color:#fff;border-radius:10px;padding:1px 9px;font-size:12px;font-weight:600}pre{background:#f6f8fa;padding:10px;overflow:auto;font-size:12px}"
           ".cp{background:#fff8c5;padding:8px;border-radius:6px}")
    return f"<!doctype html><meta charset=utf-8><title>PreFile live run</title><style>{css}</style>" + "\n".join(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("case_folder")
    ap.add_argument("--model", default="rules")
    ap.add_argument("--details")
    ap.add_argument("--today", default=str(date.today()))
    a = ap.parse_args()
    today = date.fromisoformat(a.today)
    details = json.loads(Path(a.details).read_text(encoding="utf-8")) if a.details else None
    sheet, case, res, log = run_folder(a.case_folder, today, "approved", a.model, details)
    Path("ibc/out/run.html").write_text(page(sheet, case, res, today, a.case_folder, log), encoding="utf-8")
    print("wrote ibc/out/run.html")
