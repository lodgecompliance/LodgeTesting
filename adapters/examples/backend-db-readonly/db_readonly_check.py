#!/usr/bin/env python3
"""Run read-only SQL checks and save the results as evidence.

  python adapters/examples/backend-db-readonly/db_readonly_check.py \\
      --sqlite path/to/replica.db --queries queries.example.yaml --out runs/<RUN_ID>/EVID

Three layers of read-only protection:
  1. the connection itself is read-only (SQLite: URI mode=ro + PRAGMA query_only;
     Postgres: a SELECT-only role + `SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY`),
  2. a statement guard that accepts a single SELECT/WITH statement only,
  3. parameters are bound, never interpolated.
Output: <CASE>_<AC>_<name>_query.json (SQL, params, columns, rows, row count) + manifest entry.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from oe_common import add_to_manifest, now_iso  # noqa: E402

WRITE_WORDS = re.compile(r"(?i)\b(insert|update|delete|merge|upsert|drop|alter|create|truncate|grant|revoke|attach|detach|pragma|vacuum|replace|copy|call|exec|execute|lock)\b")


class ReadOnlyViolation(RuntimeError):
    pass


def guard(sql: str) -> str:
    s = sql.strip().rstrip(";").strip()
    if ";" in s:
        raise ReadOnlyViolation("multiple statements are not allowed")
    if not re.match(r"(?is)^(select|with)\b", s):
        raise ReadOnlyViolation("only SELECT / WITH queries are allowed")
    if WRITE_WORDS.search(re.sub(r"'[^']*'", "''", s)):
        raise ReadOnlyViolation("write/DDL keyword found in query")
    return s


def connect_sqlite_ro(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{path.resolve()}?mode=ro", uri=True)
    conn.execute("PRAGMA query_only = ON")
    return conn


def run(conn, q: dict, out: Path, forbidden: list) -> dict:
    sql = guard(q["sql"])
    cur = conn.execute(sql, q.get("params", {}))
    cols = [d[0] for d in cur.description or []]
    rows = [list(r) for r in cur.fetchmany(q.get("max_rows", 200))]
    blob = json.dumps(rows, default=str)
    for ident in forbidden:
        if ident.lower() in blob.lower():
            raise ReadOnlyViolation(f"query returned forbidden identifier {ident!r}; STOP and narrow to test fixtures")
    rec = {"captured_at": now_iso(), "sql": sql, "params": q.get("params", {}), "columns": cols,
           "rows": rows, "row_count": len(rows), "truncated": len(rows) >= q.get("max_rows", 200)}
    fname = f"{q['case']}_{q['ac']}_{q['name']}_query.json"
    (out / fname).write_text(json.dumps(rec, indent=2, default=str))
    add_to_manifest(out, out / fname, case_id=q["case"], criterion_ids=[f"{q['case']}-{q['ac']}"],
                    tool="db_readonly_check.py/sqlite3", source="tool", actor_role="db_readonly",
                    description=f"read-only query, {len(rows)} row(s)")
    return {"file": fname, "row_count": len(rows)}


def main(argv=None) -> int:
    import yaml
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sqlite", type=Path, required=True, help="SQLite file (for Postgres, see README)")
    ap.add_argument("--queries", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--adapter", type=Path, default=Path(__file__).with_name("adapter.yaml"))
    args = ap.parse_args(argv)
    spec = yaml.safe_load(args.adapter.read_text())
    forbidden = spec.get("forbidden_data", {}).get("identifiers", [])
    args.out.mkdir(parents=True, exist_ok=True)
    conn = connect_sqlite_ro(args.sqlite)
    try:
        res = [run(conn, q, args.out, forbidden) for q in yaml.safe_load(args.queries.read_text())]
    finally:
        conn.close()
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
