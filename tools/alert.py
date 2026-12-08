#!/usr/bin/env python3
"""Send a minimal Critical/guardrail alert to the channels in oe.config.yaml.

  alert.py --config oe.config.yaml --severity P1 --bug OE-BUG-0042 \\
      --title "Booking page shows another tenant's data" --run OE-RUN-20270102-01-O \\
      --link "<link to register row>" [--dry-run]
  alert.py --config oe.config.yaml --guardrail-event --title "Stop condition: send to unapproved recipient" --run ...

Posts JSON {"text": "..."} to the webhook URL held in each channel's `target_env`
environment variable (works with most chat webhooks; adapt the payload if yours differs).
Refuses non-alertable severities: alerts are only for Critical findings and guardrail events.
Never include exploit details, payloads, repro steps, secrets or customer data.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path


def build(detail: str, sev: str, bug: str, title: str, run: str, link: str) -> str:
    if detail == "minimal":
        return f"[OE ALERT] {sev} | {bug or 'guardrail'} | {link or run}"
    return f"[OE ALERT] {sev} | {bug or 'guardrail event'} | {title}\nRun: {run}   Register: {link or 'n/a'}"


def main(argv=None) -> int:
    import yaml
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--severity", default="")
    ap.add_argument("--guardrail-event", action="store_true")
    ap.add_argument("--bug", default="")
    ap.add_argument("--title", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--link", default="")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    cfg = yaml.safe_load(a.config.read_text())
    al = cfg.get("alerts", {})
    sev = "GUARDRAIL" if a.guardrail_event else a.severity
    if a.guardrail_event and not al.get("guardrail_events", True):
        print("guardrail alerts disabled in config"); return 0
    if not a.guardrail_event and sev not in al.get("severities", ["P1"]):
        print(f"not alerting: {sev!r} is not an alert severity (alerts are for Critical/guardrail only)")
        return 0
    rc = 0
    for ch in al.get("channels", []):
        text = build(ch.get("detail", "full"), sev, a.bug, a.title, a.run, a.link)
        if a.dry_run or ch["type"] == "stdout":
            print(f"--> {ch['name']} ({ch['type']}, {ch.get('detail', 'full')}):\n{text}")
            continue
        url = os.environ.get(ch.get("target_env", ""))
        if not url:
            print(f"channel {ch['name']}: env var {ch.get('target_env')} not set; skipped", file=sys.stderr)
            rc = 1
            continue
        req = urllib.request.Request(url, data=json.dumps({"text": text}).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                print(f"channel {ch['name']}: HTTP {r.status}")
        except Exception as exc:  # noqa: BLE001
            print(f"channel {ch['name']}: failed: {exc}", file=sys.stderr)
            rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
