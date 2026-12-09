# Glossary

The last column maps our terms to the nearest term in ISO/IEC/IEEE 29119-3 (test documentation), ISTQB, and IEEE 1012 (verification). The mappings are **approximate**: those standards don't define our terms, and the match is rarely one to one. Check the standard itself before relying on a mapping.

| Term | Meaning | Standard term (approximate) |
|---|---|---|
| **AC (acceptance criterion)** | A mechanical, checkable assertion that a case must meet, with a source of truth, required evidence, and an "indeterminate when" condition. ID `<CASE>-ACNN`. | Expected result / test condition (29119-3 test case specification); acceptance criterion (ISTQB) |
| **ADJ** | Adjudication document, written by a fresh-context Adjudicator for split verdicts. | No direct equivalent (closest: a recorded decision on a disputed result) |
| **Adapter (app adapter)** | Config + hooks that plug an application into the framework: URLs, auth, OTP handoff, sandbox payments, fixtures, forbidden data. | Test environment and test harness setup (ISTQB) |
| **Annotated copy** | A marked-up copy of an evidence image (boxes, arrows, labels) made by one role with `tools/annotate_image.py` to help people read a result. Lives in that role's folder (`TESTER/annotated/`, `VERIFIER/annotated/`, `VERIFIER/annotated_adjudicator/`), never in `EVID/`, and records its original's SHA-256. Grades always cite the original. | No direct equivalent (closest: annotated test evidence) |
| **Canary** | A known-answer case (known pass or planted flaw) used to measure Verifier accuracy. The answer lives only in the Tester's canary key. | Known-answer check; fault seeding (ISTQB); the key is the test oracle |
| **Cleanup list** | Every artifact the run created in a non-ephemeral environment, tracked until it's removed. | Postconditions / test environment clean-up (29119-3) |
| **Context** | A human-written, multi-step scenario (`<PREFIX>-CTX-NNNN`) whose steps become a run's steps. | Test scenario (ISTQB); test procedure (29119-3) |
| **Decision path** | How an accepted result was reached: `agree`, `adjudicated`, or `indeterminate`. | No direct equivalent |
| **Boxes file** | `<prefix>_boxes.json` from `capture_spa.py`: pixel boxes on the full-page screenshot where each expected or forbidden string was found. An observation, not a verdict; feeds `annotate_image.py --from-boxes`. | No direct equivalent |
| **EVID** | The run's raw evidence folder. No verdicts. | Test evidence; actual results (29119-3 test execution log) |
| **Fixture** | Test data created for a run, for example a test booking or test report. A **fresh fixture** is created when an earlier one's state was consumed. | Test data (ISTQB, 29119-3) |
| **Guardrail level** | `read-only`, `state-changing`, or `destructive`, set per case. | No direct equivalent (closest: test risk or safety constraints) |
| **Human owner** | The person accountable for the testing program. Gives OTPs, approvals and rulings. | Test manager / approver (ISTQB) |
| **Human hooks** | The tools through which agents reach the human for one-time codes and send approvals (adapter hooks; in Claude Code the `human-hooks` MCP server). The agent never sees a code, only a handle. | No direct equivalent |
| **Indeterminate** | Can't be graded from the evidence. Never a pass. | Inconclusive (xUnit-family tools); not a 29119 status, closest ISTQB: blocked or skipped |
| **LOG** | Append-only, numbered run log. | Test execution log (29119-3) |
| **Maturity** | `draft` → `proven` after N consecutive agreeing runs. | Test case status (for example draft, approved) |
| **OTP handoff** | A hook that gets a one-time code from the human into the app without storing or repeating it. | Manual test step / human-in-the-loop step |
| **Re-capture pass** | Collecting missing evidence for existing state without re-running the flow. | No direct equivalent (collecting missing test evidence) |
| **Re-test** | Re-running steps, often on a fresh fixture. | Confirmation testing / re-testing (ISTQB) |
| **RPT** | Run report, with append-only dated sections and a current-results table. | Test status report / test completion report (29119-3) |
| **Source of truth** | Where an AC's evidence must come from: UI, API, DB, log, scanner. | Test oracle (ISTQB) |
| **Track** | Case category: DES, FUN, API, SEC, VAPT. | Test type (ISTQB) |
| **VRF** | The Verifier's blind grading document. | Independent verification report (IEEE 1012) |
| **Orchestrator** | The session that starts the roles, moves files between them, compares grades and starts the adjudicator, without grading anything itself (the Claude Code `test-cycle` skill, or the CI compare job). | Test manager / test harness (ISTQB) |
| **Role guard** | The Claude Code hook (`integrations/claude/hooks/role_guard.py`) that blocks the Verifier and Adjudicator from Tester material, keeps `EVID/` append-only and keeps every agent out of the one-time-code handoff folder. Defence in depth, not isolation. | No direct equivalent |
| **Run report** | `REPORT/report.html` (and `.pdf`) from `tools/render_report.py`: final verdicts, screenshots and every role's annotated copies. Built after verification. | Test completion report / test summary report (29119-3) |
