import json
import sqlite3
import subprocess
import sys
import threading
from http.server import ThreadingHTTPServer

import pytest

from conftest import ROOT

sys.path.insert(0, str(ROOT / "adapters" / "examples" / "backend-db-readonly"))
sys.path.insert(0, str(ROOT / "examples" / "acme-bookings" / "demo"))
from db_readonly_check import ReadOnlyViolation, connect_sqlite_ro, guard  # noqa: E402


def test_sql_guard():
    assert guard("SELECT 1;") == "SELECT 1"
    for bad in ("DELETE FROM t", "SELECT 1; DROP TABLE t", "WITH x AS (SELECT 1) UPDATE t SET a=1",
                "PRAGMA writable_schema=1", "select * from t where 1=1; insert into t values(1)"):
        with pytest.raises(ReadOnlyViolation):
            guard(bad)
    assert guard("SELECT 'delete me' AS label")  # keywords inside string literals are fine


def test_readonly_connection_blocks_writes_even_without_guard(tmp_path):
    db = tmp_path / "x.db"
    c = sqlite3.connect(db); c.execute("CREATE TABLE t(a)"); c.commit(); c.close()
    ro = connect_sqlite_ro(db)
    with pytest.raises(sqlite3.OperationalError):
        ro.execute("INSERT INTO t VALUES (1)")


def test_api_check_against_stub(tmp_path, monkeypatch):
    import build_demo_evidence as demo
    srv = ThreadingHTTPServer(("127.0.0.1", 8765), demo.Stub)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        evid = tmp_path / "OE-RUN-20270101-01-O" / "EVID"
        env = {"ACME_API_KEY": "test-key-value-1234567890", "PATH": "/usr/bin:/bin"}
        checks = ROOT / "adapters" / "examples" / "rest-api" / "checks.example.yaml"
        r = subprocess.run([sys.executable, str(ROOT / "adapters/examples/rest-api/api_check.py"),
                            "--adapter", str(ROOT / "adapters/examples/rest-api/adapter.yaml"), "--env", "local",
                            "--checks", str(checks), "--out", str(evid)], capture_output=True, text=True, env=env)
        assert r.returncode == 0, r.stderr
    finally:
        srv.shutdown(); srv.server_close()
    res = {p.name: json.loads(p.read_text()) for p in evid.glob("API-*.json")}
    assert res["API-001_AC01_health_exchange.json"]["response"]["status"] == 200
    assert res["API-001_AC02_list_rooms_unauth_exchange.json"]["response"]["status"] == 401
    auth = res["API-001_AC03_list_rooms_auth_exchange.json"]
    assert auth["response"]["status"] == 200
    assert auth["request"]["headers"]["X-Api-Key"] == "[REDACTED]"
    assert "test-key-value" not in "".join(p.read_text() for p in evid.glob("*.json"))


def test_api_check_refuses_state_changing(tmp_path):
    chk = tmp_path / "c.yaml"
    chk.write_text("- {case: API-001, ac: AC09, name: create, method: POST, path: /v1/bookings, json: {a: 1}}\n")
    r = subprocess.run([sys.executable, str(ROOT / "adapters/examples/rest-api/api_check.py"),
                        "--adapter", str(ROOT / "adapters/examples/rest-api/adapter.yaml"), "--env", "local",
                        "--checks", str(chk), "--out", str(tmp_path / "EVID")], capture_output=True, text=True)
    assert r.returncode != 0 and "state-changing" in (r.stderr + r.stdout)
