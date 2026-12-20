"""Run the whole thing on a case folder: Intake, then Route -> (Consistency, Limitation) -> Report, an AI reader in each.
Usage: py -m ibc.live <case_folder> --checkpoint1 approved [--model rules|gemini] [--today YYYY-MM-DD] [--details d.json]
"""
import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "intake agent"))
import intake  # noqa: E402
from read_any import read_any  # noqa: E402
from run import check_folder  # noqa: E402

from .bridge import case_from_intake, doc_key  # noqa: E402
from .files import files_check  # noqa: E402
from .pipeline import audit_lines, render, run  # noqa: E402
from .reader import explain_gemini, make_reader, propose_gemini  # noqa: E402


def load_key():
    """Use GEMINI_API_KEY from the environment; if this process lacks it, take the user's Windows variable (set with setx).
    Never reads a file and never prints or stores the value. Returns True when a key is available."""
    if not os.environ.get("GEMINI_API_KEY") and sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
                os.environ["GEMINI_API_KEY"] = winreg.QueryValueEx(k, "GEMINI_API_KEY")[0]
        except OSError:
            pass
    return bool(os.environ.get("GEMINI_API_KEY"))


def read_sheet(folder, model="rules"):
    """Intake's Fact sheet: live Gemini when asked, else the rule-based reader."""
    if model == "gemini":
        return check_folder(folder, intake.propose_for("gemini"), f"live model {intake.MODEL_IDS['gemini']}")
    return check_folder(folder)


def run_folder(folder, today, checkpoint1, model="rules", details=None, propose=None, explain=None, sheet=None):
    if model == "gemini":  # Intake only counts the files; each agent reads inside them itself
        propose, explain = propose or propose_gemini, explain or explain_gemini
        sheet = files_check(folder)
        case = dict(checkpoint1=checkpoint1, docs={doc_key(f): {} for f in sheet["files"]})
        for d, fields in (details or {}).items():
            case["docs"].setdefault(d, {}).update(fields)
    else:  # no key: the old rule-based Intake reader fills what it can; the other fields stay UNKNOWN
        sheet = sheet or read_sheet(folder, model)
        propose = propose or (lambda agent, pages: [])
        case = case_from_intake(sheet, details, checkpoint1)
    pages, _, _ = read_any(folder)
    log = {}
    res = run(case, today, make_reader(pages, propose, case, log), explain)
    return sheet, case, res, log


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("case_folder")
    ap.add_argument("--checkpoint1", choices=["approved", "override"])
    ap.add_argument("--model", choices=["rules", "gemini"], default="rules")
    ap.add_argument("--today", default=str(date.today()))
    ap.add_argument("--details")
    a = ap.parse_args()
    today = date.fromisoformat(a.today)
    details = json.loads(Path(a.details).read_text(encoding="utf-8")) if a.details else None
    sheet, case, res, log = run_folder(a.case_folder, today, a.checkpoint1, a.model, details)
    print("Intake reader:", sheet["reader"], "| AI reads (kept/dropped):", log)
    print("\n\n".join(render(x) for x in res.values()), "\n\n" + "\n".join(audit_lines(res, today)))
