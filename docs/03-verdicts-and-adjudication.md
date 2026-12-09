# Verdict model and adjudication

## Values

| Verdict | Meaning |
|---|---|
| `pass` | Evidence from the criterion's named source of truth shows the criterion was met. |
| `fail` | Evidence shows the criterion was **not** met. |
| `indeterminate` | The criterion can't be graded: evidence is missing, truncated, ambiguous or contaminated, or the step was never exercised. |

**Indeterminate never counts as a pass.** A check that didn't run hasn't failed either. A claim without evidence is `indeterminate`, not `fail`: only evidence of breakage is a `fail`. If a pending owner ruling blocks a step, grade it `indeterminate` with a note saying which ruling is awaited. Record *why* every indeterminate happened (`reason` in `schemas/verdict.schema.json`), because the reason picks the recovery path:

| Indeterminate reason | Typical recovery |
|---|---|
| `evidence_missing` | Re-capture pass (same fixture, same state) |
| `state_consumed` | Fresh-fixture re-test, for example create a fresh record because the original was already sent or purchased |
| `not_exercised` | Re-run the step |
| `needs_human_input` | Escalation question to the human owner |
| `out_of_scope_data` | A precondition doesn't exist in test data, for example "no test record of plan type X exists". Ask the human or create a fixture. |
| `ambiguous_criterion` | Improvement item to tighten the AC |

## Grading granularity
Grade per **acceptance criterion**. When the human wrote a multi-step context, also roll up per **step**:
- any AC `fail` → step `fail`
- else any AC `indeterminate` → step `indeterminate`
- else → step `pass`

## Standard Verifier rules
These are defaults, and they can be changed in the config's `verifier_rules`. Both agents must apply the same rules.

**Confirmed defaults.** The human owner has confirmed two rules directly:
- **Close-enough wording passes** (rule 2).
- **Greyed-out counts as disabled** (rule 3).

They are built-in defaults (`source: confirmed_default` in the config), not relayed rulings, and need no further confirmation. A project can still override or disable them in `verifier_rules`, and should record that in the changelog.

1. **Blind.** Grade from ACs and `EVID/` only.
2. **Close-enough wording counts.** UI text that differs in case, punctuation, whitespace or trivial wording ("Book now" vs "Book Now") matches. A different *meaning* doesn't.
3. **A greyed-out control counts as disabled** when the evidence shows the visual disabled state, even without a DOM `disabled` attribute.
4. **Wrong-context evidence is indeterminate.** That covers a different run, account, role or fixture, or evidence captured before the action completed.
5. **Forbidden content found means fail.** If the AC lists forbidden strings and the DOM grep finds them, the criterion fails even when the screenshot looks fine.
6. **Unredacted-but-unreadable evidence is indeterminate.** If redaction destroyed the very thing being graded, re-capture.

## Comparison and decision path

```
Tester grade == Verifier grade         → accepted = shared grade, decision_path = agree
Tester grade != Verifier grade         → Adjudicator grades blind (ADJ)
  2 of 3 agree                         → accepted = majority,      decision_path = adjudicated
  all three differ                     → accepted = indeterminate, decision_path = indeterminate
                                         + open improvement item (usually the AC)
```

Majority is a decision rule, not proof. If the evidence contradicts the majority, record `indeterminate` and say so.

## Re-grading
After a re-capture or re-test, the Verifier re-grades in a **new dated section** of the VRF (`## Re-grade YYYY-MM-DD`). Earlier grades stay. The latest accepted result wins, and the register keeps the history.

## Canary accuracy
Canary cases have a known answer, known-pass or planted-flaw, stored only in the Tester's canary key. After the VRF is written, the Tester compares and records `canary_result` (`correct` / `incorrect`). If accuracy drops below the config threshold, open an `investigate-finding` item for the Verifier setup.

## Exporting results as JUnit XML
`tools/export_junit.py RUN_DIR [--indeterminate-as error|skipped] [-o FILE]` writes the run's **final** results (the same ones as the `CURRENT VERDICTS` table: adjudicator's grade, else the agreed Tester/Verifier grade, else the Verifier's grade flagged as a split) as JUnit XML, so any CI system can show them.

| Here | JUnit XML |
|---|---|
| Run | `<testsuite name="RUN_ID">`, with `tests`, `failures`, `errors`, `skipped` and a `timestamp` |
| Case | `classname` of the testcase |
| Acceptance criterion | one `<testcase name="CASE-ACnn">` |
| `pass` | `<testcase>` with no child element |
| `fail` | `<failure type="fail" message="…">` |
| `indeterminate` | `<error type="indeterminate" message="reason; notes">` by default, or `<skipped message="…">` with `--indeterminate-as skipped` |
| Evidence files | `[[ATTACHMENT\|EVID/<file>]]` lines in `<system-out>`, plus where the final result came from |
| No verdict at all | `<error type="ungraded" message="ungraded: … It is not a pass.">`, for every criterion the run's cases (or its steps in `run.json`) define but that has no Verifier or Adjudicator grade |

JUnit has no "inconclusive". Most tools that need one map it to *skipped*; the default here is `error` so a CI gate that fails on errors keeps "indeterminate is never a pass". With `skipped` it shows as neutral or green in most CI systems, so choose that on purpose. The `[[ATTACHMENT|…]]` line is a convention several CI systems read, not part of the JUnit schema. An ungraded criterion is always an `error`, whatever `--indeterminate-as` says, so a CI gate never turns green because a check was forgotten.

## Run report
`tools/render_report.py RUN_DIR [--pdf]` shows the same final results as the `CURRENT VERDICTS` table and the JUnit export, in one HTML (or PDF) page for people: each criterion's verdict and its source, the evidence with thumbnails, and every role's annotated copies. A split still pending adjudication is flagged at the top. See [docs/04](04-evidence-standards.md#run-report).
