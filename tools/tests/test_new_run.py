import json

from conftest import EXAMPLE, run_tool


def test_scaffold_sequence_and_valid(tmp_path):
    runs = tmp_path / "runs"
    reg = tmp_path / "runs.csv"
    args = ["--root", runs, "--config", EXAMPLE / "oe.config.yaml", "--cases", "FUN-001,API-001",
            "--context", "ACME-CTX-0001", "--date", "20270102", "--register", reg]
    r1 = run_tool("new_run.py", *args)
    r2 = run_tool("new_run.py", *args, "--type", "S")
    assert r1.returncode == 0, r1.stderr
    assert r1.stdout.splitlines()[0] == "ACME-RUN-20270102-01-O"
    assert r2.stdout.splitlines()[0] == "ACME-RUN-20270102-02-S"
    run_dir = runs / "ACME-RUN-20270102-01-O"
    for f in ("EVID/manifest.json", "TESTER/PLAN.md", "TESTER/LOG.md", "TESTER/RPT.md", "TESTER/run.json",
              "VERIFIER/VRF.md", "VERIFIER/ADJ.md"):
        assert (run_dir / f).exists(), f
    run = json.loads((run_dir / "TESTER" / "run.json").read_text())
    assert run["cases"] == [{"id": "FUN-001", "version": 2}, {"id": "API-001", "version": 1}]
    assert "{{" not in (run_dir / "TESTER" / "PLAN.md").read_text()
    assert "FUN-001-AC02" in (run_dir / "TESTER" / "PLAN.md").read_text()
    v = run_tool("validate.py", run_dir)
    assert v.returncode == 0, v.stdout
    assert len(reg.read_text().strip().splitlines()) == 3


def test_rejects_bad_case_id(tmp_path):
    r = run_tool("new_run.py", "--root", tmp_path, "--cases", "FOO-1")
    assert r.returncode != 0
