# {{RUN_ID}}: PLAN (Tester)

| Field | Value |
|---|---|
| Run ID | {{RUN_ID}} |
| Parent run | {{PARENT_RUN_ID}} |
| Type | {{RUN_TYPE}} |
| Context | {{CONTEXT_ID}} |
| Environment | {{ENVIRONMENT}} |
| Tester / Verifier | {{TESTER}} / {{VERIFIER}} |
| Created | {{NOW}} |

## Cases and criteria
{{CASES_TABLE}}

## Step → AC map
| Step | Title | ACs | Consumes state? |
|---|---|---|---|
| 1 | | | |

## Accounts (by role; never passwords)
| Role | Account ref | Exception? (who approved, for which steps) |
|---|---|---|
| | | |

## Guardrail checklist
- [ ] Every case's guardrail level is allowed here (destructive cases need written authorization)
- [ ] Only accounts that match `test_accounts.allowed_patterns`, plus approved exceptions
- [ ] No forbidden identifiers in scope
- [ ] OTP steps listed, with codes coming via the handoff hook only
- [ ] Sends listed, with the human approval naming the recipient obtained or requested
- [ ] Payments are sandbox, and the proof to check is listed
- [ ] In-scope hosts, rate limits and time window confirmed
- [ ] Stop conditions confirmed
- [ ] Canaries added (IDs only, never the key)

## Human touchpoints
| Step | Type (otp / send / staff login / purchase / escalation) | Status |
|---|---|---|

## Evidence to collect
| AC | Source of truth | Artifacts (capture_spa / API JSON / DB query / human screenshot) |
|---|---|---|

## Fixtures and cleanup plan
| Fixture | Created at step | Cleanup method |
|---|---|---|

## Recovery
Re-capture or fresh-fixture re-test rules for steps that consume state.
