# CI: scheduled suites

[`scheduled-suite.yml`](scheduled-suite.yml) is a GitHub Actions template for a **private** QA repo:

- **tester job:** scaffolds an `-S` run, executes **proven** cases plus canaries, validates the evidence, and uploads `EVID/` and `TESTER/` as **separate** artifacts.
- **verifier job:** a separate runner that downloads **only** `EVID/` plus the case files, so blindness is enforced by what's on disk.
- **compare-and-alert job:** `oe_loop.py decide`, adjudication for splits, registers, `tools/export_junit.py` for a JUnit report, and `tools/alert.py` for P1 or guardrail events only.

## JUnit report

`python tools/export_junit.py RUN_DIR [--indeterminate-as error|skipped] [-o junit.xml]` turns the run's final results (adjudicated where there is an adjudication) into JUnit XML, one test case per acceptance criterion, with evidence files as `[[ATTACHMENT|EVID/<file>]]` lines. Feed `junit.xml` to your CI's test-report feature (GitHub Actions, GitLab, Jenkins and Buildkite all read JUnit). The example workflow writes it in the compare-and-alert job and uploads it as an artifact.

By default an `indeterminate` result is a JUnit **error**, so a gate that fails on errors never lets it through as a pass. `--indeterminate-as skipped` shows it as neutral; pick that only on purpose. Mapping table: [docs/03](../../docs/03-verdicts-and-adjudication.md#exporting-results-as-junit-xml). A criterion the run's cases or plan define but that has no verdict at all is also an **error** (`type="ungraded"`), so a forgotten check can't pass unnoticed.

Rules for unattended runs:
- Exclude cases with `human_touchpoints` (OTP, sends, staff-login exceptions). No human is online to approve them.
- Store secrets as CI secrets and expose them only to the tester job's environment.
- `concurrency` ensures only one browser-driving run happens at a time.
- Evidence artifacts can contain production UI. Keep the repo private and the retention short.

The scripts in `scripts/` (`proven_cases.py`, `run_suite.py`, `verify.py`, `alert_if_critical.py`) are yours to write for your app. They're thin wrappers around `tools/` and `integrations/plain-python/oe_loop.py`.

Other CI systems (GitLab, Jenkins, Buildkite) follow the same three-stage pattern with artifact passing.

> **TODO:** `scheduled-suite.yml` refers to `your-org/LodgeTesting`. Replace `your-org` with the organization that hosts the LodgeTesting repository.
