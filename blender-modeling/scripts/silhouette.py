"""Compare the model's outline with the reference's.

The model mask is rendered through the reference camera. The reference mask
comes from the first of these that exists:
  1. --ref-mask FILE (white subject on black, or an alpha channel)
  2. reference/mask.png
  3. the reference image's own alpha channel
  4. keying a flat background colour (taken from the image border)

IoU is reported only when the reference mask can be trusted. A keyed mask is
trusted only when the border is one flat colour; open the output image and
check the mask before relying on the number. Shadows, gradients and busy
backgrounds need a hand-made reference/mask.png.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bmk import cli, paths  # noqa: E402


def build_parser():
    p = cli.parser("silhouette", __doc__)
    p.add_argument("--blend", help="default output/model.blend")
    p.add_argument("--camera", help="camera to use instead of CAM_reference")
    p.add_argument("--reference", help="reference image (default reference/original.*)")
    p.add_argument("--ref-mask", help="reference mask image")
    p.add_argument("--render-mask", help="use this mask instead of rendering one")
    p.add_argument("--key-color", help="background colour r,g,b in 0..1 (default: from the border)")
    p.add_argument("--tolerance", type=float, default=0.08, help="keying tolerance in 0..1")
    p.add_argument("--force", action="store_true", help="report metrics even for an untrusted mask")
    p.add_argument("--name", help="output name without extension (default silhouette)")
    p.add_argument("--no-history", action="store_true")
    return p


def main(args):
    import numpy as np
    from bmk import comparison, img, masks

    proj = paths.Project()
    warnings = []
    result = {}
    blend = None

    ref_path = proj.reference_image(args.reference, required=True)
    ref_rgba = img.load(ref_path)
    if max(ref_rgba.shape[:2]) > masks.WORK_SIDE:
        ref_rgba = img.fit(ref_rgba, masks.WORK_SIDE)
    gh, gw = ref_rgba.shape[:2]

    # --- reference mask -----------------------------------------------------
    explicit = cli.resolve(args.ref_mask) if args.ref_mask else None
    if explicit and not os.path.isfile(explicit):
        raise cli.ToolError("reference mask not found: %s" % args.ref_mask)
    stored = proj.path("reference", "mask.png")
    info = {}
    if explicit or os.path.isfile(stored):
        src = explicit or stored
        m = masks.from_mask_image(img.load(src))
        ref_mask = masks.to_work(m, gw, gh)
        info = {"method": "mask file", "file": cli.host(src), "reliable": True}
    else:
        ref_mask = masks.from_alpha(ref_rgba)
        if ref_mask is not None:
            info = {"method": "reference alpha", "reliable": True}
        else:
            color = cli.floats(args.key_color, 3) if args.key_color else None
            ref_mask, info = masks.key_background(ref_rgba, args.tolerance, color)

    # --- render mask --------------------------------------------------------
    if args.render_mask:
        p = cli.resolve(args.render_mask)
        if not os.path.isfile(p):
            raise cli.ToolError("render mask not found: %s" % args.render_mask)
        ren_img = masks.as_image(masks.from_mask_image(img.load(p)))
    else:
        from bmk import modes
        from bmk import scene as sc
        blend = proj.blend(args.blend)
        scene = sc.open_blend(blend)
        aspect = sc.render_aspect(scene)
        subject = sc.subject_objects(scene)
        cam = sc.reference_camera(scene, args.camera)
        side = masks.WORK_SIDE
        w, h = (side, max(1, round(side / aspect))) if aspect >= 1 else (max(1, round(side * aspect)), side)
        modes.prepare(scene, "silhouette", subject, cam, {}, warnings)
        ren_img, alpha = modes.render(scene, cam, w, h, "silhouette")
        result["blend"] = cli.host(blend)
        result["camera"] = cam.name
        if float(alpha.max()) < 0.01:
            warnings.append("the subject does not appear in frame")
    _, ren_reg, more = comparison.register(masks.as_image(ref_mask), ren_img, masks.WORK_SIDE)
    warnings.extend(more)
    ren_mask = img.luminance(ren_reg) > 0.5

    # --- metrics ------------------------------------------------------------
    result["reference_mask"] = info
    if info.get("reliable") or args.force:
        result["metrics"] = masks.compare(ref_mask, ren_mask)
        if not info.get("reliable"):
            warnings.append("metrics were forced on an untrusted reference mask")
    else:
        result["metrics"] = None
        result["iou_unavailable"] = ("the reference mask could not be derived reliably; inspect the "
                                     "image, then supply reference/mask.png, pass --key-color/--tolerance, "
                                     "or --force if the keyed mask looks right")

    # --- sheet --------------------------------------------------------------
    tiles = [
        img.labeled(img.rgb(ref_rgba, (0.5, 0.5, 0.5)), "reference"),
        img.labeled(masks.as_image(ref_mask), "reference mask (%s)" % info.get("method", "?")),
        img.labeled(masks.as_image(ren_mask), "model mask"),
        img.labeled(masks.overlap_image(ref_mask, ren_mask), "white both, red ref only, blue model only"),
    ]
    sheet = img.grid(tiles, cols=2)
    name = (args.name or "silhouette") + ".png"
    target = os.path.join(proj.latest, name)
    img.save(target, sheet)
    result.update(proj.record(target, name, blend, history=not args.no_history))
    if warnings:
        result["warnings"] = warnings
    return result


cli.run("silhouette", build_parser, main)
