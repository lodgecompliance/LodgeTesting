#!/usr/bin/env python3
"""Print the case IDs a scheduled (unattended) suite may run: proven cases plus canaries,
minus any case that needs a human (one-time codes, send approvals, staff exceptions...).

  python proven_cases.py --cases-dir cases                 # -> FUN-001,API-001,...
  python proven_cases.py --cases-dir cases --allow-touchpoint purchase_sandbox
  python proven_cases.py --cases-dir cases --explain        # why each case is in or out

Exit code 1 when nothing qualifies (so the CI job stops instead of running an empty suite).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml


def select(cases_dir: Path, allow: set[str]) -> tuple[list[str], list[tuple[str, str]]]:
    chosen, why = [], []
    for p in sorted(cases_dir.glob("*.y*ml")):
        c = yaml.safe_load(p.read_text()) or {}
        cid = c.get("id", p.stem)
        touch = set(c.get("human_touchpoints") or []) - allow
        if c.get("status") in ("retired", "deprecated"):
            why.append((cid, f"out: status {c.get('status')}"))
        elif touch:
            why.append((cid, f"out: needs a human ({', '.join(sorted(touch))})"))
        elif c.get("is_canary"):
            chosen.append(cid); why.append((cid, "in: canary"))
        elif c.get("maturity") == "proven":
            chosen.append(cid); why.append((cid, "in: proven"))
        else:
            why.append((cid, f"out: maturity {c.get('maturity', 'draft')}"))
    return chosen, why


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cases-dir", type=Path, default=Path("cases"))
    ap.add_argument("--allow-touchpoint", action="append", default=[], help="a human touchpoint your CI handles itself")
    ap.add_argument("--explain", action="store_true")
    args = ap.parse_args(argv)
    chosen, why = select(args.cases_dir, set(args.allow_touchpoint))
    if args.explain:
        for cid, w in why:
            print(f"{cid:10s} {w}", file=sys.stderr)
    if not chosen:
        print("no proven, human-free cases to run", file=sys.stderr)
        return 1
    print(",".join(chosen))
    return 0


if __name__ == "__main__":
    sys.exit(main())
