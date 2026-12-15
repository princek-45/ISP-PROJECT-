"""The offline viewer: one HTML file, no key and no network, built from the real PDFs and recorded replies."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_viewer_is_one_offline_file_with_all_cases_and_the_demo_label(tmp_path):
    out = tmp_path / "viewer.html"
    subprocess.run([sys.executable, str(ROOT / "tools" / "make_viewer.py"), str(out)], check=True)
    html = out.read_text(encoding="utf-8")
    assert "recorded model reply, not a live model run" in html
    assert "synthetic test set, not real bank files" in html
    for name in ("meridian", "missing_nesl_record_date", "conflicting_claim_amount", "meridian_model_slip"):
        assert name in html
    assert "Date of default: 14 March 2024" in html          # real text read from the PDF
    assert not re.search(r"(src|href)=[\"']https?://", html)  # nothing loaded from the network
