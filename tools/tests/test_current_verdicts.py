import json

from conftest import RUN_ID, run_tool


def vrf(example_copy):
    return example_copy / "runs" / RUN_ID / "VERIFIER" / "VRF.md"


def test_example_block_is_current():
    from conftest import EXAMPLE
    r = run_tool("current_verdicts.py", EXAMPLE / "runs" / RUN_ID, "--check")
    assert r.returncode == 0, r.stdout


def test_latest_grade_wins_and_only_verifier_grades_count(example_copy):
    r = run_tool("current_verdicts.py", example_copy / "runs" / RUN_ID)
    assert r.returncode == 0
    rows = {l.split("|")[1].strip(): l for l in r.stdout.splitlines() if l.startswith("| ") and "---" not in l}
    assert "| pass |" in rows["FUN-002-AC01"]          # indeterminate in v1, pass in the re-grade
    assert "| indeterminate |" in rows["FUN-002-AC04"]
    assert "| pass |" in rows["FUN-002-AC03"]           # the Verifier's own grade, not the adjudicator's
    assert "as of 2026-12-08T11:20:00+01:00" in r.stdout


def test_write_replaces_only_the_block(example_copy):
    p = vrf(example_copy)
    before = p.read_text()
    start = before.index("<!-- CURRENT-VERDICTS:START -->")
    end = before.index("<!-- CURRENT-VERDICTS:END -->") + len("<!-- CURRENT-VERDICTS:END -->")
    # make the block stale
    p.write_text(before[:start] + "<!-- CURRENT-VERDICTS:START -->\nstale\n<!-- CURRENT-VERDICTS:END -->" + before[end:])
    assert run_tool("current_verdicts.py", example_copy / "runs" / RUN_ID, "--check").returncode == 1
    assert run_tool("current_verdicts.py", example_copy / "runs" / RUN_ID, "--write").returncode == 0
    after = p.read_text()
    assert after == before                              # block restored; history byte-identical
    assert after[:start] == before[:start] and after[end:] == before[end:]


def test_write_inserts_block_above_history_when_markers_missing(example_copy):
    p = vrf(example_copy)
    text = p.read_text()
    s, e = text.index("<!-- CURRENT-VERDICTS:START -->"), text.index("<!-- CURRENT-VERDICTS:END -->") + len("<!-- CURRENT-VERDICTS:END -->")
    history = text[:s].rstrip("\n") + "\n\n" + text[e:].lstrip("\n")
    p.write_text(history)
    assert run_tool("current_verdicts.py", example_copy / "runs" / RUN_ID, "--check").returncode == 1
    run_tool("current_verdicts.py", example_copy / "runs" / RUN_ID, "--write")
    new = p.read_text()
    assert new.index("CURRENT VERDICTS") < new.index("## Blind grading v1")
    assert new.replace(new[new.index("<!-- CURRENT-VERDICTS:START -->"):new.index("<!-- CURRENT-VERDICTS:END -->") + len("<!-- CURRENT-VERDICTS:END -->")] + "\n\n", "") == history


def test_new_verdict_file_makes_block_stale_and_validate_warns(example_copy):
    run = example_copy / "runs" / RUN_ID
    v = json.loads((run / "VERIFIER" / "verdicts_regrade_2026-12-08.json").read_text())
    v["pass_label"] = "Re-grade 2026-12-09 (step 6)"
    v["graded_at"] = "2026-12-09T09:00:00+01:00"
    v["grades"] = [{"criterion_id": "FUN-002-AC04", "step": 6, "verdict": "pass", "evidence": ["FUN-002_AC04_human_inbox_screenshot_01.png"]}]
    (run / "VERIFIER" / "verdicts_regrade_2026-12-09.json").write_text(json.dumps(v))
    r = run_tool("validate.py", run)
    assert r.returncode == 0, r.stdout                   # warning only
    assert "CURRENT VERDICTS table is out of date" in r.stdout
    run_tool("current_verdicts.py", run, "--write")
    assert "out of date" not in run_tool("validate.py", run).stdout
    assert "| FUN-002-AC04 | pass |" in vrf(example_copy).read_text()


def test_fresh_scaffold_has_no_stale_warning(tmp_path):
    from conftest import EXAMPLE
    runs = tmp_path / "runs"
    r = run_tool("new_run.py", "--root", runs, "--config", EXAMPLE / "oe.config.yaml", "--cases", "FUN-001", "--date", "20270102")
    assert r.returncode == 0, r.stderr
    d = runs / "ACME-RUN-20270102-01-O"
    assert "CURRENT-VERDICTS:START" in (d / "VERIFIER" / "VRF.md").read_text()
    assert run_tool("current_verdicts.py", d, "--check").returncode == 0
    assert "out of date" not in run_tool("validate.py", d).stdout
