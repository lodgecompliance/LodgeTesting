# Templates

| File | Used for | Schema |
|---|---|---|
| `test-case.min.yaml` | The smallest valid test case: required fields only |
| `oe.config.yaml` | Project config (one per app under test). **Optional for a first run**: copy it when you add agents or guardrails. Required keys and `forbidden_data` (generic placeholders) are active, the other optional blocks are commented out | `schemas/config.schema.json` |
| `test-case.yaml` | One test case + its acceptance criteria. Required keys active, optional keys commented out | `schemas/test-case.schema.json` |
| `test-context.md` | Human-written multi-step scenario (`<PREFIX>-CTX-NNNN`) | – |
| `PLAN.md` | Tester's run plan → `TESTER/PLAN.md` | – |
| `LOG.md` | Append-only numbered run log → `TESTER/LOG.md` | – |
| `RPT.md` | Run report with append-only dated sections → `TESTER/RPT.md` | – |
| `VRF.md` | Verifier blind grading → `VERIFIER/VRF.md` | `verdicts.json` → `schemas/verdict.schema.json` |
| `ADJ.md` | Adjudication of splits → `VERIFIER/ADJ.md` | `schemas/verdict.schema.json` |
| `bug-report.md` | One bug write-up | `schemas/bug.schema.json` |
| `registers/*.csv` | Runs, Bugs, Improvements registers; canary key (Tester-only) | – |

`tools/new_run.py` fills `{{PLACEHOLDERS}}` in PLAN/LOG/RPT/VRF/ADJ when it scaffolds a run.

Not templates, but written into the run folder later by tools: `TESTER/annotated/`, `VERIFIER/annotated/` and `VERIFIER/annotated_adjudicator/` with an `annotations.json` each (`tools/annotate_image.py`, `schemas/annotations.schema.json`), and `REPORT/report.html` (`tools/render_report.py`).
