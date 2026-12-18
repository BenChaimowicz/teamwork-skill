"""Render a rigged model in its test poses and measure what each pose does.

  pose_sheet.py                         every pose in rig/poses.json
  pose_sheet.py --poses blink,smile     only these
  pose_sheet.py --views front,right     override the views

Writes renders/latest/pose_<name>.png (one row of views per pose) and
poses_overview.png (the first view of every pose). Open them: a rig is judged
by how the model looks when it moves. Never modifies the .blend.

Per pose the result also gives numbers that point at weight mistakes: how many
vertices moved, and the most stretched and most squashed edge against the
rest pose, with the object and place. A vertex left behind by its bone shows
as a large stretch.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bmk import cli, paths  # noqa: E402


def build_parser():
    p = cli.parser("pose_sheet", __doc__)
    p.add_argument("--blend", help="default output/model.blend")
    p.add_argument("--poses-file", help="default rig/poses.json")
    p.add_argument("--poses", help="comma-separated pose names (default: all)")
    p.add_argument("--views", help="comma-separated views, overriding the pose file")
    p.add_argument("--focus", help="objects, collections or landmarks to frame, overriding the pose file")
    p.add_argument("--hide", help="objects to leave out of the picture (glasses in front of the eyes), "
                                  "added to the pose's own \"hide\" list")
    p.add_argument("--style", default="clay", help="clay (default), preview, wireframe, normals, ids")
    p.add_argument("--res", type=int, default=384, help="pixels per tile")
    p.add_argument("--no-history", action="store_true")
    return p


def main(args):
    import bpy
    from bmk import img, modes, rig
    from bmk import scene as sc

    if args.style not in modes.STYLES or args.style == "depth":
        raise cli.UsageError("unknown --style %r" % args.style)
    proj = paths.Project()
    blend = proj.blend(args.blend)
    scene = sc.open_blend(blend)
    subject = sc.subject_objects(scene)
    arm = rig.armature(scene, subject)
    poses, default_views = rig.load_poses(proj, args.poses_file)
    wanted = cli.csv(args.poses) or list(poses)
    for name in wanted:
        if name not in poses:
            raise cli.ToolError("no pose %r in the pose file. Poses: %s" % (name, ", ".join(poses)))

    rig.reset(arm)
    rest = rig.snapshot(subject)
    refcam = sc.reference_camera(scene, None, required=False)
    warnings = []
    info = modes.prepare(scene, args.style, subject, refcam, {"samples": None, "cage": False, "wire_thickness": 1.0}, warnings)
    suffix = "" if args.style == "clay" else "_" + args.style
    out, overview = [], []
    for name in wanted:
        pose = poses[name]
        rig.apply(arm, pose["bones"])
        entry = {"pose": name}
        entry.update(rig.deformation(rest, rig.snapshot(subject)))
        if pose["bones"] and not entry["moved_vertices"]:
            warnings.append("pose %s moves no vertex: its bones have no weights" % name)
        lo, hi = sc.bounds(subject)
        center, radius = sc.sphere(lo, hi)
        focus = cli.csv(args.focus) or cli.csv(pose["focus"])
        box = (lo, hi)
        if focus:
            center, radius = sc.focus_sphere(scene, focus, radius, 0.15)
            box = None
        views = cli.csv(args.views) or pose["views"] or default_views
        present = set(o.name for o in scene.objects) | set(c.name for c in bpy.data.collections)
        hide = cli.csv(args.hide) + [n for n in (pose["hide"] or []) if n in present]   # a variant may lack a part
        hidden = [o for o in sc.subject_objects(scene, hide) if not o.hide_render] if hide else []
        for o in hidden:
            o.hide_render = True
        tiles = []
        for v in views:
            cam = sc.view_camera(scene, v, center, radius, like=refcam, box=box)
            rgb, _ = modes.render(scene, cam, args.res, args.res, args.style)
            tiles.append(img.labeled(rgb, "%s  %s" % (name, v)))
        for o in hidden:
            o.hide_render = False
        overview.append(tiles[0])
        target = os.path.join(proj.latest, "pose_%s%s.png" % (name, suffix))
        img.save(target, img.grid(tiles))
        entry.update(proj.record(target, os.path.basename(target), blend, history=not args.no_history))
        out.append(entry)
    rig.reset(arm)
    result = {"blend": cli.host(blend), "armature": arm.name, "style": args.style, "engine": info["engine"], "poses": out}
    if len(overview) > 1:
        target = os.path.join(proj.latest, "poses_overview%s.png" % suffix)
        img.save(target, img.grid(overview, cols=min(4, len(overview))))
        result["overview"] = proj.record(target, os.path.basename(target), blend, history=not args.no_history)["image"]
    if warnings:
        result["warnings"] = warnings
    return result


cli.run("pose_sheet", build_parser, main)
