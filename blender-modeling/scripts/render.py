"""Render the model for inspection. Never modifies the .blend.

Modes
  preview      project materials and lights, fast EEVEE
  reference    preview through the locked reference camera
  clay         geometry only, neutral studio shading
  silhouette   white subject on black
  detail       close-up framed on --focus (objects, collections or landmarks)
  multiview    labelled sheet of standard views (default style: clay)
  comparison   reference image | render | 50% overlay, on one registered grid
  overlay      overlay | checkerboard | edge comparison
  final        full-quality Cycles
  wireframe    evaluated topology (--cage hides subdivision)
  normals      camera-space normals
  depth        distance from camera, near = bright
  ids          one flat colour per object

Camera: reference/comparison/overlay always use the reference camera. Other
modes use it too unless --view or --focus asks for an inspection camera.
A rigged model renders in its rest pose unless --pose names a test pose.
Views: front right back left top bottom three_quarter three_quarter_left
three_quarter_back three_quarter_back_left high low, or orbit:AZIMUTH:ELEVATION.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bmk import cli, paths  # noqa: E402

MODES = ("preview", "reference", "clay", "silhouette", "detail", "multiview", "comparison",
         "overlay", "final", "wireframe", "normals", "depth", "ids")
REF_MODES = ("reference", "comparison", "overlay")
STYLED_MODES = REF_MODES + ("detail", "multiview")
DEFAULT_RES = {"reference": 768, "comparison": 768, "overlay": 768, "detail": 768, "multiview": 384}
DEFAULT_PANELS = {"comparison": ("reference", "render", "overlay"), "overlay": ("overlay", "checker", "edges")}


def build_parser():
    p = cli.parser("render", __doc__)
    p.add_argument("--mode", default="preview", help="one of: " + " ".join(MODES))
    p.add_argument("--blend", help="default output/model.blend")
    p.add_argument("--style", help="shading for reference/comparison/overlay/detail/multiview "
                                   "(preview clay wireframe normals ids silhouette ...)")
    p.add_argument("--camera", help="camera object to use instead of CAM_reference")
    p.add_argument("--view", help="inspection view name, or orbit:AZ:EL")
    p.add_argument("--focus", help="comma-separated objects, collections or landmark names to frame")
    p.add_argument("--focus-size", type=float, default=0.15,
                   help="radius around a focused landmark, as a fraction of the subject radius")
    p.add_argument("--views", help="multiview: comma-separated views")
    p.add_argument("--res", type=int, help="long side in pixels (multiview: per tile)")
    p.add_argument("--samples", type=int, help="render samples (preview 16, final 256)")
    p.add_argument("--reference", help="reference image (default reference/original.*)")
    p.add_argument("--panels", help="comparison/overlay panels: reference render overlay checker diff edges")
    p.add_argument("--crop", help="comparison/overlay: normalised x0,y0,x1,y1 applied to both images")
    p.add_argument("--panel-size", type=int,
                   help="comparison/overlay: long side of each panel (default 512, or up to 768 with --crop)")
    p.add_argument("--pose", help="rigged models: render in this pose from rig/poses.json")
    p.add_argument("--poses-file", help="pose file to use instead of rig/poses.json")
    p.add_argument("--cage", action="store_true", help="wireframe: hide subdivision modifiers")
    p.add_argument("--wire-thickness", type=float, default=1.0)
    p.add_argument("--name", help="output file name without extension")
    p.add_argument("--out", help="write to this exact path instead of renders/latest + history")
    p.add_argument("--no-history", action="store_true")
    return p


def main(args):
    from bmk import comparison, img, modes
    from bmk import scene as sc

    mode = args.mode
    if mode not in MODES:
        raise cli.UsageError("unknown --mode %r. Modes: %s" % (mode, " ".join(MODES)))
    if mode in STYLED_MODES:
        style = args.style or ("clay" if mode == "multiview" else "preview")
    else:
        if args.style and args.style != mode:
            raise cli.UsageError("--style only applies to modes: %s" % " ".join(STYLED_MODES))
        style = mode
    if style not in modes.STYLES:
        raise cli.UsageError("unknown --style %r. Styles: %s" % (style, " ".join(modes.STYLES)))
    if mode == "multiview" and style == "depth":
        raise cli.UsageError("depth is measured from one camera; use --mode depth --view <view> instead")
    if mode in REF_MODES and (args.view or args.focus):
        raise cli.UsageError("--mode %s always uses the reference camera; use --crop for a matched "
                             "close-up, or --mode detail for a free close-up" % mode)
    if mode == "detail" and not args.focus:
        raise cli.UsageError("--mode detail needs --focus <object|collection|landmark>")

    proj = paths.Project()
    blend = proj.blend(args.blend)
    scene = sc.open_blend(blend)
    warnings = []
    if scene.render.use_border:
        warnings.append("the scene has a render border enabled; toolkit renders ignore it")
    aspect = sc.render_aspect(scene)
    full_res = (scene.render.resolution_x * scene.render.resolution_percentage // 100,
                scene.render.resolution_y * scene.render.resolution_percentage // 100)

    subject = sc.subject_objects(scene)
    if args.pose:
        from bmk import rig
        rig.apply_named(scene, proj, subject, args.pose, args.poses_file)
    lo, hi = sc.bounds(subject)
    center, radius = sc.sphere(lo, hi)
    refcam = sc.reference_camera(scene, args.camera, required=mode in REF_MODES)
    fcenter, fradius = center, radius
    if args.focus:
        fcenter, fradius = sc.focus_sphere(scene, cli.csv(args.focus), radius, args.focus_size)

    opts = {"samples": args.samples, "cage": args.cage, "wire_thickness": args.wire_thickness}
    result = {"mode": mode, "blend": cli.host(blend)}
    if style != mode:
        result["style"] = style
    suffix = "" if style in (mode, "preview") or (mode == "multiview" and style == "clay") else "_" + style
    if args.pose:
        suffix += "_" + args.pose
        result["pose"] = args.pose

    def finish(array, name, extra_history=True):
        if args.out:
            target = proj.typed(args.out)
            img.save(target, array)
            return {"image": cli.host(target)}
        target = os.path.join(proj.latest, name + ".png")
        img.save(target, array)
        return proj.record(target, name + ".png", blend, history=extra_history and not args.no_history)

    # --- multiview ----------------------------------------------------------
    if mode == "multiview":
        views = cli.csv(args.views) or list(sc.DEFAULT_MULTIVIEW)
        res = args.res or DEFAULT_RES["multiview"]
        info = modes.prepare(scene, style, subject, refcam, opts, warnings)
        tiles = []
        for v in views:
            cam = sc.view_camera(scene, v, fcenter, fradius, like=refcam, box=None if args.focus else (lo, hi))
            rgb, _ = modes.render(scene, cam, res, res, style)
            tiles.append(img.labeled(rgb, v))
        sheet = img.grid(tiles, cols=3 if len(tiles) > 4 else len(tiles))
        result.update(finish(sheet, args.name or ("multiview" + suffix)))
        result.update({"views": views, "tile": res, "engine": info["engine"]})
        if "lighting" in info:
            result["lighting"] = info["lighting"]
        if warnings:
            result["warnings"] = warnings
        return result

    # --- camera -------------------------------------------------------------
    inspection = bool(args.view or args.focus)
    if inspection:
        view = args.view or ("ref" if refcam is not None else "three_quarter")
        cam = sc.view_camera(scene, view, fcenter, fradius, like=refcam)
        result["camera"] = "inspection:" + view
    elif refcam is not None:
        cam = refcam
        result["camera"] = cam.name
    else:
        cam = sc.view_camera(scene, "three_quarter", center, radius)
        inspection = True
        result["camera"] = "inspection:three_quarter"
        warnings.append("the scene has no camera; used a three-quarter inspection view")

    if inspection:
        side = args.res or DEFAULT_RES.get(mode, 1024 if mode == "final" else 512)
        w = h = side
    elif mode == "final" and not args.res:
        w, h = full_res
    else:
        side = args.res or DEFAULT_RES.get(mode, 512)
        w, h = (side, max(1, round(side / aspect))) if aspect >= 1 else (max(1, round(side * aspect)), side)

    info = modes.prepare(scene, style, subject, cam, opts, warnings)
    rgb, alpha = modes.render(scene, cam, w, h, style)
    for k in ("engine", "lighting", "device", "depth_range", "transparent_faces_hidden"):
        if k in info:
            result[k] = info[k]
    result["resolution"] = [w, h]
    if style in modes.DIAGNOSTIC and float(alpha.max()) < 0.01:
        warnings.append("the subject does not appear in frame (empty alpha)")

    # --- output -------------------------------------------------------------
    if mode in ("comparison", "overlay"):
        ref_path = proj.reference_image(args.reference, required=True)
        ref = img.rgb(img.load(ref_path), modes.BACKDROP[style])
        panels = cli.csv(args.panels) or DEFAULT_PANELS[mode]
        crop = cli.floats(args.crop, 4) if args.crop else None
        panel = args.panel_size
        if not panel:
            # a crop is asked for to see more: give the panels the pixels that were rendered for it
            shown = max(w * (crop[2] - crop[0]), h * (crop[3] - crop[1])) if crop else 0
            panel = int(min(768, max(512, shown)))
        sheet, metrics, more = comparison.build(ref, rgb, panels, panel_side=panel, crop=crop)
        warnings.extend(more)
        if not args.out:  # keep the plain render too, for progress strips
            plain = finish(rgb, "reference" + suffix)
            result["render_image"] = plain["image"]
        result.update(finish(sheet, args.name or (mode + suffix)))
        result.update({"reference": cli.host(ref_path), "panels": list(panels), "metrics": metrics})
        if crop:
            result["crop"] = crop
    else:
        name = args.name
        if not name:
            name = mode + suffix
            if args.view:
                name += "_" + args.view.replace(":", "_")
            if args.focus:
                name += "_" + "_".join(cli.csv(args.focus))
        result.update(finish(rgb, name))
        if mode == "reference":
            ref_path = proj.reference_image(args.reference)
            if ref_path:
                rw, rh = img.size(img.load(ref_path))
                if abs(rw / rh - aspect) / aspect > comparison.ASPECT_TOLERANCE:
                    warnings.append("scene aspect %.3f differs from the reference image's %.3f; "
                                    "set the render resolution to the reference's aspect" % (aspect, rw / rh))

    result["subject"] = {"objects": len(subject), "min": list(lo), "max": list(hi)}
    if warnings:
        result["warnings"] = warnings
    return result


cli.run("render", build_parser, main)
