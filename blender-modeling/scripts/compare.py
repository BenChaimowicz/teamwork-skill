"""Compare two existing images on one registered pixel grid.

Typical uses
  reference vs latest reference-camera render (the defaults)
  a matched close-up of both:      --crop 0.30,0.10,0.70,0.45
  this iteration vs the last one:  --previous reference.png

Neither image is cropped or re-framed on its own, so position and scale
errors stay visible. Panels: reference render overlay checker diff edges.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bmk import cli, paths  # noqa: E402


def build_parser():
    p = cli.parser("compare", __doc__)
    p.add_argument("--reference", help="left image (default reference/original.*)")
    p.add_argument("--render", help="right image (default renders/latest/reference.png)")
    p.add_argument("--previous", metavar="NAME",
                   help="compare renders/latest/NAME with the same file from the previous iteration")
    p.add_argument("--panels", default="reference,render,overlay")
    p.add_argument("--crop", help="normalised x0,y0,x1,y1 applied to both images")
    p.add_argument("--panel-size", type=int, default=512)
    p.add_argument("--ref-label")
    p.add_argument("--render-label")
    p.add_argument("--name", help="output name without extension (default compare)")
    p.add_argument("--out", help="write to this exact path instead")
    p.add_argument("--no-history", action="store_true")
    return p


def main(args):
    from bmk import comparison, img

    proj = paths.Project()
    labels = {}
    if args.previous:
        name = args.previous if args.previous.lower().endswith(".png") else args.previous + ".png"
        cur = os.path.join(proj.latest, name)
        if not os.path.isfile(cur):
            raise cli.ToolError("renders/latest/%s does not exist" % name)
        hist = proj.history_files(name)
        if len(hist) < 2:
            raise cli.ToolError("no earlier iteration holds %s; history has %d" % (name, len(hist)))
        (pn, ppath), (cn, _) = hist[-2], hist[-1]
        ref_path, ren_path = ppath, cur
        labels = {"reference": "iteration %04d" % pn, "render": "iteration %04d (latest)" % cn,
                  "edges": "edges: %04d red, %04d cyan" % (pn, cn)}
        default_name = "compare_prev_" + os.path.splitext(name)[0]
    else:
        ref_path = proj.reference_image(args.reference, required=True)
        ren_path = cli.resolve(args.render) if args.render else os.path.join(proj.latest, "reference.png")
        if not os.path.isfile(ren_path):
            raise cli.ToolError("render not found: %s (run render.py --mode reference first, or pass --render)"
                                % cli.host(ren_path))
        default_name = "compare"
    if args.ref_label:
        labels["reference"] = args.ref_label
    if args.render_label:
        labels["render"] = args.render_label

    bg = (0.20, 0.21, 0.23)
    ref = img.rgb(img.load(ref_path), bg)
    ren = img.rgb(img.load(ren_path), bg)
    panels = cli.csv(args.panels)
    crop = cli.floats(args.crop, 4) if args.crop else None
    sheet, metrics, warnings = comparison.build(ref, ren, panels, args.panel_size, crop, labels)

    result = {"left": cli.host(ref_path), "right": cli.host(ren_path), "panels": panels, "metrics": metrics}
    if crop:
        result["crop"] = crop
    if args.out:
        target = cli.resolve(args.out)
        img.save(target, sheet)
        result["image"] = cli.host(target)
    else:
        name = (args.name or default_name) + ".png"
        target = os.path.join(proj.latest, name)
        img.save(target, sheet)
        result.update(proj.record(target, name, history=not args.no_history))
    if warnings:
        result["warnings"] = warnings
    return result


cli.run("compare", build_parser, main)
