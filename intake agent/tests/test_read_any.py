"""Seam: `intake agent/run.py <folder>` on a folder of mixed file formats -> fact_sheet.json.

Each format below carries one line the rule-based reader can quote. Formats the reader cannot read
(a photo, an unknown extension, a scanned PDF) must be reported, never guessed at.
"""
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

AGENT = Path(__file__).resolve().parent.parent
REPO = AGENT.parent
sys.path.insert(0, str(AGENT))
from read_any import read_any  # noqa: E402

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
S = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'


def make_docx(path, first, second):
    body = (f"<w:p><w:r><w:t>{first}</w:t></w:r></w:p>"
            f'<w:p><w:r><w:br w:type="page"/></w:r></w:p><w:p><w:r><w:t>{second}</w:t></w:r></w:p>')
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", f"<w:document {W}><w:body>{body}</w:body></w:document>")


def make_xlsx(path, label, value):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/sharedStrings.xml", f"<sst {S}><si><t>{label}</t></si></sst>")
        z.writestr("xl/worksheets/sheet1.xml",
                   f'<worksheet {S}><sheetData><row><c t="s"><v>0</v></c><c><v>{value}</v></c></row></sheetData></worksheet>')


def mixed_case(tmp):
    d = tmp / "case"
    d.mkdir()
    (d / "loan agreement.txt").write_text("Loan account number: SYN-TL-9\nDebtor: Acme Pvt Ltd", encoding="utf-8")
    (d / "notes.md").write_text("# Notes\nCreditor: Synthetic Bank", encoding="utf-8")
    (d / "register.csv").write_text("field,value\nDate of default: 14 March 2024,x", encoding="utf-8")
    (d / "portal.html").write_text("<html><style>p{}</style><body><p>Record date on NeSL: 18 March 2024</p></body></html>", encoding="utf-8")
    make_docx(d / "statement.docx", "Amount in default: Rs. 41,85,00,000", "Account classified as NPA on 12 June 2024")
    make_xlsx(d / "sheet.xlsx", "Amount in default", "1")
    (d / "photo.jpg").write_bytes(b"\xff\xd8\xff")
    (d / "legacy.xyz").write_bytes(b"?")
    (d / "answer_key.json").write_text("Date of default: 14 March 2024", encoding="utf-8")  # must never be read as evidence
    return d


def test_every_readable_format_gives_text_and_the_rest_is_reported(tmp_path):
    pages, unreadable, ocr = read_any(mixed_case(tmp_path))
    assert "Loan account number: SYN-TL-9" in pages["loan agreement.txt"][0]
    assert "Creditor: Synthetic Bank" in pages["notes.md"][0]
    assert "Date of default: 14 March 2024" in pages["register.csv"][0]
    assert "Record date on NeSL: 18 March 2024" in pages["portal.html"][0] and "p{}" not in pages["portal.html"][0]
    assert len(pages["statement.docx"]) == 2 and "Account classified as NPA on 12 June 2024" in pages["statement.docx"][1]
    assert pages["sheet.xlsx"] == ["Amount in default\t1"]
    assert "answer_key.json" not in pages
    assert set(unreadable) == {"photo.jpg", "legacy.xyz"}
    assert "OCR" in unreadable["photo.jpg"] and "not supported" in unreadable["legacy.xyz"]


def test_scanned_pdf_and_corrupt_file_are_reported_not_fatal(tmp_path):
    d = mixed_case(tmp_path)
    shutil.copy(sorted((AGENT / "cases" / "meridian").glob("*.pdf"))[0], d / "real.pdf")
    (d / "broken.docx").write_bytes(b"not a zip")
    pages, unreadable, ocr = read_any(d)
    assert "real.pdf" in pages and "loan agreement.txt" in pages
    assert "could not be read" in unreadable["broken.docx"]


def test_run_builds_a_sheet_across_formats_and_missing_critical_stays_unknown(tmp_path):
    d = mixed_case(tmp_path)
    out = tmp_path / "sheet.json"
    done = subprocess.run([sys.executable, str(AGENT / "run.py"), str(d), "--out", str(out)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    sheet = json.loads(out.read_text(encoding="utf-8"))
    got = {f["field"]: f for f in sheet["facts"] if f["value"] is not None and f.get("status") != "UNKNOWN"}
    assert got["loan_account_number"]["value"] == "SYN-TL-9" and got["loan_account_number"]["confidence"] == "high"
    assert got["default_date"]["document"] == "register.csv" and got["default_date"]["value"] == "2024-03-14"
    assert got["claim_amount"]["document"] == "statement.docx" and got["claim_amount"]["page"] == 1
    assert got["npa_date"]["page"] == 2  # the docx page break is respected
    assert got["nesl_record_date"]["document"] == "portal.html" and got["nesl_record_date"]["value"] == "2024-03-18"
    assert not [f for f in sheet["facts"] if f.get("status") == "UNKNOWN"]
    assert set(sheet["unreadable"]) == {"photo.jpg", "legacy.xyz"}
    assert "stand-in" in sheet["reader"]


def test_a_folder_missing_critical_facts_leaves_them_unknown(tmp_path):
    d = tmp_path / "thin"
    d.mkdir()
    (d / "loan agreement.txt").write_text("Loan account number: SYN-TL-9", encoding="utf-8")
    (d / "photo.jpg").write_bytes(b"\xff\xd8\xff")
    out = tmp_path / "sheet.json"
    subprocess.run([sys.executable, str(AGENT / "run.py"), str(d), "--out", str(out)], check=True, capture_output=True)
    sheet = json.loads(out.read_text(encoding="utf-8"))
    unknown = {f["field"] for f in sheet["facts"] if f.get("status") == "UNKNOWN"}
    assert unknown == {"default_date", "claim_amount", "nesl_record_date", "npa_date"}


# ---------- OCR: photos and scans (Windows' built-in engine; skipped where there is none) ----------
FIX = AGENT / "tests" / "ocr_fixtures"
SCANS = ["form d photo.png", "form d sideways.png", "form d scan.pdf"]


def ocr_folder(tmp, names):
    d = tmp / "scans"
    d.mkdir()
    for n in names:
        shutil.copy(FIX / n, d / n)
    pages, unreadable, ocr = read_any(d)
    if unreadable:
        pytest.skip("no working OCR engine here: " + "; ".join(unreadable.values()))
    return d, pages, ocr


def test_photo_sideways_photo_and_scanned_pdf_are_read_by_ocr(tmp_path):
    _, pages, ocr = ocr_folder(tmp_path, SCANS)
    assert ocr == set(SCANS)
    for name in SCANS:
        assert "Date of default: 14 March 2024" in pages[name][0], name  # the sideways photo is turned upright


def test_facts_from_ocr_are_flagged_and_only_trusted_when_the_quote_matches(tmp_path):
    d, pages, _ = ocr_folder(tmp_path, ["form d photo.png"])
    out = tmp_path / "sheet.json"
    subprocess.run([sys.executable, str(AGENT / "run.py"), str(d), "--out", str(out)], check=True, capture_output=True)
    sheet = json.loads(out.read_text(encoding="utf-8"))
    assert sheet["ocr_files"] == ["form d photo.png"]
    facts = {f["field"]: f for f in sheet["facts"]}
    assert facts["default_date"]["value"] == "2024-03-14" and facts["default_date"]["confidence"] == "high"
    assert facts["default_date"]["read_by_ocr"] is True
    for f in sheet["facts"]:  # a misread (for example 0 read as o) can never be high confidence
        if f["confidence"] == "high" and f["quote"]:
            assert " ".join(f["quote"].split()) in " ".join(pages["form d photo.png"][0].split())


# ---------- the case desk: Intake only counts the files ----------
def test_case_desk_intake_names_missing_documents_and_does_not_read_inside(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)  # no live model in tests
    from datetime import date
    sys.path.insert(0, str(REPO / "case desk"))
    import run_case

    (tmp_path / "loan agreement.txt").write_text("Loan account number: SYN-TL-9", encoding="utf-8")
    (tmp_path / "empty recall notice.pdf").write_bytes(b"")  # an empty file does not count as supplied
    sheet, results, overall, path, ibc = run_case.process(tmp_path, date(2026, 12, 19))
    assert results[0]["agent"] == "Intake" and results[0]["result"] == "BLOCKER"
    assert "Sanction letter" in results[0]["reason"] and "Recall notice" in results[0]["reason"] and "Loan agreement" not in results[0]["reason"]
    assert path == "DOCUMENTS MISSING" and overall == "BLOCKER" and ibc is None
    assert [r["result"] for r in results[1:4]] == ["NOT RUN"] * 3
    import reports
    html = reports.staff_html("case x", "a user", {"ibc": ibc, "agents": results}, sheet, [], date(2026, 12, 19))
    assert "Documents received" in html and "MISSING" in html and "documents are missing" in html
