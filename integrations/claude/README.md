# Claude Code and the Claude Agent SDK

The skills already use the Agent Skills layout (a folder with `SKILL.md` and `name`/`description` front matter).

## Claude Code
```bash
mkdir -p .claude/skills
for s in outcome-engineering-testing design-test-case run-test verify-test-run investigate-finding; do
  cp -r path/to/oe-testing-framework/skills/$s .claude/skills/
done
```
Claude loads a skill when its description matches the task ("run the ACME-CTX-0001 test context…").

**Separation in Claude Code:** run the Verifier in a **separate session**, ideally a separate checkout or container that holds only `cases/` and `runs/<id>/EVID` + `VERIFIER/`, so `TESTER/` isn't on disk. Add a deny rule in `.claude/settings.json` for the Verifier workspace:
```json
{ "permissions": { "deny": ["Read(runs/*/TESTER/**)", "Read(**/canary-key*)"] } }
```

## Claude Agent SDK (Python)
```python
import asyncio
from claude_agent_sdk import query, ClaudeAgentOptions

TESTER = ClaudeAgentOptions(
    cwd="/work/acme-qa",                       # contains .claude/skills/, oe.config.yaml, cases/, runs/
    setting_sources=["project"],               # load project skills from .claude/skills
    allowed_tools=["Skill", "Read", "Write", "Bash"],
)
VERIFIER = ClaudeAgentOptions(
    cwd="/work/acme-qa-verifier",              # separate workspace: cases/ + runs/<id>/EVID + VERIFIER only
    setting_sources=["project"],
    allowed_tools=["Skill", "Read", "Write", "Bash"],
)

async def main(run_id):
    async for m in query(prompt=f"Use run-test to execute {run_id}. Hand-off file only, no verdicts.", options=TESTER):
        pass
    # sync EVID/ and cases/ into the Verifier workspace here (rsync, object store, …)
    async for m in query(prompt=f"Use verify-test-run to grade {run_id} blind.", options=VERIFIER):
        pass
    # if splits: start a NEW query() with a fresh workspace for the adjudicator

asyncio.run(main("ACME-RUN-20270102-01-O"))
```
Each `query()` call is a fresh session, so a new call is a fresh-context adjudicator. Check the SDK docs for the current option names. The pattern doesn't depend on them.

## OTP and approvals
Expose the adapter hooks as tools (for example an MCP server with `request_otp_and_fill(selector)` and `request_send_approval(recipient, summary)`). Have the tool fill the code itself and return only "filled", so the code never appears in the transcript.
