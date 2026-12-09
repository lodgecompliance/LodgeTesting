import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from conftest import EXAMPLE, ROOT

CLAUDE = ROOT / "integrations" / "claude"
GUARD = CLAUDE / "hooks" / "role_guard.py"
MCP = CLAUDE / "mcp" / "human_hooks_server.py"
CI = ROOT / "integrations" / "ci" / "scripts"


def guard(tool, tool_input, agent_type=None, env_role=None, cwd=None, tmp=None):
    ev = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": tool_input, "cwd": str(cwd or tmp or ROOT)}
    if agent_type:
        ev["agent_type"] = agent_type
    env = {k: v for k, v in os.environ.items() if k != "LODGETESTING_ROLE"}
    if env_role:
        env["LODGETESTING_ROLE"] = env_role
    if tmp:
        env["CLAUDE_PROJECT_DIR"] = str(tmp)
    r = subprocess.run([sys.executable, str(GUARD)], input=json.dumps(ev), capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"] if r.stdout.strip() else None


def test_verifier_is_kept_out_of_tester_material(tmp_path):
    for tool, ti in [("Read", {"file_path": "runs/X/TESTER/run.json"}), ("Bash", {"command": "cat runs/X/TESTER/RPT.md"}),
                     ("Glob", {"pattern": "runs/*/TESTER/**"}), ("Grep", {"pattern": "fail", "path": "runs/X/REPORT/"}),
                     ("Read", {"file_path": "qa/canary-key.yaml"}), ("Read", {"file_path": "registers/bugs.csv"})]:
        assert guard(tool, ti, agent_type="lodgetesting:lt-verifier", tmp=tmp_path), (tool, ti)
    assert guard("Read", {"file_path": "runs/X/EVID/manifest.json"}, agent_type="lodgetesting:lt-verifier", tmp=tmp_path) is None
    assert guard("Write", {"file_path": "runs/X/VERIFIER/verdicts.json", "content": "{}"}, env_role="verifier", tmp=tmp_path) is None
    log = (tmp_path / ".lodgetesting" / "guard-events.jsonl").read_text().splitlines()
    assert len(log) == 6 and json.loads(log[0])["role"] == "verifier"


def test_adjudicator_sees_only_its_own_verifier_outputs(tmp_path):
    a = "lt-adjudicator"
    assert guard("Read", {"file_path": "runs/X/VERIFIER/verdicts.json"}, agent_type=a, tmp=tmp_path)
    assert guard("Read", {"file_path": "runs/X/VERIFIER/VRF.md"}, agent_type=a, tmp=tmp_path)
    assert guard("Bash", {"command": "ls runs/X/VERIFIER"}, agent_type=a, tmp=tmp_path)
    assert guard("Write", {"file_path": "runs/X/VERIFIER/ADJ.md", "content": "x"}, agent_type=a, tmp=tmp_path) is None
    assert guard("Write", {"file_path": "runs/X/VERIFIER/verdicts_adjudicator.json", "content": "{}"}, agent_type=a, tmp=tmp_path) is None
    assert guard("Bash", {"command": "python tools/annotate_image.py runs/X/EVID/a.png --out runs/X/VERIFIER/annotated_adjudicator --role adjudicator"},
                 agent_type=a, tmp=tmp_path) is None


def test_everyone_rules_evid_append_only_and_otp_folder(tmp_path):
    evid = tmp_path / "runs" / "X" / "EVID"
    evid.mkdir(parents=True)
    (evid / "a.json").write_text("{}")
    assert guard("Edit", {"file_path": str(evid / "a.json"), "old_string": "{", "new_string": "["}, tmp=tmp_path)
    assert guard("Write", {"file_path": str(evid / "a.json"), "content": "x"}, tmp=tmp_path)
    assert guard("Write", {"file_path": str(evid / "b.json"), "content": "x"}, tmp=tmp_path) is None
    assert guard("Bash", {"command": "cat /tmp/lodgetesting-otp-1000/otp-abc.code"}, tmp=tmp_path)
    assert guard("Write", {"file_path": "runs/X/VERIFIER/VRF.md", "content": "x"}, env_role="tester", tmp=tmp_path)
    assert guard("Read", {"file_path": "runs/X/TESTER/run.json"}, env_role="tester", tmp=tmp_path) is None
    (tmp_path / ".lodgetesting-role").write_text("verifier\n")
    assert guard("Read", {"file_path": "runs/X/TESTER/run.json"}, cwd=tmp_path, tmp=tmp_path)
    assert guard("WebFetch", {"url": "https://x.example/TESTER/"}, env_role="verifier", tmp=tmp_path) is None


class Client:
    """Minimal MCP client over stdio for the human-hooks server."""

    def __init__(self, env, elicit=True):
        self.p = subprocess.Popen([sys.executable, str(MCP)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env)
        self.n = 0
        caps = {"elicitation": {}} if elicit else {}
        self.req("initialize", {"protocolVersion": "2025-06-18", "capabilities": caps, "clientInfo": {"name": "t", "version": "1"}})
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def send(self, m):
        self.p.stdin.write(json.dumps(m) + "\n"); self.p.stdin.flush()

    def recv(self):
        return json.loads(self.p.stdout.readline())

    def req(self, method, params, answer=None):
        self.n += 1
        self.send({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params})
        while True:
            m = self.recv()
            if m.get("method") == "elicitation/create":
                self.elicited = m["params"]
                self.send({"jsonrpc": "2.0", "id": m["id"], "result": answer})
                continue
            return m

    def call(self, name, args, answer=None):
        r = self.req("tools/call", {"name": name, "arguments": args}, answer)
        return json.loads(r["result"]["content"][0]["text"])

    def close(self):
        self.p.stdin.close(); self.p.wait(timeout=5)


@pytest.fixture
def mcp_env(tmp_path):
    env = dict(os.environ, LODGETESTING_OTP_DIR=str(tmp_path / "otp"), CLAUDE_PROJECT_DIR=str(tmp_path), LODGETESTING_OTP_TTL="60")
    return env, tmp_path


def test_otp_handoff_never_returns_the_code(mcp_env):
    env, tmp = mcp_env
    c = Client(env)
    tools = {t["name"] for t in c.req("tools/list", {})["result"]["tools"]}
    assert {"request_otp", "request_send_approval", "check_send_approval"} <= tools
    out = c.call("request_otp", {"purpose": "Acme sign-in", "account_role": "customer_test"},
                 answer={"action": "accept", "content": {"code": "482913"}})
    c.close()
    assert out["status"] == "ready" and "482913" not in json.dumps(out)
    assert "482913" not in json.dumps(c.elicited)
    f = tmp / "otp" / f"{out['handle']}.code"
    assert f.is_file() and oct(f.stat().st_mode & 0o777) == "0o600"
    sys.path.insert(0, str(ROOT / "adapters" / "python"))
    os.environ["LODGETESTING_OTP_DIR"] = str(tmp / "otp")
    try:
        from oe_adapter import GuardrailViolation, handoff_otp_provider
        assert handoff_otp_provider(out["handle"])("sign-in") == "482913"
        assert not f.exists()                                           # used once, then gone
        with pytest.raises(GuardrailViolation):
            handoff_otp_provider(out["handle"], wait_s=0.2, poll_s=0.05)("sign-in")
        with pytest.raises(GuardrailViolation):
            handoff_otp_provider("../../etc/passwd")
    finally:
        os.environ.pop("LODGETESTING_OTP_DIR", None)


def test_otp_declined_and_no_dialog_fallback(mcp_env):
    env, tmp = mcp_env
    c = Client(env)
    assert c.call("request_otp", {"purpose": "x"}, answer={"action": "decline"})["status"] == "declined"
    c.close()
    c = Client(env, elicit=False)
    out = c.call("request_otp", {"purpose": "x"})
    c.close()
    assert out["status"] == "waiting_for_human" and "--provide" in out["human_command"]


def test_send_approval_is_logged_and_fails_closed(mcp_env):
    env, tmp = mcp_env
    c = Client(env)
    ok = c.call("request_send_approval", {"recipient": "qa+customer@acme-bookings.example", "summary": "Booking confirmation"},
                answer={"action": "accept", "content": {"approve": True}})
    no = c.call("request_send_approval", {"recipient": "qa+customer@acme-bookings.example", "summary": "Second send"},
                answer={"action": "cancel"})
    chk = c.call("check_send_approval", {"request_id": ok["request_id"]})
    c.close()
    assert ok["approved"] is True and no["approved"] is False and chk["approved"] is True
    log = [json.loads(x) for x in (tmp / ".lodgetesting" / "approvals.jsonl").read_text().splitlines()]
    assert [e["decision"] for e in log] == ["approved", "declined"]
    c = Client(env, elicit=False)
    pend = c.call("request_send_approval", {"recipient": "a@b.example", "summary": "s"})
    assert pend["approved"] is False and pend["status"] == "pending"
    assert c.call("check_send_approval", {"request_id": pend["request_id"]})["status"] == "pending"
    c.close()


def test_proven_cases_selection(tmp_path):
    cases = tmp_path / "cases"
    cases.mkdir()
    (cases / "FUN-010.yaml").write_text("id: FUN-010\nmaturity: proven\n")
    (cases / "FUN-011.yaml").write_text("id: FUN-011\nmaturity: proven\nhuman_touchpoints: [otp]\n")
    (cases / "FUN-012.yaml").write_text("id: FUN-012\nmaturity: draft\nis_canary: true\n")
    (cases / "FUN-013.yaml").write_text("id: FUN-013\nmaturity: draft\n")
    r = subprocess.run([sys.executable, str(CI / "proven_cases.py"), "--cases-dir", cases], capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip() == "FUN-010,FUN-012"
    r = subprocess.run([sys.executable, str(CI / "proven_cases.py"), "--cases-dir", EXAMPLE / "cases"], capture_output=True, text=True)
    assert "FUN-001" not in r.stdout and "FUN-002" not in r.stdout     # both need a human (OTP, sends)


def test_run_with_claude_builds_role_sessions_and_refuses_tester_folder(tmp_path):
    run = tmp_path / "runs" / "ACME-RUN-20270101-01-S"
    (run / "EVID").mkdir(parents=True)
    r = subprocess.run([sys.executable, str(CI / "run_with_claude.py"), "verifier", "--run", run, "--lt", ROOT, "--model", "sonnet", "--dry-run"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and "--agent lodgetesting:lt-verifier" in r.stdout and "--plugin-dir" in r.stdout and "--model sonnet" in r.stdout
    (run / "TESTER").mkdir()
    r = subprocess.run([sys.executable, str(CI / "run_with_claude.py"), "verifier", "--run", run, "--lt", ROOT, "--dry-run"],
                       capture_output=True, text=True)
    assert r.returncode == 2 and "TESTER" in r.stderr


def test_plugin_manifest_points_at_real_files():
    m = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())
    for p in m["agents"] + [m["hooks"]] + m["skills"]:
        assert (ROOT / p).exists(), p
    srv = m["mcpServers"]["human-hooks"]["args"][0].replace("${CLAUDE_PLUGIN_ROOT}/", "")
    assert (ROOT / srv).is_file()
    hooks = json.loads((ROOT / m["hooks"]).read_text())
    cmd = hooks["hooks"]["PreToolUse"][0]["hooks"][0]["args"][0].replace("${CLAUDE_PLUGIN_ROOT}/", "")
    assert (ROOT / cmd).is_file()
    for f in (CLAUDE / "agents").glob("*.md"):
        head = f.read_text().split("---")[1]
        assert f"name: {f.stem}" in head and "description:" in head
    mk = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
    assert mk["plugins"][0]["name"] == m["name"] and mk["plugins"][0]["source"] == "./"
