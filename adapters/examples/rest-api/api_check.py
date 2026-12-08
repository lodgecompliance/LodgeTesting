#!/usr/bin/env python3
"""Run declarative HTTP checks and save redacted request/response evidence to EVID/.

  python adapters/examples/rest-api/api_check.py --adapter adapters/examples/rest-api/adapter.yaml \\
      --env local --checks adapters/examples/rest-api/checks.example.yaml --out runs/<RUN_ID>/EVID

Read-only by default: only GET/HEAD/OPTIONS run unless --allow-state-changing is given
(which you should only pass for cases whose guardrail_level permits it).
Evidence files: <CASE>_<AC>_<name>_exchange.json, plus manifest entries.
The script records observations (status, headers, body excerpt, timing); the Verifier grades.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "adapters" / "python"))
from capture_spa import redact_body_text, redact_headers, redact_url  # noqa: E402
from oe_adapter import AppAdapter  # noqa: E402
from oe_common import add_to_manifest, now_iso  # noqa: E402

SAFE = {"GET", "HEAD", "OPTIONS"}


def run_check(app: AppAdapter, env: str, chk: dict, out: Path, allow_state: bool, timeout: float) -> dict:
    method = chk.get("method", "GET").upper()
    if method not in SAFE and not allow_state:
        raise SystemExit(f"{chk['case']} {chk['name']}: {method} is state-changing; pass --allow-state-changing if the case allows it")
    url = app.base_url(env).rstrip("/") + chk["path"]
    app.assert_in_scope(url)
    headers = {"Accept": "application/json", **chk.get("headers", {})}
    if chk.get("auth"):
        headers["X-Api-Key"] = app.get_credential("api")
    body = json.dumps(chk["json"]).encode() if "json" in chk else None
    if body:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            status, rh, raw = r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        status, rh, raw = e.code, dict(e.headers), e.read()
    except Exception as e:  # noqa: BLE001
        status, rh, raw = None, {}, str(e).encode()
    ms = int((time.time() - t0) * 1000)
    text = raw.decode("utf-8", errors="replace")
    app.assert_no_forbidden(text)
    try:
        parsed = json.loads(text)
    except ValueError:
        parsed = None
    exchange = {"captured_at": now_iso(), "request": {"method": method, "url": redact_url(url),
                "headers": redact_headers(headers), "body": redact_body_text(body.decode()) if body else None},
                "response": {"status": status, "headers": redact_headers(rh), "elapsed_ms": ms,
                             "json": parsed, "text_excerpt": None if parsed is not None else text[:4000]},
                "note": chk.get("note", "")}
    fname = f"{chk['case']}_{chk['ac']}_{chk['name']}_exchange.json"
    (out / fname).write_text(json.dumps(exchange, indent=2))
    add_to_manifest(out, out / fname, case_id=chk["case"], criterion_ids=[f"{chk['case']}-{chk['ac']}"],
                    tool="api_check.py/urllib", source="tool", actor_role="api_key" if chk.get("auth") else "anonymous",
                    description=f"{method} {chk['path']} → {status}", url=redact_url(url))
    return {"file": fname, "status": status, "elapsed_ms": ms}


def main(argv=None) -> int:
    import yaml
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--adapter", type=Path, required=True)
    ap.add_argument("--config", type=Path)
    ap.add_argument("--env", default="production")
    ap.add_argument("--checks", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--allow-state-changing", action="store_true")
    ap.add_argument("--timeout", type=float, default=20)
    args = ap.parse_args(argv)
    app = AppAdapter.from_files(args.adapter, config_path=args.config)
    args.out.mkdir(parents=True, exist_ok=True)
    results = [run_check(app, args.env, c, args.out, args.allow_state_changing, args.timeout)
               for c in yaml.safe_load(args.checks.read_text())]
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    sys.exit(main())
