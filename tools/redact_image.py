#!/usr/bin/env python3
"""Black out regions of an evidence image with solid boxes (never blur).

  # pixel boxes x1,y1,x2,y2 in the image's own coordinates
  redact_image.py in.png out.png --box 120,40,380,90 --box 10,500,200,530

  # coordinates measured on a scaled preview (e.g. shown at 456x1024, real 481x1080)
  redact_image.py in.png out.png --scale-from 456x1024 --box 100,300,350,340

  # fractional boxes (0..1) independent of size
  redact_image.py in.png out.png --pct-box 0.1,0.2,0.6,0.25

  # write in place, record the redaction in EVID/manifest.json
  redact_image.py EVID/FUN-005_email_code_01.png --in-place --manifest --note "OTP code boxed"
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def parse_box(s: str) -> tuple[float, float, float, float]:
    parts = [float(p) for p in s.replace(" ", "").split(",")]
    if len(parts) != 4:
        raise argparse.ArgumentTypeError(f"box needs 4 numbers x1,y1,x2,y2: {s!r}")
    x1, y1, x2, y2 = parts
    return min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)


def redact(src: Path, dst: Path, boxes=(), pct_boxes=(), scale_from: str | None = None,
           color: str = "black", pad: int = 2) -> list[tuple[int, int, int, int]]:
    from PIL import Image, ImageDraw

    img = Image.open(src)
    img.load()
    mode_in = img.mode
    if img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGBA" if "A" in img.mode else "RGB")
    W, H = img.size
    sx = sy = 1.0
    if scale_from:
        pw, ph = (float(v) for v in scale_from.lower().split("x"))
        sx, sy = W / pw, H / ph
    applied = []
    draw = ImageDraw.Draw(img)
    for x1, y1, x2, y2 in boxes:
        b = (int(x1 * sx) - pad, int(y1 * sy) - pad, int(round(x2 * sx)) + pad, int(round(y2 * sy)) + pad)
        applied.append(b)
    for x1, y1, x2, y2 in pct_boxes:
        applied.append((int(x1 * W) - pad, int(y1 * H) - pad, int(round(x2 * W)) + pad, int(round(y2 * H)) + pad))
    clamped = []
    for x1, y1, x2, y2 in applied:
        b = (max(0, x1), max(0, y1), min(W - 1, x2), min(H - 1, y2))
        if b[2] <= b[0] or b[3] <= b[1]:
            raise ValueError(f"box {b} is outside the {W}x{H} image")
        draw.rectangle(b, fill=color)
        clamped.append(b)
    fmt = (dst.suffix.lstrip(".") or "png").upper()
    fmt = "JPEG" if fmt in ("JPG", "JPEG") else fmt
    if fmt == "JPEG" and img.mode == "RGBA":
        img = img.convert("RGB")
    # Re-encode from pixels only: metadata (EXIF/GPS/text chunks) is not copied.
    img.save(dst, format=fmt)
    _ = mode_in
    return clamped


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", type=Path)
    ap.add_argument("dst", type=Path, nargs="?")
    ap.add_argument("--in-place", action="store_true")
    ap.add_argument("--box", type=parse_box, action="append", default=[])
    ap.add_argument("--pct-box", type=parse_box, action="append", default=[])
    ap.add_argument("--scale-from", help="WxH of the preview the --box coordinates were measured on")
    ap.add_argument("--color", default="black")
    ap.add_argument("--pad", type=int, default=2, help="extra pixels around each box")
    ap.add_argument("--manifest", action="store_true", help="update EVID/manifest.json next to the output")
    ap.add_argument("--note", default="region(s) blacked out", help="redaction note for the manifest")
    ap.add_argument("--case")
    args = ap.parse_args(argv)

    if not args.box and not args.pct_box:
        ap.error("give at least one --box or --pct-box")
    dst = args.src if args.in_place else args.dst
    if dst is None:
        ap.error("give dst or --in-place")
    boxes = redact(args.src, dst, args.box, args.pct_box, args.scale_from, args.color, args.pad)
    print(f"redacted {len(boxes)} box(es) -> {dst}: {boxes}")
    if args.manifest:
        from oe_common import add_to_manifest
        add_to_manifest(dst.parent, dst, case_id=args.case, tool="redact_image.py", source="agent",
                        redactions=[f"{args.note}: {len(boxes)} box(es)"])
        print("manifest updated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
