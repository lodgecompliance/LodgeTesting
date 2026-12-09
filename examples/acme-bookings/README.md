# Example: Acme Bookings (fictional)

A made-up cabin-booking SPA with a public API, used to show the whole framework working end to end. Every name, URL, ID and email here is fictional, and the `.example` domains are reserved and can't be resolved.

| Path | What |
|---|---|
| `oe.config.yaml` | Project config (prefix `ACME`, so IDs look like `ACME-RUN-…`) |
| `adapter.yaml` | App adapter |
| `contexts/ACME-CTX-0001.md` | Human-written six-step scenario |
| `cases/` | `FUN-001` booking + sandbox checkout, `FUN-002` confirmation send + public page, `API-001` API auth |
| `runs/ACME-RUN-20261208-01-O/` | A completed run: EVID + manifest (including the `_boxes.json` string positions), TESTER (PLAN/LOG/RPT/run.json, `annotated/`), VERIFIER (VRF/verdicts/ADJ, `annotated_adjudicator/`) |
| `runs/ACME-RUN-20261208-01-O/REPORT/report.html` | The run report: final verdicts, screenshots, and the Tester's and Adjudicator's annotated copies. Open it in a browser |
| `registers/` | Runs, Bugs, Improvements registers |
| `demo/build_demo_evidence.py` | Regenerates the run's evidence, annotated copies and report using the real tools against local stub servers. Timestamps are pinned with `SOURCE_DATE_EPOCH`, so rebuilds are reproducible |

What the sample run demonstrates:
- **agree** pass (API-001)
- **fresh-fixture re-test**: the original booking's send was consumed, so a new test booking was created and the step re-run
- **re-capture pass**: the outbox count, read-only from the DB
- a **split**: the Verifier passed a screenshot that looked fine, but the DOM grep found a forbidden "Upgrade to Plus" CTA. The adjudicator decided **fail** → `ACME-BUG-0001`
- a step left **indeterminate** with an escalation question (`needs_human_input`)
- a human-supplied screenshot with the one-time code **blacked out**
- **annotated copies**: the forbidden CTA circled automatically from `capture_spa.py`'s boxes (by the Tester and, separately, by the Adjudicator), the sandbox proof on the checkout, and why step 6 can't be graded
- the **run report** that puts it all on one page (`python tools/render_report.py examples/acme-bookings/runs/ACME-RUN-20261208-01-O --pdf`)

```bash
python tools/validate.py examples/acme-bookings
python examples/acme-bookings/demo/build_demo_evidence.py --check   # rebuild into a temp dir and validate
```
