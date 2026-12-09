#!/usr/bin/env python3
"""Run one LodgeTesting role headless with Claude Code, for CI.

  # tester job: execute a scaffolded run
  python run_with_claude.py tester   --run runs/<RUN_ID> --lt oe
  # verifier job (separate runner holding only cases/, oe.config.yaml and runs/<RUN_ID>/EVID)
  python run_with_claude.py verifier --run runs/<RUN_ID> --lt oe --model <a different model>
  # compare job, only for criteria that split
  python run_with_claude.py adjudicator --run runs/<RUN_ID> --lt oe --criteria FUN-002-AC03

Each call is a fresh Claude Code session (`claude -p`) started as the plugin's lt-<role> agent, with
LODGETESTING_ROLE set so the role guard applies, and the LodgeTesting plugin loaded from --lt.
Needs the Claude Code CLI and ANTHROPIC_API_KEY (or your provider's settings) in the environment.
--dry-run prints the command instead of running it.

Unattended runs have no human: cases with human_touchpoints must already be filtered out
(proven_cases.py). The human-hooks MCP server refuses quietly without a client dialog.
"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

PROMPTS = {
    "tester": ("Execute run {run_id} with the run-test skill. LodgeTesting tools are at {lt}/tools. This is an unattended "
               "scheduled suite: no human is online, so any step needing a one-time code, a send or a staff exception is "
               "indeterminate (needs_human_input). Capture evidence, log, self-grade, annotate every fail and indeterminate "
               "into TESTER/annotated, run validate.py on the run, and reply with the hand-off only."),
    "verifier": ("Grade run {run_id} blind with the verify-test-run skill, sections 1 to 5 only. LodgeTesting tools are at "
                 "{lt}/tools. Open only cases/, oe.config.yaml and runs/{run_id}/EVID. Write VERIFIER/VRF.md and "
                 "VERIFIER/verdicts.json, then stop."),
    "adjudicator": ("Adjudicate run {run_id}, criteria {criteria}, blind. LodgeTesting tools are at {lt}/tools. Write "
                    "VERIFIER/ADJ.md and VERIFIER/verdicts_adjudicator.json."),
}
TOOLS = {"tester": "Read,Write,Edit,Glob,Grep,Bash,mcp__plugin_lodgetesting_human-hooks__request_otp,"
                   "mcp__plugin_lodgetesting_human-hooks__request_send_approval",
         "verifier": "Read,Write,Glob,Grep,Bash", "adjudicator": "Read,Write,Glob,Grep,Bash"}


def build(role: str, run: Path, lt: Path, model: str | None, criteria: list[str], extra: list[str]) -> list[str]:
    prompt = PROMPTS[role].format(run_id=run.name, lt=lt.resolve(), criteria=", ".join(criteria) or "(none)")
    cmd = ["claude", "-p", prompt, "--plugin-dir", str(lt.resolve()), "--agent", f"lodgetesting:lt-{role}",
           "--allowedTools", TOOLS[role], "--permission-mode", "acceptEdits", "--output-format", "json"]
    if model:
        cmd += ["--model", model]
    return cmd + extra


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("role", choices=list(PROMPTS))
    ap.add_argument("--run", type=Path, required=True)
    ap.add_argument("--lt", type=Path, required=True, help="LodgeTesting checkout (the plugin root)")
    ap.add_argument("--model", help="model for this role; give the Verifier a different one from the Tester")
    ap.add_argument("--criteria", nargs="*", default=[])
    ap.add_argument("--dry-run", action="store_true")
    a, extra = ap.parse_known_args(argv)   # anything unknown (after --) goes to claude
    if a.role == "adjudicator" and not a.criteria:
        ap.error("the adjudicator needs --criteria")
    if a.role in ("verifier", "adjudicator") and (a.run / "TESTER").exists():
        print(f"refusing: {a.run}/TESTER is on this machine; the {a.role} must run where only EVID/ exists", file=sys.stderr)
        return 2
    cmd = build(a.role, a.run, a.lt, a.model, a.criteria, [x for x in extra if x != "--"])
    if a.dry_run:
        print(shlex.join(cmd))
        return 0
    if not shutil.which("claude"):
        print("Claude Code CLI not found: npm install -g @anthropic-ai/claude-code", file=sys.stderr)
        return 2
    env = {**os.environ, "LODGETESTING_ROLE": a.role}
    r = subprocess.run(cmd, env=env, text=True, capture_output=True)
    try:
        out = json.loads(r.stdout)
        print(out.get("result", r.stdout))
    except json.JSONDecodeError:
        print(r.stdout)
    if r.returncode:
        print(r.stderr, file=sys.stderr)
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
