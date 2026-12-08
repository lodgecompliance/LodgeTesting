import json

from PIL import Image

from conftest import run_tool


def test_redact_scaled_box(tmp_path):
    src = tmp_path / "in.png"
    Image.new("RGB", (481, 1080), "white").save(src)
    out = tmp_path / "out.png"
    # box measured on a 456x1024 preview
    r = run_tool("redact_image.py", src, out, "--scale-from", "456x1024", "--box", "100,500,200,520", "--pad", "0")
    assert r.returncode == 0, r.stderr
    im = Image.open(out).convert("RGB")
    sx, sy = 481 / 456, 1080 / 1024
    assert im.getpixel((int(150 * sx), int(510 * sy))) == (0, 0, 0)
    assert im.getpixel((int(150 * sx), int(560 * sy))) == (255, 255, 255)


def test_redact_out_of_bounds_fails(tmp_path):
    src = tmp_path / "in.png"
    Image.new("RGB", (100, 100), "white").save(src)
    r = run_tool("redact_image.py", src, tmp_path / "o.png", "--box", "200,200,300,300")
    assert r.returncode != 0


def test_manifest_add_verify_and_inplace_redaction(tmp_path):
    evid = tmp_path / "OE-RUN-20270101-01-O" / "EVID"
    evid.mkdir(parents=True)
    img = evid / "FUN-003_AC01_email_code_01.png"
    Image.new("RGB", (200, 100), "white").save(img)
    assert run_tool("manifest.py", "add", img, "--source", "human", "--desc", "inbox").returncode == 0
    assert run_tool("manifest.py", "verify", evid).returncode == 0
    r = run_tool("redact_image.py", img, "--in-place", "--box", "10,10,50,30", "--manifest", "--note", "code boxed")
    assert r.returncode == 0, r.stderr
    m = json.loads((evid / "manifest.json").read_text())
    e = m["files"][0]
    assert m["run_id"] == "OE-RUN-20270101-01-O"
    assert e["source"] == "human" and e["criterion_ids"] == ["FUN-003-AC01"]
    assert any("code boxed" in x for x in e["redactions"])
    assert run_tool("manifest.py", "verify", evid).returncode == 0
    img.write_bytes(img.read_bytes() + b"x")
    v = run_tool("manifest.py", "verify", evid)
    assert v.returncode == 1 and "CHANGED" in v.stdout
