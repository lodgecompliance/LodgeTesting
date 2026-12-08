#!/usr/bin/env python3
"""Scaffold a run folder with PLAN/LOG/RPT/VRF/ADJ, run.json and an empty evidence manifest.

  python tools/new_run.py --root examples/acme-bookings/runs \\
      --config examples/acme-bookings/oe.config.yaml --cases FUN-001,API-001 \\
      --context ACME-CTX-0001 --type O

Creates:
  <root>/<PREFIX>-RUN-YYYYMMDD-NN-<O|S>/
    EVID/manifest.json
    TESTER/PLAN.md  TESTER/LOG.md  TESTER/RPT.md  TESTER/run.json
    VERIFIER/VRF.md VERIFIER/ADJ.md
NN is the next free number for that date (one-off and scheduled share the sequence).
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from oe_common import TEMPLATE_DIR, ZoneInfo, now_iso  # noqa: E402


def load_yaml(p: Path):
    import yaml
    return yaml.safe_load(p.read_text())


def next_run_id(root: Path, prefix: str, date: str, kind: str) -> str:
    pat = re.compile(rf"^{re.escape(prefix)}-RUN-{date}-(\d{{2}})-[OS]$")
    used = [int(m.group(1)) for d in (root.iterdir() if root.exists() else []) if (m := pat.match(d.name))]
    nn = max(used, default=0) + 1
    if nn > 99:
        raise SystemExit("more than 99 runs on one date; use another date or prefix")
    return f"{prefix}-RUN-{date}-{nn:02d}-{kind}"


def fill(text: str, values: dict) -> str:
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", str(v))
    return text


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, required=True, help="runs directory")
    ap.add_argument("--config", type=Path, help="oe.config.yaml (prefix, timezone, roles, library)")
    ap.add_argument("--cases", required=True, help="comma-separated case IDs, e.g. FUN-001,API-002")
    ap.add_argument("--cases-dir", type=Path, help="library folder of case YAMLs (default: config storage.library)")
    ap.add_argument("--type", choices=["O", "S"], default="O", help="O = one-off, S = scheduled")
    ap.add_argument("--context", help="context ID, e.g. OE-CTX-0001")
    ap.add_argument("--parent", help="parent run ID (re-tests, investigations)")
    ap.add_argument("--environment", default="production")
    ap.add_argument("--date", help="YYYYMMDD (default: today in the config time zone)")
    ap.add_argument("--prefix", help="override naming.prefix")
    ap.add_argument("--suite", default="")
    ap.add_argument("--register", type=Path, help="runs.csv to append a 'planned' row to")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    cfg = load_yaml(args.config) if args.config else {}
    tz = cfg.get("timezone")
    prefix = args.prefix or cfg.get("naming", {}).get("prefix", "OE")
    roles = cfg.get("roles", {})
    if args.date:
        date = args.date
    else:
        now = dt.datetime.now(ZoneInfo(tz)) if (tz and ZoneInfo) else dt.datetime.now()
        date = now.strftime("%Y%m%d")
    if not re.fullmatch(r"\d{8}", date):
        ap.error("--date must be YYYYMMDD")

    case_ids = [c.strip() for c in args.cases.split(",") if c.strip()]
    bad = [c for c in case_ids if not re.fullmatch(r"(DES|FUN|API|SEC|VAPT)-\d{3}", c)]
    if bad:
        ap.error(f"bad case IDs: {bad}")

    cases_dir = args.cases_dir
    if cases_dir is None and args.config and cfg.get("storage", {}).get("library"):
        cases_dir = (args.config.parent / cfg["storage"]["library"]).resolve()
    cases = []
    for cid in case_ids:
        version, title, acs = 1, "", []
        if cases_dir and (cases_dir / f"{cid}.yaml").exists():
            c = load_yaml(cases_dir / f"{cid}.yaml")
            version, title = c.get("version", 1), c.get("title", "")
            acs = [a["id"] for a in c.get("acceptance_criteria", [])]
        elif cases_dir:
            print(f"warning: {cid}.yaml not found in {cases_dir}; version assumed 1", file=sys.stderr)
        cases.append({"id": cid, "version": version, "title": title, "acs": acs})

    run_id = next_run_id(args.root, prefix, date, args.type)
    run_dir = args.root / run_id
    if args.dry_run:
        print(run_id)
        return 0

    for sub in ("EVID", "TESTER", "VERIFIER"):
        (run_dir / sub).mkdir(parents=True, exist_ok=False)

    now = now_iso(tz)
    table = "| Case | Version | Title | ACs |\n|---|---|---|---|\n" + "\n".join(
        f"| {c['id']} | {c['version']} | {c['title']} | {', '.join(c['acs']) or '(see case file)'} |" for c in cases)
    values = {"RUN_ID": run_id, "PARENT_RUN_ID": args.parent or "none", "RUN_TYPE": "one-off" if args.type == "O" else "scheduled",
              "CONTEXT_ID": args.context or "none", "ENVIRONMENT": args.environment,
              "TESTER": roles.get("tester", "tester"), "VERIFIER": roles.get("verifier", "verifier"),
              "NOW": now, "DATE": now[:10], "TZ": tz or "local time", "CASES_TABLE": table,
              "CASE_LIST": ", ".join(f"{c['id']} v{c['version']}" for c in cases), "PREFIX": prefix}
    for name, dest in (("PLAN.md", "TESTER"), ("LOG.md", "TESTER"), ("RPT.md", "TESTER"),
                       ("VRF.md", "VERIFIER"), ("ADJ.md", "VERIFIER")):
        (run_dir / dest / name).write_text(fill((TEMPLATE_DIR / name).read_text(), values))

    run = {"run_id": run_id, "parent_run_id": args.parent, "type": "one-off" if args.type == "O" else "scheduled",
           "status": "planned", "environment": args.environment, "timezone": tz or "local",
           "started_at": now, "ended_at": None, "suite": args.suite,
           "cases": [{"id": c["id"], "version": c["version"]} for c in cases],
           "actors": {"tester": values["TESTER"], "verifier": values["VERIFIER"], "adjudicator": None},
           "steps": [], "human_approvals": [], "cleanup": [], "bugs": [], "improvements": [],
           "data_class": "test", "limitations": [],
           "documents": {"plan": "TESTER/PLAN.md", "log": "TESTER/LOG.md", "rpt": "TESTER/RPT.md",
                         "vrf": "VERIFIER/VRF.md", "adj": "VERIFIER/ADJ.md", "evidence": "EVID/manifest.json"}}
    if args.context:
        run["context_id"] = args.context
    (run_dir / "TESTER" / "run.json").write_text(json.dumps(run, indent=2) + "\n")
    (run_dir / "EVID" / "manifest.json").write_text(
        json.dumps({"run_id": run_id, "generated_by": "new_run.py", "files": []}, indent=2) + "\n")

    if args.register:
        new = not args.register.exists() or args.register.stat().st_size == 0
        with args.register.open("a", newline="") as fh:
            w = csv.writer(fh)
            if new:
                w.writerow((TEMPLATE_DIR / "registers" / "runs.csv").read_text().strip().split(","))
            w.writerow([run_id, now, run["type"], args.suite, args.context or "",
                        ";".join(f"{c['id']} v{c['version']}" for c in cases), "", "", "", "planned",
                        "", "", "", "", "", "", str(run_dir / "EVID"), ""])

    print(run_id)
    print(f"created {run_dir}")
    print(f"next: save evidence in {run_dir / 'EVID'}, then run `python tools/manifest.py add <file>`")
    return 0


if __name__ == "__main__":
    sys.exit(main())
