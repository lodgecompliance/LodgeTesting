# CI: scheduled suites

[`scheduled-suite.yml`](scheduled-suite.yml) is a GitHub Actions template for a **private** QA repo:

- **tester job:** scaffolds an `-S` run, executes **proven** cases plus canaries, validates the evidence, and uploads `EVID/` and `TESTER/` as **separate** artifacts.
- **verifier job:** a separate runner that downloads **only** `EVID/` plus the case files, so blindness is enforced by what's on disk.
- **compare-and-alert job:** `oe_loop.py decide`, adjudication for splits, registers, and `tools/alert.py` for P1 or guardrail events only.

Rules for unattended runs:
- Exclude cases with `human_touchpoints` (OTP, sends, staff-login exceptions). No human is online to approve them.
- Store secrets as CI secrets and expose them only to the tester job's environment.
- `concurrency` ensures only one browser-driving run happens at a time.
- Evidence artifacts can contain production UI. Keep the repo private and the retention short.

The scripts in `scripts/` (`proven_cases.py`, `run_suite.py`, `verify.py`, `alert_if_critical.py`) are yours to write for your app. They're thin wrappers around `tools/` and `integrations/plain-python/oe_loop.py`.

Other CI systems (GitLab, Jenkins, Buildkite) follow the same three-stage pattern with artifact passing.

> **TODO:** `scheduled-suite.yml` refers to `your-org/LodgeTesting`. Replace `your-org` with the organization that hosts the LodgeTesting repository.
