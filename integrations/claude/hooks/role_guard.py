#!/usr/bin/env python3
"""LodgeTesting role guard: a Claude Code PreToolUse hook that keeps the roles apart on disk.

Claude Code runs it before each file or shell tool call and passes the call as JSON on stdin.
The hook decides from the ROLE of whoever is calling:

  role                  where it comes from (first match wins)
  lt-tester / lt-verifier / lt-adjudicator subagent   the hook input's agent_type
  tester | verifier | adjudicator                     env LODGETESTING_ROLE (separate sessions, CI)
  tester | verifier | adjudicator                     a .lodgetesting-role file in the working dir
  (none)                                              the orchestrating main session

Rules (a denied call gets a reason back, and is logged to .lodgetesting/guard-events.jsonl):
  everyone      no access to the one-time-code handoff folder; no Edit/MultiEdit of EVID/ files,
                no Write over an existing EVID/ file (evidence is append-only)
  tester        no writes into VERIFIER/
  verifier      no TESTER/, REPORT/, registers/ or canary key, before or after grading
                (the orchestrator, not the Verifier, compares grades)
  adjudicator   everything the verifier can't, plus no VERIFIER/ except its own outputs
                (VERIFIER/ADJ.md, VERIFIER/verdicts_adjudicator.json, VERIFIER/annotated_adjudicator/)

This is defence in depth, not isolation: a determined shell command can still find a way
around a text check. For results you rely on, give the Verifier its own workspace with no
TESTER/ on disk (see integrations/claude/README.md). Standard library only.
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROLES = ("tester", "verifier", "adjudicator")
FILE_TOOLS = {"Read", "Edit", "MultiEdit", "Write", "NotebookEdit", "Grep", "Glob", "LS", "Bash"}
TESTER_RE = re.compile(r"(?<![A-Za-z0-9_])TESTER(?:[/\\*]|$|[\"'\s])")
VERIFIER_PATH_RE = re.compile(r"(?<![A-Za-z0-9_])VERIFIER[/\\]([^\s\"'|;&<>]*)")
VERIFIER_BARE_RE = re.compile(r"(?<![A-Za-z0-9_])VERIFIER(?![/\\A-Za-z0-9_])")
ADJ_ALLOWED = re.compile(r"^(ADJ\.md|verdicts_adjudicator\.json|annotated_adjudicator(?:[/\\].*)?)$")
CANARY_RE = re.compile(r"(?i)canary[-_ ]?key")
REPORT_RE = re.compile(r"(?<![A-Za-z0-9_])REPORT[/\\]")
REGISTERS_RE = re.compile(r"(?<![A-Za-z0-9_])registers[/\\]")
EVID_RE = re.compile(r"(?<![A-Za-z0-9_])EVID[/\\]")


def otp_dir() -> str:
    return os.environ.get("LODGETESTING_OTP_DIR") or os.path.join(tempfile.gettempdir(), f"lodgetesting-otp-{os.getuid() if hasattr(os, 'getuid') else 'user'}")


def role_of(event: dict) -> str | None:
    agent = str(event.get("agent_type") or "")
    for r in ROLES:
        if agent == f"lt-{r}" or agent.endswith(f":lt-{r}"):
            return r
    env = os.environ.get("LODGETESTING_ROLE", "").strip().lower()
    if env in ROLES:
        return env
    cwd = Path(event.get("cwd") or os.getcwd())
    marker = cwd / ".lodgetesting-role"
    if marker.is_file():
        first = marker.read_text(encoding="utf-8", errors="ignore").strip().splitlines()
        if first and first[0].strip().lower() in ROLES:
            return first[0].strip().lower()
    return None


def decide(event: dict) -> str | None:
    """Return a denial reason, or None to let the normal permission flow continue."""
    tool = event.get("tool_name", "")
    if tool not in FILE_TOOLS:
        return None
    ti = event.get("tool_input") or {}
    text = json.dumps(ti, ensure_ascii=False)
    od = otp_dir()
    if od and (od in text or "lodgetesting-otp" in text):
        return "The one-time-code handoff folder is off-limits to every agent. Pass the handle to the adapter instead."
    path = str(ti.get("file_path") or ti.get("notebook_path") or "")
    if EVID_RE.search(path):
        if tool in ("Edit", "MultiEdit", "NotebookEdit"):
            return "Evidence in EVID/ is never edited. Capture a new file (with a pass label) instead."
        if tool == "Write" and Path(path).exists():
            return "This EVID/ file already exists; evidence is never overwritten. Save a new file instead."
    role = role_of(event)
    if role == "tester":
        if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit") and VERIFIER_PATH_RE.search(path):
            return "The Tester never writes in VERIFIER/."
        return None
    if role in ("verifier", "adjudicator"):
        if TESTER_RE.search(text):
            return f"The {role} grades blind: TESTER/ (plan, log, report, run.json, annotations) is off-limits."
        if CANARY_RE.search(text):
            return f"The {role} never sees the canary key."
        if REPORT_RE.search(text):
            return f"REPORT/ shows the Tester's grades, so the {role} can't open it."
        if REGISTERS_RE.search(text):
            return f"The registers hold Tester verdicts and severities; the orchestrator fills them, not the {role}."
    if role == "adjudicator":
        if VERIFIER_BARE_RE.search(text):
            return "The adjudicator gets only the criteria and EVID/, never the Verifier's folder."
        for m in VERIFIER_PATH_RE.finditer(text):
            if not ADJ_ALLOWED.match(m.group(1)):
                return ("The adjudicator gets only the criteria and EVID/. In VERIFIER/ it may write only ADJ.md, "
                        "verdicts_adjudicator.json and annotated_adjudicator/.")
    return None


def log_event(event: dict, reason: str) -> None:
    base = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or ".")
    try:
        d = base / ".lodgetesting"
        d.mkdir(exist_ok=True)
        snippet = json.dumps(event.get("tool_input") or {}, ensure_ascii=False)[:240]
        with (d / "guard-events.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"tool": event.get("tool_name"), "agent_type": event.get("agent_type"),
                                 "role": role_of(event), "reason": reason, "input_excerpt": snippet}) + "\n")
    except OSError:
        pass


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except Exception:  # noqa: BLE001 - unreadable input: fail closed for the risky roles
        if os.environ.get("LODGETESTING_ROLE", "").lower() in ("verifier", "adjudicator"):
            print("LodgeTesting role guard could not read the tool call; blocked.", file=sys.stderr)
            return 2
        return 0
    reason = decide(event)
    if reason:
        log_event(event, reason)
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": f"LodgeTesting role guard: {reason}"}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
