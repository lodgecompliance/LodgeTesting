---
name: verify-test-run
description: >-
  Use when the Verifier is asked to independently and blindly grade a completed
  (or re-captured / re-tested) test run from its acceptance criteria and raw
  evidence, or when a disagreement between Tester and Verifier needs a
  fresh-context adjudicator.
---
# Verify Test Run (Task mode, Verifier)
**Version: 1.3.0**

Grade a run on your own from its acceptance criteria and raw evidence, try to disprove it, and settle disagreements through adjudication. Load `outcome-engineering-testing` first.

## 1. Load config and inputs
1. Read `oe.config.yaml`, especially `verifier_rules`, which are human rulings that change grading.
2. From the hand-off, take the run ID, the `EVID/` location, the `VERIFIER/` location and the ACs. Open **only** the ACs (library case files) and `EVID/` (manifest first).
3. **Never open** the canary key. **Don't open** `TESTER/` (PLAN, LOG, RPT, run.json, `annotated/`), `REPORT/`, the Tester verdict columns in the registers, or bug severities **before your grades are written.** Where an orchestrator does the comparison (section 6) for you, as in the Claude Code integration, don't open them at all.
4. Don't edit evidence, cases or Tester columns.
5. Run `python tools/validate.py <run dir>/EVID` to confirm the manifest hashes match. If a file doesn't match its hash, any criterion that depends on it is indeterminate.

## 2. Grade each criterion
6. For each AC, compare the text and its "indeterminate when" with evidence from the **named source of truth**.
7. Grade **pass / fail / indeterminate**, citing the evidence file(s). Missing, truncated, mismatched, or unreadable-because-redacted evidence is **indeterminate**, never pass. A claim without evidence is indeterminate, not fail: only evidence of breakage is a fail. If a pending owner ruling blocks a step, grade it indeterminate and note the ruling awaited.
8. Apply the standard rules unless the config overrides them. The first two are **confirmed defaults**, confirmed directly by the human owner:
   - **close-enough wording passes**: case, punctuation and trivial wording differences match, as long as the meaning is the same
   - **a greyed-out control counts as disabled**
   - **forbidden strings found** in the rendered DOM mean fail
   - **wrong-context evidence** (other run, account, fixture, or captured before the action finished) is indeterminate
9. Roll up to steps if the run has a context: any fail → fail, else any indeterminate → indeterminate, else pass.

## 3. Try to disprove
10. Look for: evidence from a different run, account or role; an AC that wasn't actually exercised; skipped steps; evidence timestamps out of order; a screenshot that contradicts the DOM counts; cleanup failures; a judgment AC graded on opinion. If you find a gap, downgrade it and explain why. Agreement is a signal, not proof.

## 4. Security findings
11. Reproduce **read-only**, from the written repro steps alone, only within written authorization and the guardrails. If you can't reproduce, record "not reproduced" and what was missing. Make no state changes and run no active scanning.

## 5. Record
12. Write `VERIFIER/VRF.md` (`templates/VRF.md`) under `## Blind grading v1`: grades per AC and per step, evidence cited, disproof attempts, limitations. Write `VERIFIER/verdicts.json` (`schemas/verdict.schema.json`).
12a. Optional: mark up the image evidence behind a fail or indeterminate with `tools/annotate_image.py <EVID image> --out <run>/VERIFIER/annotated --role verifier --criterion <AC>`. Grades cite the originals, never the copies.
13. Fill the Verifier-only register columns.

## 6. Compare and adjudicate
14. **Only now** read the Tester's grades.
15. **Agree:** accepted = the shared grade, `decision_path: agree`.
16. **Disagree:** start a **fresh-context Adjudicator**, a new agent instance or session with no history. Give it only the ACs and `EVID/`, never either verdict, and never `TESTER/` or the canary key. It follows sections 2–3 of this skill and writes `VERIFIER/ADJ.md` (`templates/ADJ.md`) and `VERIFIER/verdicts_adjudicator.json`. Its own annotated copies, if any, go in `VERIFIER/annotated_adjudicator/`; it never sees `VERIFIER/annotated/`.
17. **Majority** of Tester, Verifier and Adjudicator decides → `adjudicated`. **Three-way split** → accepted `indeterminate`, `decision_path: indeterminate`, and open `<PREFIX>-IMP-NNNN` to refine the AC.
18. If the evidence contradicts the majority, record indeterminate and say so.
19. Refresh the `CURRENT VERDICTS` table at the top of the VRF with `python tools/current_verdicts.py --write <run dir>`. It shows the **final** result per criterion (adjudicator's grade, else the agreed Tester/Verifier grade, else your grade marked as a split) with its source, so run it only now: it reads `TESTER/run.json`, which you may open only after your grades are written. It rebuilds only that table and never touches the dated sections.

## 7. Re-grades
20. When the Tester reports a re-capture or fresh-fixture re-test, re-grade **only the named steps**, in a new dated section `## Re-grade YYYY-MM-DD (steps …)`. Never edit earlier sections. Then compare and adjudicate again as in section 6.

## 8. Canaries
21. Grade canaries like any other case. You never see the answer. Afterwards the Tester records `canary_result`, and you may be told your accuracy, but never shown the key.

## 9. Report
22. Summarize grades, disagreements, adjudication outcomes, accepted results, and improvement items opened. Don't send alerts unless the config gives that job to the Verifier.
23. Your own view for the record: `tools/render_report.py <run> --view verifier` → `VERIFIER/report.html` (your grades and annotations only).
