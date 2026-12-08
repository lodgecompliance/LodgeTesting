from conftest import EXAMPLE, run_tool


def test_alert_only_for_critical():
    r = run_tool("alert.py", "--config", EXAMPLE / "oe.config.yaml", "--severity", "P3", "--title", "x", "--run", "R", "--dry-run")
    assert r.returncode == 0 and "not alerting" in r.stdout


def test_alert_dry_run_full_and_minimal():
    r = run_tool("alert.py", "--config", EXAMPLE / "oe.config.yaml", "--severity", "P1", "--bug", "ACME-BUG-0009",
                 "--title", "Cross-tenant data shown", "--run", "ACME-RUN-20270102-01-O", "--link", "registers/bugs.csv#9", "--dry-run")
    assert r.returncode == 0
    assert "Cross-tenant data shown" in r.stdout          # full channel
    assert "[OE ALERT] P1 | ACME-BUG-0009 | registers/bugs.csv#9" in r.stdout   # minimal channel
