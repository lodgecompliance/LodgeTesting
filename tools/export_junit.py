#!/usr/bin/env python3
"""Export a run's final results as JUnit XML, so any CI system can show them.

  export_junit.py RUN_DIR [--indeterminate-as error|skipped] [-o FILE]

One <testcase> per graded acceptance criterion (classname = case ID, name = criterion ID), using the same
final result as the CURRENT VERDICTS table (tools/final_results.py): the adjudicator's grade if there is one,
else the agreed Tester/Verifier grade, else the Verifier's grade flagged as a split.

  pass          -> plain <testcase>
  fail          -> <failure type="fail">
  indeterminate -> <error type="indeterminate"> (default: fails a CI gate, like "never a pass"),
                   or <skipped> with --indeterminate-as skipped (stays green)

<system-out> names where the final result came from and lists the evidence files as `[[ATTACHMENT|EVID/<file>]]`
lines, a convention several CI systems read (it is not part of the JUnit schema). Without -o the XML is printed to stdout.
A criterion that the run's cases (or its steps in run.json) define but that has no verdict at all is exported
as <error type="ungraded">, so a CI gate never turns green because a check was forgotten.
"""
from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from final_results import final_results, ungraded_criteria  # noqa: E402


def build_xml(run_dir: Path, indeterminate_as: str = "error") -> ET.ElementTree:
    as_of, rows = final_results(run_dir)
    counts = {"fail": 0, "indeterminate": 0, "ungraded": 0}
    suite = ET.Element("testsuite", name=run_dir.name, tests=str(len(rows)))
    if as_of:
        suite.set("timestamp", as_of)
    for r in rows:
        case_id = r["key"].rsplit("-AC", 1)[0] if "-AC" in r["key"] else "run"
        tc = ET.SubElement(suite, "testcase", classname=case_id, name=r["key"])
        detail = "; ".join(x for x in (r["reason"], r["notes"]) if x)
        if r["verdict"] == "fail":
            counts["fail"] += 1
            ET.SubElement(tc, "failure", message=detail or "criterion not met", type="fail")
        elif r["verdict"] == "indeterminate":
            counts["indeterminate"] += 1
            msg = detail or "could not be graded"
            if indeterminate_as == "skipped":
                ET.SubElement(tc, "skipped", message=msg)
            else:
                ET.SubElement(tc, "error", message=msg, type="indeterminate")
        ev = [e if e.startswith("EVID/") else f"EVID/{e}" for e in r["evidence"]]
        out = [f"final result source: {r['source']}"] + [f"[[ATTACHMENT|{e}]]" for e in ev]
        ET.SubElement(tc, "system-out").text = "\n".join(out)
    for key in ungraded_criteria(run_dir):
        counts["ungraded"] += 1
        tc = ET.SubElement(suite, "testcase", classname=key.rsplit("-AC", 1)[0], name=key)
        ET.SubElement(tc, "error", type="ungraded",
                      message="ungraded: this criterion is in the run's cases or plan but has no verdict "
                              "(no Verifier or Adjudicator grade). It is not a pass.")
    suite.set("tests", str(len(rows) + counts["ungraded"]))
    suite.set("failures", str(counts["fail"]))
    suite.set("errors", str(counts["ungraded"] + (counts["indeterminate"] if indeterminate_as == "error" else 0)))
    suite.set("skipped", str(counts["indeterminate"] if indeterminate_as == "skipped" else 0))
    tree = ET.ElementTree(ET.Element("testsuites"))
    tree.getroot().append(suite)
    ET.indent(tree, space="  ")
    return tree


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_dir", type=Path)
    ap.add_argument("--indeterminate-as", choices=["error", "skipped"], default="error")
    ap.add_argument("-o", "--output", type=Path, help="write to this file instead of stdout")
    a = ap.parse_args(argv)
    if not (a.run_dir / "VERIFIER").is_dir():
        print(f"{a.run_dir}: no VERIFIER/ folder", file=sys.stderr)
        return 2
    tree = build_xml(a.run_dir, a.indeterminate_as)
    if not len(tree.getroot()[0]):
        print(f"{a.run_dir}: no verdicts to export", file=sys.stderr)
    if a.output:
        tree.write(a.output, encoding="utf-8", xml_declaration=True)
        print(f"wrote {a.output}")
    else:
        sys.stdout.write(ET.tostring(tree.getroot(), encoding="unicode") + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
