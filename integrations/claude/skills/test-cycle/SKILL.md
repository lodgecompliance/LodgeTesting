---
name: test-cycle
description: >-
  Use in Claude Code to run a full LodgeTesting cycle with subagents: scaffold a run, have the
  lt-tester subagent execute it, hand off to the blind lt-verifier subagent, compare grades,
  start a fresh lt-adjudicator on splits, then build the annotated HTML/PDF report. Also use
  when asked to "test <feature> with LodgeTesting" or "run the LodgeTesting cycle".
---
# LodgeTesting test cycle (Claude Code orchestrator)
**Version: 1.0.0**

You are the **orchestrator**: the main session. You never grade. You start the roles, move files between
them, compare their grades, and keep the human informed. Load `outcome-engineering-testing` first.

`LT` below means the LodgeTesting folder: `${CLAUDE_PLUGIN_ROOT}` when installed as a plugin, otherwise the
checkout or vendored copy in this project. Tell every subagent this path.

## 0. Before the first run
1. Confirm the project has `cases/` (or a feature description to turn into cases), and ideally `oe.config.yaml`
   and `adapter.yaml`. If cases are missing, delegate to **lt-tester** with `design-test-case`.
2. Confirm test accounts, sandbox payments and the human's availability for one-time codes and send approvals.
   No human online: leave out cases with `human_touchpoints`.
3. Different models: the Tester should not share a model with the Verifier. Check the agents' `model:` against
   the session model; if they match, say so and suggest changing one.

## 1. Scaffold
`python $LT/tools/new_run.py --root runs --cases-dir cases --cases <IDs> [--config oe.config.yaml] [--context <CTX>]`
Note the printed RUN_ID.

## 2. Tester
Delegate to **lt-tester**: "Execute RUN_ID with `run-test`. LodgeTesting tools are at $LT/tools. Use
`request_otp` and `request_send_approval` for human steps. Annotate every fail, indeterminate and bug.
Reply with the hand-off only."
Then run `python $LT/tools/validate.py runs/<RUN_ID>`. Fix nothing yourself; send problems back to the Tester.

## 3. Verifier (blind)
Delegate to **lt-verifier** with the run ID and the criterion IDs only. Never paste the Tester's reply, its
grades, bug IDs or opinions into this prompt. Wait for `VERIFIER/verdicts.json`.
For runs you will rely on, prefer a **separate session or workspace** for the Verifier: a folder holding only
`cases/`, `oe.config.yaml` and `runs/<RUN_ID>/EVID`, started with `LODGETESTING_ROLE=verifier`
(see `$LT/integrations/claude/README.md`). The subagent route shares your disk; the role guard is a check,
not isolation.

## 4. Compare (you)
`python $LT/integrations/plain-python/oe_loop.py decide --run runs/<RUN_ID>` or compare by hand:
Tester grades are the steps in `TESTER/run.json`, Verifier grades in `VERIFIER/verdicts*.json`.
- Agree: accepted.
- Split on any criterion: go to 5.

## 5. Adjudicator (fresh, blind)
Start a **new** **lt-adjudicator** for the split criteria: "Adjudicate RUN_ID, criteria <IDs>. Tools at $LT/tools."
Give it nothing else. Majority of Tester, Verifier and Adjudicator decides; all three different → accepted
`indeterminate` and open an improvement item for the criterion (`investigate-finding`).

## 6. Record and report
1. Fill `run.json` steps (`verifier_verdict`, `adjudicator_verdict`, `accepted_verdict`, `decision_path`),
   the registers, and `python $LT/tools/current_verdicts.py --write runs/<RUN_ID>`.
2. `python $LT/tools/validate.py runs/<RUN_ID>` must show 0 errors.
3. `python $LT/tools/render_report.py runs/<RUN_ID> --pdf` builds `REPORT/report.html` and `.pdf`: final verdict
   per criterion, screenshots, and the Tester's, Verifier's and Adjudicator's annotated copies beside the
   criterion they explain. Share it with the human.
4. Optional for CI: `python $LT/tools/export_junit.py runs/<RUN_ID> -o junit.xml`.

## 7. Learn
Bugs, splits, flaky cases, canary drops and any role-guard events in `.lodgetesting/guard-events.jsonl` go to
`investigate-finding`. An improvement closes only after a validated retest.

## Rules
- Never forward a role's conclusions to a role that must be blind.
- Never ask for a one-time code in chat; never read `.lodgetesting` handoff files.
- Report to the human in plain words: what ran, what failed, what is indeterminate and why, and the report path.
