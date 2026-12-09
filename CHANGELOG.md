# Changelog

## 0.4.1 (2026-12-09)
Documentation for everything 0.4.0 added. No code changes.
- `docs/01` (report step), `docs/02` (access matrix rows for each role's annotated folder and `REPORT/`, and what "after grading only" means with an orchestrator), `docs/03` (run report), `docs/05` (OTP and send approvals through the Claude human hooks), `docs/08` (annotated folders and `REPORT/` in each backend's access separation), `docs/09` (glossary: annotated copy, boxes file, human hooks, orchestrator, role guard, run report).
- `integrations/README.md` (reporting tools for every integration; Claude plugin and CI rows), `skills/README.md` (`test-cycle`; plugin install), `adapters/SPEC.md` (`handoff_otp_provider`), `templates/README.md`, `RPT.md`, `VRF.md`, `bug-report.md` (where annotated copies go), `examples/acme-bookings/README.md` (annotated copies, report, reproducible rebuilds), `tools/README.md` (`oe_common.now_iso` and `SOURCE_DATE_EPOCH`), `CONTRIBUTING.md` (`claude plugin validate`, example rebuilds, version bumps).
- Version 0.4.1 in the README status line and `.claude-plugin/plugin.json`.

## 0.4.0 (2026-12-09)
Annotated evidence and run reports
- New `tools/annotate_image.py`: marked-up **copies** of evidence images (numbered boxes and arrows, a legend, a footer naming the original and its SHA-256). Copies never go in `EVID/`: the Tester's go in `TESTER/annotated/`, the Verifier's in `VERIFIER/annotated/`, the Adjudicator's in `VERIFIER/annotated_adjudicator/`. The tool refuses another role's folder and an original whose hash no longer matches the manifest, crops to the marked area by default, and records every copy in `annotations.json`.
- New `schemas/annotations.schema.json`. `validate.py` now errors on an annotated copy inside `EVID/`, a copy in another role's folder, a copy that changed, and a copy whose original changed after it was marked.
- `tools/capture_spa.py` now also writes `<prefix>_boxes.json` (where each `--expect`/`--forbid` string sits on the full-page screenshot), added to the manifest. `annotate_image.py --from-boxes` turns it into marks.
- New `tools/render_report.py`: one self-contained HTML run report (PDF with `--pdf`) with the final verdict per criterion and its source, steps, evidence thumbnails, every role's annotated copies, bugs, limitations, cleanup and a manifest-hash integrity check. Role views: `--view tester` (labelled unverified) and `--view verifier` (never reads `TESTER/`).
- `run-test` 1.2.0 (annotate every fail, indeterminate and bug; build the report), `verify-test-run` 1.3.0 (`TESTER/annotated` and `REPORT/` are off-limits; optional Verifier annotations; Adjudicator outputs). `docs/04` (annotated copies, run report) and `docs/07` (folder layout, report phase) updated.
- The Acme example now ships annotated copies and `REPORT/report.html`, rebuilt by `build_demo_evidence.py`. Rebuilds are reproducible: the builder pins timestamps with `SOURCE_DATE_EPOCH`, which `oe_common.now_iso()` now honours (never set it in a real run).
Claude
- LodgeTesting is now a **Claude Code plugin** (`.claude-plugin/plugin.json`, marketplace `lodgecompliance`): the five skills, a `test-cycle` orchestrator skill, `lt-tester` / `lt-verifier` / `lt-adjudicator` subagents (Verifier on a different model by default), a PreToolUse **role guard** hook, and a **human-hooks MCP server**.
- Role guard (`integrations/claude/hooks/role_guard.py`): keeps the Verifier and Adjudicator out of `TESTER/`, `REPORT/`, the registers and the canary key, keeps the Adjudicator out of the Verifier's files, keeps `EVID/` append-only and every agent out of the one-time-code handoff folder. Logs blocked attempts to `.lodgetesting/guard-events.jsonl`. Documented as defence in depth; the README shows how to run the Verifier where `TESTER/` isn't on disk.
- Human hooks (`integrations/claude/mcp/human_hooks_server.py`, standard library): `request_otp` asks the human through the client dialog and returns only a handle; `oe_adapter.handoff_otp_provider(handle)` reads the code once and deletes it. `request_send_approval` / `check_send_approval` log every decision to `.lodgetesting/approvals.jsonl` and fail closed. Terminal fallbacks when the client has no dialog.
- CI: new `integrations/ci/scripts/proven_cases.py` and `run_with_claude.py` (one `claude -p` session per role; refuses to start a grader where `TESTER/` exists). `scheduled-suite.yml` now runs tester, verifier, compare, adjudicator (on splits) and report jobs on separate runners and uploads the annotated report with `junit.xml`.
- No changes to existing schemas' required fields. README status is v0.4.0.

## 0.3.2 (2026-12-08)
- `SECURITY.md`: the private vulnerability-reporting contact is now **hello@lodgecompliance.com**, plus a short list of what to include in a report. The existing "acknowledge within 5 business days" wording is kept. This closes the earlier SECURITY.md contact TODO.
- `integrations/ci`: `your-org` stays a placeholder, but the comments in `scheduled-suite.yml` and the README now say it is for adopters to replace with their GitHub org/repo (no longer marked TODO).
- README status is v0.3.2.

## 0.3.1 (2026-12-08)
- **Safety fix:** `tools/export_junit.py` now exports every acceptance criterion that the run's cases (or the steps in `run.json`) define but that has no verdict at all as `<error type="ungraded">`, with a message saying it is not a pass. This applies whatever `--indeterminate-as` says. The lookup lives in the shared `tools/final_results.py` (`defined_criteria`, `ungraded_criteria`); the `CURRENT VERDICTS` table is unchanged. `docs/03` mapping table, `tools/README.md` and `integrations/ci/README.md` updated.
- **Safety fix:** `templates/oe.config.yaml` has the `forbidden_data` block active again, with generic placeholder identifiers and secret patterns only. The other optional blocks stay commented out. The template still validates and scaffolds a run, and `validate.py --scan` flags the placeholders in evidence.
- README status is v0.3.1.

## 0.3.0 (2026-12-08)
Simplicity
- README: new **Smallest possible run** section (five commands, no config, no adapter) and a Core / Add later table. New `templates/test-case.min.yaml` (required fields only). Copying `oe.config.yaml` is now optional in the quickstart, `templates/README.md` and `integrations/README.md`. Every part is labeled **Core** or **Add later** in the README and the `docs/`, `skills/` and `tools/` READMEs.
- `templates/test-case.yaml` and `templates/oe.config.yaml`: required keys active, optional blocks commented out. Both still validate.
- `new_run.py` and `manifest.py add` print a one-line next step. `validate.py` no longer warns per criterion about missing evidence on a run whose manifest is still empty (still warns once something is captured).
Interoperability
- New `tools/export_junit.py`: JUnit XML of a run's final results (one test case per criterion, evidence as `[[ATTACHMENT|path]]` lines, `--indeterminate-as error|skipped`). Documented in `tools/README.md`, `integrations/ci` (README and `scheduled-suite.yml`) and `docs/03` (mapping table).
- `docs/09-glossary.md`: "Standard term" column (ISO/IEC/IEEE 29119-3, ISTQB, IEEE 1012), marked approximate.
- `docs/04`, `run-test` (1.1.0) and `design-test-case` (1.1.0): evidence proportionality. Prefer system-generated records, screenshot when the visual is the source of truth.
- `docs/02-roles.md`: Independence and maker-checker paragraph (IEEE 1012, arXiv 2404.18796) recommending a different model or provider for the Verifier. One line in `integrations/plain-python/README.md`.
Fix
- `CURRENT VERDICTS` now shows the **final** result per criterion and its source (adjudicator; Tester = Verifier; Verifier, split pending adjudication; Verifier, no Tester grade) instead of the Verifier's own grade. A three-way split shows as `indeterminate` (`ambiguous_criterion`), as in `docs/03`. The logic lives in the new `tools/final_results.py`, shared with `export_junit.py`. The Acme example block is regenerated. `verify-test-run` (1.2.0) now refreshes the table after comparison and adjudication, because it reads `TESTER/run.json`.
- `verdict.schema.json` is unchanged. No new required fields anywhere.
- README status is v0.3.0.

## 0.2.0 (2026-12-08)
- **Rule:** a claim without evidence is `indeterminate`; only evidence of breakage is a `fail`. A step blocked by a pending owner ruling is graded `indeterminate` with a note. Stated in `docs/03`, `verify-test-run` (1.1.0) and `outcome-engineering-testing` (1.1.0). No schema changes.
- `validate.py` now **warns** (never errors) on empty or trivially small evidence files, and on acceptance criteria whose `evidence_required` has no matching manifest entry (`criterion_ids`, or `step`).
- New `tools/current_verdicts.py` and a `CURRENT VERDICTS` table at the top of `templates/VRF.md`, built from the latest Verifier grades in `verdicts*.json`. It rewrites only its own marked block, never the dated history. `validate.py` warns if the block is stale. The Acme example VRF now has the block.
- Tests: `test_copyright.py` no longer hardcodes the holder and passes under any `project.yaml` holder; new tests for the evidence warnings and the current-verdicts block.
- README status line corrected to the current version.

## 0.1.1 (2026-12-08)
- Renamed the repository/project to **LodgeTesting** (folder, README title, CI, schema `$id`s, references). The method name "Outcome Engineering", `oe.config.yaml` and the `OE` ID prefix are unchanged.
- Copyright holder set to **Lodge Compliance**, with a single source of truth in `project.yaml` and a new `tools/set_copyright.py` (`--holder`, `--year`, `--sync`, `--check`). `validate.py` now flags copyright lines that are out of sync.
- Grading defaults "close-enough wording passes" and "greyed-out counts as disabled" are marked as **confirmed defaults** by the human owner (`source: confirmed_default`, with an `enabled` switch).
- Marked the SECURITY.md contact and the `your-org` placeholders as TODO.

## 0.1.0 (2026-12-08)
- Initial release: method docs, five agent-agnostic skills, templates, JSON Schemas, app-adapter spec and examples (web/Playwright, REST, read-only DB), tools (`capture_spa`, `redact_image`, `validate`, `new_run`, `manifest`, `alert`) with a pytest suite, the Acme Bookings example with a completed run, and integration guides (plain Python, Claude, OpenAI Agents SDK, LangGraph, CrewAI, GitHub Actions).
