#!/usr/bin/env python3
"""Build the CURRENT VERDICTS table at the top of a run's VERIFIER/VRF.md from its verdict JSON files.

  current_verdicts.py RUN_DIR            # print the table
  current_verdicts.py RUN_DIR --write    # (re)write ONLY the block between the CURRENT-VERDICTS markers
  current_verdicts.py RUN_DIR --check    # exit 1 if the block in VRF.md is missing or out of date

One row per acceptance criterion (or step): the Verifier's latest grade from VERIFIER/verdicts*.json,
newest `graded_at` wins. The dated sections of the VRF below the block are history and are never touched.
If VRF.md has no markers yet, --write inserts the block before its first "## " heading.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

START = "<!-- CURRENT-VERDICTS:START -->"
END = "<!-- CURRENT-VERDICTS:END -->"


def latest_grades(run_dir: Path) -> tuple[str, list[dict]]:
    """Return (as_of, rows). The latest Verifier grade per criterion/step wins."""
    files = []
    for f in sorted((run_dir / "VERIFIER").glob("verdicts*.json")):
        try:
            v = json.loads(f.read_text())
        except Exception:  # noqa: BLE001 - validate.py reports unparsable files
            continue
        if isinstance(v, dict) and v.get("grader_role") == "verifier":
            files.append(v)
    files.sort(key=lambda v: v.get("graded_at", ""))
    best: dict[str, dict] = {}
    for v in files:
        for g in v.get("grades", []):
            key = g.get("criterion_id") or f"step {g.get('step')}"
            best[key] = {**g, "key": key, "pass_label": v.get("pass_label", "")}
    as_of = files[-1].get("graded_at", "") if files else ""
    return as_of, [best[k] for k in sorted(best)]


def build_block(run_dir: Path) -> str:
    as_of, rows = latest_grades(run_dir)
    lines = [START, f"## CURRENT VERDICTS (as of {as_of or 'n/a'})", "",
             "Latest Verifier grade per criterion, rebuilt from `verdicts*.json` by `tools/current_verdicts.py`. "
             "Accepted results after adjudication are in the Comparison section. The dated sections below are history; don't edit them.", "",
             "| AC / step | Verdict | Reason | Evidence | Graded in |", "|---|---|---|---|---|"]
    for g in rows:
        ev = ", ".join(g.get("evidence") or []) or "–"
        lines.append(f"| {g['key']} | {g['verdict']} | {g.get('reason') or ''} | {ev} | {g['pass_label']} |")
    lines.append(END)
    return "\n".join(lines)


def split_doc(text: str) -> tuple[str, str] | None:
    """(before, after) around an existing block, or None if the markers are absent."""
    if START in text and END in text and text.index(START) < text.index(END):
        a = text.index(START)
        b = text.index(END) + len(END)
        return text[:a], text[b:]
    return None


def render(run_dir: Path, text: str) -> str:
    block = build_block(run_dir)
    parts = split_doc(text)
    if parts:
        return parts[0] + block + parts[1]
    lines = text.splitlines(keepends=True)
    for i, line in enumerate(lines):
        if line.startswith("## "):
            return "".join(lines[:i]) + block + "\n\n" + "".join(lines[i:])
    return text.rstrip("\n") + "\n\n" + block + "\n"


def is_stale(run_dir: Path) -> bool:
    """True if VRF.md has a CURRENT-VERDICTS block that differs from what the verdict files give."""
    vrf = run_dir / "VERIFIER" / "VRF.md"
    if not vrf.is_file():
        return False
    text = vrf.read_text()
    parts = split_doc(text)
    if not parts:
        return False                      # no block to be stale
    if not latest_grades(run_dir)[1]:
        return False                      # nothing to compare yet (fresh scaffold)
    return render(run_dir, text) != text


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_dir", type=Path)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--write", action="store_true")
    g.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    vrf = a.run_dir / "VERIFIER" / "VRF.md"
    if not (a.run_dir / "VERIFIER").is_dir():
        print(f"{a.run_dir}: no VERIFIER/ folder", file=sys.stderr)
        return 2
    if not (a.write or a.check):
        print(build_block(a.run_dir))
        return 0
    if not vrf.is_file():
        print(f"{vrf}: not found", file=sys.stderr)
        return 2
    text = vrf.read_text()
    new = render(a.run_dir, text)
    if a.check:
        if new != text:
            print(f"{vrf}: CURRENT VERDICTS block is missing or out of date (run with --write)")
            return 1
        print(f"{vrf}: CURRENT VERDICTS block is up to date")
        return 0
    vrf.write_text(new)
    print(f"{vrf}: CURRENT VERDICTS block {'updated' if new != text else 'already current'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
