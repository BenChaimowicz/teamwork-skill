"""Export the subject and verify the file by importing it back.

  export.py --format glb            also: fbx, obj, stl (comma-separate several)

Writes output/<name>.<ext>, then re-imports each file into an empty scene and
compares triangle count and bounding box with the source. A model that renders
correctly can still export wrongly (unapplied modifiers, lost materials, axis
or scale changes), so a mismatch is reported instead of assumed away.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bmk import cli, paths  # noqa: E402

FORMATS = ("glb", "fbx", "obj", "stl")


def build_parser():
    p = cli.parser("export", __doc__)
    p.add_argument("--blend", help="default output/model.blend")
    p.add_argument("--format", default="glb", help="comma-separated: " + " ".join(FORMATS))
    p.add_argument("--name", default="model", help="file name without extension")
    return p


def _stats(objects):
    import bpy
    from mathutils import Vector
    dg = bpy.context.evaluated_depsgraph_get()
    tris, lo, hi, mats = 0, [1e30] * 3, [-1e30] * 3, set()
    for o in objects:
        oe = o.evaluated_get(dg)
        try:
            me = oe.to_mesh()
        except RuntimeError:
            continue
        if me is None:
            continue
        tris += sum(len(p.vertices) - 2 for p in me.polygons)
        for v in me.vertices:
            p = oe.matrix_world @ v.co
            for i in range(3):
                lo[i], hi[i] = min(lo[i], p[i]), max(hi[i], p[i])
        oe.to_mesh_clear()
        mats.update(s.material.name for s in o.material_slots if s.material)
    return {"triangles": tris, "size": [hi[i] - lo[i] for i in range(3)], "materials": len(mats)}


def _export(fmt, path):
    import bpy
    if fmt == "glb":
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True)
    elif fmt == "fbx":
        bpy.ops.export_scene.fbx(filepath=path, use_selection=True, use_mesh_modifiers=True)
    elif fmt == "obj":
        bpy.ops.wm.obj_export(filepath=path, export_selected_objects=True, apply_modifiers=True)
    elif fmt == "stl":
        bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True, apply_modifiers=True)


def _import(fmt, path):
    import bpy
    if fmt == "glb":
        bpy.ops.import_scene.gltf(filepath=path)
    elif fmt == "fbx":
        if hasattr(bpy.ops.wm, "fbx_import"):
            bpy.ops.wm.fbx_import(filepath=path)
        else:
            bpy.ops.import_scene.fbx(filepath=path)
    elif fmt == "obj":
        bpy.ops.wm.obj_import(filepath=path)
    elif fmt == "stl":
        bpy.ops.wm.stl_import(filepath=path)


def main(args):
    import bpy
    from bmk import scene as sc

    formats = cli.csv(args.format)
    for f in formats:
        if f not in FORMATS:
            raise cli.UsageError("unknown format %r. Formats: %s" % (f, " ".join(FORMATS)))
    proj = paths.Project()
    blend = proj.blend(args.blend)
    files = {}
    scene = sc.open_blend(blend)
    subject = sc.subject_objects(scene)
    sc.bounds(subject)
    source = _stats(subject)
    for o in scene.objects:
        o.select_set(o in set(subject))
    bpy.context.view_layer.objects.active = subject[0]
    out = []
    for fmt in formats:
        path = proj.path("output", "%s.%s" % (args.name, fmt))
        entry = {"format": fmt, "file": cli.host(path)}
        try:
            _export(fmt, path)
            entry["bytes"] = os.path.getsize(path)
            files[fmt] = path
        except Exception as e:  # noqa: BLE001
            entry.update({"ok": False, "error": "export failed: %s" % str(e)[:200]})
        out.append(entry)

    for entry in out:
        fmt = entry["format"]
        if fmt not in files:
            continue
        try:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            _import(fmt, files[fmt])
            back = _stats([o for o in bpy.context.scene.objects if o.type == "MESH"])
        except Exception as e:  # noqa: BLE001
            entry.update({"ok": False, "error": "re-import failed: %s" % str(e)[:200]})
            continue
        notes = []
        if back["triangles"] != source["triangles"]:
            notes.append("triangle count %d differs from the source's %d" % (back["triangles"], source["triangles"]))
        a, b = sorted(source["size"]), sorted(back["size"])
        if any(abs(x - y) > 0.01 * max(a[-1], 1e-9) for x, y in zip(a, b)):
            notes.append("bounding box %s differs from the source's %s (scale or unit change)"
                         % ([round(v, 4) for v in back["size"]], [round(v, 4) for v in source["size"]]))
        if fmt in ("glb", "fbx") and back["materials"] != source["materials"]:
            notes.append("%d material(s) came back, the source has %d" % (back["materials"], source["materials"]))
        entry.update({"ok": not notes, "reimported": back})
        if notes:
            entry["mismatch"] = notes
    return {"blend": cli.host(blend), "source": source, "exports": out,
            "note": "sizes are compared sorted, so an axis swap (Y-up formats) is not counted as a mismatch"}


cli.run("export", build_parser, main)
