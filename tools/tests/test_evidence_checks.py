import json

import yaml

from conftest import RUN_ID, run_tool


def run_dir(example_copy):
    return example_copy / "runs" / RUN_ID


def test_example_has_no_evidence_warnings():
    from conftest import EXAMPLE
    r = run_tool("validate.py", EXAMPLE / "runs" / RUN_ID)
    assert r.returncode == 0, r.stdout
    assert "0 warning(s)" in r.stdout


def test_empty_evidence_file_warns_not_errors(example_copy):
    f = run_dir(example_copy) / "EVID" / "API-001_AC01_health_exchange.json"
    f.write_text("")
    m = run_dir(example_copy) / "EVID" / "manifest.json"
    man = json.loads(m.read_text())
    import hashlib
    for e in man["files"]:
        if e["path"] == f.name:
            e["sha256"] = hashlib.sha256(b"").hexdigest()
    m.write_text(json.dumps(man))
    r = run_tool("validate.py", run_dir(example_copy))
    assert r.returncode == 0, r.stdout            # a warning, not an error
    assert "empty evidence file" in r.stdout and f.name in r.stdout
    assert run_tool("validate.py", "--strict", run_dir(example_copy)).returncode == 1


def test_trivially_small_image_warns(example_copy):
    f = run_dir(example_copy) / "EVID" / "FUN-001_AC01_booking_created_01.png"
    f.write_bytes(b"\x89PNG\r\n")
    m = run_dir(example_copy) / "EVID" / "manifest.json"
    man = json.loads(m.read_text())
    import hashlib
    for e in man["files"]:
        if e["path"] == f.name:
            e["sha256"] = hashlib.sha256(f.read_bytes()).hexdigest()
    m.write_text(json.dumps(man))
    r = run_tool("validate.py", run_dir(example_copy))
    assert r.returncode == 0, r.stdout
    assert "trivially small evidence file" in r.stdout


def test_missing_evidence_for_required_criterion_warns(example_copy):
    m = run_dir(example_copy) / "EVID" / "manifest.json"
    man = json.loads(m.read_text())
    gone = "FUN-002-AC02"
    for e in man["files"]:
        if gone in (e.get("criterion_ids") or []):
            e["criterion_ids"] = [c for c in e["criterion_ids"] if c != gone]
            e.pop("step", None)
    m.write_text(json.dumps(man))
    r = run_tool("validate.py", run_dir(example_copy))
    assert r.returncode == 0, r.stdout
    assert f"{gone} requires evidence" in r.stdout
    assert r.stdout.count("requires evidence") == 1      # only the criterion that lost its entry


def test_step_match_counts_as_coverage(example_copy):
    """An entry that names no criterion_ids still covers an AC if its step lists that AC."""
    m = run_dir(example_copy) / "EVID" / "manifest.json"
    man = json.loads(m.read_text())
    for e in man["files"]:
        if "FUN-001-AC01" in (e.get("criterion_ids") or []):
            e["criterion_ids"] = []
            assert e["step"] == 1
    m.write_text(json.dumps(man))
    r = run_tool("validate.py", run_dir(example_copy))
    assert "FUN-001-AC01 requires evidence" not in r.stdout


def test_no_case_library_means_no_coverage_warning(tmp_path, example_copy):
    import shutil
    solo = tmp_path / "solo" / "runs"
    solo.mkdir(parents=True)
    shutil.copytree(run_dir(example_copy), solo / RUN_ID)
    r = run_tool("validate.py", solo / RUN_ID)
    assert "requires evidence" not in r.stdout
