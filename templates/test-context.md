# {{PREFIX}}-CTX-NNNN: <scenario title>

| Field | Value |
|---|---|
| Context ID | {{PREFIX}}-CTX-NNNN |
| Author (human owner) | |
| Date | |
| App / environment | |
| Test accounts (roles) | |
| Human touchpoints | OTP steps, send approvals, staff-login exceptions, sandbox purchases |
| Fixtures | What test data is created; which steps consume state |

## Why
What this scenario proves and who benefits.

## Steps
Write what a person would do and what they should see. Each step becomes a run step and maps to one or more acceptance criteria.

| # | Actor (role) | Action | Expected outcome | ACs |
|---|---|---|---|---|
| 1 | customer_test | Signs up and orders X | Order appears in their dashboard | FUN-001-AC01 |
| 2 | staff_test | Reviews the order in the queue | Order shows status "New" | FUN-002-AC01 |
| 3 | staff (exception) | Sends the result to the customer *(needs send approval)* | Toast "Sent"; customer test inbox receives one email | FUN-003-AC01, FUN-003-AC02 |
| … | | | | |

## Constraints
- Test data only. Forbidden identifiers: see config.
- Sends go only to: …
- Payments: sandbox only.

## Cleanup
List what to remove afterwards.
