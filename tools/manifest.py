#!/usr/bin/env python3
"""Maintain EVID/manifest.json.

  manifest.py add EVID/FUN-001_AC01_home_01.png --tool screenshot --desc "Home page after login"
  manifest.py add EVID/note.txt --case FUN-002 --ac FUN-002-AC01 --source human --redaction "OTP boxed"
  manifest.py verify EVID/
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from oe_common import add_to_manifest, load_manifest, sha256_file  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add", help="add/replace one or more files")
    a.add_argument("files", nargs="+", type=Path)
    a.add_argument("--evid", type=Path, help="EVID dir (default: parent of each file)")
    a.add_argument("--case"); a.add_argument("--ac", action="append", dest="acs")
    a.add_argument("--tool"); a.add_argument("--source", choices=["agent", "tool", "human"])
    a.add_argument("--role", dest="actor_role"); a.add_argument("--desc"); a.add_argument("--redaction", action="append")
    a.add_argument("--pass-label"); a.add_argument("--url"); a.add_argument("--step", type=int); a.add_argument("--tz")
    v = sub.add_parser("verify", help="check every manifest entry exists and hashes match")
    v.add_argument("evid", type=Path)
    args = ap.parse_args(argv)

    if args.cmd == "add":
        for f in args.files:
            evid = args.evid or f.parent
            e = add_to_manifest(evid, f, case_id=args.case, criterion_ids=args.acs, tool=args.tool,
                                source=args.source, actor_role=args.actor_role, description=args.desc,
                                redactions=args.redaction, pass_label=args.pass_label, url=args.url,
                                step=args.step, tz=args.tz)
            print(f"added {e['path']} ({e['case_id']}, sha256 {e['sha256'][:12]}…)")
        run_dir = (args.evid or args.files[0].parent).parent
        print(f"next: write {run_dir / 'VERIFIER' / 'verdicts.json'}, then run `python tools/validate.py {run_dir}`")
        return 0

    man = load_manifest(args.evid)
    bad = 0
    listed = set()
    for e in man["files"]:
        p = args.evid / e["path"]; listed.add(e["path"])
        if not p.exists():
            print(f"MISSING  {e['path']}"); bad += 1
        elif sha256_file(p) != e["sha256"]:
            print(f"CHANGED  {e['path']}"); bad += 1
    for p in sorted(args.evid.rglob("*")):
        rel = p.relative_to(args.evid).as_posix()
        if p.is_file() and rel != "manifest.json" and rel not in listed:
            print(f"UNLISTED {rel}"); bad += 1
    print(f"{len(man['files'])} entries, {bad} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
