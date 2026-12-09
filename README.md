# LodgeTesting

An open-source framework for the **Outcome Engineering** testing method: two-agent, evidence-first software testing that any team can run on its own infrastructure, with any agent system, against any application.

A **Tester** designs and runs tests and saves raw evidence. A **Verifier** grades the same run on its own, from the acceptance criteria and evidence only, without seeing the Tester's verdict. When they disagree, a fresh-context **Adjudicator** breaks the tie. A **Human owner** sets the guardrails, supplies one-time codes, and approves anything that leaves the sandbox.

The method came out of running long, multi-step production test runs with two cooperating AI agents. This repo packages it so it doesn't depend on any one vendor: plain Markdown skills, YAML/JSON templates, JSON Schemas, an app-adapter spec, and small Python tools. Its terms map onto the standard test vocabulary (ISO/IEC/IEEE 29119, ISTQB); see the "Standard term" column of the [glossary](docs/09-glossary.md).

> Status: v0.4.0, experimental. The method has been used in practice, but this packaged form is new. Feedback is welcome (see [CONTRIBUTING.md](CONTRIBUTING.md)).

---

## Why use it

| Problem with typical agent testing | What this framework does |
|---|---|
| The agent that ran the test also says it passed | **Independent verification.** The Verifier grades blind, from evidence alone. Splits go to adjudication. |
| "I checked it and it works" with nothing to show | **Evidence first.** No evidence means no pass. Every verdict cites files in `EVID/`, hashed in a manifest. |
| Missing evidence gets quietly treated as a pass | **Three-value verdicts.** `pass` / `fail` / `indeterminate`. Indeterminate never counts as a pass. |
| Agents touching real customer data, real payments, real inboxes | **Hard guardrails.** Test accounts only, sandbox payments, human-approved sends, a forbidden-data list, a cleanup list. |
| One-time codes and tokens end up in logs | **Secret hygiene.** OTPs pass through a human handoff hook, are never stored or repeated, and are blacked out in evidence. |
| Screenshots of a single-page app show an empty shell | **SPA-grade capture.** Headless full-page screenshot + rendered DOM + redacted network log + string hit counts (`tools/capture_spa.py`). |
| A report full of file names that nobody can read | **Annotated evidence and a real report.** Marked-up copies of screenshots (`tools/annotate_image.py`, kept out of `EVID/` and traced to the original's hash) and one HTML/PDF run report with verdicts and images (`tools/render_report.py`). |
| Is the grader itself any good? | **Canaries.** Known-answer cases, with the answers held only by the Tester, measure Verifier accuracy. |

## What's in the box

**Core** is all you need for a first verdict. **Add later** parts are there when you need them; ignore them until then.

| Part | What it is | |
|---|---|---|
| `docs/` 01, 03, 04 | The method: overview, verdicts and adjudication, evidence standards | Core |
| `skills/run-test`, `skills/verify-test-run` | The Tester and Verifier procedures | Core |
| `tools/` `validate.py`, `new_run.py`, `manifest.py` | Check files, scaffold a run, hash evidence | Core |
| `templates/` | Test case (`test-case.min.yaml` is the smallest), PLAN, RPT, LOG, VRF, ADJ, bug report, registers | Core: the test case and run files. Add later: the rest |
| `docs/` 02, 05-09 | Roles, guardrails, severity and alerting, run lifecycle, storage backends, glossary | Add later |
| `skills/` the other three | The shared method, design test cases, investigate findings | Add later |
| `tools/` the other scripts | `capture_spa.py`, `redact_image.py`, `annotate_image.py`, `render_report.py`, `current_verdicts.py`, `export_junit.py`, `alert.py`, `set_copyright.py` | Add later |
| `schemas/` | JSON Schema for config, test case, run, verdict, bug, manifest, annotations, adapter (used by `validate.py`) | Core, behind the scenes |
| `adapters/` | App-adapter spec + examples: web (Playwright), REST API, read-only DB check | Add later |
| `examples/` | "Acme Bookings": a fictional app with config, 3 test cases, and a completed run | Add later: read it to see a full run |
| `integrations/` | Plain Python, Claude (a Claude Code plugin: subagents, role guard hook, human-hooks MCP server), OpenAI Agents SDK, LangGraph, CrewAI, CI (GitHub Actions) | Add later |
| `.claude-plugin/` | Claude Code plugin and marketplace manifests (`/plugin install lodgetesting@lodgecompliance`) | Add later |

## Smallest possible run

Five commands, no config file, no adapter. Evidence is whatever file proves the check (a screenshot, an API response, a log excerpt).

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -r tools/requirements.txt
mkdir -p my-testing/cases && cp templates/test-case.min.yaml my-testing/cases/FUN-001.yaml   # then edit it
python tools/new_run.py --root my-testing/runs --cases-dir my-testing/cases --cases FUN-001  # prints the RUN_ID
python tools/manifest.py add my-testing/runs/<RUN_ID>/EVID/FUN-001_AC01_confirmation.png     # after saving it there
python tools/validate.py my-testing/runs/<RUN_ID>                                           # after writing the verdict file
```

The verdict file is `my-testing/runs/<RUN_ID>/VERIFIER/verdicts.json`:

```json
{
  "run_id": "<RUN_ID>",
  "grader_role": "verifier",
  "grader": "your name or agent",
  "pass_label": "First grading",
  "graded_at": "2027-01-15T10:00:00+00:00",
  "blind": true,
  "grades": [
    { "criterion_id": "FUN-001-AC01", "verdict": "pass", "evidence": ["FUN-001_AC01_confirmation.png"] }
  ]
}
```

A verdict is `pass`, `fail` or `indeterminate` (add `"reason": "evidence_missing"` or another reason from [docs/03](docs/03-verdicts-and-adjudication.md)). A `pass` must cite evidence.

## Quick start (10 minutes)

```bash
git clone <your-fork-url> LodgeTesting && cd LodgeTesting
python3 -m venv .venv && . .venv/bin/activate
pip install -r tools/requirements.txt
python -m playwright install chromium        # only needed for capture_spa.py

# 1. Check the bundled example passes validation
python tools/validate.py examples/acme-bookings

# 2. OPTIONAL, when you add agents or guardrails: copy the config template and describe YOUR app.
#    A first verdict needs neither the config nor an adapter (see "Smallest possible run").
mkdir -p my-testing && cp templates/oe.config.yaml my-testing/oe.config.yaml
$EDITOR my-testing/oe.config.yaml           # app, environments, test-account policy, guardrails, storage

# 3. Write a test case (or have your Tester agent do it with skills/design-test-case)
mkdir -p my-testing/cases && cp templates/test-case.yaml my-testing/cases/FUN-001.yaml
python tools/validate.py my-testing/cases/FUN-001.yaml

# 4. Scaffold a run (add --config my-testing/oe.config.yaml if you made one)
python tools/new_run.py --root my-testing/runs --cases-dir my-testing/cases --cases FUN-001 --type O

# 5. Capture evidence for a web page (example)
python tools/capture_spa.py https://example.com --out my-testing/runs/<RUN_ID>/EVID \
       --prefix FUN-001_AC01_home --expect "Example Domain" --forbid "Internal Server Error"

# 6. Hand EVID/ + the acceptance criteria to your Verifier agent (skills/verify-test-run)
python tools/validate.py my-testing/runs/<RUN_ID>

# 7. Mark up the screenshot behind a fail (a copy, outside EVID/), then build the report
python tools/annotate_image.py my-testing/runs/<RUN_ID>/EVID/FUN-001_AC01_home_fullpage.png \
       --out my-testing/runs/<RUN_ID>/TESTER/annotated --role tester --criterion FUN-001-AC01 \
       --from-boxes my-testing/runs/<RUN_ID>/EVID/FUN-001_AC01_home_boxes.json --select all
python tools/render_report.py my-testing/runs/<RUN_ID> --pdf      # after the Verifier's grades: REPORT/report.html
```

Then load the skills into your agent system. See [integrations/](integrations/README.md).

## How a run flows

```
 Human owner ──context, guardrails, OTPs, send approvals──┐
                                                          ▼
 design-test-case ─► test library (cases + ACs) ─► run-test (Tester)
                                                    │  PLAN → execute → EVID/ (raw evidence, manifest)
                                                    │  LOG (append-only) → RPT (Tester verdicts, self-graded)
                                                    ▼
                                    hand-off: Run ID + EVID/ + ACs   (no verdicts, no TESTER/)
                                                    ▼
                                    verify-test-run (Verifier, blind) → VRF
                                                    │ compare
                               agree ◄──────────────┴──────────────► split → Adjudicator (fresh context) → ADJ
                                                    ▼
                         accepted result → Runs register, Bug register, alerts (Critical only)
                                                    ▼
                         render_report → REPORT/report.html (+ PDF): verdicts, screenshots, annotated copies
                                                    ▼
                         investigate-finding (bugs, splits, flaky cases, canary drops) → improvements
```

## Plugging in your application

Optional for a first run. When you want agents to sign in, handle one-time codes or clean up fixtures, write an `adapter.yaml` ([spec](adapters/SPEC.md)) that tells agents and tools:

- base URLs per environment and which hosts are in scope
- how test accounts sign in (password from a vault, SSO test tenant, API key, magic link)
- the **OTP handoff hook**: how a code gets from a human to the agent without being stored
- whether payments are sandboxed, and how to prove it (for example a test-mode badge or a test key prefix)
- fixture create and cleanup hooks (how to make a fresh record when a test consumes state)
- forbidden-data rules (patterns and real-customer identifiers the agent must never touch)

## Using with your agent system

The skills are plain Markdown with YAML front matter (`name`, `description`). That's the Anthropic Agent Skills format, so Claude Code and the Claude Agent SDK can load them directly. Any other system can paste them into a system prompt or tool description:

| System | Guide |
|---|---|
| No framework (any LLM API + Python) | [integrations/plain-python](integrations/plain-python/README.md) |
| Claude Code / Claude Agent SDK | [integrations/claude](integrations/claude/README.md): install the plugin with `/plugin marketplace add lodgecompliance/LodgeTesting` then `/plugin install lodgetesting@lodgecompliance` |
| OpenAI Agents SDK | [integrations/openai-agents](integrations/openai-agents/README.md) |
| LangGraph | [integrations/langgraph](integrations/langgraph/README.md) |
| CrewAI | [integrations/crewai](integrations/crewai/README.md) |
| Scheduled suites in CI | [integrations/ci](integrations/ci/README.md) |
| Humans | Follow the same skills by hand. They are written as checklists. |

## Attribution

This framework adapts **Outcome Engineering** v0.1.0 by Tokunbo Elegbe and contributors (Apache-2.0) for software testing. See [NOTICE](NOTICE).

## Project metadata and copyright

`project.yaml` is the single source of truth for the project name and the copyright holder (`project.copyright_holder`). To change the holder, run one command:

```bash
python tools/set_copyright.py --holder "New Holder" --year 2027   # --year is optional
```

It updates `project.yaml`, the NOTICE copyright line and the README footer. `python tools/set_copyright.py --check` (and `python tools/validate.py .`) reports any location that's out of sync. `--sync` regenerates them from `project.yaml`. The upstream credit to Tokunbo Elegbe's *Outcome Engineering* in NOTICE is never changed.

## License

[Apache License 2.0](LICENSE). See [NOTICE](NOTICE) for attribution.

---

Copyright 2026 Lodge Compliance. Licensed under the Apache License, Version 2.0.
