import pytest
import yaml

from conftest import EXAMPLE, ROOT
from oe_adapter import AppAdapter, GuardrailViolation

WEB = ROOT / "adapters" / "examples" / "web-playwright" / "adapter.yaml"


def make(tmp_path, **kw):
    return AppAdapter.from_files(WEB, config_path=EXAMPLE / "oe.config.yaml", cleanup_path=tmp_path / "cleanup.json", **kw)


def test_scope_and_accounts(tmp_path):
    app = make(tmp_path)
    app.assert_in_scope("https://app.acme-bookings.example/login")
    with pytest.raises(GuardrailViolation):
        app.assert_in_scope("https://evil.example/")
    app.assert_allowed_account("qa+customer@acme-bookings.example")
    app.assert_allowed_account("ops-staff (named non-test staff login)")  # approved exception
    with pytest.raises(GuardrailViolation):
        app.assert_allowed_account("real.person@acme-bookings.example")


def test_otp_sandbox_send_forbidden(tmp_path):
    app = make(tmp_path)
    with pytest.raises(GuardrailViolation):
        app.request_otp("sign-in")                       # default: no human available -> refuse
    app2 = make(tmp_path, otp_provider=lambda p: "123", send_approver=lambda r, s: True)
    assert app2.request_otp("sign-in") == "123"
    app.assert_sandbox_payment({"url": "https://pay.example/c/cs_test_abc", "text": ""})
    with pytest.raises(GuardrailViolation):
        app.assert_sandbox_payment({"url": "https://pay.example/c/cs_live_abc", "text": "Pay now"})
    assert app.approve_send("qa+customer@acme-bookings.example", "x") is False   # default approver says no
    assert app2.approve_send("qa+customer@acme-bookings.example", "x") is True
    with pytest.raises(GuardrailViolation):
        app2.approve_send("someone@realcustomer.example", "x")
    with pytest.raises(GuardrailViolation):
        app.assert_no_forbidden("Booking for Harbor View Resort LLC")


def test_cleanup_list(tmp_path):
    app = make(tmp_path)
    app.record_fixture("booking AB-1")
    app.record_fixture("booking AB-2")
    app.mark_cleanup("booking AB-1", "removed")
    assert [i["artifact"] for i in app.pending_cleanup()] == ["booking AB-2"]


def test_adapter_refuses_unsafe_spec(tmp_path):
    spec = yaml.safe_load(WEB.read_text())
    spec["otp_handoff"]["store"] = True
    p = tmp_path / "adapter.yaml"
    p.write_text(yaml.safe_dump(spec))
    with pytest.raises(GuardrailViolation):
        AppAdapter.from_files(p)
