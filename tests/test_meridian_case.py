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


def test_generator_writes_ten_cases_of_five_pdfs(tmp_path):
    subprocess.run([sys.executable, str(ROOT / "tools" / "make_cases.py"), str(tmp_path)], check=True)
    cases = [p for p in tmp_path.iterdir() if p.is_dir()]
    assert len(cases) == 10 and all(len(list(c.glob("*.pdf"))) == 5 for c in cases)
