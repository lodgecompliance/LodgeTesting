#!/usr/bin/env python3
"""Capture SPA-grade evidence for one URL with headless Playwright.

Produces, in --out (usually a run's EVID/ folder):
  <prefix>_fullpage.png   full-page screenshot after the page settles
  <prefix>_dom.html       rendered DOM (page.content()), not the empty app shell
  <prefix>_network.json   request/response log; sensitive headers, cookies and
                          token-like query params are redacted
  <prefix>_grep.json      hit counts for --expect / --forbid strings in the DOM
                          and in the visible text (observations, NOT verdicts)
  <prefix>_boxes.json     where each --expect / --forbid string was found on the
                          full-page screenshot (pixel boxes, observations only), so
                          annotate_image.py --from-boxes can highlight them
and adds them to <out>/manifest.json with SHA-256 hashes (boxes only when strings were given).

Uses a FRESH browser context by default (no cookies: like a logged-out customer or
an incognito window). Pass --storage-state to capture as a signed-in test account.

Example:
  python tools/capture_spa.py https://example.com --out runs/OE-RUN-20260115-01-O/EVID \\
      --prefix FUN-016_AC02_public_page --expect "Example Domain" --forbid "Error"
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from oe_common import add_to_manifest, now_iso  # noqa: E402

SENSITIVE_HEADER_RE = re.compile(
    r"(?i)^(cookie|set-cookie|authorization|proxy-authorization|x-api-key|api-key|x-auth-token|"
    r"x-csrf-token|x-xsrf-token|x-amz-security-token|.*token.*|.*secret.*|.*session.*|.*signature.*)$")
SENSITIVE_PARAM_RE = re.compile(
    r"(?i)^(token|access_token|id_token|refresh_token|code|otp|key|api_key|apikey|sig|signature|"
    r"secret|password|pass|session|sid|auth|jwt|client_secret|x-amz-signature|x-amz-credential)$")
REDACTED = "[REDACTED]"


URL_HEADERS = {"referer", "location", "content-location", "origin", "link", "refresh"}


def redact_headers(headers: dict) -> dict:
    out = {}
    for k, v in headers.items():
        if SENSITIVE_HEADER_RE.match(k):
            out[k] = REDACTED
        elif k.lower() in URL_HEADERS and isinstance(v, str):
            out[k] = redact_url(v) if "?" in v else v
        else:
            out[k] = v
    return out


def redact_url(url: str) -> str:
    try:
        parts = urlsplit(url)
    except ValueError:
        return url
    if not parts.query:
        return url
    q = [(k, REDACTED if SENSITIVE_PARAM_RE.match(k) else v) for k, v in parse_qsl(parts.query, keep_blank_values=True)]
    return urlunsplit(parts._replace(query=urlencode(q, safe="[]")))


def redact_body_text(text: str) -> str:
    """Best-effort scrub of obvious secrets in request bodies (form or JSON)."""
    text = re.sub(r'(?i)("?(password|passcode|otp|code|token|secret|card(_?number)?|cvc|cvv)"?\s*[:=]\s*)"?[^",&}\s]+"?',
                  lambda m: m.group(1) + '"' + REDACTED + '"', text)
    return text


def _all_headers(obj) -> dict:
    """all_headers() includes cookie/set-cookie that .headers omits, so they get redacted visibly."""
    try:
        return obj.all_headers()
    except Exception:  # noqa: BLE001
        return dict(obj.headers)


# Runs in the page: find text matches and return their boxes in full-page (document) pixels.
FIND_BOXES_JS = """
([needles, ci]) => {
  const dpr = window.devicePixelRatio || 1;
  const out = {};
  const walker = document.createTreeWalker(document.body || document.documentElement, NodeFilter.SHOW_TEXT, {
    acceptNode: n => (n.parentElement && /^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE)$/.test(n.parentElement.tagName))
      ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT });
  const nodes = []; let n; while ((n = walker.nextNode())) nodes.push(n);
  for (const needle of needles) {
    const hits = []; const want = ci ? needle.toLowerCase() : needle;
    for (const node of nodes) {
      const text = ci ? node.data.toLowerCase() : node.data; let i = text.indexOf(want);
      while (i >= 0 && hits.length < 50) {
        const r = document.createRange(); r.setStart(node, i); r.setEnd(node, i + needle.length);
        const rects = [...r.getClientRects()].filter(q => q.width > 0 && q.height > 0);
        if (rects.length) {
          const x1 = Math.min(...rects.map(q => q.left)), y1 = Math.min(...rects.map(q => q.top));
          const x2 = Math.max(...rects.map(q => q.right)), y2 = Math.max(...rects.map(q => q.bottom));
          const st = getComputedStyle(node.parentElement);
          const visible = st.visibility !== 'hidden' && st.display !== 'none' && parseFloat(st.opacity || '1') > 0;
          hits.push({x: Math.round((x1 + scrollX) * dpr), y: Math.round((y1 + scrollY) * dpr),
                     w: Math.round((x2 - x1) * dpr), h: Math.round((y2 - y1) * dpr), visible,
                     tag: node.parentElement.tagName.toLowerCase()});
        }
        i = text.indexOf(want, i + Math.max(1, want.length));
      }
    }
    out[needle] = hits;
  }
  return out;
}
"""

SCRIPT_STYLE_RE = re.compile(r"(?is)<(script|style|noscript)\b.*?</\1>")


def count_hits(haystack: str, needles: list[str], case_insensitive: bool) -> dict:
    out = {}
    for n in needles:
        if case_insensitive:
            out[n] = len(re.findall(re.escape(n), haystack, flags=re.IGNORECASE))
        else:
            out[n] = haystack.count(n)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url")
    ap.add_argument("--out", type=Path, required=True, help="output dir (a run's EVID/)")
    ap.add_argument("--prefix", required=True, help="file prefix, e.g. FUN-016_AC02_public_page")
    ap.add_argument("--expect", action="append", default=[], help="string expected on the page (repeatable)")
    ap.add_argument("--forbid", action="append", default=[], help="string that must not appear (repeatable)")
    ap.add_argument("--case-insensitive", action="store_true", help="case-insensitive hit counts")
    ap.add_argument("--wait-until", default="networkidle", choices=["load", "domcontentloaded", "networkidle", "commit"])
    ap.add_argument("--settle-ms", type=int, default=1500, help="extra wait after load for late renders")
    ap.add_argument("--wait-for", help="CSS selector or text=... to wait for before capturing")
    ap.add_argument("--viewport", default="1366x900")
    ap.add_argument("--timeout-ms", type=int, default=45000)
    ap.add_argument("--storage-state", type=Path, help="Playwright storage state for a TEST account session")
    ap.add_argument("--case", help="case ID for the manifest (default: inferred from prefix)")
    ap.add_argument("--role", help="account role used, for the manifest (e.g. anonymous, customer_test)")
    ap.add_argument("--pass-label", default=None, help="e.g. 'Re-capture 2026-01-16'")
    ap.add_argument("--tz", help="IANA time zone for timestamps")
    ap.add_argument("--no-manifest", action="store_true")
    args = ap.parse_args(argv)

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("playwright not installed: pip install playwright && python -m playwright install chromium", file=sys.stderr)
        return 2

    args.out.mkdir(parents=True, exist_ok=True)
    w, h = (int(x) for x in args.viewport.lower().split("x"))
    net: list[dict] = []
    started = time.time()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        ctx_kwargs = {"viewport": {"width": w, "height": h}}
        if args.storage_state:
            ctx_kwargs["storage_state"] = str(args.storage_state)
        context = browser.new_context(**ctx_kwargs)
        page = context.new_page()

        def on_request(req):
            entry = {"t_ms": int((time.time() - started) * 1000), "method": req.method,
                     "url": redact_url(req.url), "resource_type": req.resource_type,
                     }
            if req.method in ("POST", "PUT", "PATCH") and req.post_data:
                entry["request_body_excerpt"] = redact_body_text(req.post_data[:2000])
            entry["_req"] = req
            net.append(entry)

        def on_response(resp):
            for e in reversed(net):
                if e.get("_req") is resp.request:
                    e["status"] = resp.status
                    e["_resp"] = resp
                    break

        def on_failed(req):
            for e in reversed(net):
                if e.get("_req") is req:
                    e["failure"] = req.failure
                    break

        page.on("request", on_request)
        page.on("response", on_response)
        page.on("requestfailed", on_failed)

        nav_error = None
        try:
            resp = page.goto(args.url, wait_until=args.wait_until, timeout=args.timeout_ms)
            main_status = resp.status if resp else None
        except Exception as exc:  # noqa: BLE001  -- still capture what rendered
            nav_error, main_status = str(exc).splitlines()[0], None
        if args.wait_for:
            try:
                page.wait_for_selector(args.wait_for, timeout=args.timeout_ms)
            except Exception as exc:  # noqa: BLE001
                nav_error = (nav_error or "") + f" wait_for failed: {str(exc).splitlines()[0]}"
        page.wait_for_timeout(args.settle_ms)

        shot = args.out / f"{args.prefix}_fullpage.png"
        dom = args.out / f"{args.prefix}_dom.html"
        netf = args.out / f"{args.prefix}_network.json"
        grepf = args.out / f"{args.prefix}_grep.json"
        boxf = args.out / f"{args.prefix}_boxes.json"

        # Resolve headers after load (calling all_headers() inside event handlers can reorder events).
        for e in net:
            e["request_headers"] = redact_headers(_all_headers(e["_req"]))
            if e.get("_resp") is not None:
                e["response_headers"] = redact_headers(_all_headers(e["_resp"]))

        boxes = None
        if args.expect or args.forbid:
            try:
                page.evaluate("window.scrollTo(0, 0)")
                boxes = {"expect": page.evaluate(FIND_BOXES_JS, [args.expect, args.case_insensitive]),
                         "forbid": page.evaluate(FIND_BOXES_JS, [args.forbid, args.case_insensitive])}
            except Exception as exc:  # noqa: BLE001 - boxes are a convenience, never block the capture
                boxes = {"error": str(exc).splitlines()[0], "expect": {}, "forbid": {}}
        page.screenshot(path=str(shot), full_page=True)
        html = page.content()
        dom.write_text(html, encoding="utf-8")
        visible_text = page.inner_text("body") if page.query_selector("body") else ""
        final_url = redact_url(page.url)
        title = page.title()
        context.close()
        browser.close()

    markup = SCRIPT_STYLE_RE.sub("", html)
    for e in net:
        e.pop("_req", None)
        e.pop("_resp", None)
    netf.write_text(json.dumps({"captured_at": now_iso(args.tz), "page_url": redact_url(args.url),
                                "final_url": final_url, "main_document_status": main_status,
                                "navigation_error": nav_error, "fresh_context": not bool(args.storage_state),
                                "redaction": "sensitive headers, cookies, token-like query params and body fields replaced with [REDACTED]",
                                "requests": net}, indent=2), encoding="utf-8")
    grep = {"captured_at": now_iso(args.tz), "url": redact_url(args.url), "final_url": final_url, "title": title,
            "case_insensitive": args.case_insensitive,
            "note": ("Raw hit counts (observations, not verdicts). dom = full rendered HTML incl. inline scripts; "
                     "dom_without_scripts = rendered markup minus <script>/<style>/<noscript>; text = visible body text."),
            "expect": {"dom": count_hits(html, args.expect, args.case_insensitive),
                       "dom_without_scripts": count_hits(markup, args.expect, args.case_insensitive),
                       "text": count_hits(visible_text, args.expect, args.case_insensitive)},
            "forbid": {"dom": count_hits(html, args.forbid, args.case_insensitive),
                       "dom_without_scripts": count_hits(markup, args.forbid, args.case_insensitive),
                       "text": count_hits(visible_text, args.forbid, args.case_insensitive)},
            "dom_bytes": len(html.encode()), "visible_text_chars": len(visible_text)}
    grepf.write_text(json.dumps(grep, indent=2), encoding="utf-8")
    if boxes is not None:
        try:
            from PIL import Image
            with Image.open(shot) as im:
                size = list(im.size)
        except Exception:  # noqa: BLE001
            size = None
        boxf.write_text(json.dumps({"captured_at": now_iso(args.tz), "screenshot": shot.name, "image_size": size,
                                    "case_insensitive": args.case_insensitive,
                                    "note": ("Pixel boxes on the full-page screenshot where each string was found in the rendered "
                                             "page text (x, y, w, h; visible = not hidden by CSS). Observations, not verdicts. "
                                             "Use with annotate_image.py --from-boxes."),
                                    **boxes}, indent=2), encoding="utf-8")

    if not args.no_manifest:
        common = dict(case_id=args.case, tool="capture_spa.py/playwright-chromium", source="tool",
                      actor_role=args.role or ("storage-state" if args.storage_state else "anonymous-fresh-context"),
                      pass_label=args.pass_label, url=redact_url(args.url), tz=args.tz)
        try:
            add_to_manifest(args.out, shot, description=f"Full-page screenshot: {title}", **common)
            add_to_manifest(args.out, dom, description="Rendered DOM after load", **common)
            add_to_manifest(args.out, netf, description=f"Network log, {len(net)} requests, redacted", redactions=["sensitive headers/params"], **common)
            add_to_manifest(args.out, grepf, description="expect/forbid hit counts", **common)
            if boxes is not None:
                add_to_manifest(args.out, boxf, description="expect/forbid string positions on the screenshot", **common)
        except ValueError as exc:
            print(f"warning: manifest not updated: {exc}", file=sys.stderr)

    print(json.dumps({"screenshot": str(shot), "dom": str(dom), "network": str(netf), "grep": str(grepf),
                      "boxes": str(boxf) if boxes is not None else None,
                      "main_document_status": main_status, "requests": len(net), "navigation_error": nav_error,
                      "expect": grep["expect"]["dom_without_scripts"], "forbid": grep["forbid"]["dom_without_scripts"]}, indent=2))
    return 0 if nav_error is None else 3


if __name__ == "__main__":
    sys.exit(main())
