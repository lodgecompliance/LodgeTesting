"""Final result per acceptance criterion, shared by current_verdicts.py and export_junit.py.

Rule (docs/03): the adjudicator's grade if one exists; otherwise the Tester/Verifier grade they agree on;
otherwise the Verifier's grade, flagged as a split awaiting adjudication.

Inputs are a run folder's VERIFIER/verdicts*.json (latest graded_at wins per criterion and role) and,
for the Tester's grade, the `steps` of TESTER/run.json (`tester_verdict` of the step that lists the criterion).
Criteria defined for the run but never graded are listed by defined_criteria()/ungraded_criteria(), so the
JUnit export can flag them. Standard library only.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

SRC_ADJ = "adjudicator"
SRC_AGREED = "Tester = Verifier"
SRC_NO_TESTER = "Verifier (no Tester grade)"
SRC_SPLIT = "Verifier (split with Tester, pending adjudication)"
SRC_THREE_WAY = "adjudicator (three-way split, so indeterminate)"


def _latest_by_role(run_dir: Path) -> tuple[str, dict[str, dict[str, dict]]]:
    """({role: {key: grade}}, newest graded_at). Grades carry their pass_label and graded_at."""
    docs = []
    for f in sorted((run_dir / "VERIFIER").glob("verdicts*.json")):
        try:
            v = json.loads(f.read_text())
        except Exception:  # noqa: BLE001 - validate.py reports unparsable files
            continue
        if isinstance(v, dict) and v.get("grader_role") in ("verifier", "adjudicator"):
            docs.append(v)
    docs.sort(key=lambda v: v.get("graded_at", ""))
    by_role: dict[str, dict[str, dict]] = {"verifier": {}, "adjudicator": {}}
    for v in docs:
        for g in v.get("grades", []):
            key = g.get("criterion_id") or f"step {g.get('step')}"
            by_role[v["grader_role"]][key] = {**g, "key": key, "pass_label": v.get("pass_label", ""),
                                              "graded_at": v.get("graded_at", "")}
    return (docs[-1].get("graded_at", "") if docs else ""), by_role


def _tester_grades(run_dir: Path) -> dict[str, str]:
    """criterion id (or 'step N') -> Tester verdict, from the steps in TESTER/run.json."""
    for p in (run_dir / "TESTER" / "run.json", run_dir / "run.json"):
        if p.is_file():
            try:
                run = json.loads(p.read_text())
            except Exception:  # noqa: BLE001
                return {}
            out: dict[str, str] = {}
            for s in run.get("steps", []) if isinstance(run, dict) else []:
                t = s.get("tester_verdict")
                if not t:
                    continue
                out[f"step {s.get('n')}"] = t
                for c in s.get("criteria", []):
                    out[c] = t
            return out
    return {}


def final_results(run_dir: Path) -> tuple[str, list[dict]]:
    """Return (as_of, rows). Each row: key, verdict, reason, evidence, source, pass_label, notes."""
    as_of, by_role = _latest_by_role(run_dir)
    tester = _tester_grades(run_dir)
    rows = []
    for key in sorted(set(by_role["verifier"]) | set(by_role["adjudicator"])):
        v, a, t = by_role["verifier"].get(key), by_role["adjudicator"].get(key), tester.get(key)
        if a:
            grade, source, verdict = a, SRC_ADJ, a["verdict"]
            if v and t and len({t, v["verdict"], a["verdict"]}) == 3:     # all three differ (docs/03)
                source, verdict = SRC_THREE_WAY, "indeterminate"
        elif v and t and t == v["verdict"]:
            grade, source, verdict = v, SRC_AGREED, v["verdict"]
        elif v and t:
            grade, source, verdict = v, SRC_SPLIT, v["verdict"]
        else:
            grade, source, verdict = v, SRC_NO_TESTER, v["verdict"]
        reason = grade.get("reason") or ""
        if source == SRC_THREE_WAY:
            reason = "ambiguous_criterion"
        elif verdict != "indeterminate":
            reason = ""
        rows.append({"key": key, "verdict": verdict, "reason": reason, "evidence": list(grade.get("evidence") or []),
                     "source": source, "pass_label": grade.get("pass_label", ""), "notes": grade.get("notes", "")})
    return as_of, rows


AC_RE = re.compile(r"(?:^|\s)-?\s*id:\s*[\"']?((?:DES|FUN|API|SEC|VAPT)-\d{3}-AC\d{2,})\b")


def _run_json(run_dir: Path) -> dict:
    for p in (run_dir / "TESTER" / "run.json", run_dir / "run.json"):
        if p.is_file():
            try:
                run = json.loads(p.read_text())
                return run if isinstance(run, dict) else {}
            except Exception:  # noqa: BLE001
                return {}
    return {}


def _find_cases_dir(run_dir: Path) -> Path | None:
    """Same lookup as validate.py: <project>/cases beside the runs folder."""
    for d in (run_dir.parent.parent / "cases", run_dir.parent / "cases"):
        if d.is_dir():
            return d
    return None


def defined_criteria(run_dir: Path) -> list[str]:
    """Criterion IDs the run is meant to cover: those in the case files of the run's cases, plus those its
    steps list in run.json. Case files are read without a YAML library (the `- id: <CASE>-ACnn` lines)."""
    run = _run_json(run_dir)
    found: set[str] = set()
    for s in run.get("steps", []):
        found.update(c for c in s.get("criteria", []) if isinstance(c, str))
    cases_dir = _find_cases_dir(run_dir)
    if cases_dir:
        for ref in run.get("cases", []):
            cid = ref.get("id") if isinstance(ref, dict) else None
            cf = cases_dir / f"{cid}.yaml"
            if cid and cf.is_file():
                for line in cf.read_text(encoding="utf-8").splitlines():
                    m = AC_RE.search(line)
                    if m:
                        found.add(m.group(1))
    return sorted(found)


def ungraded_criteria(run_dir: Path) -> list[str]:
    """Defined criteria that have no verdict from the Verifier or the Adjudicator."""
    _, by_role = _latest_by_role(run_dir)
    graded = set(by_role["verifier"]) | set(by_role["adjudicator"])
    return [c for c in defined_criteria(run_dir) if c not in graded]
