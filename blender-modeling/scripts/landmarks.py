"""Measure how far the model's landmarks sit from the reference's.

reference/landmarks.json holds image-space landmarks measured on the
reference. Each one is matched to a scene object named LM_<name> (normally an
empty placed by the build script), which is projected through the reference
camera. Errors are reported in reference pixels and as a percentage of the
subject's size ("subject_bbox" in the JSON; the image's long side otherwise).

{
  "resolution": [1024, 1024],
  "subject_bbox": [212, 60, 812, 980],            optional: x0, y0, x1, y1 in pixels
  "landmarks": {
    "chin":     {"pixel": [512, 552], "weight": 3},
    "left_eye": {"normalized": [0.44, 0.365], "weight": 5}
  },
  "proportions": {                                  optional
    "head_to_height": {"num": ["subject_top", "chin"], "den": ["subject_top", "feet"]}
  }
}

Landmarks with weight >= 4 are treated as critical. Limits per --phase:
blockout 5% (critical 3%), refinement 2% (critical 1%). They are starting
points for judgement, not acceptance criteria.
"""

import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bmk import cli, paths  # noqa: E402

LIMITS = {"blockout": (5.0, 3.0, 10.0), "refinement": (2.0, 1.0, 3.0)}  # major, critical, proportion
CRITICAL_WEIGHT = 4
GREEN, RED, YELLOW = (0.2, 1.0, 0.3), (1.0, 0.2, 0.35), (1.0, 0.9, 0.2)


def build_parser():
    p = cli.parser("landmarks", __doc__)
    p.add_argument("--blend", help="default output/model.blend")
    p.add_argument("--landmarks", default="reference/landmarks.json")
    p.add_argument("--camera", help="camera to use instead of CAM_reference")
    p.add_argument("--reference", help="reference image (default reference/original.*)")
    p.add_argument("--phase", default="blockout", choices=sorted(LIMITS))
    p.add_argument("--no-render", action="store_true", help="skip the clay panel in the overlay image")
    p.add_argument("--name", help="output name without extension (default landmarks)")
    p.add_argument("--no-history", action="store_true")
    return p


def _pixel(spec, W, H):
    if "pixel" in spec:
        return float(spec["pixel"][0]), float(spec["pixel"][1])
    if "normalized" in spec:
        return float(spec["normalized"][0]) * W, float(spec["normalized"][1]) * H
    raise cli.ToolError("each landmark needs \"pixel\": [x, y] or \"normalized\": [u, v]")


def _dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def main(args):
    from bmk import img, modes
    from bmk import scene as sc

    proj = paths.Project()
    lm_path = cli.resolve(args.landmarks)
    if not os.path.isfile(lm_path):
        raise cli.ToolError("landmark file not found: %s. Measure the reference and write it first."
                            % args.landmarks)
    with open(lm_path, encoding="utf-8") as f:
        data = json.load(f)
    try:
        W, H = (float(v) for v in data["resolution"])
        specs = data["landmarks"]
    except (KeyError, ValueError, TypeError):
        raise cli.ToolError("landmarks.json needs \"resolution\": [w, h] and a \"landmarks\" object")

    blend = proj.blend(args.blend)
    scene = sc.open_blend(blend)
    cam = sc.reference_camera(scene, args.camera)
    warnings = []
    aspect = sc.render_aspect(scene)
    if abs(W / H - aspect) / aspect > 0.01:
        warnings.append("scene render aspect %.3f differs from landmarks.json resolution aspect %.3f; "
                        "projected positions are not comparable until they match" % (aspect, W / H))
    if scene.render.use_border:
        warnings.append("the scene has a render border enabled; projection uses the full frame")

    bbox = data.get("subject_bbox")
    if bbox:
        norm = max(abs(bbox[2] - bbox[0]), abs(bbox[3] - bbox[1]))
        norm_source = "subject_bbox"
    else:
        norm = max(W, H)
        norm_source = "image long side"
        warnings.append("no \"subject_bbox\" in landmarks.json: errors are normalised by the image size, "
                        "which understates them when the subject does not fill the frame")
    major, critical, prop_limit = LIMITS[args.phase]

    sc.depsgraph()
    objs = sc.landmark_objects(scene)
    rows, missing, ref_px, ren_px = [], [], {}, {}
    wsum = esum = 0.0
    for name, spec in specs.items():
        rx, ry = _pixel(spec, W, H)
        ref_px[name] = (rx, ry)
        o = objs.get(name)
        if o is None:
            missing.append(name)
            continue
        u, v, depth = sc.project(scene, cam, o.matrix_world.translation)
        px, py = u * W, v * H
        ren_px[name] = (px, py)
        weight = float(spec.get("weight", 1))
        err = _dist((px, py), (rx, ry))
        pct = err / norm * 100.0
        limit = critical if weight >= CRITICAL_WEIGHT else major
        row = {"name": name, "reference": [round(rx, 1), round(ry, 1)], "model": [round(px, 1), round(py, 1)],
               "dx": round(px - rx, 1), "dy": round(py - ry, 1), "error_pct": round(pct, 2),
               "weight": weight, "limit_pct": limit, "within": pct <= limit}
        if depth <= 0:
            row["behind_camera"] = True
        elif not (0 <= u <= 1 and 0 <= v <= 1):
            row["out_of_frame"] = True
        rows.append(row)
        wsum += weight
        esum += weight * pct
    rows.sort(key=lambda r: -r["error_pct"] * r["weight"])

    props = []
    for name, spec in (data.get("proportions") or {}).items():
        try:
            (a, b), (c, d) = spec["num"], spec["den"]
        except (KeyError, ValueError, TypeError):
            warnings.append("proportion %r needs \"num\": [a, b] and \"den\": [c, d]" % name)
            continue
        if not all(k in ref_px for k in (a, b, c, d)):
            warnings.append("proportion %r names a landmark that is not defined" % name)
            continue
        ref_ratio = _dist(ref_px[a], ref_px[b]) / max(_dist(ref_px[c], ref_px[d]), 1e-9)
        entry = {"name": name, "reference": round(ref_ratio, 4)}
        if all(k in ren_px for k in (a, b, c, d)):
            ren_ratio = _dist(ren_px[a], ren_px[b]) / max(_dist(ren_px[c], ren_px[d]), 1e-9)
            e = (ren_ratio / ref_ratio - 1.0) * 100.0 if ref_ratio else 0.0
            entry.update({"model": round(ren_ratio, 4), "error_pct": round(e, 2), "limit_pct": prop_limit,
                          "within": abs(e) <= prop_limit})
        else:
            entry["model"] = None
        props.append(entry)

    # --- overlay image ------------------------------------------------------
    side = 768
    panels = []
    ref_path = proj.reference_image(args.reference)

    def mark(canvas_img):
        ch, cw = canvas_img.shape[:2]
        sx, sy = cw / W, ch / H
        for name, (rx, ry) in ref_px.items():
            if name in ren_px:
                px, py = ren_px[name]
                img.draw_line(canvas_img, rx * sx, ry * sy, px * sx, py * sy, YELLOW, 1)
                img.draw_cross(canvas_img, px * sx, py * sy, RED, 6, 2, diagonal=True)
            img.draw_cross(canvas_img, rx * sx, ry * sy, GREEN, 7, 2)
            img.draw_text(canvas_img, int(rx * sx) + 9, int(ry * sy) - 12, name, (1, 1, 1), 1, bg=(0, 0, 0), pad=1)
        return canvas_img

    if ref_path:
        ref = img.fit(img.rgb(img.load(ref_path), (0.5, 0.5, 0.5)), side).copy()
        panels.append(img.labeled(mark(ref), "reference: + measured, x model"))
    if not args.no_render:
        subject = sc.subject_objects(scene)
        w, h = (side, max(1, round(side / aspect))) if aspect >= 1 else (max(1, round(side * aspect)), side)
        modes.prepare(scene, "clay", subject, cam, {}, warnings)
        clay, _ = modes.render(scene, cam, w, h, "clay")
        panels.append(img.labeled(mark(clay.copy()), "model (clay): + measured, x model"))

    result = {
        "blend": cli.host(blend), "camera": cam.name, "phase": args.phase,
        "normalised_by": "%s (%d px)" % (norm_source, round(norm)),
        "weighted_mean_error_pct": round(esum / wsum, 2) if wsum else None,
        "over_limit": [r["name"] for r in rows if not r["within"]],
        "units": "dx, dy = model - reference in reference pixels; +x right, +y down",
        "landmarks": rows,
    }
    if props:
        result["proportions"] = props
    if missing:
        result["missing_3d"] = missing
        warnings.append("no LM_<name> object for: %s" % ", ".join(missing))
    extra = sorted(set(objs) - set(specs))
    if extra:
        result["unmeasured_3d"] = extra
    if panels:
        name = (args.name or "landmarks") + ".png"
        target = os.path.join(proj.latest, name)
        img.save(target, img.grid(panels))
        result.update(proj.record(target, name, blend, history=not args.no_history))
    if warnings:
        result["warnings"] = warnings
    return result


cli.run("landmarks", build_parser, main)
