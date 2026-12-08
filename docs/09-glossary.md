# Glossary

| Term | Meaning |
|---|---|
| **AC (acceptance criterion)** | A mechanical, checkable assertion that a case must meet, with a source of truth, required evidence, and an "indeterminate when" condition. ID `<CASE>-ACNN`. |
| **ADJ** | Adjudication document, written by a fresh-context Adjudicator for split verdicts. |
| **Adapter (app adapter)** | Config + hooks that plug an application into the framework: URLs, auth, OTP handoff, sandbox payments, fixtures, forbidden data. |
| **Canary** | A known-answer case (known pass or planted flaw) used to measure Verifier accuracy. The answer lives only in the Tester's canary key. |
| **Cleanup list** | Every artifact the run created in a non-ephemeral environment, tracked until it's removed. |
| **Context** | A human-written, multi-step scenario (`<PREFIX>-CTX-NNNN`) whose steps become a run's steps. |
| **Decision path** | How an accepted result was reached: `agree`, `adjudicated`, or `indeterminate`. |
| **EVID** | The run's raw evidence folder. No verdicts. |
| **Fixture** | Test data created for a run, for example a test booking or test report. A **fresh fixture** is created when an earlier one's state was consumed. |
| **Guardrail level** | `read-only`, `state-changing`, or `destructive`, set per case. |
| **Human owner** | The person accountable for the testing program. Gives OTPs, approvals and rulings. |
| **Indeterminate** | Can't be graded from the evidence. Never a pass. |
| **LOG** | Append-only, numbered run log. |
| **Maturity** | `draft` → `proven` after N consecutive agreeing runs. |
| **OTP handoff** | A hook that gets a one-time code from the human into the app without storing or repeating it. |
| **Re-capture pass** | Collecting missing evidence for existing state without re-running the flow. |
| **Re-test** | Re-running steps, often on a fresh fixture. |
| **RPT** | Run report, with append-only dated sections and a current-results table. |
| **Source of truth** | Where an AC's evidence must come from: UI, API, DB, log, scanner. |
| **Track** | Case category: DES, FUN, API, SEC, VAPT. |
| **VRF** | The Verifier's blind grading document. |
