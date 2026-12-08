# ACME-CTX-0001: Book, pay, confirm, view publicly, API guard

| Field | Value |
|---|---|
| Context ID | ACME-CTX-0001 |
| Author (human owner) | acme-qa-owner |
| Date | 2026-12-07 |
| App / environment | Acme Bookings / production |
| Test accounts | customer_test, staff_test, plus one approved staff-login exception for step 3 |
| Human touchpoints | OTP at customer sign-in (step 1), send approval (step 3), sandbox purchase (step 2) |
| Fixtures | Test booking "OE-TEST Cabin". Step 3 **consumes** it, because a confirmation can be sent once |

## Why
Customers must be able to book and pay, get exactly one confirmation, and see a public booking page that doesn't upsell them before they've paid for the base booking.

## Steps
| # | Actor | Action | Expected outcome | ACs |
|---|---|---|---|---|
| 1 | customer_test | Signs in (OTP from the human) and books "OE-TEST Cabin" | Booking page shows "Booking created" and a reference AB-NNNNNN | FUN-001-AC01 |
| 2 | customer_test | Pays with the sandbox test card | Checkout shows sandbox proof. The booking shows "Paid" | FUN-001-AC02 |
| 3 | staff (exception) | Sends the confirmation *(human approves the recipient)* | Toast "Confirmation sent". Exactly one email queued to the qa+ inbox | FUN-002-AC01, FUN-002-AC02 |
| 4 | anonymous | Opens the public booking link in a fresh browser | Shows "Manage booking". **No** "Upgrade to Plus" or "$49.00" before an upgrade is bought | FUN-002-AC03 |
| 5 | anonymous | Calls the API without a key | `/v1/health` 200, `/v1/rooms` 401 | API-001-AC01, API-001-AC02 |
| 6 | customer_test | Opens the emailed link from the inbox | Link opens the same public page | FUN-002-AC04 |

## Constraints
Test data only (property names start with `OE-TEST`). Sends go only to qa+customer@acme-bookings.example. Sandbox payments only.

## Cleanup
Delete the test bookings AB-000123 and AB-000124, and revoke their public links.
