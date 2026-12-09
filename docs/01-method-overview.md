# Method overview

> Understand why. Plan the work. Prove the outcome. Make success repeatable.

Outcome Engineering for testing treats every test as a claim that needs proof. A claim is accepted only when **evidence** shows that its **acceptance criteria** were met, and when someone other than the person or agent who made the claim has checked that evidence.

## The ten principles, applied to testing

1. **Purpose before work.** Every case says why it exists, who benefits, and the one outcome it proves.
2. **Discovery before invention.** Check the test library, the human's context, and the relevant standards (WCAG 2.2, OWASP WSTG/ASVS/API Top 10, NIST SP 800-115) before writing a new case.
3. **Planning before execution.** Every run has a written PLAN: cases, accounts, guardrail checks, evidence to collect, stop conditions, and recovery.
4. **Evidence before acceptance.** Running a test, feeling confident about it, or two agents agreeing on it is not proof. Evidence is.
5. **Capability over repetition.** Cases that are proven become library entries that can be repeated, and join scheduled suites.
6. **Governance before autonomy.** Guardrails are hard rules. Use mechanical checks for exact rules, and agent judgment only inside them.
7. **Testing before production.** Challenge new cases and the graders (with canaries) before trusting them, using only test accounts and synthetic data.
8. **Traceability before diagnosis.** Every result links to its run ID, case and criterion IDs and versions, evidence files, and documents.
9. **Learning beyond correction.** Fix root causes and validate the fix. A proposed fix is not learning.
10. **Simplicity before complexity.** Stop adding process when it no longer adds value.

## Three modes

| Mode | Skill | Purpose |
|---|---|---|
| **Capability** | [`design-test-case`](../skills/design-test-case/SKILL.md) | Turn context into versioned, reusable test cases with mechanical acceptance criteria |
| **Task** | [`run-test`](../skills/run-test/SKILL.md) (Tester) and [`verify-test-run`](../skills/verify-test-run/SKILL.md) (Verifier) | Execute a one-off or scheduled run and deliver a verified result |
| **Audit** | [`investigate-finding`](../skills/investigate-finding/SKILL.md) | Root-cause a bug, split decision, flaky case or canary drop without changing production |

The shared method lives in [`skills/outcome-engineering-testing`](../skills/outcome-engineering-testing/SKILL.md). Every other skill loads it first.

## Core loop

1. **Context.** A human writes a test context: a multi-step scenario such as "customer orders, staff approves, customer receives the report, customer upgrades". That becomes the run's steps (`templates/test-context.md`).
2. **Design.** Steps map to library cases, and each case has acceptance criteria (ACs) that a script could check.
3. **Plan.** The Tester writes a PLAN and confirms every guardrail before touching the app.
4. **Execute.** The Tester drives the app through an **app adapter**, saves **raw** evidence into `EVID/` (no verdicts there), and appends to the LOG.
5. **Self-grade.** The Tester grades each step or criterion as pass, fail or indeterminate in the RPT, labeled "unverified (Tester self-graded)".
6. **Hand off.** The Verifier gets only the run ID, the `EVID/` location, and the ACs.
7. **Verify.** The Verifier grades blind, tries to disprove the result, and writes the VRF.
8. **Adjudicate.** Splits go to a fresh-context Adjudicator, who writes the ADJ. The majority decides. A three-way split is accepted as indeterminate.
9. **Record.** Accepted results go to the Runs register. Defects go to the Bug register. Only Critical or guardrail findings raise alerts.
9a. **Report.** Marked-up copies of the screenshots behind fails, indeterminates and bugs (`tools/annotate_image.py`, never in `EVID/`) and one HTML/PDF run report with verdicts and images (`tools/render_report.py`) make the result readable by people who weren't there ([docs/04](04-evidence-standards.md#annotated-copies-for-people-not-for-grading)).
10. **Recover indeterminates.** Re-capture evidence, or re-test on a fresh fixture, or ask the human an escalation question.
11. **Learn.** Bugs, splits, flaky cases and canary drops open improvement items. These close only after a validated retest.
12. **Clean up.** Every test artifact created in a real environment is on the cleanup list until it's removed.

## Maturity

A case starts as **draft**. It becomes **proven** after *N* consecutive runs (default 3) where Tester and Verifier agreed without adjudication. Scheduled suites include only proven cases, plus canaries. Changing a case resets it to draft.
