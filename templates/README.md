# Templates

| File | Used for | Schema |
|---|---|---|
| `oe.config.yaml` | Project config (one per app under test) | `schemas/config.schema.json` |
| `test-case.yaml` | One test case + its acceptance criteria | `schemas/test-case.schema.json` |
| `test-context.md` | Human-written multi-step scenario (`<PREFIX>-CTX-NNNN`) | – |
| `PLAN.md` | Tester's run plan → `TESTER/PLAN.md` | – |
| `LOG.md` | Append-only numbered run log → `TESTER/LOG.md` | – |
| `RPT.md` | Run report with append-only dated sections → `TESTER/RPT.md` | – |
| `VRF.md` | Verifier blind grading → `VERIFIER/VRF.md` | `verdicts.json` → `schemas/verdict.schema.json` |
| `ADJ.md` | Adjudication of splits → `VERIFIER/ADJ.md` | `schemas/verdict.schema.json` |
| `bug-report.md` | One bug write-up | `schemas/bug.schema.json` |
| `registers/*.csv` | Runs, Bugs, Improvements registers; canary key (Tester-only) | – |

`tools/new_run.py` fills `{{PLACEHOLDERS}}` in PLAN/LOG/RPT/VRF/ADJ when it scaffolds a run.
