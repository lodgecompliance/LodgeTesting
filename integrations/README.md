# Integrations

Every integration has to keep the same **four invariants**, whatever the framework:

1. **Separate contexts.** The Tester and the Verifier are different agent instances: different sessions, different message histories. Never one agent switching hats.
2. **Information separation.** The Verifier and Adjudicator get only the ACs and `EVID/` (`oe_loop.verifier_packet`). Never `TESTER/`, the canary key, or another grader's verdict.
3. **A fresh adjudicator.** A *new* instance with no history, started only for splits.
4. **Humans in the loop through tools, not prompts.** OTPs and send approvals go through adapter hooks (`request_otp`, `approve_send`) that call a human. OTP codes go straight into the field and never enter model context. (Claude Code: the plugin's `human-hooks` MCP server does this for you.)

Every integration can also use the framework-neutral reporting tools: `tools/annotate_image.py` for marked-up copies of screenshots (each role writes only to its own folder, which stays behind the same walls as its grades) and `tools/render_report.py` for the HTML/PDF run report after verification ([docs/04](../docs/04-evidence-standards.md#annotated-copies-for-people-not-for-grading)).

The config (`oe.config.yaml`) and the adapter are **not needed for a first verdict**: see the [smallest possible run](../README.md#smallest-possible-run). Add them when you add agents or guardrails; these guides assume you have.

| Guide | Use when |
|---|---|
| [plain-python](plain-python/README.md) | Any LLM API, no framework. Includes the deterministic glue (`oe_loop.py`) the other integrations reuse |
| [claude](claude/README.md) | Claude Code or the Claude Agent SDK: an installable plugin with Tester/Verifier/Adjudicator subagents, a `test-cycle` orchestrator skill, a role guard hook and a human-hooks MCP server |
| [openai-agents](openai-agents/README.md) | OpenAI Agents SDK |
| [langgraph](langgraph/README.md) | LangGraph state machines |
| [crewai](crewai/README.md) | CrewAI crews |
| [ci](ci/README.md) | Scheduled suites in GitHub Actions (or any CI): one runner per role, Claude Code agents via `scripts/run_with_claude.py`, annotated report + JUnit |
