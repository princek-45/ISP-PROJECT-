"""The PreFile demo page: one offline file that says what is real and what is demo logic."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_demo_is_one_offline_file_and_labels_what_is_not_built(tmp_path):
    out = tmp_path / "demo.html"
    subprocess.run([sys.executable, str(ROOT / "tools" / "make_demo.py"), str(out)], check=True)
    html = out.read_text(encoding="utf-8")
    assert "synthetic test set, not real bank files" in html
    assert "recorded model reply, not a live model run" in html
    assert "are not built yet" in html                          # the four unbuilt agents are named as demo logic
    assert "READY FOR OFFICER REVIEW" in html and "ready to file" not in html.lower()
    for name in ("meridian", "missing_default_date", "conflicting_claim_amount", "meridian_model_slip"):
        assert name in html
    assert "Date of default: 14 March 2024" in html              # real text read from the PDF
    assert not re.search(r"(src|href)=[\"']https?://", html)    # nothing loaded from the network
