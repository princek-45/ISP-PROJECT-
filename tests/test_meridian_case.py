"""The Meridian synthetic Case file: five PDFs and a 16-Fact answer key that agree with them."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEY = json.loads((ROOT / "cases" / "meridian" / "answer_key.json").read_text(encoding="utf-8"))


def test_key_has_all_sixteen_fields():
    assert len({f["field"] for f in KEY["facts"]}) == 16


def test_default_date_is_form_d_date_and_differs_from_recall_notice_date():
    value = {f["field"]: f["value"] for f in KEY["facts"]}
    assert value["default_date"] == "2024-03-14"
    assert value["default_date"] != value["recall_notice_date"]
    assert value["default_date"] != value["npa_date"]


def test_generator_writes_five_pdfs_and_every_key_quote_is_on_its_page(tmp_path):
    subprocess.run(
        [sys.executable, str(ROOT / "tools" / "make_meridian.py"), str(tmp_path)],
        check=True,  # the generator exits non-zero if a key quote is not on its stated page
    )
    pdfs = sorted(p.name for p in tmp_path.glob("*.pdf"))
    assert len(pdfs) == 5
    assert pdfs == sorted({f["document"] for f in KEY["facts"] if f["document"]} | {"account_statement.pdf"})
