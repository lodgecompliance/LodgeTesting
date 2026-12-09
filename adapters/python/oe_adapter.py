"""Reference app-adapter interface for the OE testing framework.

Load an adapter.yaml, then call the hooks from your orchestration code or agent tools.
The hooks ENFORCE guardrails mechanically; agents still read the YAML for context.

    from oe_adapter import AppAdapter, GuardrailViolation
    app = AppAdapter.from_files("adapter.yaml", config_path="oe.config.yaml",
                                cleanup_path="runs/<RUN_ID>/TESTER/cleanup.json")
    app.assert_in_scope("https://app.example.com/login")
    app.assert_allowed_account("qa+customer@example.com")

Human interaction (OTP, send approvals) goes through callables you inject, so the same
adapter works in a terminal, a chat bot, a CI job (which should refuse), or a web form.
"""
from __future__ import annotations

import datetime as _dt
import getpass
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urlsplit


class GuardrailViolation(RuntimeError):
    """Raised when an action would break a guardrail. Stop and ask the human; do not work around it."""


def _now() -> str:
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def terminal_otp_provider(purpose: str) -> str:
    """Ask the human at a terminal with hidden input. The code is returned, never printed."""
    return getpass.getpass(f"[human] Enter the one-time code for: {purpose} (input hidden): ").strip()


def terminal_send_approver(recipient: str, summary: str) -> bool:
    ans = input(f"[human] Approve send to {recipient}? {summary} [type 'yes' to approve]: ")
    return ans.strip().lower() == "yes"


def _otp_dir() -> Path:
    import tempfile
    return Path(os.environ.get("LODGETESTING_OTP_DIR") or
                os.path.join(tempfile.gettempdir(), f"lodgetesting-otp-{os.getuid() if hasattr(os, 'getuid') else 'user'}"))


def handoff_otp_provider(handle: str, wait_s: float = 180.0, poll_s: float = 1.0) -> Callable[[str], str]:
    """OTP provider for the Claude human-hooks MCP server (integrations/claude/mcp).

    The agent calls the MCP tool request_otp, gets a HANDLE (never the code), and starts the adapter
    with handoff_otp_provider(handle). This reads the code once from the private handoff file,
    deletes the file, and refuses an expired code. It waits up to wait_s for a human who is still
    typing the code in their own terminal (`human_hooks_server.py --provide <handle>`).
    """
    if not re.fullmatch(r"otp-[0-9a-f]{16}", handle or ""):
        raise GuardrailViolation("invalid OTP handle")

    def provider(purpose: str) -> str:
        import time as _t
        p = _otp_dir() / f"{handle}.code"
        deadline = _t.time() + wait_s
        while not p.is_file():
            if _t.time() > deadline:
                raise GuardrailViolation(f"no code arrived for {purpose}; mark step indeterminate: needs_human_input")
            _t.sleep(poll_s)
        try:
            expires, code = p.read_text().split("\n", 1)
        finally:
            p.unlink(missing_ok=True)
        if _t.time() > int(expires):
            raise GuardrailViolation("the one-time code expired before use; ask the human again")
        return code.strip()
    return provider


def refuse_otp(purpose: str) -> str:
    raise GuardrailViolation(f"no human available for OTP ({purpose}); mark step indeterminate: needs_human_input")


def refuse_send(recipient: str, summary: str) -> bool:
    return False


@dataclass
class AppAdapter:
    spec: dict
    config: dict = field(default_factory=dict)
    cleanup_path: Optional[Path] = None
    otp_provider: Callable[[str], str] = refuse_otp
    send_approver: Callable[[str, str], bool] = refuse_send
    environment: str = "production"

    # ---------- construction ----------
    @classmethod
    def from_files(cls, adapter_path, config_path=None, cleanup_path=None, **kw) -> "AppAdapter":
        import yaml
        spec = yaml.safe_load(Path(adapter_path).read_text())
        cfg = yaml.safe_load(Path(config_path).read_text()) if config_path else {}
        if spec.get("otp_handoff", {}).get("store") is not False:
            raise GuardrailViolation("adapter otp_handoff.store must be false")
        if spec.get("payments", {}).get("sandbox") is not True:
            raise GuardrailViolation("adapter payments.sandbox must be true")
        if spec.get("sends", {}).get("requires_approval") is not True:
            raise GuardrailViolation("adapter sends.requires_approval must be true")
        return cls(spec=spec, config=cfg or {}, cleanup_path=Path(cleanup_path) if cleanup_path else None, **kw)

    # ---------- scope ----------
    def base_url(self, env: Optional[str] = None) -> str:
        return self.spec["environments"][env or self.environment]["base_url"]

    def in_scope_hosts(self) -> set:
        hosts = set()
        for env in self.spec["environments"].values():
            hosts.update(env.get("in_scope_hosts", []))
            for k in ("base_url", "api_base_url"):
                if env.get(k):
                    hosts.add(urlsplit(env[k]).hostname)
        for env in self.config.get("environments", {}).values():
            hosts.update(env.get("in_scope_hosts", []))
        return {h for h in hosts if h}

    def assert_in_scope(self, url: str) -> None:
        host = urlsplit(url).hostname
        if host not in self.in_scope_hosts():
            raise GuardrailViolation(f"host {host!r} is not in scope")

    # ---------- accounts & secrets ----------
    def _allowed_patterns(self) -> list:
        return self.config.get("test_accounts", {}).get("allowed_patterns", []) or \
            self.spec.get("sends", {}).get("allowed_recipient_patterns", [])

    def assert_allowed_account(self, account_ref: str) -> None:
        if any(re.search(p, account_ref) for p in self._allowed_patterns()):
            return
        for ex in self.config.get("test_accounts", {}).get("exceptions", []) or []:
            if ex.get("account_ref") == account_ref and ex.get("approved_by"):
                return
        raise GuardrailViolation(f"account {account_ref!r} is not a test account or approved exception")

    def get_credential(self, role: str) -> str:
        """Resolve credential_ref like 'env:APP_{ROLE}_PASSWORD'. Never log the return value."""
        ref = self.spec["auth"].get("credential_ref", "")
        if ref.startswith("env:"):
            name = ref[4:].replace("{ROLE}", role.upper()).replace("{role}", role)
            val = os.environ.get(name)
            if not val:
                raise GuardrailViolation(f"credential env var {name} not set (ask the human / vault)")
            return val
        raise NotImplementedError(f"credential source {ref.split(':')[0]!r}: plug in your vault client here")

    def request_otp(self, purpose: str) -> str:
        """Get a one-time code from the HUMAN. Use it immediately; never store, log or echo it."""
        code = self.otp_provider(purpose)
        if not code:
            raise GuardrailViolation("no code received; mark step indeterminate (needs_human_input)")
        return code

    # ---------- payments ----------
    def assert_sandbox_payment(self, observed: dict) -> None:
        """observed: {'url': ..., 'text': ...} from the checkout page."""
        url, text = observed.get("url", ""), observed.get("text", "")
        for proof in self.spec["payments"].get("sandbox_proof", []):
            kind, _, needle = proof.partition(":")
            if kind == "url_contains" and needle in url:
                return
            if kind == "text_contains" and needle.lower() in text.lower():
                return
        raise GuardrailViolation("no sandbox proof observed on checkout; STOP (guardrail event)")

    # ---------- sends ----------
    def approve_send(self, recipient: str, summary: str) -> bool:
        pats = self.spec["sends"].get("allowed_recipient_patterns", [])
        if pats and not any(re.search(p, recipient) for p in pats):
            raise GuardrailViolation(f"recipient {recipient!r} not allowed by sends.allowed_recipient_patterns")
        return bool(self.send_approver(recipient, summary))

    # ---------- forbidden data ----------
    def assert_no_forbidden(self, text: str) -> None:
        fd = {**self.config.get("forbidden_data", {})}
        for k, v in (self.spec.get("forbidden_data") or {}).items():
            fd[k] = list(fd.get(k, [])) + list(v) if isinstance(v, list) else v
        low = text.lower()
        for ident in fd.get("identifiers", []):
            if ident.lower() in low:
                raise GuardrailViolation(f"forbidden identifier present: {ident!r}; STOP")
        for pat in fd.get("patterns", []):
            if re.search(pat, text):
                raise GuardrailViolation(f"forbidden pattern present: {pat!r}; STOP")

    # ---------- fixtures & cleanup ----------
    def _load_cleanup(self) -> list:
        if self.cleanup_path and self.cleanup_path.exists():
            return json.loads(self.cleanup_path.read_text())
        return []

    def _save_cleanup(self, items: list) -> None:
        if self.cleanup_path:
            self.cleanup_path.parent.mkdir(parents=True, exist_ok=True)
            self.cleanup_path.write_text(json.dumps(items, indent=2) + "\n")

    def record_fixture(self, artifact: str, notes: str = "") -> None:
        items = self._load_cleanup()
        items.append({"artifact": artifact, "created_at": _now(), "status": "pending", "notes": notes})
        self._save_cleanup(items)

    def mark_cleanup(self, artifact: str, status: str, notes: str = "") -> None:
        if status not in ("removed", "left_with_approval", "failed", "pending"):
            raise ValueError(status)
        items = self._load_cleanup()
        for it in items:
            if it["artifact"] == artifact:
                it["status"], it["notes"] = status, notes or it.get("notes", "")
        self._save_cleanup(items)

    def pending_cleanup(self) -> list:
        return [i for i in self._load_cleanup() if i["status"] == "pending"]

    def create_fixture(self, kind: str, **params) -> str:  # override per app
        raise NotImplementedError("implement create_fixture for your app and call record_fixture()")

    def cleanup(self, artifact: str) -> str:  # override per app
        raise NotImplementedError("implement cleanup for your app and call mark_cleanup()")
