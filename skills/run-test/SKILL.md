---
name: run-test
description: >-
  Use when the Tester is asked to run an assigned one-off test, a multi-step test
  context, or a scheduled suite against the project's app, API, or backend, and
  must capture evidence, log the run, self-grade, raise bugs, and hand off to the
  Verifier.
---
# Run Test (Task mode, Tester)
**Version: 1.2.0**

Run cases from the library, capture raw evidence, grade each criterion, log everything, and hand off to the Verifier **without** your verdict. Load `outcome-engineering-testing` first.

## 1. Load config and library
1. Read `oe.config.yaml` + the adapter.
2. Find case IDs and versions in the library. A requested check with no case gets designed as a draft first (`design-test-case`).
3. Scheduled suites include only **proven** cases plus canaries. One-off runs may include drafts.

## 2. Pre-run checklist (record in PLAN)
4. **Guardrails per case:**
   - read-only runs freely
   - state-changing runs only within pre-approved limits, on test data, with cleanup
   - destructive needs explicit written authorization
5. **Accounts.** Use only accounts that match `test_accounts.allowed_patterns`, one per role. Passwords come from the vault at runtime. If a step needs a non-test staff account (because the app blocks test accounts from that action), you need a named human authorization for that account and those steps, and the *data* must still be test data.
6. **Human touchpoints:** list every step that needs an OTP (through the handoff hook), an outbound send (needs approval naming the recipient), or a purchase (sandbox only, with proof). Ask for approvals up front where you can.
7. **Scope and rate:** in-scope hosts only, low rates, no load tests, scanners on safe profiles, within the allowed window. Security testing beyond the baseline needs current written authorization.
8. **Stop conditions** confirmed.
9. Canaries added. Never open or copy the canary key into a run folder.
10. **Anything outside the guardrails: stop and ask the human before doing it.**

## 3. Create the run
11. Run `python tools/new_run.py --root <runs dir> --config <oe.config.yaml> --cases <IDs> [--context <CTX file>] --type O|S`. It assigns `<PREFIX>-RUN-YYYYMMDD-NN-<O|S>` and creates `EVID/`, `TESTER/` (PLAN, LOG, RPT, run.json) and `VERIFIER/`.
12. Complete the PLAN.

## 4. Execute
13. Run each step within its guardrail level. Use **one browser-driving session at a time**. API checks may use limited concurrency.
14. **Evidence:** proportionate: prefer a system-generated record (API response, DB query, log line) over a screenshot, and screenshot when the visual itself is the source of truth. Raw only, in `EVID/`, named `<CASE>[_<ACnn>][_qualifier]_<what>_<nn>.<ext>`, with no verdict words. For SPA pages, run `tools/capture_spa.py` with the AC's `expect`/`forbid` strings (it also writes `<prefix>_boxes.json`, where each string sits on the screenshot). Redact images with `tools/redact_image.py`. Add every file to the manifest (`tools/manifest.py add`).
15. **OTP:** request the code from the human through the handoff hook (in Claude Code: the `request_otp` tool, which returns a handle, never the code), enter it, then forget it. Never write it to the LOG, RPT, memory, a commit or chat. Black it out if it appears in a screenshot.
16. **Fixtures:** record every artifact you create (record IDs, public links, sent status) in the LOG's cleanup list right away.
17. **LOG:** append numbered items with the time (owner's time zone, with offset), account role, action, interventions, approvals received (who and what, never codes), stop events and cleanup.
18. If a stop condition fires: stop, log it, clean up where it's safe, and alert if it's guardrail-class.

## 5. Grade and report
19. Grade every AC **pass / fail / indeterminate** from the evidence, and roll up to steps. Give each indeterminate a reason (`evidence_missing`, `state_consumed`, `not_exercised`, `needs_human_input`, `out_of_scope_data`, `ambiguous_criterion`). Label the grades "unverified (Tester self-graded)".
20. Security passes get a residual-uncertainty note.
21. **RPT:** a current-results table at the top, then append-only dated sections (`## Tester verdicts v1`). Include bugs, limitations and cleanup status.
22. Fill `TESTER/run.json` and add a row to the Runs register.
22a. **Annotated copies** for people reading the result: for every fail, every indeterminate and every bug, mark up the image evidence that shows it with `tools/annotate_image.py <EVID image> --out <run>/TESTER/annotated --role tester --criterion <AC>` (`--from-boxes <prefix>_boxes.json` highlights the strings `capture_spa.py` found; `--box x1,y1,x2,y2:label` marks anything else). Copies never go in `EVID/`, and grades and bugs still cite the **original** file. Optionally build your own unverified view: `tools/render_report.py <run> --view tester`.

## 6. Raise bugs
23. Each failed AC that points to a product defect becomes the next `<PREFIX>-BUG-NNNN` (`templates/bug-report.md` + a Bug register row): source run ID and document, case and AC, role, environment, severity (P1–P4, or CVSS v4.0 for security), **observation vs hypothesis**, repro steps, expected vs actual, evidence files (the originals), impact, recommendation. Point to the annotated copy in the bug's evidence notes where one helps. Don't write in Verifier-only columns.
24. Findings that aren't failures of an AC but are still defects (for example wrong media on a page) can be raised as bugs with severity, linked to the run.

## 7. Alerts
25. Only for **Critical** (P1 / CVSS ≥ 9.0) or **guardrail events**. Send to `alerts.channels`: severity, title, bug ID, register link. Include no exploit details or repro steps. An alert is never an approval gate.

## 8. Hand off to the Verifier
26. Send the run ID, the `EVID/` location, the `VERIFIER/` location, and the ACs (case files). **Do not include your verdicts, RPT conclusions, severities, or a link to `TESTER/`.** Remind the Verifier not to open `TESTER/` or the canary key.

## 9. Recover indeterminates
27. For each indeterminate step, choose:
   - **re-capture** (same state, missing evidence)
   - **fresh-fixture re-test** (state consumed: create a new fixture, add it to cleanup, re-run only the affected steps; needs human approval if it involves sends or purchases)
   - **escalation question** to the human (missing access or data)
28. Write a new dated RPT section and new LOG update for each, then ask the Verifier to re-grade **only** those steps.

## 10. After verification
29. Record the accepted result and decision path (`agree` / `adjudicated` / `indeterminate`). For canaries, compare the Verifier's grades with the canary key and record `canary_result`.
30. **Maturity:** add 1 on `agree`, reset to 0 otherwise. A case is promoted to `proven` at the threshold. Splits and flaky results open `<PREFIX>-IMP-NNNN`.
31. **Cleanup:** remove the test data on the cleanup list (with human approval where required) and report anything left behind.
32. **Report:** after the accepted results are recorded, build the run report: `tools/render_report.py <run> [--pdf]` → `REPORT/report.html` (final verdict per criterion, screenshots, every role's annotated copies, bugs, cleanup). Share that with the human owner.
