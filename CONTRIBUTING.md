# Contributing

Thanks for helping improve the framework.

## Ground rules
- **No real data.** Examples, tests and issues must use fictional apps and reserved domains (`*.example`, `example.com`). Never paste evidence from a real system, real customer names, emails, tokens or codes.
- **Don't loosen guardrails casually.** PRs that weaken a guardrail (schema `const: true` fields, adapter checks, skill rules) need a written rationale and maintainer sign-off, and are called out in the changelog.
- **Keep it vendor-neutral.** Skills must work with any agent system. Put provider-specific material in `integrations/`.
- **Skill edits:** bump the skill's `Version` line and add a `CHANGELOG.md` entry.

## Development
```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r tools/requirements.txt && python -m playwright install chromium
python -m pytest tools/tests -q
python tools/validate.py examples/acme-bookings templates
claude plugin validate .            # if you changed .claude-plugin/ or integrations/claude/ (needs the Claude Code CLI)
```

- Rebuild the example run with `python examples/acme-bookings/demo/build_demo_evidence.py` after changing a tool that writes evidence, annotations or the report. It pins timestamps with `SOURCE_DATE_EPOCH`, so only real changes show up in the diff. Never set `SOURCE_DATE_EPOCH` in a real run.
- A release bumps `version` in `.claude-plugin/plugin.json` together with the README status line and `CHANGELOG.md`.

## Pull requests
1. One topic per PR. Include tests for tool changes.
2. Update docs and templates if you change a schema. Schemas use JSON Schema draft 2020-12.
3. Explain the outcome the change improves (Outcome Engineering principle 1).

## Copyright holder
The copyright holder lives in one place: `project.yaml` → `project.copyright_holder` (with `project.copyright_year`). Don't edit copyright lines by hand. Run:

```bash
python tools/set_copyright.py --holder "New Holder"      # updates project.yaml, NOTICE and the README footer
python tools/set_copyright.py --check                   # fails if a location is out of sync
```

`python tools/validate.py .` also flags mismatches. If you add a new file that carries a copyright line, add it to `LOCATIONS` in `tools/set_copyright.py` and add a test.

## Proposing method changes
Open an issue labeled `method` describing the observation (evidence), the hypothesis, the proposed change, and how you'd validate it. That's the same shape as an improvement item.
