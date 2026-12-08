#!/usr/bin/env python3
"""Regenerate the sample run's evidence with the framework's real tools.

Starts local stub servers for the fictional app (an SPA public page + a tiny API),
then runs capture_spa.py, api_check.py, db_readonly_check.py and redact_image.py,
and writes mock UI screenshots with Pillow. Everything is fictional and local.

  python examples/acme-bookings/demo/build_demo_evidence.py            # rebuild the bundled run's EVID
  python examples/acme-bookings/demo/build_demo_evidence.py --check    # build into a temp copy and validate
"""
from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
EX = HERE.parent
ROOT = EX.parents[1]
RUN_ID = "ACME-RUN-20261208-01-O"
PY = sys.executable
PORT = 8765

PUBLIC_PAGE = """<!doctype html><html><head><title>Acme Bookings</title>
<style>body{font-family:sans-serif;margin:0;background:#f6f7fb}header{background:#1d3557;color:#fff;padding:16px 24px}
main{max-width:720px;margin:24px auto;background:#fff;padding:24px;border-radius:8px}
.btn{display:inline-block;background:#e63946;color:#fff;padding:10px 16px;border-radius:6px;text-decoration:none}
footer{max-width:720px;margin:0 auto 40px;color:#666;font-size:12px}</style></head>
<body><div id="root"></div>
<script>
// Content is rendered by JavaScript, like a real SPA: a plain "Save HTML" would capture only <div id="root">.
setTimeout(function(){document.getElementById('root').innerHTML =
 '<header><b>Acme Bookings</b></header>' +
 '<main><h1>Your booking AB-000124</h1><p>OE-TEST Cabin 2 &middot; 2 nights &middot; Paid</p>' +
 '<a class="btn" href="#">Manage booking</a></main>' +
 '<footer>Questions? Reply to your confirmation email. &nbsp; <a href="#">Upgrade to Plus</a> for late checkout.</footer>';
 fetch('/v1/health');}, 300);
</script></body></html>"""


class Stub(BaseHTTPRequestHandler):
    def log_message(self, *a):  # quiet
        pass

    def _send(self, code, body, ctype="application/json", extra=None):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Set-Cookie", "acme_session=FAKE-SESSION-VALUE-123456; HttpOnly")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path.startswith("/b/"):
            return self._send(200, PUBLIC_PAGE, "text/html; charset=utf-8")
        if self.path == "/v1/health":
            return self._send(200, json.dumps({"status": "ok"}))
        if self.path == "/v1/rooms":
            if self.headers.get("X-Api-Key"):
                return self._send(200, json.dumps({"rooms": [{"id": "r1", "name": "OE-TEST Cabin"}]}))
            return self._send(401, json.dumps({"error": "missing api key"}), extra={"WWW-Authenticate": "ApiKey"})
        return self._send(404, json.dumps({"error": "not found"}))


def mock_screenshot(path: Path, title: str, lines: list[str], badge: str | None = None, toast: str | None = None):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (900, 560), "#f6f7fb")
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, 900, 56), fill="#1d3557")
    d.text((24, 20), "Acme Bookings   |   app.acme-bookings.example", fill="white")
    d.rectangle((90, 90, 810, 500), fill="white", outline="#dddddd")
    d.text((120, 120), title, fill="#111111")
    y = 170
    for ln in lines:
        d.text((120, y), ln, fill="#333333")
        y += 34
    if badge:
        d.rectangle((640, 110, 790, 140), fill="#ffb703")
        d.text((655, 118), badge, fill="#111111")
    if toast:
        d.rectangle((560, 440, 800, 485), fill="#2a9d8f")
        d.text((580, 456), toast, fill="white")
    img.save(path)


def run(cmd):
    r = subprocess.run([PY, *map(str, cmd)], capture_output=True, text=True)
    if r.returncode not in (0,):
        raise SystemExit(f"command failed ({r.returncode}): {' '.join(map(str, cmd))}\n{r.stdout}\n{r.stderr}")
    return r.stdout


def build(run_dir: Path):
    evid = run_dir / "EVID"
    if evid.exists():
        shutil.rmtree(evid)
    evid.mkdir(parents=True)
    (evid / "manifest.json").write_text(json.dumps({"run_id": RUN_ID, "generated_by": "build_demo_evidence.py", "files": []}, indent=2))
    sys.path.insert(0, str(ROOT / "tools"))
    from oe_common import add_to_manifest

    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Stub)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        # Steps 1-2: mock UI screenshots (in a real run these come from the browser driver)
        shots = [
            ("FUN-001_AC01_booking_created_01.png", "Booking created", ["Reference: AB-000123", "Property: OE-TEST Cabin", "Signed in: qa+customer@acme-bookings.example"], None, None, 1, "initial"),
            ("FUN-001_AC02_checkout_sandbox_01.png", "Checkout", ["Session: cs_test_a1B2c3 (sandbox)", "Amount: $180.00", "Card: test card ending 4242"], "Test mode", None, 2, "initial"),
            ("FUN-001_AC02_booking_status_01.png", "Booking AB-000123", ["Status: Paid", "Receipt emailed: no (sends need approval)"], None, None, 2, "initial"),
            ("FUN-002_AC01_retest_send_toast_01.png", "Booking AB-000124 (fresh fixture)", ["Property: OE-TEST Cabin 2", "Recipient: qa+customer@acme-bookings.example", "Signed in: ops-staff (approved exception)"], None, "Confirmation sent", 3, "Re-test fresh fixture 2026-12-08"),
        ]
        for name, title, lines, badge, toast, step, label in shots:
            mock_screenshot(evid / name, title, lines, badge, toast)
            add_to_manifest(evid, evid / name, tool="browser screenshot (mock)", source="agent",
                            actor_role="customer_test" if name.startswith("FUN-001") else "staff-exception",
                            description=title, step=step, pass_label=label)

        # Step 3 AC02: read-only DB count (re-capture pass)
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "replica.db"
            con = sqlite3.connect(db)
            con.executescript("""CREATE TABLE email_outbox(id INTEGER PRIMARY KEY, booking_ref TEXT, recipient TEXT, template TEXT);
                INSERT INTO email_outbox(booking_ref, recipient, template) VALUES
                ('AB-000124','qa+customer@acme-bookings.example','booking_confirmation');""")
            con.commit(); con.close()
            q = Path(td) / "q.yaml"
            q.write_text("- case: FUN-002\n  ac: AC02\n  name: outbox_count_retest_booking\n  sql: >\n"
                         "    SELECT COUNT(*) AS emails_sent FROM email_outbox WHERE booking_ref = :booking_ref AND recipient LIKE 'qa+%'\n"
                         "  params: { booking_ref: \"AB-000124\" }\n")
            run([ROOT / "adapters/examples/backend-db-readonly/db_readonly_check.py", "--sqlite", db, "--queries", q, "--out", evid])
        _label(evid, "FUN-002_AC02_outbox_count_retest_booking_query.json", "Re-capture 2026-12-08", 3)

        # Step 4: SPA capture of the public page in a fresh context
        run([ROOT / "tools/capture_spa.py", f"http://127.0.0.1:{PORT}/b/AB-000124?token=FAKE-LINK-TOKEN", "--out", evid,
             "--prefix", "FUN-002_AC03_public_page", "--expect", "Manage booking", "--expect", "AB-000124",
             "--forbid", "Upgrade to Plus", "--forbid", "$49.00", "--settle-ms", "800", "--role", "anonymous-fresh-context",
             "--pass-label", "Re-test fresh fixture 2026-12-08"])

        # Step 5: API checks (read-only)
        checks = HERE / "api_checks.yaml"
        run([ROOT / "adapters/examples/rest-api/api_check.py", "--adapter", ROOT / "adapters/examples/rest-api/adapter.yaml",
             "--env", "local", "--checks", checks, "--out", evid])

        # Step 6: human-supplied inbox screenshot; the one-time code is blacked out BEFORE it lands in EVID
        with tempfile.TemporaryDirectory() as td:
            raw = Path(td) / "raw.png"
            mock_screenshot(raw, "Inbox (qa+customer) - provided by human owner",
                            ["From: Acme Bookings <no-reply@acme-bookings.example>  - Your booking AB-000124",
                             "From: Acme Bookings <no-reply@acme-bookings.example>  - Your sign-in code: 000000",
                             "(link inside the email is not visible in this screenshot)"])
            out = evid / "FUN-002_AC04_human_inbox_screenshot_01.png"
            run([ROOT / "tools/redact_image.py", raw, out, "--box", "120,204,800,224"])
        add_to_manifest(evid, out, tool="human screenshot + redact_image.py", source="human", actor_role="human-owner",
                        description="Inbox list supplied by the human owner", redactions=["sign-in code line blacked out"],
                        step=6, pass_label="Re-test fresh fixture 2026-12-08")
    finally:
        srv.shutdown()


def _label(evid: Path, name: str, label: str, step: int):
    m = json.loads((evid / "manifest.json").read_text())
    for f in m["files"]:
        if f["path"] == name:
            f["pass_label"], f["step"] = label, step
    (evid / "manifest.json").write_text(json.dumps(m, indent=2) + "\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="build into a temp copy and run validate.py on it")
    args = ap.parse_args(argv)
    src = EX / "runs" / RUN_ID
    if args.check:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "acme"
            shutil.copytree(EX, proj, ignore=shutil.ignore_patterns("demo"))
            build(proj / "runs" / RUN_ID)
            r = subprocess.run([PY, ROOT / "tools/validate.py", "-q", proj / "runs" / RUN_ID], capture_output=True, text=True)
            print(r.stdout)
            return r.returncode
    build(src)
    print(f"evidence rebuilt in {src / 'EVID'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
