"""Enlarge a region of an image, optionally with a pixel-coordinate grid.

  crop.py --grid                              whole reference with a labelled grid
  crop.py --box 0.30,0.08,0.70,0.46 --name head
  crop.py --box 310,80,716,470 --name head --grid

Boxes are x0,y0,x1,y1, either normalised (0..1) or in pixels (any value > 1).
Crops are written to reference/crops/<name>.png, enlarged so small features
can be read. Grid labels are in the original image's pixel coordinates: use
them to measure landmarks for reference/landmarks.json instead of guessing.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bmk import cli, paths  # noqa: E402


def build_parser():
    p = cli.parser("crop", __doc__)
    p.add_argument("--image", help="image to crop (default reference/original.*)")
    p.add_argument("--box", help="x0,y0,x1,y1 normalised or in pixels (default: the whole image)")
    p.add_argument("--name", help="output name without extension (default grid or crop)")
    p.add_argument("--grid", action="store_true", help="draw gridlines labelled in original pixels")
    p.add_argument("--divisions", type=int, default=10, help="grid lines along the long side")
    p.add_argument("--size", type=int, default=1024, help="long side of the output in pixels")
    p.add_argument("--out", help="write to this exact path instead of reference/crops/")
    return p


def _step(span, divisions):
    """A round grid spacing close to span / divisions."""
    raw = span / float(max(1, divisions))
    for s in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000):
        if s >= raw:
            return s
    return 5000


def main(args):
    import numpy as np
    from bmk import img

    proj = paths.Project()
    src = proj.reference_image(args.image, required=True)
    a = img.rgb(img.load(src), (0.5, 0.5, 0.5))
    H, W = a.shape[:2]
    if args.box:
        b = cli.floats(args.box, 4)
        if max(b) > 1.0:
            b = [b[0] / W, b[1] / H, b[2] / W, b[3] / H]
    else:
        b = [0.0, 0.0, 1.0, 1.0]
    x0, x1 = sorted((max(0.0, min(1.0, b[0])), max(0.0, min(1.0, b[2]))))
    y0, y1 = sorted((max(0.0, min(1.0, b[1])), max(0.0, min(1.0, b[3]))))
    if x1 - x0 < 1.0 / W or y1 - y0 < 1.0 / H:
        raise cli.ToolError("the box is empty after clamping to the image")
    px = [x0 * W, y0 * H, x1 * W, y1 * H]
    out = img.fit(img.crop_norm(a, (x0, y0, x1, y1)), args.size).copy()
    oh, ow = out.shape[:2]

    if args.grid:
        sx, sy = ow / (px[2] - px[0]), oh / (px[3] - px[1])
        step = _step(max(px[2] - px[0], px[3] - px[1]), args.divisions)
        line, text_bg = np.array((1.0, 0.9, 0.1), dtype=np.float32), (0.0, 0.0, 0.0)
        v = int(px[0] // step + 1) * step
        while v < px[2]:
            x = int(round((v - px[0]) * sx))
            if 0 <= x < ow:
                out[:, x, :] = out[:, x, :] * 0.45 + line * 0.55
                img.draw_text(out, x + 3, 3, str(int(v)), (1, 1, 1), 2, bg=text_bg)
            v += step
        v = int(px[1] // step + 1) * step
        while v < px[3]:
            y = int(round((v - px[1]) * sy))
            if 0 <= y < oh:
                out[y, :, :] = out[y, :, :] * 0.45 + line * 0.55
                img.draw_text(out, 3, y + 3, str(int(v)), (1, 1, 1), 2, bg=text_bg)
            v += step

    name = args.name or ("grid" if args.grid and not args.box else "crop")
    target = cli.resolve(args.out) if args.out else proj.path("reference", "crops", name + ".png")
    img.save(target, out)
    result = {"image": cli.host(target), "source": cli.host(src), "source_size": [W, H],
              "box_pixels": [round(v, 1) for v in px], "enlargement": round(ow / (px[2] - px[0]), 2)}
    if args.grid:
        result["grid_step_pixels"] = step
    return result


cli.run("crop", build_parser, main)
