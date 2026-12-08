import subprocess
import sys

import pytest

from conftest import ROOT, has_playwright


@pytest.mark.skipif(not has_playwright(), reason="playwright/chromium not installed")
def test_demo_rebuild_validates():
    r = subprocess.run([sys.executable, str(ROOT / "examples/acme-bookings/demo/build_demo_evidence.py"), "--check"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "0 error(s)" in r.stdout
