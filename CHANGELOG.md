# Changelog

## 0.1.1 (2026-12-08)
- Renamed the repository/project to **LodgeTesting** (folder, README title, CI, schema `$id`s, references). The method name "Outcome Engineering", `oe.config.yaml` and the `OE` ID prefix are unchanged.
- Copyright holder set to **Lodge Compliance**, with a single source of truth in `project.yaml` and a new `tools/set_copyright.py` (`--holder`, `--year`, `--sync`, `--check`). `validate.py` now flags copyright lines that are out of sync.
- Grading defaults "close-enough wording passes" and "greyed-out counts as disabled" are marked as **confirmed defaults** by the human owner (`source: confirmed_default`, with an `enabled` switch).
- Marked the SECURITY.md contact and the `your-org` placeholders as TODO.

## 0.1.0 (2026-12-08)
- Initial release: method docs, five agent-agnostic skills, templates, JSON Schemas, app-adapter spec and examples (web/Playwright, REST, read-only DB), tools (`capture_spa`, `redact_image`, `validate`, `new_run`, `manifest`, `alert`) with a pytest suite, the Acme Bookings example with a completed run, and integration guides (plain Python, Claude, OpenAI Agents SDK, LangGraph, CrewAI, GitHub Actions).
