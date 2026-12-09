#!/usr/bin/env python3
"""Make a marked-up COPY of an evidence image: numbered boxes, arrows and a legend.

The original in EVID/ is never touched. Annotated copies are derived, human-readable
material: they carry the grader's conclusion, so they live with that grader's documents
(TESTER/annotated/, VERIFIER/annotated/ or VERIFIER/annotated_adjudicator/), never in EVID/.
Grades always cite the original; annotations only help people read the result.

Each copy is listed in <out>/annotations.json with the source file, the source's SHA-256
(checked against EVID/manifest.json before drawing), the copy's own hash, role, criteria and
every mark, so anyone can trace it back and confirm the original was unchanged.

  # boxes and arrows in the image's own pixel coordinates; ":" adds a label
  annotate_image.py EVID/FUN-002_AC03_public_page_fullpage.png --out TESTER/annotated \\
      --role tester --criterion FUN-002-AC03 --style fail \\
      --box "40,610,420,660:Upsell shown before purchase" --arrow "700,500,430,630"

  # highlight the strings capture_spa.py located on the page (from <prefix>_boxes.json)
  annotate_image.py EVID/FUN-002_AC03_public_page_fullpage.png --out TESTER/annotated \\
      --role tester --criterion FUN-002-AC03 --from-boxes EVID/FUN-002_AC03_public_page_boxes.json --select forbid

  # by default the copy is cropped to the marked area plus context (long full-page shots stay readable);
  # pass --crop none to keep the whole image. Mark coordinates in annotations.json always refer to the original.

  # fractional boxes (0..1), coordinates measured on a scaled preview, a title
  annotate_image.py EVID/x.png --out VERIFIER/annotated --role verifier --pct-box 0.1,0.2,0.6,0.25:Total \\
      --scale-from 456x1024 --title "Totals row checked against the API response"

Styles: fail (red), pass (green), ind (amber), info (blue). A mark can override the style with
"label|style", e.g. --box "10,10,90,40:Expected text|pass".
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from oe_common import find_run_id, now_iso, sha256_file  # noqa: E402

STYLES = {  # outline, fill (RGBA)
    "fail": ((220, 53, 45), (220, 53, 45, 40)),
    "pass": ((14, 143, 128), (14, 143, 128, 36)),
    "ind": ((214, 140, 20), (242, 169, 59, 44)),
    "info": ((29, 128, 184), (29, 128, 184, 36)),
}
ROLES = ("tester", "verifier", "adjudicator", "human")
ROLE_DIRS = {"tester": ("TESTER",), "verifier": ("VERIFIER",), "adjudicator": ("VERIFIER",), "human": ("TESTER", "VERIFIER", "REPORT")}
SUFFIX = "__annotated"


class AnnotationError(ValueError):
    pass


def _parse_mark(s: str, n: int, kind: str) -> dict:
    coords, _, rest = s.partition(":")
    label, _, style = rest.partition("|")
    parts = [float(p) for p in coords.replace(" ", "").split(",")]
    if len(parts) != n:
        raise AnnotationError(f"{kind} needs {n} numbers: {s!r}")
    m = {"kind": kind, "coords": parts}
    if label.strip():
        m["label"] = label.strip()
    if style.strip():
        if style.strip() not in STYLES:
            raise AnnotationError(f"unknown style {style!r}; use one of {', '.join(STYLES)}")
        m["style"] = style.strip()
    return m


def _find_evid(src: Path) -> Path | None:
    for p in src.resolve().parents:
        if p.name == "EVID":
            return p
    return None


def _check_out_dir(out: Path, evid: Path | None, role: str) -> None:
    out_r = out.resolve()
    if evid is not None and (out_r == evid or evid in out_r.parents):
        raise AnnotationError("annotated copies must not be written inside EVID/ (EVID holds raw evidence only)")
    if evid is not None:
        run_dir = evid.parent
        allowed = [run_dir / d for d in ROLE_DIRS[role]]
        if not any(out_r == a.resolve() or a.resolve() in out_r.parents for a in allowed):
            raise AnnotationError(f"a {role}'s annotated copies belong under {' or '.join(d + '/' for d in ROLE_DIRS[role])} "
                                  f"of the run, not {out}")
        if role == "adjudicator" and (run_dir / "VERIFIER" / "annotated_adjudicator").resolve() not in [out_r, *out_r.parents]:
            raise AnnotationError("an adjudicator's annotated copies go in VERIFIER/annotated_adjudicator/")


def _source_record(src: Path, evid: Path | None, allow_unlisted: bool) -> tuple[str, str]:
    """(path relative to the run, sha256). Refuses a source whose hash no longer matches the manifest."""
    digest = sha256_file(src)
    if evid is None:
        if not allow_unlisted:
            raise AnnotationError("source is not inside a run's EVID/ folder (pass --allow-unlisted for a loose image)")
        return src.as_posix(), digest
    rel = src.resolve().relative_to(evid).as_posix()
    mpath = evid / "manifest.json"
    entry = None
    if mpath.is_file():
        entry = next((f for f in json.loads(mpath.read_text()).get("files", []) if f.get("path") == rel), None)
    if entry is None and not allow_unlisted:
        raise AnnotationError(f"{rel} is not in EVID/manifest.json; add it (and redact it) before annotating")
    if entry is not None and entry.get("sha256") != digest:
        raise AnnotationError(f"{rel} does not match its manifest hash; the original changed after capture")
    return f"EVID/{rel}", digest


def marks_from_boxes(boxes_file: Path, select: str, max_per_string: int = 5) -> list[dict]:
    """Turn capture_spa.py <prefix>_boxes.json into box marks. select: forbid | expect | all | a literal string."""
    data = json.loads(boxes_file.read_text())
    out = []
    groups = []
    if select in ("forbid", "all"):
        groups.append(("forbid", "fail", "Forbidden"))
    if select in ("expect", "all"):
        groups.append(("expect", "info", "Expected"))
    for group, style, word in groups:
        for needle, hits in (data.get(group) or {}).items():
            for h in [h for h in hits if h.get("visible", True)][:max_per_string]:
                out.append({"kind": "box", "coords": [h["x"], h["y"], h["x"] + h["w"], h["y"] + h["h"]],
                            "label": f'{word}: "{needle}"', "style": style, "from": boxes_file.name})
    if select not in ("forbid", "expect", "all"):
        for group, style, word in (("forbid", "fail", "Forbidden"), ("expect", "info", "Expected")):
            for h in (data.get(group) or {}).get(select, [])[:max_per_string]:
                out.append({"kind": "box", "coords": [h["x"], h["y"], h["x"] + h["w"], h["y"] + h["h"]],
                            "label": f'{word}: "{select}"', "style": style, "from": boxes_file.name})
    return out


def _font(size: int):
    from PIL import ImageFont
    for name in ("DejaVuSans-Bold.ttf", "Arial Bold.ttf", "Arial.ttf", "LiberationSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 10.1
        return ImageFont.load_default()


def draw(src: Path, dst: Path, marks: list[dict], *, default_style: str, title: str | None,
         footer: str, scale: tuple[float, float], crop: str = "auto") -> tuple[list[dict], list[int] | None]:
    from PIL import Image, ImageDraw

    img = Image.open(src)
    img.load()
    base = img.convert("RGBA")
    W, H = base.size
    sx, sy = scale
    unit = max(2, round(max(W, H) / 600))                  # line width scales with the image
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    drawn, n = [], 0
    for m in marks:
        style = m.get("style", default_style)
        line, fill = STYLES[style]
        c = m["coords"]
        if m["kind"] == "pct-box":
            x1, y1, x2, y2 = c[0] * W, c[1] * H, c[2] * W, c[3] * H
        else:
            x1, y1, x2, y2 = c[0] * sx, c[1] * sy, c[2] * sx, c[3] * sy
        if m["kind"] in ("box", "pct-box"):
            x1, x2 = sorted((x1, x2)); y1, y2 = sorted((y1, y2))
            pad = unit * 2
            x1, y1, x2, y2 = max(0, x1 - pad), max(0, y1 - pad), min(W - 1, x2 + pad), min(H - 1, y2 + pad)
            if x2 <= x1 or y2 <= y1:
                raise AnnotationError(f"mark {c} is outside the {W}x{H} image")
            od.rectangle((x1, y1, x2, y2), fill=fill, outline=line + (255,), width=unit * 2)
            ax, ay = x1, y1
        else:  # arrow from (x1,y1) to (x2,y2)
            import math
            od.line((x1, y1, x2, y2), fill=line + (255,), width=unit * 2)
            ang = math.atan2(y2 - y1, x2 - x1); L = unit * 9
            head = [(x2, y2), (x2 - L * math.cos(ang - 0.45), y2 - L * math.sin(ang - 0.45)),
                    (x2 - L * math.cos(ang + 0.45), y2 - L * math.sin(ang + 0.45))]
            od.polygon(head, fill=line + (255,))
            ax, ay = x1, y1
        n += 1
        r = unit * 7
        cx, cy = min(max(ax - r * 0.35, r), W - r), min(max(ay - r * 0.35, r), H - r)
        od.ellipse((cx - r, cy - r, cx + r, cy + r), fill=line + (255,), outline=(255, 255, 255, 255), width=max(1, unit))
        f = _font(int(r * 1.2))
        od.text((cx, cy), str(n), font=f, fill=(255, 255, 255, 255), anchor="mm")
        drawn.append({**m, "n": n, "style": style, "pixels": [round(v) for v in (x1, y1, x2, y2)]})
    out = Image.alpha_composite(base, overlay)
    box = None
    if crop == "auto" and drawn:
        # focus on the marks: union of their boxes plus generous context, only when it saves real space
        xs = [v for d in drawn for v in (d["pixels"][0], d["pixels"][2])]
        ys = [v for d in drawn for v in (d["pixels"][1], d["pixels"][3])]
        pad_x, pad_y = max(160, W * 0.12), max(120, H * 0.08)
        bx = [min(xs) - pad_x, min(ys) - pad_y, max(xs) + pad_x, max(ys) + pad_y]
        for lo, hi, full, least in ((0, 2, W, 900), (1, 3, H, 420)):      # keep enough context to read
            need = min(full, least) - (bx[hi] - bx[lo])
            if need > 0:
                bx[lo] -= need / 2; bx[hi] += need / 2
            if bx[lo] < 0:
                bx[hi] -= bx[lo]; bx[lo] = 0
            if bx[hi] > full:
                bx[lo] = max(0, bx[lo] - (bx[hi] - full)); bx[hi] = full
        if (bx[2] - bx[0]) * (bx[3] - bx[1]) < 0.7 * W * H:
            box = [round(v) for v in bx]
            out = out.crop(tuple(box))
            W, H = out.size

    # legend strip below the image: title, numbered labels, footer (provenance)
    fs = max(14, round(W / 70))
    f, fsmall = _font(fs), _font(max(11, round(fs * 0.75)))
    raw: list[tuple[str, tuple, object]] = []
    if title:
        raw.append((title, (11, 42, 63), f))
    for d in drawn:
        raw.append((f"{d['n']}  {d.get('label', '(no label)')}", STYLES[d["style"]][0], f))
    raw.append((footer, (110, 128, 140), fsmall))
    lines = []
    max_w = W - 2 * round(fs * 0.8)
    for text, color, font in raw:                      # wrap to the image width
        words, cur = text.split(" "), ""
        for w in words:
            trial = f"{cur} {w}".strip()
            if cur and font.getlength(trial) > max_w:
                lines.append((cur, color, font)); cur = w
            else:
                cur = trial
        lines.append((cur, color, font))
    lh = round(fs * 1.6)
    strip_h = lh * len(lines) + lh // 2
    canvas = Image.new("RGBA", (W, H + strip_h), (255, 255, 255, 255))
    canvas.paste(out, (0, 0))
    cd = ImageDraw.Draw(canvas)
    cd.rectangle((0, H, W, H + unit), fill=(220, 232, 240, 255))
    y = H + lh // 2
    for text, color, font in lines:
        cd.text((round(fs * 0.8), y), text, font=font, fill=color + (255,))
        y += lh
    dst.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(dst, "PNG")
    return drawn, box


def annotate(src: Path, out_dir: Path, *, role: str, marks: list[dict], criterion_ids: list[str] | None = None,
             style: str = "info", title: str | None = None, note: str | None = None, scale_from: str | None = None,
             allow_unlisted: bool = False, tz: str | None = None, crop: str = "auto") -> dict:
    if role not in ROLES:
        raise AnnotationError(f"role must be one of {', '.join(ROLES)}")
    if style not in STYLES:
        raise AnnotationError(f"style must be one of {', '.join(STYLES)}")
    if not marks:
        raise AnnotationError("nothing to draw: give --box, --pct-box, --arrow or --from-boxes")
    src = Path(src)
    if not src.is_file():
        raise AnnotationError(f"no such image: {src}")
    evid = _find_evid(src)
    _check_out_dir(Path(out_dir), evid, role)
    source_rel, source_sha = _source_record(src, evid, allow_unlisted)
    scale = (1.0, 1.0)
    if scale_from:
        from PIL import Image
        pw, ph = (float(v) for v in scale_from.lower().split("x"))
        with Image.open(src) as im:
            scale = (im.size[0] / pw, im.size[1] / ph)
    out_dir = Path(out_dir)
    index_path = out_dir / "annotations.json"
    index = json.loads(index_path.read_text()) if index_path.is_file() else {
        "run_id": find_run_id(evid) if evid else None, "role": role, "generated_by": "annotate_image.py", "annotations": []}
    if index.get("role") and index["role"] != role:
        raise AnnotationError(f"{index_path} belongs to the {index['role']}; use your own folder")
    stem = src.stem
    k = 1 + sum(1 for a in index["annotations"] if a.get("source") == source_rel)
    dst = out_dir / f"{stem}{SUFFIX}{'' if k == 1 else f'_{k:02d}'}.png"
    footer = f"Annotated copy by {role}. Original: {source_rel}  sha256 {source_sha[:16]}…  Grade from the original."
    drawn, box = draw(src, dst, marks, default_style=style, title=title, footer=footer, scale=scale, crop=crop)
    entry = {"file": dst.name, "source": source_rel, "source_sha256": source_sha, "sha256": sha256_file(dst),
             "role": role, "criterion_ids": criterion_ids or [], "created_at": now_iso(tz), "title": title or "",
             "note": note or "", "tool": "annotate_image.py", "marks": drawn}
    if box:
        entry["crop"] = box
    index["annotations"] = [a for a in index["annotations"] if a.get("file") != dst.name] + [entry]
    out_dir.mkdir(parents=True, exist_ok=True)
    index_path.write_text(json.dumps(index, indent=2) + "\n")
    return entry


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", type=Path, help="evidence image inside a run's EVID/")
    ap.add_argument("--out", type=Path, required=True, help="TESTER/annotated, VERIFIER/annotated or VERIFIER/annotated_adjudicator")
    ap.add_argument("--role", required=True, choices=ROLES)
    ap.add_argument("--criterion", action="append", dest="criteria", help="criterion ID this copy explains (repeatable)")
    ap.add_argument("--box", action="append", default=[], help="x1,y1,x2,y2[:label[|style]]")
    ap.add_argument("--pct-box", action="append", default=[], help="fractions 0..1: x1,y1,x2,y2[:label[|style]]")
    ap.add_argument("--arrow", action="append", default=[], help="from x1,y1 to x2,y2[:label[|style]]")
    ap.add_argument("--from-boxes", type=Path, help="capture_spa.py <prefix>_boxes.json")
    ap.add_argument("--select", default="forbid", help="with --from-boxes: forbid | expect | all | a literal string")
    ap.add_argument("--style", default="info", choices=list(STYLES), help="default style for marks")
    ap.add_argument("--title", help="one line printed above the legend")
    ap.add_argument("--note", help="free text stored in annotations.json")
    ap.add_argument("--scale-from", help="coordinates were measured on a preview of this size, e.g. 456x1024")
    ap.add_argument("--allow-unlisted", action="store_true", help="annotate an image that is not in a manifest (not for grading)")
    ap.add_argument("--crop", choices=["auto", "none"], default="auto",
                    help="auto (default): crop the copy to the marked area plus context when that saves space; none: keep the whole image")
    ap.add_argument("--tz", help="IANA time zone for created_at")
    args = ap.parse_args(argv)
    try:
        marks = ([_parse_mark(b, 4, "box") for b in args.box] + [_parse_mark(b, 4, "pct-box") for b in args.pct_box]
                 + [_parse_mark(a, 4, "arrow") for a in args.arrow])
        if args.from_boxes:
            found = marks_from_boxes(args.from_boxes, args.select)
            if not found:
                print(f"note: {args.from_boxes.name} has no visible hits for {args.select!r}", file=sys.stderr)
            marks += found
        e = annotate(args.src, args.out, role=args.role, marks=marks, criterion_ids=args.criteria, style=args.style,
                     title=args.title, note=args.note, scale_from=args.scale_from, allow_unlisted=args.allow_unlisted, tz=args.tz,
                     crop=args.crop)
    except (AnnotationError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"wrote {args.out / e['file']} ({len(e['marks'])} mark(s), source {e['source']} sha256 {e['source_sha256'][:12]}…)")
    print(f"next: cite the ORIGINAL ({e['source']}) in grades; the copy is for people reading the report")
    return 0


if __name__ == "__main__":
    sys.exit(main())
