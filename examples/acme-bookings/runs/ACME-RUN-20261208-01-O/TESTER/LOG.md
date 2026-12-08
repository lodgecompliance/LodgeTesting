# ACME-RUN-20261208-01-O: LOG (append-only)

Times are Europe/Paris (+01:00). No codes, passwords or tokens are recorded here.

### Update 1: 2026-12-08T10:30:00+01:00
1. Run scaffolded by new_run.py. Cases: FUN-001 v2, FUN-002 v1, API-001 v1.
2. PLAN written. Guardrail checklist complete.

### Update 2: 2026-12-08T10:34:00+01:00
3. Signed in as customer_test. The OTP came from the human owner through the hidden-prompt handoff and was entered directly. Not recorded.
4. Created booking AB-000123 "OE-TEST Cabin". **Added to cleanup list (#1).** Evidence: FUN-001_AC01_booking_created_01.png.
5. Checkout opened. Sandbox proof observed: `cs_test_` session and "Test mode" badge. Paid with the processor test card. Evidence: FUN-001_AC02_checkout_sandbox_01.png, FUN-001_AC02_booking_status_01.png.

### Update 3: 2026-12-08T10:40:00+01:00
6. The human owner approved the send to qa+customer@acme-bookings.example for AB-000123.
7. Signed in with the approved staff exception (ops-staff). Sent the confirmation for AB-000123. **The toast disappeared before the screenshot was taken, so no toast evidence exists.** The send can't be repeated for this booking (state consumed).
8. No outbox count captured yet.
9. Public page and API checks deferred until after recovery.

### Update 4: 2026-12-08T10:46:00+01:00
10. Tester verdicts v1 written to the RPT. Step 3 is indeterminate (state_consumed, evidence_missing).
11. Hand-off to the Verifier: run ID, EVID location, VERIFIER location and ACs. No verdicts were included.

### Update 5: 2026-12-08T10:50:00+01:00 (fresh-fixture re-test, steps 3, 4 and 6)
12. The human owner approved a fresh fixture and the send to qa+customer@acme-bookings.example for the new booking.
13. Created and paid booking AB-000124 "OE-TEST Cabin 2" (sandbox proof observed again). **Added to cleanup list (#2).**
14. Sent the confirmation with the staff exception. Toast captured: FUN-002_AC01_retest_send_toast_01.png. **Public link for AB-000124 added to cleanup list (#3).**
15. Re-capture: read-only replica query of email_outbox for AB-000124 → FUN-002_AC02_outbox_count_retest_booking_query.json.
16. capture_spa.py on the public link in a fresh context, with expect "Manage booking"/"AB-000124" and forbid "Upgrade to Plus"/"$49.00". Four files saved. The link token is redacted in the evidence.
17. api_check.py (read-only): health and rooms without a key. Two exchanges saved.
18. The human owner supplied an inbox screenshot. The sign-in code line was blacked out with redact_image.py before saving: FUN-002_AC04_human_inbox_screenshot_01.png. The email's link isn't visible in it.
19. Escalation question to the human: "Can you forward the AB-000124 confirmation to a test inbox we can read, or share the link from it?" Step 6 stays indeterminate until answered.
20. Asked the Verifier to re-grade steps 3, 4, 5 and 6 only.

### Update 6: 2026-12-08T11:40:00+01:00
21. VRF re-grade received. Step 4 split (Tester fail, Verifier pass). The Verifier started a fresh-context adjudicator, and the ADJ decided fail.
22. ACME-BUG-0001 (P3) raised for step 4. ACME-IMP-0001 opened (Verifier missed the DOM grep counts).
23. Registers updated. The run status is verified, with step 6 indeterminate pending the human's answer.

## Cleanup list (keep current)
| # | Artifact | Created (item #) | Status |
|---|---|---|---|
| 1 | Booking AB-000123 "OE-TEST Cabin" (paid, confirmation sent) | 4 | pending |
| 2 | Booking AB-000124 "OE-TEST Cabin 2" (paid, confirmation sent) | 13 | pending |
| 3 | Public link for AB-000124 | 14 | pending |
