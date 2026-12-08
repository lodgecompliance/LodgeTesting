import shutil

import yaml

from conftest import ROOT, run_tool

FILES = ["project.yaml", "NOTICE", "README.md"]


def copy_repo_meta(tmp_path):
    for f in FILES:
        shutil.copy(ROOT / f, tmp_path / f)
    return tmp_path


def test_repo_copyright_in_sync():
    r = run_tool("set_copyright.py", "--check")
    assert r.returncode == 0, r.stdout
    proj = yaml.safe_load((ROOT / "project.yaml").read_text())["project"]
    assert proj["name"] == "LodgeTesting"
    assert proj["copyright_holder"] == "Lodge Compliance"
    assert f"Copyright {proj['copyright_year']} {proj['copyright_holder']}" in (ROOT / "NOTICE").read_text()


def test_changing_holder_updates_every_location(tmp_path):
    root = copy_repo_meta(tmp_path)
    r = run_tool("set_copyright.py", "--root", root, "--holder", "Example Org Ltd", "--year", "2031")
    assert r.returncode == 0, r.stdout + r.stderr
    proj = yaml.safe_load((root / "project.yaml").read_text())["project"]
    assert proj["copyright_holder"] == "Example Org Ltd" and str(proj["copyright_year"]) == "2031"
    notice = (root / "NOTICE").read_text()
    readme = (root / "README.md").read_text()
    assert "Copyright 2031 Example Org Ltd\n" in notice
    assert "Copyright 2031 Example Org Ltd. Licensed under the Apache License, Version 2.0." in readme
    assert "Lodge Compliance" not in notice
    gen = [l for l in readme.splitlines() if l.startswith("Copyright 20")]
    assert gen == ["Copyright 2031 Example Org Ltd. Licensed under the Apache License, Version 2.0."]
    assert "Tokunbo Elegbe and contributors" in notice          # upstream credit untouched
    assert run_tool("set_copyright.py", "--root", root, "--check").returncode == 0


def test_validate_flags_mismatch(tmp_path):
    root = copy_repo_meta(tmp_path)
    readme = root / "README.md"
    readme.write_text(readme.read_text().replace("Copyright 2026 Lodge Compliance. Licensed", "Copyright 2026 Someone Else. Licensed"))
    r = run_tool("validate.py", "-q", root / "project.yaml")
    assert r.returncode == 1
    assert "out of sync" in r.stdout and "README.md" in r.stdout
    fix = run_tool("set_copyright.py", "--root", root, "--sync")
    assert fix.returncode == 0, fix.stdout
    assert run_tool("validate.py", "-q", root / "project.yaml").returncode == 0


def test_validate_flags_missing_copyright_line(tmp_path):
    root = copy_repo_meta(tmp_path)
    n = root / "NOTICE"
    n.write_text("\n".join(l for l in n.read_text().splitlines() if not l.startswith("Copyright ")) + "\n")
    r = run_tool("validate.py", "-q", root)
    assert r.returncode == 1 and "expected exactly 1 generated copyright line, found 0" in r.stdout
