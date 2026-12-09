# CI: scheduled suites

[`scheduled-suite.yml`](scheduled-suite.yml) is a GitHub Actions template for a **private** QA repo. Each role runs on its own runner, with Claude Code agents from the LodgeTesting plugin:

- **tester:** picks proven, human-free cases plus canaries ([`scripts/proven_cases.py`](scripts/proven_cases.py)), scaffolds an `-S` run, runs the `lt-tester` agent ([`scripts/run_with_claude.py`](scripts/run_with_claude.py)), validates the evidence, and uploads `EVID/` and `TESTER/` (with `TESTER/annotated/`) as **separate** artifacts.
- **verifier:** a separate runner that downloads **only** `EVID/` plus the case files and runs the `lt-verifier` agent on a different model (`VERIFIER_MODEL`), so blindness is enforced by what's on disk.
- **compare:** `oe_loop.py decide`, and the list of criteria that split.
- **adjudicator** (only when something split): another fresh runner with only `EVID/` and the cases, running `lt-adjudicator` on the split criteria.
- **report:** merges everything, refreshes `CURRENT VERDICTS`, writes `junit.xml`, builds `REPORT/report.html` and `.pdf` (final verdicts, screenshots, every role's annotated copies), validates, uploads, and alerts on P1 or guardrail events only.

`run_with_claude.py` starts `claude -p` with `--plugin-dir`, `--agent lodgetesting:lt-<role>` and `LODGETESTING_ROLE=<role>`, and refuses to start a Verifier or Adjudicator where `TESTER/` is on disk. `--dry-run` prints the command. It needs the Claude Code CLI and `ANTHROPIC_API_KEY` (a separate `VERIFIER_API_KEY` secret is used for the Verifier when set).

## JUnit report

`python tools/export_junit.py RUN_DIR [--indeterminate-as error|skipped] [-o junit.xml]` turns the run's final results (adjudicated where there is an adjudication) into JUnit XML, one test case per acceptance criterion, with evidence files as `[[ATTACHMENT|EVID/<file>]]` lines. Feed `junit.xml` to your CI's test-report feature (GitHub Actions, GitLab, Jenkins and Buildkite all read JUnit). The example workflow writes it in the compare-and-alert job and uploads it as an artifact.

By default an `indeterminate` result is a JUnit **error**, so a gate that fails on errors never lets it through as a pass. `--indeterminate-as skipped` shows it as neutral; pick that only on purpose. Mapping table: [docs/03](../../docs/03-verdicts-and-adjudication.md#exporting-results-as-junit-xml). A criterion the run's cases or plan define but that has no verdict at all is also an **error** (`type="ungraded"`), so a forgotten check can't pass unnoticed.

Rules for unattended runs:
- Exclude cases with `human_touchpoints` (OTP, sends, staff-login exceptions). No human is online to approve them.
- Store secrets as CI secrets and expose them only to the tester job's environment.
- `concurrency` ensures only one browser-driving run happens at a time.
- Evidence artifacts can contain production UI. Keep the repo private and the retention short.

`scripts/proven_cases.py` and `scripts/run_with_claude.py` ship here. `scripts/alert_if_critical.py` (a thin wrapper around `tools/alert.py`) is yours to write. Not using Claude? Replace the `run_with_claude.py` steps with your own agent calls (see `integrations/plain-python/oe_loop.py`); the job layout stays the same.

Other CI systems (GitLab, Jenkins, Buildkite) follow the same three-stage pattern with artifact passing.

> **Placeholder for adopters:** `scheduled-suite.yml` refers to `your-org/LodgeTesting`. Replace `your-org` with your GitHub org/repo.
