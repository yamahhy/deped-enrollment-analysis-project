"""The report must stay within the guide's 4-6 page limit. Needs run_all.py to have run first."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(not (ROOT / "reports" / "tables" / "summary.json").exists(),
                    reason="run python run_all.py first")
def test_report_builds_and_has_4_to_6_pages():
    from pypdf import PdfReader
    result = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_report.py")], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr[-500:]
    pages = len(PdfReader(ROOT / "reports" / "report.pdf").pages)
    assert 4 <= pages <= 6
