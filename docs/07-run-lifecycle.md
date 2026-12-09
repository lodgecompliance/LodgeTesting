# Run lifecycle

## IDs

| Thing | Format | Example |
|---|---|---|
| Run | `<PREFIX>-RUN-YYYYMMDD-NN-<O\|S>` (date in the owner's time zone; `O` = one-off, `S` = scheduled) | `OE-RUN-20260115-01-O` |
| Context | `<PREFIX>-CTX-NNNN` | `OE-CTX-0001` |
| Case | `<TRACK>-NNN`, TRACK ∈ `DES` (design/accessibility), `FUN`, `API`, `SEC`, `VAPT` | `FUN-008` |
| Criterion | `<CASE>-ACNN` | `FUN-008-AC02` |
| Bug | `<PREFIX>-BUG-NNNN` | `OE-BUG-0007` |
| Improvement | `<PREFIX>-IMP-NNNN` | `OE-IMP-0003` |
| Change (skill or config) | `<PREFIX>-CHG-NNNN` | `OE-CHG-0012` |

`PREFIX` comes from `oe.config.yaml` (`naming.prefix`, default `OE`).

## Folder layout

```
runs/
  OE-RUN-20260115-01-O/
    run.json                 # run record (schemas/run.schema.json). Tester verdicts live here, so keep it out of the Verifier's view (see below)
    EVID/                    # raw evidence + manifest.json. The Verifier reads this.
    TESTER/                  # PLAN.md, LOG.md, RPT.md. The Verifier does not open these before grading.
      annotated/             # the Tester's marked-up copies of evidence images + annotations.json
    VERIFIER/                # VRF.md, verdicts.json, ADJ.md. Written by the Verifier and Adjudicator.
      annotated/             # the Verifier's marked-up copies (never shown to the Adjudicator)
      annotated_adjudicator/ # the Adjudicator's marked-up copies
    REPORT/                  # report.html (+ .pdf): built after verification by render_report.py
```
`new_run.py` places `run.json` at `TESTER/run.json` so that "don't open `TESTER/`" covers it.

## Phases

1. **Scaffold.** `tools/new_run.py` assigns the next run ID and creates the folders and documents.
2. **PLAN.** Cases and versions, context steps mapped to ACs, accounts by role, guardrail checks, human approvals needed (sends, staff logins, OTP steps), stop conditions, canaries, and fixtures to create.
3. **Execute.** One browser-driving session at a time. API checks can run with limited concurrency. Evidence goes to `EVID/` and the manifest. Each meaningful event is appended to the LOG as a numbered item.
4. **Tester grading.** RPT section `## Tester verdicts v1`, per step and per AC, labeled *unverified*.
5. **Hand-off.** Send the run ID, the EVID location, the VERIFIER location and the ACs. Exclude verdicts and TESTER/.
6. **Verification.** VRF section `## Blind grading v1`, then the comparison and, for splits, step 7. After both, refresh the `CURRENT VERDICTS` table at the top of the VRF (`tools/current_verdicts.py --write`): it shows the final result per criterion and its source, and the dated sections stay as history.
7. **Adjudication.** ADJ for splits only.
8. **Indeterminate recovery.** Loop these until each step is resolved or explicitly accepted as indeterminate:
   - **Re-capture pass.** Same fixture and same state, with missing evidence collected. RPT section `## Re-capture YYYY-MM-DD`. The human approves it if it involves new state changes.
   - **Fresh-fixture re-test.** If the state was consumed (for example the record was already sent or paid), create a fresh fixture and re-run only the affected steps. RPT section `## Re-test on fresh fixture YYYY-MM-DD`. Add the new fixture to the cleanup list.
   - **Escalation question.** Ask the human for missing access or a data decision, for example "Is there a sent-mail log I can count from?" The step stays indeterminate until it's answered.
   - Each loop asks the Verifier to **re-grade only the affected steps**, in a new dated VRF section.
9. **Record.** Update the Runs register (accepted result, decision path, canary result) and the Bug register.
10. **Maturity.** Add 1 to consecutive agreeing runs on `agree`, and reset to 0 on `adjudicated` or `indeterminate`.
10a. **Report.** `tools/render_report.py <run> [--pdf]` writes `REPORT/report.html`: final verdicts, screenshots and every role's annotated copies (docs/04). Rebuild it after any re-grade.
11. **Cleanup.** Work through the cleanup list. Anything that remains is reported in the RPT, with the owner's approval to leave it.
12. **Close.** Set run status to `closed`.

## Append-only documents
- **LOG:** numbered items (`39.`, `40.` …) grouped under `### Update N – <timestamp>`. Never edit or delete earlier items. Correct them with a new item: "Correction to item 41: …".
- **RPT:** new dated `##` sections. Earlier sections are never rewritten. The *current accepted result* table at the top is the only part that's updated.
- **VRF / ADJ:** new dated sections for re-grades.

## Run status values
`planned` → `executing` → `awaiting_verification` → `adjudicating` → `recovering` (re-capture or re-test) → `verified` → `closed`. A stop condition sets `stopped`.
