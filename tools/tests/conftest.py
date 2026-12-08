import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(ROOT / "adapters" / "python"))
EXAMPLE = ROOT / "examples" / "acme-bookings"
RUN_ID = "ACME-RUN-20261208-01-O"


def run_tool(script, *args, cwd=ROOT):
    return subprocess.run([sys.executable, str(TOOLS / script), *map(str, args)], capture_output=True, text=True, cwd=cwd)


@pytest.fixture
def example_copy(tmp_path):
    dst = tmp_path / "acme"
    shutil.copytree(EXAMPLE, dst)
    return dst


def has_playwright():
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True)
            b.close()
        return True
    except Exception:
        return False
