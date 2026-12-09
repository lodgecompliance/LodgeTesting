import json
import shutil

import pytest

from conftest import RUN_ID, run_tool


def run_dir(example_copy):
    return example_copy / "runs" / RUN_ID


SHOT = "FUN-001_AC02_checkout_sandbox_01.png"


def test_annotate_writes_copy_outside_evid_with_provenance(example_copy):
    r = run_dir(example_copy)
    out = r / "VERIFIER" / "annotated"
    res = run_tool("annotate_image.py", r / "EVID" / SHOT, "--out", out, "--role", "verifier",
                   "--criterion", "FUN-001-AC02", "--box", "640,110,790,140:Test-mode badge|pass", "--arrow", "500,300,640,130",
                   "--crop", "none")
    assert res.returncode == 0, res.stderr
    idx = json.loads((out / "annotations.json").read_text())
    a = idx["annotations"][0]
    assert idx["role"] == "verifier" and a["source"] == f"EVID/{SHOT}"
    man = json.loads((r / "EVID" / "manifest.json").read_text())
    assert a["source_sha256"] == next(f["sha256"] for f in man["files"] if f["path"] == SHOT)
    assert [m["n"] for m in a["marks"]] == [1, 2] and a["marks"][0]["style"] == "pass"
    assert (out / a["file"]).is_file() and "__annotated" in a["file"]
    from PIL import Image
    with Image.open(out / a["file"]) as im, Image.open(r / "EVID" / SHOT) as orig:
        assert im.width == orig.width and im.height > orig.height          # legend strip added, nothing cropped
    v = run_tool("validate.py", "-q", r)
    assert "0 error(s)" in v.stdout, v.stdout


def test_annotate_refuses_evid_wrong_role_folder_and_changed_source(example_copy):
    r = run_dir(example_copy)
    src = r / "EVID" / SHOT
    assert run_tool("annotate_image.py", src, "--out", r / "EVID" / "x", "--role", "tester", "--box", "1,1,20,20").returncode == 2
    bad = run_tool("annotate_image.py", src, "--out", r / "TESTER" / "annotated", "--role", "verifier", "--box", "1,1,20,20")
    assert bad.returncode == 2 and "VERIFIER" in bad.stderr
    adj = run_tool("annotate_image.py", src, "--out", r / "VERIFIER" / "annotated", "--role", "adjudicator", "--box", "1,1,20,20")
    assert adj.returncode == 2 and "annotated_adjudicator" in adj.stderr
    src.write_bytes(src.read_bytes() + b"tampered")
    ch = run_tool("annotate_image.py", src, "--out", r / "TESTER" / "annotated", "--role", "tester", "--box", "1,1,20,20")
    assert ch.returncode == 2 and "manifest hash" in ch.stderr


def test_annotate_from_capture_boxes_and_auto_crop(example_copy):
    r = run_dir(example_copy)
    out = r / "TESTER" / "annotated"
    shutil.rmtree(out, ignore_errors=True)
    res = run_tool("annotate_image.py", r / "EVID" / "FUN-002_AC03_public_page_fullpage.png", "--out", out, "--role", "tester",
                   "--from-boxes", r / "EVID" / "FUN-002_AC03_public_page_boxes.json", "--select", "forbid", "--style", "fail")
    assert res.returncode == 0, res.stderr
    a = json.loads((out / "annotations.json").read_text())["annotations"][0]
    assert a["marks"][0]["label"] == 'Forbidden: "Upgrade to Plus"' and a["marks"][0]["style"] == "fail"
    assert "crop" in a and a["crop"][2] - a["crop"][0] >= 900


def test_validate_flags_annotation_problems(example_copy):
    r = run_dir(example_copy)
    copy = r / "EVID" / "FUN-001_AC02_checkout_sandbox_01__annotated.png"
    shutil.copy(r / "EVID" / SHOT, copy)
    v = run_tool("validate.py", "-q", r)
    assert "annotated copy inside EVID" in v.stdout and v.returncode == 1
    copy.unlink()
    idx = r / "TESTER" / "annotated" / "annotations.json"
    d = json.loads(idx.read_text())
    d["annotations"][0]["source_sha256"] = "0" * 64
    idx.write_text(json.dumps(d))
    v = run_tool("validate.py", "-q", r)
    assert "changed since it was annotated" in v.stdout and v.returncode == 1


def test_report_final_view_embeds_annotations_and_verdicts(example_copy, tmp_path):
    r = run_dir(example_copy)
    out = tmp_path / "report.html"
    res = run_tool("render_report.py", r, "--out", out)
    assert res.returncode == 0, res.stderr
    html = out.read_text()
    assert "FUN-002-AC03" in html and "adjudicator" in html and "ACME-BUG-0001" in html
    assert html.count("data:image/jpeg;base64,") >= 5                   # thumbnails + annotated copies
    assert "Grades are based on the original evidence" in html
    assert "annotated by" in html.lower() or "Annotated" in html


def test_report_verifier_view_never_uses_tester_material(example_copy, tmp_path):
    r = run_dir(example_copy)
    shutil.rmtree(r / "TESTER")                                     # the Verifier's workspace has no TESTER/
    out = tmp_path / "vrf.html"
    res = run_tool("render_report.py", r, "--view", "verifier", "--out", out)
    assert res.returncode == 0, res.stderr
    html = out.read_text()
    assert "Verifier report" in html and "tester-agent" not in html and "self-grade" not in html.lower()
    assert "upsell is visible before any upgrade" not in html            # Tester's annotation title must not appear


def test_report_tester_view_is_labelled_unverified(example_copy, tmp_path):
    r = run_dir(example_copy)
    out = tmp_path / "t.html"
    assert run_tool("render_report.py", r, "--view", "tester", "--out", out).returncode == 0
    html = out.read_text()
    assert "unverified" in html and "annotated_adjudicator" not in html


def test_report_flags_changed_evidence(example_copy, tmp_path):
    r = run_dir(example_copy)
    p = r / "EVID" / "FUN-002_AC03_public_page_grep.json"
    p.write_text(p.read_text() + " ")
    out = tmp_path / "r.html"
    assert run_tool("render_report.py", r, "--out", out).returncode == 0
    assert "Evidence integrity problem" in out.read_text()


def test_report_needs_verdicts_for_final_view(example_copy, tmp_path):
    r = run_dir(example_copy)
    for f in (r / "VERIFIER").glob("verdicts*.json"):
        f.unlink()
    res = run_tool("render_report.py", r, "--out", tmp_path / "x.html")
    assert res.returncode == 2 and "--view tester" in res.stderr
