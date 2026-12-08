"""Example web adapter for the fictional Acme Bookings SPA (illustrative; selectors are made up).

Shows the pattern every web adapter follows:
  scope check → test-account check → credential from env/vault → OTP from the human
  → act → record fixtures → sandbox proof before paying → human approval before sending.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "python"))
from oe_adapter import AppAdapter, GuardrailViolation, terminal_otp_provider, terminal_send_approver  # noqa: E402,F401


class AcmeWebAdapter(AppAdapter):
    def login(self, page, role: str) -> None:
        account = self.spec["auth"]["roles"][role]["account_ref"]
        self.assert_allowed_account(account)
        login_url = self.spec["auth"]["login_url"]
        self.assert_in_scope(login_url)
        page.goto(login_url)
        page.fill("input[name=email]", account)
        page.fill("input[name=password]", self.get_credential(role))   # never logged
        page.click("button[type=submit]")
        if page.locator("input[name=one_time_code]").count():
            # The code goes from the human straight into the field. It never passes through
            # LLM context, the LOG, or any file.
            page.fill("input[name=one_time_code]", self.request_otp(f"Acme sign-in for {role}"))
            page.click("button[type=submit]")
        page.wait_for_load_state("networkidle")

    def create_fixture(self, kind: str, page=None, run_id: str = "", n: int = 1, **params) -> str:
        if kind != "booking":
            raise NotImplementedError(kind)
        name = self.spec["fixtures"]["naming"].format(run_id=run_id, n=n)
        page.goto(self.base_url() + "/bookings/new")
        page.fill("input[name=property]", name)
        page.click("text=Create booking")
        booking_id = page.locator("[data-testid=booking-id]").inner_text()
        self.record_fixture(f"booking {booking_id} ({name})")
        return booking_id

    def pay_sandbox(self, page) -> None:
        self.assert_sandbox_payment({"url": page.url, "text": page.inner_text("body")})
        page.click("text=Pay")   # only reached when sandbox proof was observed

    def send_report(self, page, recipient: str) -> None:
        if not self.approve_send(recipient, "Send booking summary email"):
            raise GuardrailViolation("human did not approve the send; step stays indeterminate")
        page.click("text=Send to customer")

    def cleanup(self, artifact: str) -> str:
        # Implement with staff UI or API; here we only mark it for a human to remove.
        self.mark_cleanup(artifact, "pending", "remove via Staff UI → Bookings → Delete")
        return "pending"


if __name__ == "__main__":
    here = Path(__file__).parent
    app = AcmeWebAdapter.from_files(here / "adapter.yaml", otp_provider=terminal_otp_provider,
                                    send_approver=terminal_send_approver)
    print("in-scope hosts:", sorted(app.in_scope_hosts()))
    print("Evidence: python tools/capture_spa.py <url> --out <EVID> --prefix FUN-001_AC01_page")
