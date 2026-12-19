"""Intake Agent, any file format.  Usage: py run.py <case_folder> [--out fact_sheet.json] [--model rules|gemini|claude]

Reads every file in the folder (read_any.py; photos and scans by OCR), proposes Facts, and writes a Fact sheet. The checking is
the project's real code (intake.build_sheet): a quote must appear word for word on the stated page,
the value must parse, a critical field with no verified Fact is UNKNOWN. The proposer here is the
rule-based stand-in by default (no model, no key). --model gemini or claude uses a live model, with the
key read from the environment. A proposer takes {file: [pages]} and returns a list of
{field, value, document, page, quote}.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import intake  # noqa: E402
from read_any import read_any  # noqa: E402
from stand_in import stand_in_reader  # noqa: E402

READER = "rule-based stand-in for the model (not live AI output); real verification code"
LIVE = "live model {}; real verification code"


def check_folder(folder, propose=stand_in_reader, reader=READER):
    """Read every file in the folder, propose Facts, verify them. Returns the Fact sheet (writes nothing)."""
    pages, unreadable, ocr = read_any(folder)
    if not pages and not unreadable:
        raise FileNotFoundError(f"no files in {folder}")
    sheet = intake.build_sheet(propose(pages), pages)
    for f in sheet["facts"]:
        if f["document"] in ocr:
            f["read_by_ocr"] = True  # Check 1 should look at the original photo or scan for these
    sheet["reader"] = reader
    sheet["files_read"] = {name: len(p) for name, p in pages.items()}
    sheet["unreadable"] = unreadable
    sheet["ocr_files"] = sorted(ocr)
    return sheet


def run(folder, out=None, propose=stand_in_reader, reader=READER):
    sheet = check_folder(folder, propose, reader)
    Path(out or Path(folder) / "fact_sheet.json").write_text(json.dumps(sheet, indent=2), encoding="utf-8")
    return sheet


def main(folder, out=None, model="rules"):
    propose, reader = (stand_in_reader, READER) if model == "rules" else (intake.propose_for(model), LIVE.format(intake.MODEL_IDS[model]))
    sheet = run(folder, out, propose, reader)
    print("reader:", sheet["reader"])
    print(f"read {len(sheet['files_read'])} file(s):", ", ".join(sheet["files_read"]) or "none")
    if sheet["ocr_files"]:
        print("  read by OCR (may contain misreads):", ", ".join(sheet["ocr_files"]))
    for name, why in sheet["unreadable"].items():
        print(f"  NOT READ  {name}: {why}")
    from fields import CRITICAL
    for f in sheet["facts"]:
        if f["field"] in CRITICAL:
            shown = "UNKNOWN" if f.get("status") == "UNKNOWN" else f"{f['value']}  ({f['document']} p.{f['page']}, {f['confidence']}{', OCR' if f.get('read_by_ocr') else ''})"
            print(f"  {f['field']:<20} {shown}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Write a Fact sheet for a Case file in any format.")
    ap.add_argument("case_folder")
    ap.add_argument("--out")
    ap.add_argument("--model", choices=["rules", "gemini", "claude"], default="rules")
    a = ap.parse_args()
    main(a.case_folder, a.out, a.model)
