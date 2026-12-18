"""Export the subject and verify the file by importing it back.

  export.py --format glb            also: fbx, obj, stl (comma-separate several)

Writes output/<name>.<ext>, then re-imports each file into an empty scene and
compares triangle count and bounding box with the source. A model that renders
correctly can still export wrongly (unapplied modifiers, lost materials, axis
or scale changes), so a mismatch is reported instead of assumed away.

A rigged model exports with its skeleton and skin weights, in the rest pose;
the check then also compares the bones and the number of skinned meshes. For a
game engine use glb. To see the file in Godot itself, run godot_check.py.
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


def _base_colour(mat):
    """The constant base colour an exporter can read from a material, or None
    when the colour comes out of nodes it cannot follow."""
    if mat is None or not mat.node_tree:
        return None
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        return None
    sock = bsdf.inputs["Base Color"]
    for _ in range(4):
        if not sock.is_linked:
            return tuple(sock.default_value)[:3]
        node = sock.links[0].from_node
        if node.type in ("MIX", "MIX_RGB") and getattr(node, "blend_type", "") == "MULTIPLY":
            pair = [i for i in node.inputs if i.type == "RGBA" and i.enabled][:2]
            free = [i for i in pair if not i.is_linked]
            if len(pair) == 2 and len(free) == 1:
                return tuple(free[0].default_value)[:3]
        return None
    return None


def _colours(objects):
    out = {}
    for o in objects:
        for slot in getattr(o, "material_slots", []):
            if slot.material and slot.material.name not in out:
                out[slot.material.name] = _base_colour(slot.material)
    return out


def _skeleton(objects):
    """Bone names and the number of meshes skinned to an armature."""
    bones, skinned = set(), 0
    for o in objects:
        if o.type == "ARMATURE":
            bones.update(b.name for b in o.data.bones)
        elif any(m.type == "ARMATURE" and m.object is not None for m in o.modifiers):
            skinned += 1
    return bones, skinned


def _export(fmt, path, rigged=False):
    import bpy
    if fmt == "glb":
        # export_apply bakes every modifier except the armature, so the skin stays live
        extra = {"export_skins": True, "export_animations": False} if rigged else {}
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True, **extra)
    elif fmt == "fbx":
        extra = {"add_leaf_bones": False, "bake_anim": False} if rigged else {}
        bpy.ops.export_scene.fbx(filepath=path, use_selection=True, use_mesh_modifiers=not rigged, **extra)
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
    src_colours = _colours(subject)
    from bmk import rig
    arm = rig.armature(scene, subject, required=False)
    src_bones, src_skinned = _skeleton(subject + ([arm] if arm else []))
    if arm is not None:
        rig.reset(arm)
        source["skeleton"] = {"bones": len(src_bones), "skinned_meshes": src_skinned}
    chosen = set(subject) | ({arm} if arm else set())
    for o in scene.objects:
        o.select_set(o in chosen)
    bpy.context.view_layer.objects.active = subject[0]
    out = []
    for fmt in formats:
        path = proj.path("output", "%s.%s" % (args.name, fmt))
        entry = {"format": fmt, "file": cli.host(path)}
        try:
            _export(fmt, path, rigged=arm is not None)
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
            # an importer may add meshes that only draw the bones: they are not the model
            shapes = set(pb.custom_shape for o in bpy.context.scene.objects if o.type == "ARMATURE"
                         for pb in o.pose.bones if pb.custom_shape)
            back = _stats([o for o in bpy.context.scene.objects if o.type == "MESH" and o not in shapes])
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
        if fmt == "glb":
            # a base colour wired through nodes the exporter cannot follow comes back white
            came = _colours(bpy.context.scene.objects)
            white = lambda c: c is not None and min(c) > 0.98
            lost = sorted(n for n, c in came.items() if white(c) and n in src_colours and not white(src_colours[n]))
            if lost:
                notes.append("%d material(s) came back white, their colour was lost: %s. Wire the base colour as a "
                             "constant, or as Color Attribute x colour in a Mix node set to Multiply"
                             % (len(lost), ", ".join(lost[:8])))
        if arm is not None and fmt in ("glb", "fbx"):
            bones, skinned = _skeleton(list(bpy.context.scene.objects))
            back["skeleton"] = {"bones": len(bones), "skinned_meshes": skinned}
            lost = sorted(src_bones - bones)
            if lost:
                notes.append("%d bone(s) did not come back: %s" % (len(lost), ", ".join(lost[:8])))
            if skinned != src_skinned:
                notes.append("%d skinned mesh(es) came back, the source has %d" % (skinned, src_skinned))
        elif arm is not None:
            notes.append("%s cannot carry a skeleton: the rig is lost in this file" % fmt)
        entry.update({"ok": not notes, "reimported": back})
        if notes:
            entry["mismatch"] = notes
    return {"blend": cli.host(blend), "source": source, "exports": out,
            "note": "sizes are compared sorted, so an axis swap (Y-up formats) is not counted as a mismatch"}


cli.run("export", build_parser, main)
