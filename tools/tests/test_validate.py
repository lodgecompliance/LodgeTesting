import json

import yaml

from conftest import EXAMPLE, ROOT, RUN_ID, run_tool


def test_example_project_is_valid():
    r = run_tool("validate.py", EXAMPLE)
    assert r.returncode == 0, r.stdout
    assert "0 error(s)" in r.stdout


def test_templates_are_valid():
    r1 = run_tool("validate.py", ROOT / "templates")
    r2 = run_tool("validate.py", "--kind", "adapter", ROOT / "adapters" / "adapter.template.yaml")
    assert r1.returncode == 0, r1.stdout
    assert r2.returncode == 0, r2.stdout


def test_tampered_evidence_detected(example_copy):
    f = example_copy / "runs" / RUN_ID / "EVID" / "API-001_AC01_health_exchange.json"
    f.write_text(f.read_text().replace('"ok"', '"OK!"'))
    r = run_tool("validate.py", example_copy / "runs" / RUN_ID)
    assert r.returncode == 1 and "hash mismatch" in r.stdout


def test_inconsistent_decision_path_detected(example_copy):
    p = example_copy / "runs" / RUN_ID / "TESTER" / "run.json"
    run = json.loads(p.read_text())
    run["steps"][3]["accepted_verdict"] = "pass"   # majority was fail
    p.write_text(json.dumps(run))
    r = run_tool("validate.py", example_copy / "runs" / RUN_ID)
    assert r.returncode == 1 and "adjudicated but majority" in r.stdout


def test_secret_and_forbidden_data_in_evidence_detected(example_copy):
    evid = example_copy / "runs" / RUN_ID / "EVID"
    (evid / "FUN-002_AC02_leak_01.txt").write_text(
        'authorization: Bearer abcdefghijklmnopqrstuvwxyz0123\nCustomer: Harbor View Resort LLC\n')
    r = run_tool("validate.py", example_copy / "runs" / RUN_ID)
    assert r.returncode == 1
    assert "unredacted Authorization header" in r.stdout
    assert "forbidden identifier" in r.stdout
    assert "file not in manifest" in r.stdout


def test_verdict_cites_missing_evidence(example_copy):
    p = example_copy / "runs" / RUN_ID / "VERIFIER" / "verdicts_v1.json"
    v = json.loads(p.read_text())
    v["grades"][0]["evidence"] = ["does_not_exist.png"]
    p.write_text(json.dumps(v))
    r = run_tool("validate.py", example_copy / "runs" / RUN_ID)
    assert r.returncode == 1 and "cites missing evidence" in r.stdout


def test_indeterminate_requires_reason(example_copy):
    p = example_copy / "runs" / RUN_ID / "VERIFIER" / "verdicts_v1.json"
    v = json.loads(p.read_text())
    del v["grades"][2]["reason"]
    p.write_text(json.dumps(v))
    r = run_tool("validate.py", p)
    assert r.returncode == 1 and "reason" in r.stdout


def test_case_rules(tmp_path):
    case = yaml.safe_load((EXAMPLE / "cases" / "FUN-001.yaml").read_text())
    case["guardrail_level"] = "destructive"
    case["requires_authorization"] = False
    case["acceptance_criteria"][1]["id"] = "FUN-009-AC01"
    p = tmp_path / "FUN-001.yaml"
    p.write_text(yaml.safe_dump(case))
    r = run_tool("validate.py", p)
    assert r.returncode == 1
    assert "requires_authorization" in r.stdout or "True was expected" in r.stdout


def test_criterion_must_belong_to_case(tmp_path):
    case = yaml.safe_load((EXAMPLE / "cases" / "FUN-001.yaml").read_text())
    case["acceptance_criteria"][1]["id"] = "FUN-009-AC01"
    p = tmp_path / "FUN-001.yaml"
    p.write_text(yaml.safe_dump(case))
    r = run_tool("validate.py", p)
    assert r.returncode == 1 and "does not belong" in r.stdout


def test_config_guardrails_cannot_be_loosened(tmp_path):
    cfg = yaml.safe_load((EXAMPLE / "oe.config.yaml").read_text())
    cfg["guardrails"]["sandbox_payments_only"] = False
    p = tmp_path / "oe.config.yaml"
    p.write_text(yaml.safe_dump(cfg))
    r = run_tool("validate.py", p)
    assert r.returncode == 1 and "sandbox_payments_only" in r.stdout


def test_verdict_word_in_evidence_name_warns(example_copy):
    evid = example_copy / "runs" / RUN_ID / "EVID"
    (evid / "FUN-001_AC01_PASS_01.txt").write_text("x")
    r = run_tool("validate.py", "--strict", example_copy / "runs" / RUN_ID)
    assert r.returncode == 1 and "verdict-like word" in r.stdout
