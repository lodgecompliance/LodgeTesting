---
name: investigate-finding
description: >-
  Use when investigating a raised bug, a split or indeterminate decision, a
  flaky test case, or a canary-accuracy drop in the testing system, without
  changing production, and opening an improvement item that closes only after
  a validated retest.
---
# Investigate Finding (Audit mode)
**Version: 1.0.0**

Find the root cause of a finding or a testing-system problem, and open an improvement item that closes only when the fix is in place and validated. Load `outcome-engineering-testing` first.

## 1. Load config and the finding
1. Read `oe.config.yaml`.
2. Locate the item. That's a bug (`<PREFIX>-BUG-NNNN`) in the Bug register, or a run, case or AC in the library. Follow its source run ID and document to the evidence.

## 2. Investigate without changing production
3. Work read-only by default: evidence, logs, docs, case definitions. Don't change app data, settings, cases or evidence. Anything state-changing or outside the guardrails needs the human's authorization.
4. Re-running a test for more evidence is allowed only within its guardrail level and on test accounts, as a **new run** with `parent_run_id` set to the original.

## 3. Observation vs hypothesis
5. **Observation:** what the evidence directly shows, citing files.
6. **Hypothesis:** the proposed cause, labeled as such, plus what would confirm or rule it out.
7. Prefer the strongest source of truth. When sources conflict, record the conflict instead of picking the convenient one.

## 4. Root cause
8. Classify it as one of:
   - `product_defect`
   - `ambiguous_criterion` (unclear or judgment-based AC)
   - `test_steps_or_data`
   - `environment_or_timing`
   - `verifier_setup`
   - `evidence_capture_gap` (for example SPA shell saved instead of the rendered DOM)
   - `shared_blind_spot`
9. Search for related failures with the same pattern.
10. Security: note residual uncertainty, and whether the finding reproduces read-only from its write-up.

## 5. Open an improvement item
11. Add it to the Improvements list: `<PREFIX>-IMP-NNNN` (never reused), linked IDs, observation vs hypothesis, proposed change, owner (the product team for product defects, the Tester for library changes), status, **closure criteria**, **retest plan** (case, baseline run, expected result), new case version.
12. Draft and version proposed library changes. Never change official cases or guardrails silently.

## 6. Close only when validated
13. Learning is complete only after a **retest run** checks the fix against the baseline, the Verifier grades it, and the result is recorded.
14. After a validated fix: bump the case version. If the case changed, set `maturity: draft` and reset consecutive agreeing runs to 0. Set `learning_complete: true` with the closed date. Watch for recurrence in scheduled suites.
