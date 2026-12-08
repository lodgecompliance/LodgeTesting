#!/usr/bin/env python3
"""Framework-free Tester ↔ Verifier ↔ Adjudicator loop.

The deterministic parts of the method live here (packet building with information
separation, comparison, majority rule). The LLM calls are injected as plain callables,
so any provider works: `def llm(system: str, user: str) -> str`.

  python integrations/plain-python/oe_loop.py packet --run <run dir> --cases <cases dir>
  python integrations/plain-python/oe_loop.py decide --run <run dir>     # compare TESTER/run.json with VERIFIER/verdicts*.json

Library use:
  from oe_loop import verifier_packet, decide, compare_steps
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ROOT / "skills"


def load_skill(name: str) -> str:
    return (SKILLS / name / "SKILL.md").read_text()


def system_prompt(role: str, config_text: str) -> str:
    skill = {"tester": "run-test", "verifier": "verify-test-run", "adjudicator": "verify-test-run",
             "designer": "design-test-case", "auditor": "investigate-finding"}[role]
    extra = ""
    if role == "adjudicator":
        extra = ("\n\nYou are the fresh-context ADJUDICATOR. Follow sections 2-3 of verify-test-run only. "
                 "You have not seen and must not ask for any other grader's verdict.")
    return (load_skill("outcome-engineering-testing") + "\n\n" + load_skill(skill) + extra +
            "\n\n# Project config (oe.config.yaml)\n```yaml\n" + config_text + "\n```")


def verifier_packet(run_dir: Path, cases_dir: Path, steps: list[int] | None = None) -> str:
    """What the Verifier/Adjudicator may see: ACs + EVID manifest + text evidence. Never TESTER/."""
    import yaml
    man = json.loads((run_dir / "EVID" / "manifest.json").read_text())
    case_ids = sorted({f["case_id"] for f in man["files"]})
    parts = [f"# Run {man['run_id']}: grading packet", "Grade each criterion pass/fail/indeterminate from this evidence only.",
             "Return JSON matching schemas/verdict.schema.json.\n", "## Acceptance criteria"]
    for cid in case_ids:
        p = cases_dir / f"{cid}.yaml"
        if p.exists():
            c = yaml.safe_load(p.read_text())
            parts.append(f"### {cid} v{c['version']}: {c['title']}\npreconditions: {c.get('preconditions', [])}")
            for ac in c["acceptance_criteria"]:
                parts.append(f"- **{ac['id']}** ({ac['source_of_truth']}): {ac['text']} | indeterminate when: {ac['indeterminate_when']}"
                             + (f" | expect {ac['expect']}" if ac.get("expect") else "") + (f" | forbid {ac['forbid']}" if ac.get("forbid") else ""))
    parts.append("\n## Evidence manifest")
    for f in man["files"]:
        if steps and f.get("step") and f["step"] not in steps:
            continue
        parts.append(f"- `{f['path']}` case={f['case_id']} acs={f.get('criterion_ids')} step={f.get('step')} "
                     f"pass={f.get('pass_label')} source={f['source']} role={f.get('actor_role')} at={f['captured_at']}")
    parts.append("\n## Text evidence (images are attached separately by your runtime)")
    for f in man["files"]:
        p = run_dir / "EVID" / f["path"]
        if p.suffix in (".json", ".txt") and p.stat().st_size < 20000:
            parts.append(f"### {f['path']}\n```\n{p.read_text()}\n```")
    return "\n".join(parts)


def decide(tester: str | None, verifier: str | None, adjudicator: str | None = None) -> tuple[str | None, str | None]:
    """Return (accepted_verdict, decision_path). (None, 'needs_adjudication') when a split has no ADJ yet."""
    if tester is None or verifier is None:
        return None, None
    if tester == verifier:
        return tester, "agree"
    if adjudicator is None:
        return None, "needs_adjudication"
    top, n = Counter([tester, verifier, adjudicator]).most_common(1)[0]
    return (top, "adjudicated") if n >= 2 else ("indeterminate", "indeterminate")


def rollup(verdicts: list[str]) -> str:
    if "fail" in verdicts:
        return "fail"
    if "indeterminate" in verdicts or not verdicts:
        return "indeterminate"
    return "pass"


def latest_grades(run_dir: Path, role: str) -> dict[int, str]:
    """Latest per-step roll-up from VERIFIER/verdicts*.json for a grader role (later passes override)."""
    files = sorted((run_dir / "VERIFIER").glob("verdicts*.json"),
                   key=lambda p: json.loads(p.read_text())["graded_at"])
    by_ac: dict[str, tuple[int, str]] = {}
    for p in files:
        v = json.loads(p.read_text())
        if v["grader_role"] != role:
            continue
        for g in v["grades"]:
            if g.get("criterion_id") and g.get("step"):
                by_ac[g["criterion_id"]] = (g["step"], g["verdict"])
    steps: dict[int, list[str]] = {}
    for step, verdict in by_ac.values():
        steps.setdefault(step, []).append(verdict)
    return {s: rollup(vs) for s, vs in steps.items()}


def compare_steps(run_dir: Path) -> list[dict]:
    run = json.loads((run_dir / "TESTER" / "run.json").read_text())
    ver, adj = latest_grades(run_dir, "verifier"), latest_grades(run_dir, "adjudicator")
    out = []
    for s in run.get("steps", []):
        acc, path = decide(s.get("tester_verdict"), ver.get(s["n"]), adj.get(s["n"]))
        out.append({"step": s["n"], "tester": s.get("tester_verdict"), "verifier": ver.get(s["n"]),
                    "adjudicator": adj.get(s["n"]), "accepted": acc, "decision_path": path})
    return out


def run_loop(run_dir: Path, cases_dir: Path, config_path: Path, verifier_llm, adjudicator_llm) -> list[dict]:
    """One verification round. Tester work (execution, evidence, run.json) happens before this."""
    cfg = config_path.read_text()
    packet = verifier_packet(run_dir, cases_dir)
    vjson = json.loads(verifier_llm(system_prompt("verifier", cfg), packet))
    (run_dir / "VERIFIER" / f"verdicts_{vjson['pass_label'].replace(' ', '_')}.json").write_text(json.dumps(vjson, indent=2))
    result = compare_steps(run_dir)
    splits = [r["step"] for r in result if r["decision_path"] == "needs_adjudication"]
    if splits:
        # Fresh context: a NEW call with no history, only ACs + EVID for the split steps.
        ajson = json.loads(adjudicator_llm(system_prompt("adjudicator", cfg), verifier_packet(run_dir, cases_dir, splits)))
        (run_dir / "VERIFIER" / "verdicts_adjudicator.json").write_text(json.dumps(ajson, indent=2))
        result = compare_steps(run_dir)
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("packet"); p.add_argument("--run", type=Path, required=True); p.add_argument("--cases", type=Path, required=True)
    p.add_argument("--steps", type=lambda s: [int(x) for x in s.split(",")])
    d = sub.add_parser("decide"); d.add_argument("--run", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.cmd == "packet":
        print(verifier_packet(a.run, a.cases, a.steps))
    else:
        print(json.dumps(compare_steps(a.run), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
