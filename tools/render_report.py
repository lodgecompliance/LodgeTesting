#!/usr/bin/env python3
"""Render a run as one self-contained HTML report (optionally PDF), with screenshots inline.

Views keep the roles apart, the same way the folders do:
  --view final     (default) after verification: final result per criterion (adjudicator, else
                   agreed grade, else Verifier's grade flagged as a split), steps, bugs, evidence
                   thumbnails and everyone's annotated copies.        -> <run>/REPORT/report.html
  --view tester    the Tester's own self-graded view (unverified).    -> <run>/TESTER/report.html
  --view verifier  the Verifier's blind grades only, never TESTER/.   -> <run>/VERIFIER/report.html

  render_report.py runs/ACME-RUN-20261208-01-O
  render_report.py runs/ACME-RUN-20261208-01-O --pdf          # also REPORT/report.pdf (needs playwright)
  render_report.py runs/X --view verifier --out /tmp/vrf.html

Images in EVID/ are shown as thumbnails; annotated copies (annotate_image.py) are shown beside
the criterion they explain, each with the original's name and hash. The report states plainly
that grades come from the originals. Every number in it comes from the run's own files.
"""
from __future__ import annotations

import argparse
import base64
import html
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import final_results as fr  # noqa: E402
from oe_common import now_iso, sha256_file  # noqa: E402

IMG_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
VIEWS = ("final", "tester", "verifier")
ANN_DIRS = {"final": ["TESTER/annotated", "VERIFIER/annotated", "VERIFIER/annotated_adjudicator", "REPORT/annotated"],
            "tester": ["TESTER/annotated"], "verifier": ["VERIFIER/annotated"]}
DEFAULT_OUT = {"final": "REPORT/report.html", "tester": "TESTER/report.html", "verifier": "VERIFIER/report.html"}
CHIP = {"pass": ("Pass", "pass"), "fail": ("Fail", "fail"), "indeterminate": ("Indeterminate", "ind"), "ungraded": ("Ungraded", "ung")}
e = html.escape


def _json(p: Path):
    try:
        return json.loads(p.read_text())
    except Exception:  # noqa: BLE001
        return None


def _yaml(p: Path):
    try:
        import yaml
        return yaml.safe_load(p.read_text())
    except Exception:  # noqa: BLE001
        return None


def thumb(path: Path, max_w: int) -> str | None:
    """data: URI of a downscaled JPEG/PNG, or None if Pillow can't read it."""
    try:
        from PIL import Image
        with Image.open(path) as im:
            im.load()
            img = im.convert("RGB")
        if img.width > max_w:
            img = img.resize((max_w, round(img.height * max_w / img.width)))
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=82, optimize=True)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:  # noqa: BLE001
        return None


def load_cases(run_dir: Path) -> dict:
    """criterion id -> {statement, case_id, case_title}."""
    out = {}
    cdir = fr._find_cases_dir(run_dir)
    if not cdir:
        return out
    for p in sorted(cdir.glob("*.y*ml")):
        c = _yaml(p)
        if not isinstance(c, dict):
            continue
        for ac in c.get("acceptance_criteria", []) or []:
            if isinstance(ac, dict) and ac.get("id"):
                out[ac["id"]] = {"statement": ac.get("text") or ac.get("statement") or "",
                                 "case_id": c.get("id"), "case_title": c.get("title", "")}
    return out


def load_annotations(run_dir: Path, view: str, manifest: dict) -> list[dict]:
    anns = []
    for d in ANN_DIRS[view]:
        idx = run_dir / d / "annotations.json"
        data = _json(idx) if idx.is_file() else None
        for a in (data or {}).get("annotations", []):
            f = idx.parent / a.get("file", "")
            src = str(a.get("source", ""))
            rel = src[5:] if src.startswith("EVID/") else None
            ok_copy = f.is_file() and sha256_file(f) == a.get("sha256")
            ok_src = rel is not None and manifest.get(rel, {}).get("sha256") == a.get("source_sha256")
            anns.append({**a, "_path": f, "_dir": d, "_ok": ok_copy and ok_src,
                         "_problem": None if ok_copy and ok_src else ("copy changed or missing" if not ok_copy else "original changed since annotation")})
    return anns


def gather(run_dir: Path, view: str) -> dict:
    man = _json(run_dir / "EVID" / "manifest.json") or {"files": []}
    manifest = {f["path"]: f for f in man.get("files", []) if isinstance(f, dict) and f.get("path")}
    integrity = {"files": len(manifest), "missing": [], "changed": []}
    for rel, f in manifest.items():
        p = run_dir / "EVID" / rel
        if not p.is_file():
            integrity["missing"].append(rel)
        elif f.get("sha256") and sha256_file(p) != f["sha256"]:
            integrity["changed"].append(rel)
    run = fr._run_json(run_dir) if view in ("final", "tester") else {}
    cases = load_cases(run_dir)
    rows: list[dict] = []
    as_of = ""
    if view == "final":
        as_of, rows = fr.final_results(run_dir)
        for cid in fr.ungraded_criteria(run_dir):
            rows.append({"key": cid, "verdict": "ungraded", "reason": "", "evidence": [], "source": "no grade yet", "notes": ""})
    elif view == "verifier":
        as_of, by_role = fr._latest_by_role(run_dir)
        for key, g in sorted(by_role["verifier"].items()):
            rows.append({"key": key, "verdict": g.get("verdict"), "reason": g.get("reason") or "", "evidence": list(g.get("evidence") or []),
                         "source": f"Verifier ({g.get('pass_label', '')})", "notes": g.get("notes", "")})
    else:  # tester: step verdicts from run.json, evidence from the manifest's criterion links
        for s in run.get("steps", []):
            for cid in s.get("criteria", []) or [f"step {s.get('n')}"]:
                ev = [rel for rel, f in manifest.items() if cid in (f.get("criterion_ids") or [])]
                rows.append({"key": cid, "verdict": s.get("tester_verdict") or "ungraded",
                             "reason": s.get("indeterminate_reason", "") if s.get("tester_verdict") == "indeterminate" else "",
                             "evidence": ev, "source": "Tester (self-graded, unverified)", "notes": ""})
    anns = load_annotations(run_dir, view, manifest)
    bugs = []
    if view != "verifier":
        bdir = next((d for d in (run_dir.parent.parent / "bugs", run_dir.parent / "bugs") if d.is_dir()), None)
        for bid in run.get("bugs", []) or []:
            b = _yaml(bdir / f"{bid}.yaml") if bdir and (bdir / f"{bid}.yaml").is_file() else None
            bugs.append({"id": bid, **(b if isinstance(b, dict) else {})})
    return {"manifest": manifest, "integrity": integrity, "run": run, "cases": cases, "rows": rows, "as_of": as_of,
            "annotations": anns, "bugs": bugs}


CSS = """
:root{--ink:#0B2A3F;--ink2:#3D5769;--mute:#6E8494;--line:#DCE8F0;--bg:#F5F9FC;--blue:#1D80B8;--teal:#14A6BB;
--pass:#0E8F80;--passT:#D9F6F1;--fail:#C8392E;--failT:#FDE6E3;--ind:#A86B0C;--indT:#FDF0DA;--ung:#5B6B78;--ungT:#E9EEF2}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 Inter,system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
main{max-width:1180px;margin:0 auto;padding:36px 28px 60px}
h1{font-size:30px;line-height:1.15;margin:6px 0 4px}h2{font-size:21px;margin:36px 0 12px}h3{font-size:16px;margin:0}
.k{color:var(--blue);font-weight:600;font-size:13px;letter-spacing:.02em}.mute{color:var(--mute)}
.banner{border-radius:12px;padding:12px 16px;margin:16px 0;background:#EAF4FA;border:1px solid #CFE3F0;color:var(--ink2)}
.banner.warn{background:var(--indT);border-color:#F3D7A6}.banner.bad{background:var(--failT);border-color:#F4C3BD}
.meta{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px 24px;margin:18px 0;align-items:start}
.meta div{background:#fff;border:1px solid var(--line);border-radius:10px;padding:10px 14px}.meta b{display:block;font-size:12px;color:var(--mute);font-weight:600}
.tally{display:flex;gap:12px;flex-wrap:wrap;margin:14px 0}.tally>div{background:#fff;border:1px solid var(--line);border-radius:12px;padding:12px 18px;min-width:130px}
.tally .n{font-size:28px;font-weight:700;line-height:1}.tally .l{font-size:13px;color:var(--mute)}
.chip{display:inline-block;padding:3px 10px;border-radius:999px;font-weight:600;font-size:13px;white-space:nowrap}
.chip.pass{background:var(--passT);color:var(--pass)}.chip.fail{background:var(--failT);color:var(--fail)}.chip.ind{background:var(--indT);color:var(--ind)}.chip.ung{background:var(--ungT);color:var(--ung)}
table{width:100%;border-collapse:collapse;background:#fff;border:1px solid var(--line);border-radius:12px;overflow:hidden}
th,td{text-align:left;padding:9px 12px;border-bottom:1px solid var(--line);vertical-align:top}th{font-size:12px;color:var(--mute);font-weight:600;background:#F8FBFD}
tr:last-child td{border-bottom:0}code,.mono{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:13px}
.crit{background:#fff;border:1px solid var(--line);border-radius:14px;padding:18px 20px;margin:14px 0;break-inside:avoid}
.crit.fail{border-left:5px solid var(--fail)}.crit.ind{border-left:5px solid #E6A23C}.crit.pass{border-left:5px solid var(--pass)}.crit.ung{border-left:5px solid var(--ung)}
.crit .hd{display:flex;gap:12px;align-items:center;flex-wrap:wrap}.stmt{color:var(--ink2);margin:8px 0 4px}
.ev{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}.ev a{display:inline-block;padding:4px 9px;border-radius:8px;background:#F1F6FA;color:var(--ink2);text-decoration:none;font-size:13px}
.shots{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px;margin-top:12px}
.shot{margin:0;background:#F8FBFD;border:1px solid var(--line);border-radius:10px;overflow:hidden}.shot img{display:block;width:100%;height:auto}
.shot figcaption{padding:8px 10px;font-size:12.5px;color:var(--ink2)}.shots.anns{grid-template-columns:repeat(auto-fill,minmax(440px,1fr))}
.ann figcaption b{color:var(--ink)}.bad{color:var(--fail)}
.bug{background:#fff;border:1px solid var(--line);border-radius:14px;padding:16px 20px;margin:12px 0}
footer{margin-top:40px;font-size:12.5px;color:var(--mute)}
@media print{body{background:#fff}main{padding:0}.crit,.bug,.shot{break-inside:avoid}a{color:inherit}}
"""


def chip(v: str) -> str:
    label, cls = CHIP.get(v or "ungraded", (v or "?", "ung"))
    return f'<span class="chip {cls}">{e(label)}</span>'


def rel_link(report_dir: Path, target: Path) -> str:
    import os
    return Path(os.path.relpath(target, report_dir)).as_posix()


def render(run_dir: Path, view: str, out: Path, thumbs: bool = True) -> Path:
    d = gather(run_dir, view)
    run, rows, manifest = d["run"], d["rows"], d["manifest"]
    report_dir = out.parent
    title = {"final": "Test run report", "tester": "Tester report (self-graded, unverified)", "verifier": "Verifier report (blind grades)"}[view]
    counts = {k: sum(1 for r in rows if r["verdict"] == k) for k in ("pass", "fail", "indeterminate", "ungraded")}
    parts = [f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
             f"<title>{e(run_dir.name)} · {e(title)}</title><style>{CSS}</style></head><body><main>",
             f"<div class='k'>LodgeTesting · {e(title)}</div><h1>{e(run_dir.name)}</h1>"]
    if run.get("intended_outcome"):
        parts.append(f"<p class='mute'>{e(run['intended_outcome'])}</p>")
    banners = []
    if view == "tester":
        banners.append(("warn", "These are the Tester's own grades. They are unverified until the Verifier grades the run blind."))
    if view == "final" and any(r["source"] == fr.SRC_SPLIT for r in rows):
        banners.append(("warn", "At least one criterion is split between Tester and Verifier and still needs an adjudicator."))
    integ = d["integrity"]
    if integ["missing"] or integ["changed"]:
        banners.append(("bad", f"Evidence integrity problem: {len(integ['changed'])} file(s) changed after capture, "
                               f"{len(integ['missing'])} missing. Grades that rely on them are not trustworthy."))
    bad_ann = [a for a in d["annotations"] if not a["_ok"]]
    if bad_ann:
        banners.append(("bad", f"{len(bad_ann)} annotated copy(ies) no longer match their original or their recorded hash."))
    banners.append(("", "Grades are based on the original evidence in <code>EVID/</code>. Annotated images are marked-up copies "
                        "made to help people read the result; each names its original and that file's SHA-256."))
    parts += [f"<div class='banner {c}'>{m}</div>" for c, m in banners]
    meta = [("Status", run.get("status")), ("Context", run.get("context_id")), ("Environment", run.get("environment")),
            ("Started", run.get("started_at")), ("Ended", run.get("ended_at")),
            ("Cases", ", ".join(f"{c.get('id')} v{c.get('version')}" for c in run.get("cases", []))),
            ("Results as of", d["as_of"]), ("Evidence files", f"{integ['files']} in manifest")]
    if view != "verifier":
        acts = run.get("actors", {})
        meta.append(("Actors", ", ".join(f"{k}: {v}" for k, v in acts.items() if v)))
    parts.append("<div class='meta'>" + "".join(f"<div><b>{e(k)}</b>{e(str(v))}</div>" for k, v in meta if v) + "</div>")
    parts.append("<div class='tally'>" + "".join(
        f"<div><div class='n'>{counts[k]}</div><div class='l'>{chip(k)}</div></div>" for k in ("pass", "fail", "indeterminate", "ungraded")
        if counts[k] or k != "ungraded") + "</div>")

    if view in ("final", "tester") and run.get("steps"):
        by_key = {r["key"]: r for r in rows}
        parts.append("<h2>Steps</h2><table><tr><th>#</th><th>Step</th><th>Criteria</th><th>Result</th><th>Decision</th></tr>")
        for s in run["steps"]:
            crit = s.get("criteria", [])
            if view == "final":
                vs = [by_key[c]["verdict"] for c in crit if c in by_key]
                v = "fail" if "fail" in vs else "indeterminate" if "indeterminate" in vs or "ungraded" in vs or not vs else "pass"
                dec = s.get("decision_path", "")
            else:
                v, dec = s.get("tester_verdict") or "ungraded", "self-graded"
            parts.append(f"<tr><td>{e(str(s.get('n')))}</td><td>{e(s.get('title', ''))}</td><td class='mono'>{e(', '.join(crit))}</td>"
                         f"<td>{chip(v)}</td><td>{e(dec)}</td></tr>")
        parts.append("</table>")

    parts.append("<h2>Criteria</h2>")
    order = {"fail": 0, "indeterminate": 1, "ungraded": 2, "pass": 3}
    for r in sorted(rows, key=lambda r: (order.get(r["verdict"], 9), r["key"])):
        cls = CHIP.get(r["verdict"], ("", "ung"))[1]
        c = d["cases"].get(r["key"], {})
        parts.append(f"<section class='crit {cls}'><div class='hd'>{chip(r['verdict'])}<h3 class='mono'>{e(r['key'])}</h3>"
                     f"<span class='mute'>{e(r['source'])}</span></div>")
        if c.get("statement"):
            parts.append(f"<div class='stmt'>{e(str(c['statement']))}</div>")
        if r.get("reason"):
            parts.append(f"<div><b>Reason:</b> <code>{e(r['reason'])}</code></div>")
        if r.get("notes"):
            parts.append(f"<div class='mute'>{e(str(r['notes']))}</div>")
        evs = [x[5:] if x.startswith("EVID/") else x for x in r.get("evidence", [])]
        if evs:
            parts.append("<div class='ev'>" + "".join(
                f"<a href='{e(rel_link(report_dir, run_dir / 'EVID' / x))}'>{e(x)}</a>" for x in evs) + "</div>")
        shots, anns_html = [], []
        mine = [a for a in d["annotations"] if r["key"] in (a.get("criterion_ids") or [])
                or (not a.get("criterion_ids") and str(a.get("source", ""))[5:] in evs)]
        for a in mine:
            uri = thumb(a["_path"], 1400) if thumbs and a["_path"].is_file() else None
            prob = f" <span class='bad'>({e(a['_problem'])})</span>" if a["_problem"] else ""
            img = f'<img alt="annotated {e(a.get("file", ""))}" src="{uri}">' if uri else ""
            anns_html.append(f"<figure class='shot ann'>{img}"
                         f"<figcaption><b>{e(a.get('title') or 'Annotated by ' + a.get('role', ''))}</b>{prob}<br>"
                         f"<span class='mono'>{e(a.get('role', ''))} · copy of {e(a.get('source', ''))} · "
                         f"sha256 {e(str(a.get('source_sha256', ''))[:16])}…</span></figcaption></figure>")
        for x in evs:
            p = run_dir / "EVID" / x
            if p.suffix.lower() in IMG_EXT and p.is_file():
                uri = thumb(p, 700) if thumbs else None
                desc = manifest.get(x, {}).get("description", "")
                img = f'<img alt="{e(x)}" src="{uri}">' if uri else ""
                shots.append(f"<figure class='shot'>{img}"
                             f"<figcaption><span class='mono'>{e(x)}</span><br>{e(desc)}</figcaption></figure>")
        if anns_html:
            parts.append("<div class='shots anns'>" + "".join(anns_html) + "</div>")
        if shots:
            parts.append("<div class='shots'>" + "".join(shots) + "</div>")
        parts.append("</section>")

    if d["bugs"]:
        parts.append("<h2>Bugs raised</h2>")
        for b in d["bugs"]:
            parts.append(f"<div class='bug'><div class='hd'><span class='chip fail'>{e(str(b.get('severity', '')))}</span> "
                         f"<b class='mono'>{e(b['id'])}</b> {e(str(b.get('title', '')))}</div>")
            for k in ("observation", "hypothesis", "expected", "actual", "impact", "recommendation"):
                if b.get(k):
                    parts.append(f"<div><b>{e(k.title())}:</b> {e(str(b[k]))}</div>")
            for a in [a for a in d["annotations"] if b.get("criterion_id") in (a.get("criterion_ids") or [])][:2]:
                uri = thumb(a["_path"], 1000) if thumbs and a["_path"].is_file() else None
                if uri:
                    parts.append(f'<figure class="shot ann" style="margin-top:10px"><img alt="annotated evidence for {e(b["id"])}" src="{uri}">'
                                 f"<figcaption>{e(a.get('role', ''))} annotation · copy of {e(a.get('source', ''))}</figcaption></figure>")
            parts.append("</div>")

    extra = [("Limitations", run.get("limitations")),
             ("Cleanup", [f"{c.get('artifact')}: {c.get('status')}" for c in run.get("cleanup", [])]),
             ("Human approvals", [f"{a.get('at')} · {a.get('by')} · {a.get('scope')}" for a in run.get("human_approvals", [])])]
    for name, items in extra:
        if items:
            parts.append(f"<h2>{e(name)}</h2><ul>" + "".join(f"<li>{e(str(i))}</li>" for i in items) + "</ul>")
    parts.append(f"<footer>Generated {e(now_iso())} by tools/render_report.py from {e(run_dir.name)}"
                 f" ({e(view)} view). Evidence: {integ['files']} files, {len(integ['changed'])} changed, {len(integ['missing'])} missing. "
                 f"Annotated copies: {len(d['annotations'])}.</footer></main></body></html>")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(parts), encoding="utf-8")
    return out


def to_pdf(html_path: Path, pdf_path: Path) -> None:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        pg = b.new_page()
        pg.goto(html_path.resolve().as_uri(), wait_until="load")
        pg.pdf(path=str(pdf_path), format="A4", print_background=True, margin={"top": "14mm", "bottom": "14mm", "left": "12mm", "right": "12mm"})
        b.close()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_dir", type=Path)
    ap.add_argument("--view", choices=VIEWS, default="final")
    ap.add_argument("--out", type=Path, help="output .html (default depends on --view)")
    ap.add_argument("--pdf", action="store_true", help="also write a PDF next to the HTML (playwright)")
    ap.add_argument("--no-images", action="store_true", help="links only, no embedded images")
    args = ap.parse_args(argv)
    run_dir = args.run_dir
    if not (run_dir / "EVID").is_dir():
        print(f"error: {run_dir} has no EVID/", file=sys.stderr)
        return 2
    if args.view in ("final", "verifier") and not list((run_dir / "VERIFIER").glob("verdicts*.json")):
        print("error: no VERIFIER/verdicts*.json yet; use --view tester for the Tester's self-graded view", file=sys.stderr)
        return 2
    out = args.out or run_dir / DEFAULT_OUT[args.view]
    render(run_dir, args.view, out, thumbs=not args.no_images)
    print(f"wrote {out}")
    if args.pdf:
        try:
            pdf = out.with_suffix(".pdf")
            to_pdf(out, pdf)
            print(f"wrote {pdf}")
        except Exception as exc:  # noqa: BLE001
            print(f"warning: PDF not written ({exc}); the HTML is complete", file=sys.stderr)
            return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
