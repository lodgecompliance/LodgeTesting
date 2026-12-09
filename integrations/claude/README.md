# Claude Code and the Claude Agent SDK

LodgeTesting ships as a **Claude Code plugin**. It bundles everything a Claude-run test cycle needs:

| Part | Where | What it does |
|---|---|---|
| The five skills | `skills/` (repo root) | The method, `design-test-case`, `run-test`, `verify-test-run`, `investigate-finding` |
| `test-cycle` skill | `integrations/claude/skills/test-cycle/` | The orchestrator: scaffold → Tester → blind Verifier → compare → Adjudicator → report |
| Three subagents | `integrations/claude/agents/` | `lt-tester`, `lt-verifier` (blind, different model by default), `lt-adjudicator` (fresh, blind) |
| Role guard hook | `integrations/claude/hooks/` | PreToolUse hook that keeps the Verifier and Adjudicator out of `TESTER/`, `REPORT/`, the registers and the canary key, keeps `EVID/` append-only, and keeps everyone out of the one-time-code handoff folder |
| Human hooks MCP server | `integrations/claude/mcp/human_hooks_server.py` | `request_otp` (returns a handle, never the code), `request_send_approval`, `check_send_approval` |

## Install

```text
/plugin marketplace add lodgecompliance/LodgeTesting
/plugin install lodgetesting@lodgecompliance
```

Or load a checkout for one session: `claude --plugin-dir path/to/LodgeTesting`. The skills show up as
`/lodgetesting:run-test`, `/lodgetesting:test-cycle` and so on, the agents as `lodgetesting:lt-tester`,
`lodgetesting:lt-verifier` and `lodgetesting:lt-adjudicator`. The MCP server needs only `python3`;
the tools need `pip install -r tools/requirements.txt` (and `python -m playwright install chromium` for screenshots).

Then, in your QA project (cases, `oe.config.yaml`, `adapter.yaml`, `runs/`):

> Run the LodgeTesting test cycle for FUN-001 and FUN-002.

`test-cycle` scaffolds the run, delegates execution to `lt-tester`, hands only the run ID and criteria to
`lt-verifier`, compares the grades itself, starts a fresh `lt-adjudicator` for splits, and builds
`REPORT/report.html` (annotated screenshots, final verdicts, bugs). See [the skill](skills/test-cycle/SKILL.md).

## How the roles stay apart

| | Subagents in one session | Separate sessions / workspaces | CI (three runners) |
|---|---|---|---|
| Fresh context | yes (each subagent starts empty) | yes | yes |
| Different model | `model:` in the agent file | `--model` | `VERIFIER_MODEL` |
| Verifier can't read `TESTER/` | role guard hook (a check on each tool call) | **not on disk** | **not on disk** |
| Good for | learning, development, quick checks | results you rely on | scheduled suites |

The role guard reads the hook input's `agent_type` (`lt-verifier`, ...), the `LODGETESTING_ROLE` environment
variable, or a `.lodgetesting-role` file in the working folder. It is defence in depth: a creative shell
command can still get around a text check, and every blocked attempt is logged to
`.lodgetesting/guard-events.jsonl` so you can investigate it. For results you rely on, run the Verifier where
`TESTER/` doesn't exist:

```bash
mkdir -p ../acme-qa-verifier/runs/$RUN && cp -r cases oe.config.yaml ../acme-qa-verifier/
cp -r runs/$RUN/EVID ../acme-qa-verifier/runs/$RUN/ && mkdir ../acme-qa-verifier/runs/$RUN/VERIFIER
cd ../acme-qa-verifier && LODGETESTING_ROLE=verifier claude --agent lodgetesting:lt-verifier --model sonnet
# copy VERIFIER/ back, then compare and adjudicate in the main workspace
```

The subagent's `model:` defaults are `inherit` (Tester), `sonnet` (Verifier) and `opus` (Adjudicator).
If your main session already runs the Verifier's model, change one of them: graders that share a model
share blind spots (docs/02).

Add `.lodgetesting/` to your QA project's `.gitignore`: it holds the role-guard log and the approval log.

## One-time codes and send approvals

The `human-hooks` MCP server asks the **human** through the client's dialog (MCP elicitation):

- `request_otp(purpose, account_role)` → `{"status": "ready", "handle": "otp-…"}`. The code goes into a private,
  short-lived file (mode 0600 in a 0700 folder; `LODGETESTING_OTP_DIR`, TTL `LODGETESTING_OTP_TTL`, default 180 s).
  The agent passes the handle to the adapter, which reads it once and deletes it:

  ```python
  from oe_adapter import AppAdapter, handoff_otp_provider
  app = AppAdapter.from_files("adapter.yaml", otp_provider=handoff_otp_provider(handle))
  ```

  Without a dialog the tool returns a command for the human to run in their own terminal
  (`human_hooks_server.py --provide <handle>`, hidden input).
- `request_send_approval(recipient, summary)` → `{"approved": true|false, ...}`. Every decision is appended to
  `.lodgetesting/approvals.jsonl` (no codes). Without a dialog it returns `pending` plus `--approve <id>` /
  `--decline <id>` for the human, and `check_send_approval` reads the answer. It never approves on its own.

## Claude Agent SDK (Python)

```python
import asyncio
from claude_agent_sdk import query, ClaudeAgentOptions

LT = "/opt/LodgeTesting"
PLUGIN = [{"type": "local", "path": LT}]          # skills, agents, role guard, human-hooks MCP server
TESTER = ClaudeAgentOptions(cwd="/work/acme-qa", plugins=PLUGIN, env={"LODGETESTING_ROLE": "tester"},
                            allowed_tools=["Skill", "Read", "Write", "Bash"])
VERIFIER = ClaudeAgentOptions(cwd="/work/acme-qa-verifier", plugins=PLUGIN, model="sonnet",   # no TESTER/ in this folder
                              env={"LODGETESTING_ROLE": "verifier"}, allowed_tools=["Skill", "Read", "Write", "Bash"])

async def main(run_id):
    async for _ in query(prompt=f"Execute {run_id} with the run-test skill. Tools at {LT}/tools. Hand-off only.", options=TESTER):
        pass
    # copy runs/<id>/EVID and cases/ into the Verifier workspace here (rsync, object store, ...)
    async for _ in query(prompt=f"Grade {run_id} blind with verify-test-run, sections 1-5 only.", options=VERIFIER):
        pass
    # splits: a NEW query() in a fresh workspace with env LODGETESTING_ROLE=adjudicator is a fresh-context adjudicator

asyncio.run(main("ACME-RUN-20270102-01-O"))
```

`LODGETESTING_ROLE` is what the role guard reads in an SDK session. Check the SDK docs for the current option names (`plugins`, `env`, `model`); the pattern doesn't depend on them.

## Headless and CI

`integrations/ci/scripts/run_with_claude.py tester|verifier|adjudicator --run runs/<id> --lt <LodgeTesting>`
starts one `claude -p` session per role with the plugin loaded, the right `lt-*` agent and `LODGETESTING_ROLE` set.
It refuses to start a Verifier or Adjudicator where `TESTER/` is on disk. The GitHub Actions template
([../ci/scheduled-suite.yml](../ci/scheduled-suite.yml)) runs each role on its own runner and publishes the
annotated report and JUnit XML.

## Without the plugin

Copy the folders into your project instead: `skills/*` and `integrations/claude/skills/*` into `.claude/skills/`,
`integrations/claude/agents/*` into `.claude/agents/`, and add the hook to `.claude/settings.json` (the `deny` rules belong only in the **Verifier's** workspace settings, since the Tester and the orchestrator need `TESTER/`):

```json
{
  "hooks": { "PreToolUse": [ { "matcher": "Read|Edit|MultiEdit|Write|NotebookEdit|Grep|Glob|LS|Bash",
    "hooks": [ { "type": "command", "command": "python3", "args": ["path/to/LodgeTesting/integrations/claude/hooks/role_guard.py"] } ] } ] }
}
```

Verifier workspace only: `{ "permissions": { "deny": ["Read(runs/*/TESTER/**)", "Read(runs/*/REPORT/**)", "Read(**/canary-key*)"] } }`

Register the MCP server in `.mcp.json`:
`{"mcpServers": {"human-hooks": {"command": "python3", "args": ["path/to/LodgeTesting/integrations/claude/mcp/human_hooks_server.py"]}}}`.
Agents copied this way are named `lt-tester` etc. (no `lodgetesting:` prefix); the role guard accepts both.
