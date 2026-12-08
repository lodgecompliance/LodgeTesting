# ACME-RUN-20261208-01-O: PLAN (Tester)

| Field | Value |
|---|---|
| Run ID | ACME-RUN-20261208-01-O |
| Parent run | none |
| Type | one-off |
| Context | ACME-CTX-0001 |
| Environment | production |
| Tester / Verifier | tester-agent / verifier-agent |
| Created | 2026-12-08T10:30:00+01:00 |

## Cases and criteria
| Case | Version | Title | ACs |
|---|---|---|---|
| FUN-001 | 2 | Customer can create a booking and pay in sandbox | FUN-001-AC01, FUN-001-AC02 |
| FUN-002 | 1 | Confirmation is sent once and the public page does not upsell before purchase | FUN-002-AC01 … AC04 |
| API-001 | 1 | Public API requires an API key for data endpoints | API-001-AC01, API-001-AC02 |

## Step → AC map
| Step | Title | ACs | Consumes state? |
|---|---|---|---|
| 1 | Customer books | FUN-001-AC01 | creates booking AB-000123 |
| 2 | Sandbox payment | FUN-001-AC02 | yes (paid) |
| 3 | Staff sends confirmation | FUN-002-AC01, FUN-002-AC02 | **yes, a send can happen only once per booking** |
| 4 | Public page before upgrade | FUN-002-AC03 | no |
| 5 | API without key | API-001-AC01, API-001-AC02 | no |
| 6 | Emailed link opens page | FUN-002-AC04 | no |

## Accounts (by role)
| Role | Account ref | Exception? |
|---|---|---|
| customer_test | qa+customer@acme-bookings.example | – |
| staff exception | ops-staff (named non-test staff login) | Approved by acme-qa-owner on 2026-12-07 for step 3 on OE-TEST bookings only (test accounts can't send) |
| anonymous | fresh browser context | – |

## Guardrail checklist
- [x] Guardrail levels: FUN-001 and FUN-002 are state-changing (pre-approved, test data only). API-001 is read-only.
- [x] Only qa+ accounts, plus the one approved exception
- [x] No forbidden identifiers in scope (bookings are "OE-TEST …" only)
- [x] OTP at step 1 comes via the handoff (hidden prompt to the human). Never logged.
- [x] Send at step 3 needs human approval naming qa+customer@acme-bookings.example
- [x] Payment needs sandbox proof: the `cs_test_` session or the "Test mode" badge
- [x] In-scope hosts only, at most 30 requests per minute
- [x] Stop conditions confirmed
- [x] No canaries in this run

## Evidence to collect
| AC | Source | Artifacts |
|---|---|---|
| FUN-001-AC01/02 | ui | screenshots |
| FUN-002-AC01 | ui | toast screenshot |
| FUN-002-AC02 | db | db_readonly_check.py JSON |
| FUN-002-AC03 | ui | capture_spa.py (fresh context): full page, DOM, network, grep |
| FUN-002-AC04 | email | human-provided inbox screenshot (codes redacted) and a capture from the link |
| API-001-AC01/02 | api | api_check.py exchanges |

## Fixtures and cleanup plan
| Fixture | Step | Cleanup |
|---|---|---|
| Booking AB-000123 "OE-TEST Cabin" | 1 | Staff UI delete |
| Public link for any booking | 3/4 | Revoke |

## Recovery
If step 3 evidence is missed, the send can't be repeated on the same booking. Create a fresh paid test booking and re-run steps 3, 4 and 6 only (needs the human's send approval again).
