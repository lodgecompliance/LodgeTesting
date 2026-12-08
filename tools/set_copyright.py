#!/usr/bin/env python3
"""Set or check the copyright holder of this repository from one source of truth: project.yaml.

  python tools/set_copyright.py --show                      # print the current holder/year and sync status
  python tools/set_copyright.py --holder "New Holder"       # change the holder (updates project.yaml + all locations)
  python tools/set_copyright.py --year 2027                 # change the year
  python tools/set_copyright.py --check                     # exit 1 if any generated location is out of sync
  python tools/set_copyright.py --sync                      # regenerate locations from project.yaml (no change of values)

Generated locations (marked lines, see LOCATIONS):
  NOTICE      line 2:  "Copyright YEAR HOLDER"
  README.md   footer:  "Copyright YEAR HOLDER. Licensed under the Apache License, Version 2.0."
The upstream credit ("Outcome Engineering" v0.1.0, (c) Tokunbo Elegbe and contributors) is NOT touched.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECT_FILE = ROOT / "project.yaml"

# (relative path, compiled regex matching the generated line in full, replacement template)
LOCATIONS = [
    ("NOTICE", re.compile(r"^Copyright \d{4} .+$"), "Copyright {year} {holder}", "replace"),
    ("README.md", re.compile(r"^Copyright \d{4} .+\. Licensed under the Apache License, Version 2\.0\.$"),
     "Copyright {year} {holder}. Licensed under the Apache License, Version 2.0.", "append"),
]
UPSTREAM = re.compile(r"Tokunbo Elegbe")


def read_project(path: Path = PROJECT_FILE) -> dict:
    import yaml
    data = yaml.safe_load(path.read_text()) or {}
    p = data.get("project") or {}
    for k in ("name", "copyright_holder", "copyright_year"):
        if not str(p.get(k, "")).strip():
            raise SystemExit(f"{path}: project.{k} is missing")
    return p


def write_project(holder: str | None, year: str | None, path: Path | None = None) -> None:
    """Update values in place, preserving comments."""
    path = path or PROJECT_FILE
    text = path.read_text()
    if holder is not None:
        text = re.sub(r'^(\s*copyright_holder:\s*).*$', lambda m: m.group(1) + '"' + holder.replace('"', '\\"') + '"', text, flags=re.M)
    if year is not None:
        text = re.sub(r'^(\s*copyright_year:\s*).*$', lambda m: m.group(1) + '"' + str(year) + '"', text, flags=re.M)
    path.write_text(text)


def expected_lines(project: dict) -> dict[str, str]:
    return {rel: tpl.format(year=project["copyright_year"], holder=project["copyright_holder"])
            for rel, _, tpl, _ in LOCATIONS}




def check(root: Path = ROOT) -> list[str]:
    """Return a list of problems (empty = in sync)."""
    project = read_project(root / "project.yaml")
    want = expected_lines(project)
    problems = []
    for rel, rx, _, where in LOCATIONS:
        p = root / rel
        if not p.exists():
            problems.append(f"{rel}: file missing")
            continue
        lines = [l for l in p.read_text().splitlines() if rx.match(l)]
        if len(lines) != 1:
            problems.append(f"{rel}: expected exactly 1 generated copyright line, found {len(lines)}")
        for l in lines:
            if l != want[rel]:
                problems.append(f"{rel}: copyright line out of sync with project.yaml\n    found:    {l}\n    expected: {want[rel]}")
    return problems


def sync(root: Path = ROOT) -> list[str]:
    project = read_project(root / "project.yaml")
    want = expected_lines(project)
    changed = []
    for rel, rx, _, where in LOCATIONS:
        p = root / rel
        text = p.read_text()
        lines = text.splitlines(keepends=True)
        hit = False
        for i, l in enumerate(lines):
            body = l.rstrip("\r\n")
            if rx.match(body):
                hit = True
                if body != want[rel]:
                    lines[i] = want[rel] + l[len(body):]
                    changed.append(rel)
        if not hit:
            if where == "append":
                lines += ["\n---\n\n", want[rel] + "\n"]
            else:
                lines.insert(1, want[rel] + "\n")
            changed.append(rel)
        p.write_text("".join(lines))
    return changed


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--holder")
    ap.add_argument("--year")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--sync", action="store_true")
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    global PROJECT_FILE
    PROJECT_FILE = a.root / "project.yaml"

    if a.holder is not None or a.year is not None:
        if a.holder is not None and not a.holder.strip():
            ap.error("--holder must not be empty")
        write_project(a.holder.strip() if a.holder else None, a.year)
        changed = sync(a.root)
        print(f"project.yaml updated; regenerated: {', '.join(sorted(set(changed))) or 'nothing (already in sync)'}")
    elif a.sync:
        changed = sync(a.root)
        print(f"regenerated: {', '.join(sorted(set(changed))) or 'nothing (already in sync)'}")

    project = read_project(PROJECT_FILE)
    problems = check(a.root)
    if a.show or not (a.check or a.sync or a.holder or a.year):
        print(f"project: {project['name']}\ncopyright: Copyright {project['copyright_year']} {project['copyright_holder']}")
    for pr in problems:
        print("OUT OF SYNC " + pr)
    if not problems:
        print("copyright lines in sync: " + ", ".join(rel for rel, _, _, _ in LOCATIONS))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
