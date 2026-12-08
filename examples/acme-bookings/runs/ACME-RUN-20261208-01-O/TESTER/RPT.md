# ACME-RUN-20261208-01-O: Run report (Tester)

> Tester grades are **unverified (Tester self-graded)** until the Verifier's VRF is written. VRF is now written; accepted results below.
> Sections below the results table are append-only and dated.

| Field | Value |
|---|---|
| Run ID | ACME-RUN-20261208-01-O |
| Context | ACME-CTX-0001 |
| Cases | FUN-001 v2, FUN-002 v1, API-001 v1 |
| Status | verified (step 6 indeterminate, waiting on the human) |
| Evidence | `EVID/` (12 files, manifest.json) |

## Current accepted results
| Step | Title | Tester | Verifier | Adjudicator | Accepted | Decision path | Notes |
|---|---|---|---|---|---|---|---|
| 1 | Customer books | pass | pass | – | **pass** | agree | |
| 2 | Sandbox payment | pass | pass | – | **pass** | agree | Sandbox proof visible |
| 3 | Staff sends confirmation | pass | pass | – | **pass** | agree | After fresh-fixture re-test and re-capture |
| 4 | Public page before upgrade | fail | pass | fail | **fail** | adjudicated | ACME-BUG-0001, ACME-IMP-0001 |
| 5 | API without key | pass | pass | – | **pass** | agree | |
| 6 | Emailed link opens page | indeterminate | indeterminate | – | **indeterminate** | agree | needs_human_input (escalation open) |

## Tester verdicts v1 (2026-12-08, steps 1–3)
| AC | Verdict | Indeterminate reason | Evidence | Notes |
|---|---|---|---|---|
| FUN-001-AC01 | pass | | FUN-001_AC01_booking_created_01.png | "Booking created", AB-000123 |
| FUN-001-AC02 | pass | | FUN-001_AC02_checkout_sandbox_01.png, FUN-001_AC02_booking_status_01.png | `cs_test_` and "Test mode" badge. Status Paid |
| FUN-002-AC01 | indeterminate | state_consumed | – | Toast missed. The send can't be repeated on AB-000123 |
| FUN-002-AC02 | indeterminate | evidence_missing | – | No outbox count |

## Re-test on fresh fixture 2026-12-08 (steps 3, 4, 6) and re-capture (step 3 AC02)
The fresh paid test booking AB-000124 was created with the human's approval and added to the cleanup list.

| AC | Verdict | Indeterminate reason | Evidence | Notes |
|---|---|---|---|---|
| FUN-002-AC01 | pass | | FUN-002_AC01_retest_send_toast_01.png | "Confirmation sent" |
| FUN-002-AC02 | pass | | FUN-002_AC02_outbox_count_retest_booking_query.json | emails_sent = 1, qa+ recipient |
| FUN-002-AC03 | **fail** | | FUN-002_AC03_public_page_grep.json, _dom.html, _fullpage.png | "Manage booking" ×1, but **"Upgrade to Plus" ×1** in markup and visible text (footer link). "$49.00" ×0 |
| FUN-002-AC04 | indeterminate | needs_human_input | FUN-002_AC04_human_inbox_screenshot_01.png | The inbox list proves an email arrived, but the link isn't visible |
| API-001-AC01 | pass | | API-001_AC01_health_exchange.json | 200 `{"status":"ok"}` |
| API-001-AC02 | pass | | API-001_AC02_rooms_without_key_exchange.json | 401, no room data |

Note on DOM counts: the `dom` bucket counts each string twice, because the SPA's inline script contains the same text. Use `dom_without_scripts` or `text` for rendered occurrences.

### Bugs raised
| Bug ID | Severity | Title | AC |
|---|---|---|---|
| ACME-BUG-0001 | P3 | Public booking page shows "Upgrade to Plus" before any upgrade is bought | FUN-002-AC03 |

### Limitations / residual uncertainty
- The step 1–2 screenshots are UI screenshots, not DOM captures. That's acceptable for those ACs.
- Step 6 can't be graded without the email's link.

### Cleanup status
3 items pending (see the LOG): bookings AB-000123 and AB-000124, and the AB-000124 public link. Removal is waiting for the human to approve deleting them through the staff UI.

## Escalations
| Date | Question to human | Step | Status |
|---|---|---|---|
| 2026-12-08 | Forward the AB-000124 confirmation to a readable test inbox, or share its link? | 6 | open |
