"""Shared helpers for the OE testing tools. Standard library only."""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
from pathlib import Path

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None  # type: ignore

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_DIR = REPO_ROOT / "schemas"
TEMPLATE_DIR = REPO_ROOT / "templates"

RUN_ID_RE = re.compile(r"^(?P<prefix>[A-Z][A-Z0-9]*)-RUN-(?P<date>\d{8})-(?P<nn>\d{2})-(?P<kind>[OS])$")
CASE_FROM_NAME_RE = re.compile(r"^((?:DES|FUN|API|SEC|VAPT)-\d{3})")
AC_FROM_NAME_RE = re.compile(r"_(AC\d{2})(?:_|\.|$)")
VERDICT_WORDS = re.compile(r"(?i)(^|[_\-.])(pass|passed|fail|failed|ok|broken|bug|verdict)([_\-.]|$)")


def now_iso(tz: str | None = None) -> str:
    """Current time as ISO 8601 with UTC offset, in the given IANA zone (or local).

    If SOURCE_DATE_EPOCH is set (the reproducible-builds convention), that instant is used
    instead, so rebuilt example data keeps stable timestamps. Never set it in a real run.
    """
    sde = os.environ.get("SOURCE_DATE_EPOCH")
    if sde:
        t = _dt.datetime.fromtimestamp(int(sde), _dt.timezone.utc)
        z = ZoneInfo(tz) if tz and ZoneInfo is not None else _dt.datetime.now().astimezone().tzinfo
        return t.astimezone(z).isoformat(timespec="seconds")
    if tz and ZoneInfo is not None:
        return _dt.datetime.now(ZoneInfo(tz)).isoformat(timespec="seconds")
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def sha256_file(path: os.PathLike | str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def guess_ids(filename: str) -> tuple[str | None, list[str]]:
    """Infer case and criterion IDs from an evidence file name like FUN-008_AC02_x.png."""
    m = CASE_FROM_NAME_RE.match(filename)
    case = m.group(1) if m else None
    acs = [f"{case}-{a}" for a in AC_FROM_NAME_RE.findall(filename)] if case else []
    return case, acs


def find_run_id(evid_dir: Path) -> str | None:
    """Walk up from an EVID folder to find a directory named like a run ID."""
    for p in [evid_dir, *evid_dir.parents]:
        if RUN_ID_RE.match(p.name):
            return p.name
    return None


def load_manifest(evid_dir: Path, run_id: str | None = None) -> dict:
    mpath = evid_dir / "manifest.json"
    if mpath.exists():
        return json.loads(mpath.read_text())
    return {"run_id": run_id or find_run_id(evid_dir) or "UNSET-RUN-00000000-00-O",
            "generated_by": "LodgeTesting", "files": []}


def add_to_manifest(evid_dir: Path, file_path: Path, *, case_id: str | None = None,
                    criterion_ids: list[str] | None = None, tool: str | None = None,
                    source: str | None = None, actor_role: str | None = None,
                    description: str | None = None, redactions: list[str] | None = None,
                    pass_label: str | None = None, url: str | None = None,
                    step: int | None = None, tz: str | None = None) -> dict:
    """Add a file to EVID/manifest.json, or refresh an existing entry.

    Refreshing (e.g. after redact_image.py --in-place) keeps the original
    captured_at/source/tool, updates the hash, and appends redaction notes.
    """
    evid_dir = Path(evid_dir)
    file_path = Path(file_path)
    rel = file_path.resolve().relative_to(evid_dir.resolve()).as_posix()
    man = load_manifest(evid_dir)
    old = next((f for f in man["files"] if f["path"] == rel), None)
    guessed_case, guessed_acs = guess_ids(file_path.name)
    entry: dict = dict(old) if old else {
        "path": rel, "case_id": case_id or guessed_case,
        "criterion_ids": guessed_acs, "captured_at": now_iso(tz),
        "tool": tool or "manual", "source": source or "agent"}
    if not entry.get("case_id"):
        raise ValueError(f"cannot infer case ID from {file_path.name!r}; pass case_id (e.g. FUN-001)")
    entry["sha256"] = sha256_file(file_path)
    if case_id:
        entry["case_id"] = case_id
    if criterion_ids is not None:
        entry["criterion_ids"] = criterion_ids
    if old and tool and tool != entry.get("tool"):
        entry["tool"] = f"{entry.get('tool')} + {tool}"
    for k, v in (("actor_role", actor_role), ("description", description),
                 ("pass_label", pass_label), ("url", url), ("step", step)):
        if v:
            entry[k] = v
    if redactions:
        entry["redactions"] = list(entry.get("redactions", [])) + list(redactions)
    man["files"] = [f for f in man["files"] if f["path"] != rel] + [entry]
    (evid_dir / "manifest.json").write_text(json.dumps(man, indent=2) + "\n")
    return entry
