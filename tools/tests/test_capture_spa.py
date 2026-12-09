import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from conftest import has_playwright, run_tool
from capture_spa import redact_headers, redact_url

PAGE = b"""<html><body><div id=root></div><script>
setTimeout(()=>{document.getElementById('root').innerHTML='<h1>Hello OE</h1><p>Manage booking</p>';
fetch('/api/x?token=SECRET123',{headers:{'Authorization':'Bearer SECRETBEARER'}})},200)</script></body></html>"""


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self.send_response(200)
        self.send_header("Set-Cookie", "sid=SECRETCOOKIE")
        self.send_header("Content-Type", "text/html" if self.path.startswith("/p") else "application/json")
        self.end_headers()
        self.wfile.write(PAGE if self.path.startswith("/p") else b"{}")


def test_redaction_helpers():
    assert "SECRET" not in redact_url("https://x.example/a?code=SECRET&page=2")
    assert "page=2" in redact_url("https://x.example/a?code=SECRET&page=2")
    h = redact_headers({"Authorization": "Bearer x", "Cookie": "a=b", "X-Session-Id": "s", "Accept": "*/*",
                        "Referer": "https://x.example/?token=abc"})
    assert h["Authorization"] == h["Cookie"] == h["X-Session-Id"] == "[REDACTED]"
    assert h["Accept"] == "*/*" and "abc" not in h["Referer"]


@pytest.mark.skipif(not has_playwright(), reason="playwright/chromium not installed")
def test_capture_local_spa(tmp_path):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{srv.server_port}/p?otp=999999"
        evid = tmp_path / "OE-RUN-20270101-01-O" / "EVID"
        r = run_tool("capture_spa.py", url, "--out", evid, "--prefix", "FUN-016_AC02_public_page",
                     "--expect", "Manage booking", "--forbid", "$49.00", "--settle-ms", "600")
        assert r.returncode == 0, r.stderr + r.stdout
    finally:
        srv.shutdown()
    grep = json.loads((evid / "FUN-016_AC02_public_page_grep.json").read_text())
    assert grep["expect"]["text"]["Manage booking"] == 1
    assert grep["forbid"]["dom_without_scripts"]["$49.00"] == 0
    blob = "".join(p.read_text(errors="ignore") for p in evid.glob("*.json"))
    for secret in ("SECRET123", "SECRETBEARER", "SECRETCOOKIE", "999999"):
        assert secret not in blob, secret
    m = json.loads((evid / "manifest.json").read_text())
    assert len(m["files"]) == 5 and all(f["case_id"] == "FUN-016" for f in m["files"])
    boxes = json.loads((evid / "FUN-016_AC02_public_page_boxes.json").read_text())
    hit = boxes["expect"]["Manage booking"][0]
    assert hit["visible"] and hit["w"] > 20 and hit["h"] > 5 and boxes["forbid"]["$49.00"] == []
    assert boxes["screenshot"] == "FUN-016_AC02_public_page_fullpage.png" and boxes["image_size"][0] == 1366
    assert run_tool("validate.py", evid).returncode == 0
