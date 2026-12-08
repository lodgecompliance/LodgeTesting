import sys

from conftest import EXAMPLE, ROOT, RUN_ID

sys.path.insert(0, str(ROOT / "integrations" / "plain-python"))
from oe_loop import compare_steps, decide, system_prompt, verifier_packet  # noqa: E402


def test_decide():
    assert decide("pass", "pass") == ("pass", "agree")
    assert decide("fail", "pass") == (None, "needs_adjudication")
    assert decide("fail", "pass", "fail") == ("fail", "adjudicated")
    assert decide("pass", "fail", "indeterminate") == ("indeterminate", "indeterminate")


def test_packet_has_no_tester_material():
    run = EXAMPLE / "runs" / RUN_ID
    pkt = verifier_packet(run, EXAMPLE / "cases")
    assert "FUN-002-AC03" in pkt and "Upgrade to Plus" in pkt
    for leak in ("Tester verdicts", "tester_verdict", "ACME-BUG-0001", "P3"):
        assert leak not in pkt, leak


def test_compare_matches_recorded_run():
    res = {r["step"]: r for r in compare_steps(EXAMPLE / "runs" / RUN_ID)}
    assert res[4]["accepted"] == "fail" and res[4]["decision_path"] == "adjudicated"
    assert res[3]["accepted"] == "pass" and res[6]["accepted"] == "indeterminate"


def test_system_prompt_loads_skills():
    sp = system_prompt("adjudicator", "project: x")
    assert "Outcome Engineering" in sp and "fresh-context ADJUDICATOR" in sp
