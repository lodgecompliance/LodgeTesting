#!/usr/bin/env python3
"""Validate OE files and folders against the schemas, plus cross-checks the schemas can't express.

  validate.py examples/acme-bookings          # whole project: config, adapter, cases, runs, registers
  validate.py my/cases/FUN-001.yaml           # one file (kind detected from name/content)
  validate.py runs/OE-RUN-20260115-01-O       # one run: schemas + manifest hashes + cross-refs + scans
  validate.py runs/X/EVID                     # just an evidence folder (what a Verifier runs first)
  validate.py --kind test-case some.yaml      # force a schema
  validate.py --config oe.config.yaml --scan runs/X   # scan evidence text for forbidden data

Kinds: config, adapter, test-case, run, verdict, bug, manifest, annotations.
Exit code 0 = no errors (warnings allowed unless --strict), 1 = errors.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from oe_common import RUN_ID_RE, SCHEMA_DIR, TEMPLATE_DIR, VERDICT_WORDS, sha256_file  # noqa: E402

SCHEMAS = {"config": "config.schema.json", "adapter": "adapter.schema.json", "test-case": "test-case.schema.json",
           "run": "run.schema.json", "verdict": "verdict.schema.json", "bug": "bug.schema.json",
           "manifest": "evidence-manifest.schema.json", "annotations": "annotations.schema.json"}
TEXT_EXT = {".html", ".htm", ".json", ".txt", ".md", ".csv", ".log", ".xml", ".yaml", ".yml", ".har", ".eml"}
# Evidence files that are empty or too small to be real captures (warning only).
SMALL_BINARY_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".pdf"}
SMALL_BINARY_BYTES = 200
# Always-on secret patterns for evidence text (redaction failures).
SECRET_PATTERNS = [
    (re.compile(r"(?i)\bauthorization\"?\s*[:=]\s*\"?(bearer|basic)\s+(?!\[REDACTED\])[a-z0-9._~+/=-]{12,}"), "unredacted Authorization header"),
    (re.compile(r"(?i)\"(cookie|set-cookie)\"\s*:\s*\"(?!\[REDACTED\])[^\"]{8,}\""), "unredacted cookie header"),
    (re.compile(r"\bsk_live_[A-Za-z0-9]{8,}"), "live payment secret key"),
    (re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"), "private key"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"), "JWT"),
]


class Report:
    def __init__(self):
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.ok: list[str] = []

    def err(self, where, msg): self.errors.append(f"ERROR {where}: {msg}")
    def warn(self, where, msg): self.warnings.append(f"WARN  {where}: {msg}")
    def good(self, where, msg="ok"): self.ok.append(f"OK    {where}: {msg}")


def load(path: Path):
    text = path.read_text(encoding="utf-8")
    if path.suffix in (".yaml", ".yml"):
        import yaml
        return yaml.safe_load(text)
    return json.loads(text)


_validators: dict = {}


def validator(kind: str):
    if kind not in _validators:
        from jsonschema import Draft202012Validator, FormatChecker
        schema = json.loads((SCHEMA_DIR / SCHEMAS[kind]).read_text())
        _validators[kind] = Draft202012Validator(schema, format_checker=FormatChecker())
    return _validators[kind]


def detect_kind(path: Path, data) -> str | None:
    n = path.name
    if n == "manifest.json":
        return "manifest"
    if n == "annotations.json":
        return "annotations"
    if n.endswith("config.yaml") or n.endswith("config.yml"):
        return "config"
    if n in ("adapter.yaml", "adapter.yml"):
        return "adapter"
    if n == "run.json":
        return "run"
    if n.startswith("verdicts") and n.endswith(".json"):
        return "verdict"
    if isinstance(data, dict):
        if "acceptance_criteria" in data:
            return "test-case"
        if re.match(r"^[A-Z][A-Z0-9]*-BUG-\d{4}$", str(data.get("id", ""))):
            return "bug"
        if "grades" in data and "grader_role" in data:
            return "verdict"
    return None


def schema_check(path: Path, kind: str | None, rep: Report):
    try:
        data = load(path)
    except Exception as exc:  # noqa: BLE001
        rep.err(path, f"cannot parse: {exc}")
        return None, None
    kind = kind or detect_kind(path, data)
    if kind is None:
        return None, data
    errs = sorted(validator(kind).iter_errors(data), key=lambda e: list(e.path))
    if errs:
        for e in errs[:20]:
            loc = "/".join(str(p) for p in e.path) or "(root)"
            rep.err(path, f"[{kind}] {loc}: {e.message}")
    else:
        rep.good(path, kind)
    if kind == "test-case" and not errs:
        case_checks(path, data, rep)
    return kind, data


def case_checks(path: Path, c: dict, rep: Report):
    cid = c["id"]
    if not cid.startswith(c["track"] + "-"):
        rep.err(path, f"track {c['track']} does not match id {cid}")
    if path.stem != cid and path.suffix in (".yaml", ".yml") and "template" not in str(path):
        rep.warn(path, f"file name should be {cid}.yaml")
    ids = [a["id"] for a in c["acceptance_criteria"]]
    for a in ids:
        if not a.startswith(cid + "-AC"):
            rep.err(path, f"criterion {a} does not belong to {cid}")
    for a, n in Counter(ids).items():
        if n > 1:
            rep.err(path, f"duplicate criterion id {a}")
    if c.get("maturity") == "proven" and c.get("consecutive_agreeing_runs", 0) < 1:
        rep.warn(path, "maturity is proven but consecutive_agreeing_runs is 0")


def scan_text(path: Path, rep: Report, forbidden: dict | None):
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except Exception:  # noqa: BLE001
        return
    for rx, label in SECRET_PATTERNS:
        if rx.search(text):
            rep.err(path, f"possible secret in evidence: {label}")
    if forbidden:
        for ident in forbidden.get("identifiers", []) or []:
            if ident and ident.lower() in text.lower():
                rep.err(path, f"forbidden identifier present: {ident!r}")
        for pat in forbidden.get("patterns", []) or []:
            if re.search(pat, text):
                rep.err(path, f"forbidden pattern matched: {pat!r}")


def check_evid(evid: Path, rep: Report, forbidden: dict | None, run_id: str | None = None,
               run_cases: set | None = None):
    mpath = evid / "manifest.json"
    if not mpath.exists():
        rep.err(evid, "no manifest.json (use tools/manifest.py add, or capture_spa.py)")
        man = {"files": []}
    else:
        _, man = schema_check(mpath, "manifest", rep)
        man = man or {"files": []}
        if run_id and man.get("run_id") != run_id:
            rep.err(mpath, f"run_id {man.get('run_id')} != folder {run_id}")
    listed = set()
    for e in man.get("files", []):
        p = evid / e.get("path", "")
        listed.add(e.get("path"))
        if not p.is_file():
            rep.err(mpath, f"listed file missing: {e.get('path')}")
        elif e.get("sha256") and sha256_file(p) != e["sha256"]:
            rep.err(mpath, f"hash mismatch (evidence changed after capture): {e.get('path')}")
        if run_cases and e.get("case_id") and e["case_id"] not in run_cases:
            rep.warn(mpath, f"{e.get('path')} is for {e['case_id']}, which is not in this run's cases")
    for p in sorted(evid.rglob("*")):
        if not p.is_file() or p.name == "manifest.json":
            continue
        rel = p.relative_to(evid).as_posix()
        if rel not in listed:
            rep.warn(evid, f"file not in manifest: {rel}")
        size = p.stat().st_size
        if size == 0:
            rep.warn(evid, f"empty evidence file (0 bytes): {rel}")
        elif p.suffix.lower() in SMALL_BINARY_EXT and size < SMALL_BINARY_BYTES:
            rep.warn(evid, f"trivially small evidence file ({size} bytes): {rel}")
        if "__annotated" in p.stem:
            rep.err(evid, f"annotated copy inside EVID (move it to TESTER/annotated or VERIFIER/annotated): {rel}")
        if VERDICT_WORDS.search(p.stem):
            rep.warn(evid, f"verdict-like word in evidence file name (EVID must hold raw evidence only): {rel}")
        if p.suffix.lower() in TEXT_EXT:
            scan_text(p, rep, forbidden)
    return listed


def find_config(start: Path) -> Path | None:
    for d in [start, *start.parents]:
        for name in ("oe.config.yaml", "oe.config.yml"):
            if (d / name).exists():
                return d / name
    return None


def find_cases_dir(run_dir: Path) -> Path | None:
    """The case library next to the runs folder (<project>/cases), if there is one."""
    for d in (run_dir.parent.parent / "cases", run_dir.parent / "cases"):
        if d.is_dir():
            return d
    return None


def check_evidence_coverage(run_dir: Path, run: dict, rep: Report):
    """Warn for each acceptance criterion that names required evidence but has no manifest entry.

    An entry matches by `criterion_ids`, or, if it names no criteria, by `step` when the run's step lists that criterion."""
    cases_dir = find_cases_dir(run_dir)
    mpath = run_dir / "EVID" / "manifest.json"
    if not cases_dir or not mpath.exists():
        return
    try:
        files = json.loads(mpath.read_text()).get("files", [])
    except Exception:  # noqa: BLE001 - schema_check already reported it
        return
    if not files:   # nothing captured yet (fresh run): no per-criterion noise
        return
    steps_of: dict[str, set] = {}
    for s in run.get("steps", []):
        for c in s.get("criteria", []):
            steps_of.setdefault(c, set()).add(s.get("n"))
    for ref in run.get("cases", []):
        cf = cases_dir / f"{ref['id']}.yaml"
        if not cf.exists():
            continue
        try:
            case = load(cf)
            acs = case["acceptance_criteria"]
        except Exception:  # noqa: BLE001
            continue
        for ac in acs:
            if not ac.get("evidence_required"):
                continue
            aid = ac["id"]
            hit = any(aid in (f.get("criterion_ids") or []) or
                      (not f.get("criterion_ids") and f.get("step") in steps_of.get(aid, ()))
                      for f in files)
            if not hit:
                rep.warn(mpath, f"{aid} requires evidence ({'; '.join(ac['evidence_required'])}) "
                                f"but no manifest entry lists it (criterion_ids/step)")


def check_run(run_dir: Path, rep: Report, forbidden: dict | None):
    run_id = run_dir.name if RUN_ID_RE.match(run_dir.name) else None
    if not run_id:
        rep.warn(run_dir, "folder name is not a run ID")
    run = None
    run_json = run_dir / "TESTER" / "run.json"
    if not run_json.exists() and (run_dir / "run.json").exists():
        run_json = run_dir / "run.json"
    if run_json.exists():
        _, run = schema_check(run_json, "run", rep)
        if run and run_id and run.get("run_id") != run_id:
            rep.err(run_json, f"run_id {run.get('run_id')} != folder {run_id}")
    else:
        rep.err(run_dir, "no TESTER/run.json")
    for sub in ("EVID", "TESTER", "VERIFIER"):
        if not (run_dir / sub).is_dir():
            rep.err(run_dir, f"missing {sub}/")
    run_cases = {c["id"] for c in (run or {}).get("cases", [])} if isinstance(run, dict) else None
    listed = check_evid(run_dir / "EVID", rep, forbidden, run_id, run_cases) if (run_dir / "EVID").is_dir() else set()

    if isinstance(run, dict):
        check_evidence_coverage(run_dir, run, rep)

    vrf = run_dir / "VERIFIER" / "VRF.md"
    if vrf.is_file():
        import current_verdicts
        if current_verdicts.is_stale(run_dir):
            rep.warn(vrf, "CURRENT VERDICTS table is out of date; run: python tools/current_verdicts.py --write " + str(run_dir))

    for vf in sorted((run_dir / "VERIFIER").glob("verdicts*.json")) if (run_dir / "VERIFIER").is_dir() else []:
        _, v = schema_check(vf, "verdict", rep)
        if not isinstance(v, dict):
            continue
        if run_id and v.get("run_id") != run_id:
            rep.err(vf, f"run_id {v.get('run_id')} != folder {run_id}")
        for g in v.get("grades", []):
            for ev in g.get("evidence", []):
                ref = ev[5:] if ev.startswith("EVID/") else ev
                if ref not in listed and not (run_dir / "EVID" / ref).is_file():
                    rep.err(vf, f"{g.get('criterion_id') or 'step ' + str(g.get('step'))} cites missing evidence {ev}")
            cid = g.get("criterion_id")
            if run_cases and cid and cid.rsplit("-AC", 1)[0] not in run_cases:
                rep.err(vf, f"{cid} is not a criterion of this run's cases")
        if v.get("grader_role") in ("verifier", "adjudicator") and v.get("blind") is False:
            rep.warn(vf, "grading pass is marked not blind")

    if isinstance(run, dict):
        for s in run.get("steps", []):
            t, ve, a, acc, path = (s.get(k) for k in ("tester_verdict", "verifier_verdict", "adjudicator_verdict",
                                                       "accepted_verdict", "decision_path"))
            where = f"{run_json} step {s.get('n')}"
            if acc is None:
                continue
            if path == "agree" and not (t == ve == acc):
                rep.err(where, f"decision_path agree but tester={t} verifier={ve} accepted={acc}")
            if path == "adjudicated":
                votes = Counter(x for x in (t, ve, a) if x)
                top, n = votes.most_common(1)[0] if votes else (None, 0)
                if n < 2 or top != acc:
                    rep.err(where, f"adjudicated but majority of {t}/{ve}/{a} is not {acc}")
            if path == "indeterminate" and acc != "indeterminate":
                rep.err(where, "decision_path indeterminate requires accepted_verdict indeterminate")
            if acc == "indeterminate" and not s.get("indeterminate_reason"):
                rep.warn(where, "indeterminate step without indeterminate_reason")
        for c in run.get("cleanup", []):
            if c.get("status") == "pending" and run.get("status") == "closed":
                rep.err(run_json, f"run closed with pending cleanup: {c.get('artifact')}")
        for actor in ("tester",):
            acts = run.get("actors", {})
            if acts.get("tester") and acts.get("tester") == acts.get("verifier"):
                rep.err(run_json, "tester and verifier must be different actors")
    check_annotations(run_dir, rep)

    for bad in run_dir.rglob("*"):
        if "canary" in bad.name.lower() and "key" in bad.name.lower():
            rep.err(bad, "canary key must never be inside a run folder")


ANNOTATION_DIRS = {"TESTER/annotated": ("tester",), "VERIFIER/annotated": ("verifier",),
                   "VERIFIER/annotated_adjudicator": ("adjudicator",), "REPORT/annotated": ("human",)}


def check_annotations(run_dir: Path, rep: Report):
    """Annotated copies: right folder for the role, source still matches its manifest hash, copy unchanged."""
    man_path = run_dir / "EVID" / "manifest.json"
    try:
        man = {f["path"]: f.get("sha256") for f in json.loads(man_path.read_text()).get("files", [])} if man_path.is_file() else {}
    except Exception:  # noqa: BLE001 - check_evid reports the parse error
        man = {}
    for idx in sorted(run_dir.rglob("annotations.json")):
        folder = idx.parent.relative_to(run_dir).as_posix()
        if folder.startswith("EVID"):
            rep.err(idx, "annotations belong outside EVID/")
            continue
        _, data = schema_check(idx, "annotations", rep)
        if not isinstance(data, dict):
            continue
        roles = ANNOTATION_DIRS.get(folder)
        if roles and data.get("role") not in roles:
            rep.err(idx, f"{folder}/ is for {roles[0]} annotations, not {data.get('role')}")
        listed = set()
        for a in data.get("annotations", []):
            listed.add(a.get("file"))
            f = idx.parent / a.get("file", "")
            if not f.is_file():
                rep.err(idx, f"annotated copy missing: {a.get('file')}")
            elif a.get("sha256") and sha256_file(f) != a["sha256"]:
                rep.err(idx, f"annotated copy changed after it was made: {a.get('file')}")
            src = str(a.get("source", ""))
            rel = src[5:] if src.startswith("EVID/") else None
            if rel is None:
                rep.warn(idx, f"{a.get('file')} is not derived from EVID/ ({src})")
            elif rel not in man:
                rep.err(idx, f"{a.get('file')}: source {src} is not in EVID/manifest.json")
            elif man[rel] and man[rel] != a.get("source_sha256"):
                rep.err(idx, f"{a.get('file')}: source {src} changed since it was annotated (re-annotate from the current file)")
        for p in sorted(idx.parent.glob("*__annotated*")):
            if p.name not in listed:
                rep.warn(idx, f"annotated copy not listed in annotations.json: {p.name}")


def check_registers(reg_dir: Path, rep: Report):
    for name in ("runs.csv", "bugs.csv", "improvements.csv"):
        p = reg_dir / name
        if not p.exists():
            continue
        want = (TEMPLATE_DIR / "registers" / name).read_text().strip().splitlines()[-1].split(",")
        with p.open(newline="") as fh:
            rows = list(csv.reader(fh))
        if not rows or rows[0] != want:
            rep.err(p, "header does not match templates/registers/" + name)
            continue
        for i, r in enumerate(rows[1:], start=2):
            if len(r) != len(want):
                rep.err(p, f"line {i}: {len(r)} columns, expected {len(want)}")
        rep.good(p, f"register, {len(rows) - 1} row(s)")


def walk(target: Path, rep: Report, kind: str | None, forbidden: dict | None):
    if target.is_file():
        schema_check(target, kind, rep)
        return
    if RUN_ID_RE.match(target.name) or ((target / "EVID").is_dir() and (target / "TESTER").is_dir()):
        check_run(target, rep, forbidden)
        return
    if target.name == "EVID" or (target / "manifest.json").exists():
        run_id = target.parent.name if RUN_ID_RE.match(target.parent.name) else None
        check_evid(target, rep, forbidden, run_id)
        return
    if target.name == "registers":
        check_registers(target, rep)
        return
    for p in sorted(target.iterdir()):
        if p.name.startswith(".") or p.name in ("schemas", "__pycache__", "node_modules"):
            continue
        if p.is_dir():
            walk(p, rep, kind, forbidden)
        elif p.suffix in (".yaml", ".yml", ".json"):
            try:
                data = load(p)
            except Exception as exc:  # noqa: BLE001
                rep.err(p, f"cannot parse: {exc}")
                continue
            k = kind or detect_kind(p, data)
            if k:
                schema_check(p, k, rep)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", type=Path)
    ap.add_argument("--kind", choices=sorted(SCHEMAS))
    ap.add_argument("--config", type=Path, help="oe.config.yaml whose forbidden_data is used for --scan")
    ap.add_argument("--scan", action="store_true", help="scan evidence for forbidden data (auto-on when a config is found)")
    ap.add_argument("--strict", action="store_true", help="treat warnings as errors")
    ap.add_argument("-q", "--quiet", action="store_true", help="only print problems and the summary")
    args = ap.parse_args(argv)

    rep = Report()
    for target in args.paths:
        if (target.is_dir() and (target / "project.yaml").exists()) or target.name == "project.yaml":
            root = target if target.is_dir() else target.parent
            try:
                import set_copyright
                probs = set_copyright.check(root)
                if probs:
                    for pr in probs:
                        rep.err(root / "project.yaml", pr)
                else:
                    rep.good(root / "project.yaml", "copyright lines in sync (NOTICE, README.md)")
            except SystemExit as exc:
                rep.err(root / "project.yaml", str(exc))
        if not target.exists():
            rep.err(target, "does not exist")
            continue
        cfg_path = args.config or find_config(target if target.is_dir() else target.parent)
        forbidden = None
        if cfg_path and (args.scan or args.config is None):
            try:
                cfg = load(cfg_path)
                forbidden = (cfg or {}).get("forbidden_data")
            except Exception:  # noqa: BLE001
                forbidden = None
        if target.name != "project.yaml":
            walk(target, rep, args.kind, forbidden)

    if not args.quiet:
        for line in rep.ok:
            print(line)
    for line in rep.warnings + rep.errors:
        print(line)
    print(f"\n{len(rep.ok)} ok, {len(rep.warnings)} warning(s), {len(rep.errors)} error(s)")
    if rep.errors or (args.strict and rep.warnings):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
