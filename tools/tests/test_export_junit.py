import json
import xml.etree.ElementTree as ET

from conftest import RUN_ID, run_tool


def cases(xml_text):
    suite = ET.fromstring(xml_text).find("testsuite")
    return suite, {tc.get("name"): tc for tc in suite.findall("testcase")}


def test_one_testcase_per_criterion_with_final_results(example_copy):
    r = run_tool("export_junit.py", example_copy / "runs" / RUN_ID)
    assert r.returncode == 0, r.stderr
    suite, tcs = cases(r.stdout)
    assert len(tcs) == 8 and suite.get("tests") == "8" and suite.get("name") == RUN_ID
    assert tcs["FUN-002-AC03"].find("failure") is not None          # adjudicator's fail, not the Verifier's pass
    assert tcs["FUN-001-AC01"].find("failure") is None and tcs["FUN-001-AC01"].find("error") is None
    assert tcs["FUN-001-AC01"].get("classname") == "FUN-001"
    assert suite.get("failures") == "1" and suite.get("errors") == "1" and suite.get("skipped") == "0"


def test_indeterminate_is_error_by_default_and_skipped_on_request(example_copy):
    run = example_copy / "runs" / RUN_ID
    _, tcs = cases(run_tool("export_junit.py", run).stdout)
    err = tcs["FUN-002-AC04"].find("error")
    assert err is not None and err.get("type") == "indeterminate" and "needs_human_input" in err.get("message")
    suite, tcs = cases(run_tool("export_junit.py", run, "--indeterminate-as", "skipped").stdout)
    assert tcs["FUN-002-AC04"].find("skipped") is not None and tcs["FUN-002-AC04"].find("error") is None
    assert suite.get("errors") == "0" and suite.get("skipped") == "1"


def test_evidence_listed_as_attachment_lines(example_copy):
    _, tcs = cases(run_tool("export_junit.py", example_copy / "runs" / RUN_ID).stdout)
    out = tcs["FUN-001-AC02"].find("system-out").text.splitlines()
    assert "[[ATTACHMENT|EVID/FUN-001_AC02_checkout_sandbox_01.png]]" in out
    assert "[[ATTACHMENT|EVID/FUN-001_AC02_booking_status_01.png]]" in out


def test_same_final_result_as_current_verdicts_table(example_copy):
    run = example_copy / "runs" / RUN_ID
    _, tcs = cases(run_tool("export_junit.py", run).stdout)
    table = run_tool("current_verdicts.py", run).stdout
    for name, tc in tcs.items():
        verdict = "fail" if tc.find("failure") is not None else "indeterminate" if tc.find("error") is not None else "pass"
        assert f"| {name} | {verdict} |" in table


def test_output_file_and_missing_verifier_dir(example_copy, tmp_path):
    out = tmp_path / "junit.xml"
    assert run_tool("export_junit.py", example_copy / "runs" / RUN_ID, "-o", out).returncode == 0
    assert ET.parse(out).getroot().tag == "testsuites"
    assert run_tool("export_junit.py", tmp_path).returncode == 2
