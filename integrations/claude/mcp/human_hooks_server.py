#!/usr/bin/env python3
"""LodgeTesting human hooks: an MCP server (stdio) for one-time codes and send approvals.

Agents must never see a one-time code, and must never decide on their own to send an email.
This server gives Claude two tools that route both to the human and keep codes out of the model:

  request_otp(purpose, account_role)
      Asks the human for the code (an MCP elicitation dialog in the client). The code goes into
      a private, short-lived handoff file; the tool returns only a HANDLE. The agent passes the
      handle to the adapter (oe_adapter.handoff_otp_provider), which reads the code once,
      deletes the file and types it into the app. The code never appears in the transcript.
      If the client has no elicitation support, the tool returns a command for the human to
      run in their own terminal (`--provide <handle>`), which prompts for the code with getpass.

  request_send_approval(recipient, summary)
      Asks the human to approve one named send. Every decision is appended to
      .lodgetesting/approvals.jsonl (recipient, summary, decision, time; never a code).
      Without elicitation it returns status "pending" and a command for the human
      (`--approve <id>` / `--decline <id>`); check_send_approval(id) reads the answer.

  check_send_approval(request_id)

Config (environment): LODGETESTING_OTP_DIR (default: <tmp>/lodgetesting-otp-<uid>, mode 0700),
LODGETESTING_OTP_TTL (seconds, default 180), CLAUDE_PROJECT_DIR (where .lodgetesting/ goes).
Standard library only. Run as an MCP server with no arguments.
"""
from __future__ import annotations

import getpass
import json
import os
import secrets
import sys
import tempfile
import time
from pathlib import Path

PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")
SERVER = {"name": "lodgetesting-human-hooks", "version": "0.4.0"}


def otp_dir() -> Path:
    d = Path(os.environ.get("LODGETESTING_OTP_DIR") or
             os.path.join(tempfile.gettempdir(), f"lodgetesting-otp-{os.getuid() if hasattr(os, 'getuid') else 'user'}"))
    d.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        os.chmod(d, 0o700)
    except OSError:
        pass
    return d


def ttl() -> int:
    return int(os.environ.get("LODGETESTING_OTP_TTL", "180"))


def state_dir() -> Path:
    d = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()) / ".lodgetesting"
    d.mkdir(parents=True, exist_ok=True)
    return d


def write_code(handle: str, code: str) -> None:
    p = otp_dir() / f"{handle}.code"
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as fh:
        fh.write(f"{int(time.time()) + ttl()}\n{code.strip()}")


def new_handle() -> str:
    return "otp-" + secrets.token_hex(8)


def log_approval(entry: dict) -> None:
    with (state_dir() / "approvals.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def pending_path(rid: str) -> Path:
    return state_dir() / "pending" / f"{rid}.json"


# ----------------------------------------------------------------------------- stdio JSON-RPC
class Conn:
    def __init__(self, rin=sys.stdin, rout=sys.stdout):
        self.rin, self.rout = rin, rout
        self.client_caps: dict = {}
        self.backlog: list[dict] = []
        self.next_id = 0

    def send(self, msg: dict) -> None:
        self.rout.write(json.dumps(msg) + "\n")
        self.rout.flush()

    def read(self) -> dict | None:
        if self.backlog:
            return self.backlog.pop(0)
        while True:
            line = self.rin.readline()
            if not line:
                return None
            line = line.strip()
            if line:
                try:
                    return json.loads(line)
                except json.JSONDecodeError:
                    continue

    def request(self, method: str, params: dict, timeout: float = 600) -> dict:
        """Server -> client request (elicitation). Other messages read meanwhile are queued."""
        self.next_id += 1
        rid = f"lt-{self.next_id}"
        self.send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
        start = time.time()
        while time.time() - start < timeout:
            line = self.rin.readline()
            if not line:
                break
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue
            if msg.get("id") == rid and "method" not in msg:
                if "error" in msg:
                    raise RuntimeError(msg["error"].get("message", "elicitation failed"))
                return msg.get("result") or {}
            if msg.get("method") == "ping" and "id" in msg:
                self.send({"jsonrpc": "2.0", "id": msg["id"], "result": {}})
                continue
            self.backlog.append(msg)
        raise TimeoutError("no answer from the client")

    @property
    def can_elicit(self) -> bool:
        return "elicitation" in (self.client_caps or {})


# ----------------------------------------------------------------------------- tools
TOOLS = [
    {"name": "request_otp",
     "description": ("Ask the HUMAN for a one-time code (sign-in, email or SMS code). Returns only a handle, never the code. "
                     "Pass the handle to the app adapter (oe_adapter.handoff_otp_provider) to fill the field. "
                     "Never ask for a code in chat and never read the handoff folder."),
     "inputSchema": {"type": "object", "required": ["purpose"], "properties": {
         "purpose": {"type": "string", "description": "What the code is for, e.g. 'Acme sign-in for customer_test'"},
         "account_role": {"type": "string", "description": "Test account role, e.g. customer_test"}}}},
    {"name": "request_send_approval",
     "description": ("Ask the HUMAN to approve one outbound send (email, SMS, chat message) to a named recipient. "
                     "Send only if the result says approved: true. Every decision is logged."),
     "inputSchema": {"type": "object", "required": ["recipient", "summary"], "properties": {
         "recipient": {"type": "string"}, "summary": {"type": "string", "description": "What will be sent and why"},
         "run_id": {"type": "string"}}}},
    {"name": "check_send_approval",
     "description": "Read the human's answer to a pending send-approval request (when the client had no approval dialog).",
     "inputSchema": {"type": "object", "required": ["request_id"], "properties": {"request_id": {"type": "string"}}}},
]


def tool_request_otp(conn: Conn, args: dict) -> dict:
    purpose = str(args.get("purpose", "")).strip() or "one-time code"
    role = str(args.get("account_role", "")).strip()
    handle = new_handle()
    if conn.can_elicit:
        res = conn.request("elicitation/create", {
            "message": (f"LodgeTesting needs a one-time code: {purpose}" + (f" ({role})" if role else "") +
                        ". Type it here. It goes straight to the test adapter and is never shown to the AI or stored."),
            "requestedSchema": {"type": "object", "required": ["code"], "properties": {
                "code": {"type": "string", "title": "One-time code", "minLength": 3, "maxLength": 32}}}})
        if res.get("action") != "accept" or not (res.get("content") or {}).get("code"):
            return {"status": "declined", "note": "The human did not provide a code. Mark the step indeterminate (needs_human_input)."}
        write_code(handle, str(res["content"]["code"]))
        return {"status": "ready", "handle": handle, "expires_in_s": ttl(),
                "next": "Pass this handle to the adapter's handoff_otp_provider. Do not try to read the code."}
    return {"status": "waiting_for_human", "handle": handle, "expires_in_s": ttl(),
            "human_command": f"python3 {Path(__file__).resolve()} --provide {handle}",
            "next": ("Ask the human to run human_command in their own terminal (it prompts for the code, hidden). "
                     "The adapter's handoff_otp_provider waits for it. Never ask for the code in chat.")}


def tool_request_send_approval(conn: Conn, args: dict) -> dict:
    recipient, summary = str(args.get("recipient", "")).strip(), str(args.get("summary", "")).strip()
    if not recipient or not summary:
        return {"approved": False, "status": "invalid", "note": "recipient and summary are required"}
    rid = "send-" + secrets.token_hex(6)
    base = {"request_id": rid, "recipient": recipient, "summary": summary, "run_id": args.get("run_id"),
            "asked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    if conn.can_elicit:
        res = conn.request("elicitation/create", {
            "message": f"Approve this send?\nTo: {recipient}\n{summary}",
            "requestedSchema": {"type": "object", "required": ["approve"], "properties": {
                "approve": {"type": "boolean", "title": f"Approve sending to {recipient}"},
                "note": {"type": "string", "title": "Note (optional)"}}}})
        ok = res.get("action") == "accept" and bool((res.get("content") or {}).get("approve"))
        entry = {**base, "decision": "approved" if ok else "declined", "by": "human (client dialog)",
                 "note": (res.get("content") or {}).get("note", ""), "decided_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
        log_approval(entry)
        return {"approved": ok, **{k: entry[k] for k in ("request_id", "decision", "decided_at")},
                "next": "Record this approval in run.json human_approvals." if ok else "Do not send. Mark the step accordingly."}
    p = pending_path(rid)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(base))
    return {"approved": False, "status": "pending", "request_id": rid,
            "human_command": f"python3 {Path(__file__).resolve()} --approve {rid}   (or --decline {rid})",
            "next": "Ask the human to run human_command, then call check_send_approval. Do not send until approved."}


def tool_check_send_approval(conn: Conn, args: dict) -> dict:
    rid = str(args.get("request_id", ""))
    p = state_dir() / "approvals.jsonl"
    if p.is_file():
        for line in reversed(p.read_text().splitlines()):
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            if e.get("request_id") == rid:
                return {"approved": e.get("decision") == "approved", "decision": e.get("decision"), "decided_at": e.get("decided_at")}
    return {"approved": False, "status": "pending" if pending_path(rid).exists() else "unknown"}


HANDLERS = {"request_otp": tool_request_otp, "request_send_approval": tool_request_send_approval,
            "check_send_approval": tool_check_send_approval}


def serve(conn: Conn) -> None:
    while True:
        msg = conn.read()
        if msg is None:
            return
        method, mid = msg.get("method"), msg.get("id")
        if method is None:
            continue                                  # a stray response
        try:
            if method == "initialize":
                p = msg.get("params") or {}
                conn.client_caps = p.get("capabilities") or {}
                ver = p.get("protocolVersion") if p.get("protocolVersion") in PROTOCOLS else PROTOCOLS[0]
                result = {"protocolVersion": ver, "capabilities": {"tools": {}}, "serverInfo": SERVER,
                          "instructions": "Use request_otp for any one-time code and request_send_approval before any send."}
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": TOOLS}
            elif method == "tools/call":
                p = msg.get("params") or {}
                h = HANDLERS.get(p.get("name"))
                if not h:
                    raise KeyError(f"unknown tool {p.get('name')}")
                out = h(conn, p.get("arguments") or {})
                result = {"content": [{"type": "text", "text": json.dumps(out)}], "isError": False}
            elif mid is None:
                continue                              # notifications (initialized, cancelled, ...)
            else:
                conn.send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {method}"}})
                continue
        except Exception as exc:  # noqa: BLE001
            if mid is not None:
                conn.send({"jsonrpc": "2.0", "id": mid, "result": {"content": [{"type": "text", "text": str(exc)}], "isError": True}})
            continue
        if mid is not None:
            conn.send({"jsonrpc": "2.0", "id": mid, "result": result})


# ----------------------------------------------------------------------------- human CLI
def cli(argv: list[str]) -> int:
    if argv[0] == "--provide" and len(argv) == 2:
        code = getpass.getpass("One-time code (hidden; it goes to the test adapter only): ")
        if not code.strip():
            print("no code entered"); return 1
        write_code(argv[1], code)
        print(f"handed off to {argv[1]} (expires in {ttl()} s)")
        return 0
    if argv[0] in ("--approve", "--decline") and len(argv) == 2:
        p = pending_path(argv[1])
        if not p.is_file():
            print(f"no pending request {argv[1]}"); return 1
        base = json.loads(p.read_text())
        print(f"To: {base['recipient']}\n{base['summary']}")
        ok = argv[0] == "--approve" and input("Type 'yes' to approve this send: ").strip().lower() == "yes"
        log_approval({**base, "decision": "approved" if ok else "declined", "by": f"human ({getpass.getuser()}, terminal)",
                      "decided_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
        p.unlink()
        print("approved" if ok else "declined")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    if len(sys.argv) > 1:
        sys.exit(cli(sys.argv[1:]))
    serve(Conn())
