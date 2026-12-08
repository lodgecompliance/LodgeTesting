# Changelog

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
