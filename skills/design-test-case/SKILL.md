---
name: design-test-case
description: >-
  Use when turning human-provided product or app context (a feature description,
  a multi-step test context, an API contract) into repeatable, versioned test
  cases with mechanical acceptance criteria (design/accessibility, functional,
  API, security/VAPT) for the test library.
---
# Design Test Case (Capability mode, Tester)
**Version: 1.1.0**

Turn context into reusable test cases with clear outcomes and acceptance criteria that a script could check. Load `outcome-engineering-testing` first.

## 1. Load config and context
1. Read `oe.config.yaml` and the app adapter: environments, test-account roles, library and register locations, guardrails, naming prefix, maturity threshold.
2. Read the context. That's either a test context document (`templates/test-context.md`, ID `<PREFIX>-CTX-NNNN`) or material the human pasted. Note why the testing matters, who benefits, and the constraints.
3. If anything material is missing (role behavior, API contract, which test data exists), list it as an **open question**. Don't invent it.

## 2. Discover before designing
4. Search the library for existing cases on the same flow, endpoint or control. Reuse or extend them rather than duplicating.
5. Map to standards where they apply: WCAG 2.2 for DES, OWASP WSTG / ASVS / API Security Top 10 for SEC and API, and NIST SP 800-115 phases for VAPT.

## 3. Write each case (`templates/test-case.yaml`, schema `schemas/test-case.schema.json`)
6. **ID:** `<TRACK>-NNN`, where TRACK is one of `DES`, `FUN`, `API`, `SEC`, `VAPT`. Use the next free number and never reuse a retired ID.
7. Fill in:
   - title, track, area, version (`1`), `maturity: draft`, `consecutive_agreeing_runs: 0`
   - source context reference and context step numbers
   - why it matters
   - **intended outcome:** one sentence describing what the case proves
   - preconditions and test data (fixtures, and whether one is created fresh)
   - **test account role** (a role name from the config, never a raw credential)
   - steps (repeatable, with no exploit payloads)
   - **guardrail level:** `read-only`, `state-changing` or `destructive`
   - human touchpoints: OTP, send approval, staff login exception
   - automation method, verification method, cleanup, standards
8. Destructive cases are never pre-approved for production. Mark them `requires_authorization: true`.

## 4. Write acceptance criteria
9. **ID:** `<CASE>-ACNN` (for example `FUN-003-AC02`).
10. Write each one as a **mechanical assertion**: an exact status code, a response field or schema, an element present or absent, a string count in the rendered DOM (`expect` / `forbid`), access denied for the wrong role, or an automated accessibility rule.
11. Each AC records:
   - text
   - `check_type` (`mechanical` / `judgment`)
   - **source of truth** (`ui`, `api`, `db`, `log`, `email`, `scanner`)
   - **evidence required**: prefer a system-generated record (API response, DB query, log line); ask for a screenshot only when the visual itself is the source of truth
   - **indeterminate when**
   - optional `expect` and `forbid` string lists
12. If a criterion needs opinion (visual polish, tone), mark it `judgment` and split out the mechanical part where you can. Judgment ACs get watched for disagreements.
13. Write ACs so that **close-enough wording** applies only to wording. Spell out the meaning that must be present.
14. A case is ready to run only when it has an intended outcome, at least one AC with source of truth and evidence, a role, a guardrail level, and cleanup.

## 5. Map context steps (multi-step contexts)
15. For each context step, list the ACs that decide it. Every step needs at least one AC. Steps that depend on earlier state, such as "after the report is sent", note which fixture state they consume, so a fresh-fixture re-test can be planned.

## 6. Canaries (optional)
16. Canaries are known-pass cases or planted-flaw cases. Use only test accounts and synthetic data.
17. Set `is_canary: true` in the library. That is the only flag. Record the known answer **only** in the Tester-only canary key named in the config. Never put it in the library, a run folder, or the hand-off.

## 7. Store and report
18. Save cases to the library and run `python tools/validate.py <case files>`.
19. Report: case and AC IDs created or updated, judgment ACs flagged, canaries added (IDs only), and open questions.
