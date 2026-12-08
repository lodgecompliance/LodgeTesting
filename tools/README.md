# Tools

Python 3.9+. `pip install -r tools/requirements.txt`, plus `python -m playwright install chromium` for `capture_spa.py`.

| Tool | What it does |
|---|---|
| `capture_spa.py URL --out EVID --prefix CASE_ACnn_name [--expect S]… [--forbid S]…` | Headless Chromium with a **fresh context** (or `--storage-state` for a test account). Writes a full-page PNG, the rendered DOM, a network log JSON (cookies, auth and token headers, token-like query params and body fields → `[REDACTED]`, including URLs inside `Referer`/`Location`), and grep counts in three buckets: `dom`, `dom_without_scripts` and visible `text`. Adds all four to `manifest.json`. Exits 3 if navigation failed, but still captures what rendered. |
| `redact_image.py IN [OUT] --box x1,y1,x2,y2 [--scale-from WxH] [--pct-box …] [--in-place] [--manifest]` | Solid-box redaction (never blur). Re-encodes the image without metadata. `--scale-from` maps coordinates measured on a scaled preview to real pixels. `--manifest` refreshes the hash and appends a redaction note. |
| `validate.py PATH… [--kind K] [--config C] [--scan] [--strict]` | JSON Schema validation (config, adapter, test case, run, verdict, bug, manifest), plus cross-checks: manifest hashes, unlisted files, verdict words in evidence names, verdicts citing missing evidence, criteria outside the run's cases, decision-path consistency (agree/majority/three-way split), tester ≠ verifier, closed runs with pending cleanup, a canary key inside a run folder, register headers, and **secret and forbidden-data scans** of text evidence. When run on the repository root (or `project.yaml`), it also checks the copyright lines against `project.yaml`. |
| `new_run.py --root RUNS --cases IDS [--config C] [--context ID] [--type O\|S]` | Next free run ID `<PREFIX>-RUN-YYYYMMDD-NN-<O\|S>`, the folder layout, filled PLAN/LOG/RPT/VRF/ADJ, `TESTER/run.json`, an empty manifest, and an optional row in the runs register. |
| `manifest.py add FILE… [--case] [--ac] [--source human]…` / `manifest.py verify EVID` | Maintain or verify `EVID/manifest.json`. |
| `set_copyright.py [--holder H] [--year Y] [--sync] [--check] [--show]` | Set or check the repository copyright holder from `project.yaml`, which is the single source of truth. Updates `project.yaml`, NOTICE and the README footer, and never touches the upstream credit. |
| `alert.py --config C --severity P1 …` | Minimal Critical or guardrail alert to the configured webhooks. Refuses non-alertable severities. `--dry-run` prints instead. |

Tests: `python -m pytest tools/tests -q`. The Playwright tests are skipped automatically if Chromium isn't installed.
