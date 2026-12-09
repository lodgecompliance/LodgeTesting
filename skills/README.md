# Skills

Plain-Markdown instructions any LLM agent, or human, can follow. Each skill is a folder with a `SKILL.md` that starts with YAML front matter:

```yaml
---
name: run-test
description: Use when ...
---
```

| Skill | Who | Mode | Core / Add later |
|---|---|---|---|
| [`outcome-engineering-testing`](outcome-engineering-testing/SKILL.md) | everyone, loaded first | shared method | Add later |
| [`design-test-case`](design-test-case/SKILL.md) | Tester | Capability | Add later |
| [`run-test`](run-test/SKILL.md) | Tester | Task | **Core** |
| [`verify-test-run`](verify-test-run/SKILL.md) | Verifier (+ Adjudicator) | Task | **Core** |
| [`investigate-finding`](investigate-finding/SKILL.md) | Tester or a separate auditor | Audit | Add later |
| [`test-cycle`](../integrations/claude/skills/test-cycle/SKILL.md) | Orchestrator (Claude Code only; ships with the plugin) | runs the others | Add later |

**Core** skills are all a first verdict needs. The others add test-case design, audits and the shared method detail; load them when you want them.

## Loading them in different systems

- **Claude Code / Claude Agent SDK (Anthropic Agent Skills):** install the LodgeTesting plugin (`/plugin marketplace add lodgecompliance/LodgeTesting`, then `/plugin install lodgetesting@lodgecompliance`), or copy each folder into `.claude/skills/` (project) or `~/.claude/skills/` (user). The front matter is already compatible. See [integrations/claude](../integrations/claude/README.md).
- **OpenAI Agents SDK:** put the shared method and the role skill into the agent's `instructions`, or load them on demand through a `load_skill(name)` function tool. See [integrations/openai-agents](../integrations/openai-agents/README.md).
- **LangGraph / LangChain:** load the skill text into each node's system message. Tester and Verifier are separate nodes with separate state keys, so the Verifier's state never holds Tester verdicts. See [integrations/langgraph](../integrations/langgraph/README.md).
- **CrewAI:** use the skill text as each Agent's `backstory`/`goal`, and the checklists as Task descriptions. See [integrations/crewai](../integrations/crewai/README.md).
- **Any other LLM:** concatenate `outcome-engineering-testing/SKILL.md` + the role skill + your `oe.config.yaml` into the system prompt. `tools/` provides the deterministic parts.
- **Humans:** the skills are numbered checklists. Follow them by hand.

## Rules for editing skills
- Bump the `Version` line and add a changelog row (`<PREFIX>-CHG-NNNN`: date, component, old/new version, summary, reason, changed by).
- Any edit that **loosens a guardrail** needs the human owner's written authorization first.
- Keep project-specific values out of skills. They belong in `oe.config.yaml` and the adapter.
