"""Turn reference-image pixels into 3D positions under the reference camera.

A pixel fixes a ray, not a point, so every answer needs a depth rule:

  px2world.py nose=512,402 chin=512,455 --plane y=-0.31
  px2world.py cuff=371,610 --surface                 where the ray hits the model
  px2world.py cuff=371,610 --surface --objects Sleeves
  px2world.py knuckle=350,640 --depth-of wrist_L     same camera depth as LM_wrist_L (or an object)
  px2world.py thumb=362,655@y=-0.08 palm=350,640@x=-0.37      a rule per point
  px2world.py tip=372,760 --plane-point -0.37,-0.03,0.44 --plane-normal -0.31,0.95,0
                                                     any plane: a point on it and its normal
  px2world.py --landmarks all                        corrections for the measured landmarks
  px2world.py --world tip=0.0,-0.31,1.05             the other way: 3D point -> pixel

Pixels are x,y in the reference image, origin top-left, as read off a
crop.py --grid sheet. Without a rule, points are placed on the model's
surface. A plane is axis=value in world units (x, y or z); a tilted plane, such
as the one a turned hand or foot lies in, takes --plane-point and
--plane-normal, and --local then reports each point in that part's own axes.

--landmarks reads the pixels from reference/landmarks.json and places each one
at the camera depth of its LM_<name> object, so "delta" is the move, in world
units, that would put that landmark on its measured pixel. Pass names
separated by commas, or all.

Every result carries "units_per_100px": the world size of 100 reference pixels
at that point's depth. A feature 30 px wide there is 0.3 times that wide.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bmk import cli, paths  # noqa: E402

AXES = {"x": 0, "y": 1, "z": 2}


def build_parser():
    p = cli.parser("px2world", __doc__)
    p.add_argument("points", nargs="*", help="[name=]px,py[@axis=value]")
    p.add_argument("--plane", help="axis=value: put the points on this world plane, e.g. y=-0.3")
    p.add_argument("--plane-point", help="x,y,z: a point on a tilted plane (with --plane-normal)")
    p.add_argument("--plane-normal", help="x,y,z: the normal of that plane")
    p.add_argument("--local", help="with --plane-point: two or three axes as x,y,z;x,y,z[;x,y,z]. Each point is also "
                                   "reported as offsets from the plane point along those axes")
    p.add_argument("--surface", action="store_true", help="put the points where their rays hit the model (default)")
    p.add_argument("--objects", help="with --surface: only these objects or collections count (default: the Subject)")
    p.add_argument("--depth-of", help="object or landmark name: use the plane facing the camera through it")
    p.add_argument("--landmarks", help="names from landmarks.json, comma-separated, or all")
    p.add_argument("--world", action="append", default=[], help="[name=]x,y,z: project a 3D point to a pixel (repeatable)")
    p.add_argument("--normalized", action="store_true", help="pixel inputs and outputs are 0..1 instead of pixels")
    p.add_argument("--resolution", help="W,H of the reference image (default: landmarks.json, then the image, then the scene)")
    p.add_argument("--landmarks-file", default="reference/landmarks.json")
    p.add_argument("--blend", help="default output/model.blend")
    p.add_argument("--camera", help="camera to use instead of CAM_reference")
    return p


def _plane_rule(text):
    try:
        axis, value = text.split("=")
        return AXES[axis.strip().lower()], float(value)
    except (ValueError, KeyError):
        raise cli.UsageError("a plane is axis=value with axis x, y or z, e.g. y=-0.3 (got %r)" % text)


def _parse_point(text, index):
    """'[name=]px,py[@axis=value]' -> (name, px, py, plane or None)."""
    body, at, rule = text.partition("@")
    name, eq, coords = body.rpartition("=")
    try:
        px, py = cli.floats(coords, 2)
    except (ValueError, cli.UsageError):
        raise cli.UsageError("a point is [name=]px,py[@axis=value], e.g. nose=512,402 (got %r)" % text)
    return (name.strip() or "p%d" % (index + 1)), px, py, (_plane_rule(rule) if at else None)


def _parse_world(text, index):
    name, eq, coords = text.rpartition("=")
    try:
        x, y, z = cli.floats(coords, 3)
    except (ValueError, cli.UsageError):
        raise cli.UsageError("--world takes [name=]x,y,z (got %r)" % text)
    return (name.strip() or "w%d" % (index + 1)), (x, y, z)


def main(args):
    import bpy
    from mathutils import Vector
    from mathutils.geometry import intersect_line_plane
    from bmk import LANDMARK_PREFIX, img
    from bmk import scene as sc

    if not (args.points or args.landmarks or args.world):
        raise cli.UsageError("give points ([name=]px,py), --landmarks or --world")
    if bool(args.plane_point) != bool(args.plane_normal):
        raise cli.UsageError("--plane-point and --plane-normal go together")
    if args.local and not args.plane_point:
        raise cli.UsageError("--local needs --plane-point: offsets are measured from that point")
    if sum(bool(v) for v in (args.plane, args.surface, args.depth_of, args.plane_point)) > 1:
        raise cli.UsageError("--plane, --plane-point, --surface and --depth-of are alternatives: pick one "
                             "(a single point can override it with @axis=value)")
    points = [_parse_point(t, i) for i, t in enumerate(args.points)]
    worlds = [_parse_world(t, i) for i, t in enumerate(args.world)]
    plane = _plane_rule(args.plane) if args.plane else None

    proj = paths.Project()
    blend = proj.blend(args.blend)
    scene = sc.open_blend(blend)
    cam = sc.reference_camera(scene, args.camera)
    dg = sc.depsgraph()
    warnings = []

    lm_data = None
    lm_path = cli.resolve(args.landmarks_file)
    if os.path.isfile(lm_path):
        with open(lm_path, encoding="utf-8") as f:
            lm_data = json.load(f)
    elif args.landmarks:
        raise cli.ToolError("landmark file not found: %s" % args.landmarks_file)

    # --- reference resolution -------------------------------------------------
    if args.resolution:
        W, H = cli.floats(args.resolution, 2)
        res_source = "--resolution"
    elif lm_data and "resolution" in lm_data:
        W, H = (float(v) for v in lm_data["resolution"])
        res_source = cli.host(lm_path)
    elif proj.reference_image():
        W, H = (float(v) for v in img.size(img.load(proj.reference_image())))
        res_source = cli.host(proj.reference_image())
    else:
        pct = scene.render.resolution_percentage / 100.0
        W, H = scene.render.resolution_x * pct, scene.render.resolution_y * pct
        res_source = "scene render resolution"
    aspect = sc.render_aspect(scene)
    if abs(W / H - aspect) / aspect > 0.01:
        warnings.append("reference aspect %.3f differs from the scene's render aspect %.3f: "
                        "pixels do not map onto this camera's frame until they match" % (W / H, aspect))

    # --- rays -------------------------------------------------------------------
    mw = cam.matrix_world
    origin_cam = mw.translation.copy()
    forward = (mw.to_3x3() @ Vector((0, 0, -1))).normalized()
    tr, br, bl, tl = (mw @ v for v in cam.data.view_frame(scene=scene))
    ortho = cam.data.type == "ORTHO"

    def ray(px, py):
        u, v = (px, py) if args.normalized else (px / W, py / H)
        on_frame = bl + (br - bl) * u + (tl - bl) * (1.0 - v)
        if ortho:
            return on_frame, forward.copy()
        return origin_cam.copy(), (on_frame - origin_cam).normalized()

    def to_pixel(point):
        u, v, depth = sc.project(scene, cam, point)
        return ((u, v) if args.normalized else (u * W, v * H)), depth

    def pixel_size(point):
        """World size of one reference pixel on the camera-facing plane through point."""
        (px, py), depth = to_pixel(point)
        step = (1.0 / W) if args.normalized else 1.0
        o, d = ray(px + step, py)
        hit = intersect_line_plane(o, o + d, Vector(point), forward)
        return (hit - Vector(point)).length if hit is not None else None

    def on_plane(o, d, axis, value):
        if abs(d[axis]) < 1e-9:
            return None
        t = (value - o[axis]) / d[axis]
        return o + d * t if t > 0 else None

    def facing_plane(o, d, through):
        hit = intersect_line_plane(o, o + d, through, forward)
        return hit if hit is not None and (hit - o).dot(d) > 0 else None

    accepted = None

    def on_surface(o, d):
        nonlocal accepted
        if accepted is None:
            names = cli.csv(args.objects)
            accepted = {ob.name for ob in sc.subject_objects(scene, names or None)}
            if not accepted:
                raise cli.ToolError("--surface has nothing to hit: no subject geometry in the scene")
        start = o.copy()
        for _ in range(64):
            ok, loc, normal, _face, ob, _m = scene.ray_cast(dg, start, d)
            if not ok:
                return None
            if ob.name in accepted:
                return loc, normal, ob.name
            start = loc + d * 1e-4
        return None

    def anchor(name):
        ob = bpy.data.objects.get(LANDMARK_PREFIX + name) or bpy.data.objects.get(name)
        if ob is None:
            raise cli.ToolError("--depth-of: no object or landmark named %r" % name)
        return ob.matrix_world.translation.copy()

    depth_anchor = anchor(args.depth_of) if args.depth_of else None
    tilted = None
    local_axes = []
    if args.plane_point:
        normal = Vector(cli.floats(args.plane_normal, 3))
        if normal.length < 1e-9:
            raise cli.UsageError("--plane-normal cannot be zero")
        tilted = (Vector(cli.floats(args.plane_point, 3)), normal.normalized())
        for part in (args.local or "").split(";"):
            if part.strip():
                axis = Vector(cli.floats(part, 3))
                if axis.length < 1e-9:
                    raise cli.UsageError("--local axes cannot be zero")
                local_axes.append(axis.normalized())
    out_points = []

    def place(name, px, py, own_plane=None, own_anchor=None):
        o, d = ray(px, py)
        row = {"name": name, "pixel": [round(px, 2), round(py, 2)]}
        hit = None
        if own_plane or (plane and own_anchor is None):
            axis, value = own_plane or plane
            hit = on_plane(o, d, axis, value)
            row["rule"] = "plane %s=%g" % ("xyz"[axis], value)
            if hit is None:
                row["miss"] = "the ray does not reach that plane in front of the camera"
        elif tilted is not None and own_anchor is None:
            through, normal = tilted
            hit = intersect_line_plane(o, o + d, through, normal)
            if hit is not None and (hit - o).dot(d) <= 0:
                hit = None
            row["rule"] = "plane through %s, normal %s" % (cli.rnd(tuple(through), 3), cli.rnd(tuple(normal), 3))
            if hit is None:
                row["miss"] = "the ray does not reach that plane in front of the camera"
            elif local_axes:
                row["local"] = cli.rnd([(hit - through).dot(a) for a in local_axes], 4)
        elif own_anchor is not None or depth_anchor is not None:
            through = own_anchor if own_anchor is not None else depth_anchor
            hit = facing_plane(o, d, through)
            row["rule"] = "camera depth of %s" % (("LM_" + name) if own_anchor is not None else args.depth_of)
        else:
            found = on_surface(o, d)
            row["rule"] = "surface"
            if found is None:
                row["miss"] = "the ray misses the model: use --plane or --depth-of for a point off the current surface"
            else:
                hit, normal, obname = found
                row["object"] = obname
                row["normal"] = cli.rnd(tuple(normal), 3)
        if hit is not None:
            row["world"] = cli.rnd(tuple(hit), 4)
            size = pixel_size(hit)
            if size is not None:
                row["units_per_100px"] = round(size * 100.0, 4)
        else:
            row["world"] = None
        return row, hit

    for name, px, py, own in points:
        out_points.append(place(name, px, py, own_plane=own)[0])

    # --- measured landmarks: where should each LM_ empty move to? ----------------
    corrections = []
    if args.landmarks:
        specs = lm_data.get("landmarks", {})
        wanted = list(specs) if args.landmarks.strip().lower() == "all" else cli.csv(args.landmarks)
        objs = sc.landmark_objects(scene)
        for name in wanted:
            spec = specs.get(name)
            if spec is None:
                raise cli.ToolError("no landmark %r in %s" % (name, args.landmarks_file))
            if "pixel" in spec:
                px, py = float(spec["pixel"][0]), float(spec["pixel"][1])
                if args.normalized:
                    px, py = px / W, py / H
            else:
                px, py = float(spec["normalized"][0]), float(spec["normalized"][1])
                if not args.normalized:
                    px, py = px * W, py * H
            ob = objs.get(name)
            if ob is None:
                row, hit = place(name, px, py)
                row["note"] = "no LM_%s object yet: placed by the general rule" % name
                corrections.append(row)
                continue
            cur = ob.matrix_world.translation.copy()
            explicit = bool(args.plane or args.surface or args.depth_of or args.plane_point)
            row, hit = place(name, px, py, own_anchor=None if explicit else cur)
            row["current"] = cli.rnd(tuple(cur), 4)
            if hit is not None:
                delta = hit - cur
                (cx, cy), _ = to_pixel(cur)
                row["delta"] = cli.rnd(tuple(delta), 4)
                row["pixel_error"] = [round(cx - px, 2), round(cy - py, 2)]
            corrections.append(row)
        corrections.sort(key=lambda r: -(Vector(r["delta"]).length if r.get("delta") else 0.0))

    projected = []
    for name, p in worlds:
        (px, py), depth = to_pixel(p)
        row = {"name": name, "world": list(p), "pixel": [round(px, 2), round(py, 2)], "camera_depth": round(depth, 4)}
        if depth <= 0:
            row["behind_camera"] = True
        size = pixel_size(p)
        if size is not None:
            row["units_per_100px"] = round(size * 100.0, 4)
        projected.append(row)

    result = {"blend": cli.host(blend), "camera": cam.name,
              "reference_resolution": [round(W), round(H)], "resolution_from": res_source,
              "pixel_units": "normalised 0..1" if args.normalized else "reference pixels, origin top-left"}
    if out_points:
        result["points"] = out_points
    if corrections:
        result["landmarks"] = corrections
        result["delta_means"] = "world move (x, y, z) that puts the landmark on its measured pixel; " \
                                "pixel_error = model - reference"
    if projected:
        result["projected"] = projected
    if warnings:
        result["warnings"] = warnings
    return result


cli.run("px2world", build_parser, main)
