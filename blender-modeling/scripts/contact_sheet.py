"""Assemble existing images into one labelled sheet.

  --progress reference.png --last 4    the same render across recent iterations
  --images a.png,b.png --labels A,B    any images, in order
  --glob "reference/crops/*.png"       everything matching a pattern

Use it to judge a change against earlier iterations in a single look, and to
build the final multi-image deliverable from finished renders.
"""

import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bmk import cli, paths  # noqa: E402


def build_parser():
    p = cli.parser("contact_sheet", __doc__)
    p.add_argument("--images", help="comma-separated image paths")
    p.add_argument("--labels", help="comma-separated labels for --images")
    p.add_argument("--glob", dest="pattern", help="glob pattern, relative to the project")
    p.add_argument("--progress", metavar="NAME", help="a render name from renders/history, e.g. clay.png")
    p.add_argument("--last", type=int, default=4, help="how many iterations --progress shows")
    p.add_argument("--with-reference", action="store_true", help="put the reference image first")
    p.add_argument("--cols", type=int)
    p.add_argument("--tile", type=int, default=384, help="long side of each tile in pixels")
    p.add_argument("--name", help="output name without extension")
    p.add_argument("--out", help="write to this exact path instead")
    p.add_argument("--no-history", action="store_true")
    return p


def main(args):
    from bmk import img

    proj = paths.Project()
    items = []  # (label, path)
    default_name = "contact_sheet"
    if args.progress:
        name = args.progress if args.progress.lower().endswith(".png") else args.progress + ".png"
        hist = proj.history_files(name, args.last)
        if not hist:
            raise cli.ToolError("renders/history holds no %s" % name)
        items += [("iteration %04d" % n, p) for n, p in hist]
        default_name = "progress_" + os.path.splitext(name)[0]
    if args.images:
        files = cli.csv(args.images)
        labels = cli.csv(args.labels)
        for i, f in enumerate(files):
            p = cli.resolve(f)
            if not os.path.isfile(p):
                raise cli.ToolError("image not found: %s" % f)
            label = labels[i] if i < len(labels) else os.path.splitext(os.path.basename(f))[0]
            items.append((label, p))
    if args.pattern:
        found = sorted(glob.glob(cli.resolve(args.pattern)))
        if not found:
            raise cli.ToolError("nothing matches %s" % args.pattern)
        items += [(os.path.splitext(os.path.basename(p))[0], p) for p in found]
    if not items:
        raise cli.UsageError("give --progress, --images or --glob")
    if args.with_reference:
        ref = proj.reference_image(required=True)
        items.insert(0, ("reference", ref))

    bg = (0.20, 0.21, 0.23)
    tiles = [img.labeled(img.fit(img.rgb(img.load(p), bg), args.tile), label) for label, p in items]
    cols = args.cols or (len(tiles) if len(tiles) <= 4 else 3 if len(tiles) <= 9 else 4)
    sheet = img.grid(tiles, cols=cols)

    result = {"tiles": [{"label": label, "file": cli.host(p)} for label, p in items], "cols": cols}
    if args.out:
        target = cli.resolve(args.out)
        img.save(target, sheet)
        result["image"] = cli.host(target)
    else:
        name = (args.name or default_name) + ".png"
        target = os.path.join(proj.latest, name)
        img.save(target, sheet)
        result.update(proj.record(target, name, history=not args.no_history))
    return result


cli.run("contact_sheet", build_parser, main)
