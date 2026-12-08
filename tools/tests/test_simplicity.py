"""Smallest-run path: the minimal template, the hints, and no noise on a fresh run."""
import json
import re

import yaml

from conftest import EXAMPLE, ROOT, run_tool

TEMPLATES = ROOT / "templates"


def test_min_template_validates_and_has_required_fields_only():
    assert run_tool("validate.py", TEMPLATES / "test-case.min.yaml").returncode == 0
    schema = json.loads((ROOT / "schemas" / "test-case.schema.json").read_text())
    case = yaml.safe_load((TEMPLATES / "test-case.min.yaml").read_text())
    assert set(case) == set(schema["required"])
    ac_schema = schema["properties"]["acceptance_criteria"]["items"]
    assert set(case["acceptance_criteria"][0]) == set(ac_schema["required"])


def test_full_templates_keep_required_keys_and_validate():
    schema = json.loads((ROOT / "schemas" / "test-case.schema.json").read_text())
    case = yaml.safe_load((TEMPLATES / "test-case.yaml").read_text())
    assert set(schema["required"]) <= set(case) and len(case) <= len(schema["required"])   # optional keys are comments
    cfg_schema = json.loads((ROOT / "schemas" / "config.schema.json").read_text())
    cfg = yaml.safe_load((TEMPLATES / "oe.config.yaml").read_text())
    assert set(cfg_schema["required"]) <= set(cfg)
    assert "canary" not in cfg and "alerts" not in cfg and "verifier_rules" not in cfg
    assert run_tool("validate.py", TEMPLATES).returncode == 0


def test_commented_out_blocks_still_scaffold_a_run_from_the_config(tmp_path):
    runs = tmp_path / "runs"
    r = run_tool("new_run.py", "--root", runs, "--config", TEMPLATES / "oe.config.yaml", "--cases", "FUN-001", "--date", "20270102")
    assert r.returncode == 0, r.stderr
    assert run_tool("validate.py", runs / "OE-RUN-20270102-01-O").returncode == 0


def test_new_run_prints_run_id_first_then_a_next_step_hint(tmp_path):
    r = run_tool("new_run.py", "--root", tmp_path / "runs", "--cases", "FUN-001", "--date", "20270102")
    lines = r.stdout.splitlines()
    assert lines[0] == "OE-RUN-20270102-01-O"           # CI parses the first line
    assert lines[-1].startswith("next: ") and "manifest.py add" in lines[-1]


def test_manifest_add_prints_a_next_step_hint(tmp_path):
    runs = tmp_path / "runs"
    run_tool("new_run.py", "--root", runs, "--cases", "FUN-001", "--date", "20270102")
    f = runs / "OE-RUN-20270102-01-O" / "EVID" / "FUN-001_AC01_response_01.json"
    f.write_text('{"status": "ok", "padding": "' + "x" * 300 + '"}')
    r = run_tool("manifest.py", "add", f)
    assert r.returncode == 0 and r.stdout.splitlines()[-1].startswith("next: ")
    assert "verdicts.json" in r.stdout and "validate.py" in r.stdout


def test_fresh_run_has_no_per_criterion_coverage_warnings(tmp_path):
    root = tmp_path / "proj"
    (root / "cases").mkdir(parents=True)
    (root / "cases" / "FUN-001.yaml").write_text((TEMPLATES / "test-case.min.yaml").read_text())
    r = run_tool("new_run.py", "--root", root / "runs", "--cases-dir", root / "cases", "--cases", "FUN-001", "--date", "20270102")
    run = root / "runs" / r.stdout.splitlines()[0]
    out = run_tool("validate.py", run).stdout
    assert "no manifest entry" not in out and "evidence_required" not in out, out


def test_coverage_warning_returns_once_the_manifest_has_other_entries(tmp_path):
    root = tmp_path / "proj"
    (root / "cases").mkdir(parents=True)
    (root / "cases" / "FUN-001.yaml").write_text((TEMPLATES / "test-case.min.yaml").read_text())
    r = run_tool("new_run.py", "--root", root / "runs", "--cases-dir", root / "cases", "--cases", "FUN-001", "--date", "20270102")
    run = root / "runs" / r.stdout.splitlines()[0]
    f = run / "EVID" / "FUN-001_other_note_01.txt"
    f.write_text("note " * 100)
    run_tool("manifest.py", "add", f, "--case", "FUN-001", "--ac", "FUN-001-AC99")
    out = run_tool("validate.py", run).stdout
    assert "WARN" in out and "FUN-001-AC01 requires evidence" in out


def test_readme_smallest_run_works_end_to_end(tmp_path):
    """Follow the README's 'Smallest possible run' literally: its commands and its verdict JSON."""
    readme = (ROOT / "README.md").read_text()
    section = readme.split("## Smallest possible run")[1].split("\n## ")[0]
    verdict = json.loads(re.search(r"```json\n(.*?)```", section, re.S).group(1))
    root = tmp_path / "my-testing"
    (root / "cases").mkdir(parents=True)
    (root / "cases" / "FUN-001.yaml").write_text((TEMPLATES / "test-case.min.yaml").read_text())
    r = run_tool("new_run.py", "--root", root / "runs", "--cases-dir", root / "cases", "--cases", "FUN-001", "--date", "20270102")
    assert r.returncode == 0, r.stderr
    run_id = r.stdout.splitlines()[0]
    run = root / "runs" / run_id
    evidence = verdict["grades"][0]["evidence"][0]
    (run / "EVID" / evidence).write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 400)
    assert run_tool("manifest.py", "add", run / "EVID" / evidence).returncode == 0
    verdict["run_id"] = run_id
    (run / "VERIFIER" / "verdicts.json").write_text(json.dumps(verdict))
    out = run_tool("validate.py", run)
    assert out.returncode == 0, out.stdout
    assert "0 error(s)" in out.stdout
    assert "tools/manifest.py add" in section and "--config" not in section


def test_config_template_forbidden_data_is_active_and_scan_uses_it(tmp_path):
    cfg = yaml.safe_load((TEMPLATES / "oe.config.yaml").read_text())
    assert cfg["forbidden_data"]["identifiers"] and cfg["forbidden_data"]["patterns"]
    text = (TEMPLATES / "oe.config.yaml").read_text()
    assert "# forbidden_data:" not in text and "# stop_conditions:" in text     # other optional blocks stay commented
    proj = tmp_path / "proj"
    (proj / "runs" / "OE-RUN-20270102-01-O" / "EVID").mkdir(parents=True)
    (proj / "oe.config.yaml").write_text(text)
    evid = proj / "runs" / "OE-RUN-20270102-01-O" / "EVID"
    (evid / "FUN-001_note_01.txt").write_text("Customer: Real Customer Inc\n" + "x" * 300)
    run_tool("manifest.py", "add", evid / "FUN-001_note_01.txt")
    r = run_tool("validate.py", "--scan", evid)
    assert r.returncode == 1 and "forbidden identifier present: 'Real Customer Inc'" in r.stdout
