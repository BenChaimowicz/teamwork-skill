"""Rigged models: the armature, test poses, and what a pose does to the mesh.

A pose file (rig/poses.json) lists test poses by name:

    {"views": ["front", "three_quarter", "right", "back"],
     "poses": {
       "arms_out": {"bones": {"*UpperArm": [["y", -60]]}},
       "blink":    {"bones": {"*UpperLid": [["bx", 28]]}, "focus": "Eyes", "views": ["front", "three_quarter"],
                    "hide": ["Glasses"]}
     }}

"focus" frames objects, collections or landmarks, "views" replaces the default
views and "hide" leaves objects out of the picture, all for that pose only.

Each bone takes a list of steps, applied in order:
  ["x"|"y"|"z", degrees]     turn about that axis of the armature, as it lies in the rest pose
  ["bx"|"by"|"bz", degrees]  turn about the bone's own axis (by runs along the bone: a twist)
  ["move", [dx, dy, dz]]     shift, in armature axes
A name starting with * stands for the Left and Right bone: the Left one moves
as written and the Right one mirrored.
"""

import json
import math
import os

from . import cli

try:                                    # the pose file and the profiles also load under plain Python
    import bpy
    from mathutils import Matrix, Quaternion, Vector
except ImportError:
    bpy = None

POSES_FILE = os.path.join("rig", "poses.json")
AXES = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}

# Godot 4 SkeletonProfileHumanoid, read from the engine: name<parent, ! = required for retargeting.
GODOT_HUMANOID = (
    "Root< Hips<Root! Spine<Hips! Chest<Spine UpperChest<Chest Neck<UpperChest Head<Neck! LeftEye<Head RightEye<Head "
    "Jaw<Head LeftShoulder<UpperChest! LeftUpperArm<LeftShoulder! LeftLowerArm<LeftUpperArm! LeftHand<LeftLowerArm! "
    "LeftThumbMetacarpal<LeftHand LeftThumbProximal<LeftThumbMetacarpal LeftThumbDistal<LeftThumbProximal "
    "LeftIndexProximal<LeftHand LeftIndexIntermediate<LeftIndexProximal LeftIndexDistal<LeftIndexIntermediate "
    "LeftMiddleProximal<LeftHand LeftMiddleIntermediate<LeftMiddleProximal LeftMiddleDistal<LeftMiddleIntermediate "
    "LeftRingProximal<LeftHand LeftRingIntermediate<LeftRingProximal LeftRingDistal<LeftRingIntermediate "
    "LeftLittleProximal<LeftHand LeftLittleIntermediate<LeftLittleProximal LeftLittleDistal<LeftLittleIntermediate "
    "RightShoulder<UpperChest! RightUpperArm<RightShoulder! RightLowerArm<RightUpperArm! RightHand<RightLowerArm! "
    "RightThumbMetacarpal<RightHand RightThumbProximal<RightThumbMetacarpal RightThumbDistal<RightThumbProximal "
    "RightIndexProximal<RightHand RightIndexIntermediate<RightIndexProximal RightIndexDistal<RightIndexIntermediate "
    "RightMiddleProximal<RightHand RightMiddleIntermediate<RightMiddleProximal RightMiddleDistal<RightMiddleIntermediate "
    "RightRingProximal<RightHand RightRingIntermediate<RightRingProximal RightRingDistal<RightRingIntermediate "
    "RightLittleProximal<RightHand RightLittleIntermediate<RightLittleProximal RightLittleDistal<RightLittleIntermediate "
    "LeftUpperLeg<Hips! LeftLowerLeg<LeftUpperLeg! LeftFoot<LeftLowerLeg! LeftToes<LeftFoot "
    "RightUpperLeg<Hips! RightLowerLeg<RightUpperLeg! RightFoot<RightLowerLeg! RightToes<RightFoot")
PROFILES = {"godot-humanoid": GODOT_HUMANOID}


def profile(name, root=None):
    """[(bone, parent or None, required)] for a naming convention: a built-in profile,
    or a profile file of the project ({"bones": [[name, parent or null, required], ...]})."""
    if str(name).endswith(".json"):
        path = name if os.path.isabs(str(name)) else os.path.join(root or os.getcwd(), str(name))
        if not os.path.isfile(path):
            raise cli.ToolError("profile file not found: %s" % name)
        try:
            with open(path, encoding="utf-8") as f:
                rows = json.load(f)["bones"]
            out = [(str(r[0]), (str(r[1]) if r[1] else None), bool(r[2]) if len(r) > 2 else False) for r in rows]
        except (ValueError, KeyError, TypeError, IndexError) as e:
            raise cli.ToolError('%s must hold {"bones": [[name, parent or null, required], ...]}: %s' % (name, e))
        names = [r[0] for r in out]
        orphans = sorted(set(r[1] for r in out if r[1] and r[1] not in names))
        if orphans:
            raise cli.ToolError("%s names parents that are not in its bone list: %s" % (name, ", ".join(orphans)))
        return out
    if name not in PROFILES:
        raise cli.UsageError("unknown naming %r. Built in: %s. Any other convention goes in a profile file "
                             "(.json) of the project" % (name, " ".join(PROFILES)))
    out = []
    for item in PROFILES[name].split():
        required = item.endswith("!")
        bone, parent = item.rstrip("!").split("<")
        out.append((bone, parent or None, required))
    return out


def poses_path(proj):
    """The pose file of the model's skeleton: rig/<skeleton>/poses.json when there is one, else rig/poses.json."""
    name = proj.skeleton()[0]
    if name:
        own = proj.path("rig", name, "poses.json")
        if os.path.isfile(own):
            return own
    return proj.path(POSES_FILE)


def skinned(obj):
    """The armature object that deforms obj, or None."""
    for m in obj.modifiers:
        if m.type == "ARMATURE" and m.object is not None:
            return m.object
    return None


def armature(scene, subject, required=True):
    """The armature that deforms the subject."""
    found = []
    for o in subject:
        a = skinned(o)
        if a is not None and a not in found:
            found.append(a)
    if not found:
        found = [o for o in scene.objects if o.type == "ARMATURE"]
    if not found:
        if required:
            raise cli.ToolError("the model has no armature: build a rig first (references/rigging.md)")
        return None
    return found[0]


def load_poses(proj, path=None):
    """(poses: name -> {"bones", "focus", "views"}, default views) from the pose file."""
    path = cli.resolve(path) if path else poses_path(proj)
    if not os.path.isfile(path):
        raise cli.ToolError("no pose file: expected %s (copy templates/rig/poses.example.json)" % cli.host(path))
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except ValueError as e:
        raise cli.ToolError("%s is not valid JSON: %s" % (cli.host(path), e))
    poses = {}
    for name, p in (data.get("poses") or {}).items():
        if "bones" not in p:
            p = {"bones": p}
        poses[name] = {"bones": p["bones"], "focus": p.get("focus"), "views": p.get("views"), "hide": p.get("hide")}
    return poses, data.get("views") or ["front", "three_quarter", "right", "back"]


def _mirror(step):
    kind, value = step
    if kind == "move":
        return [kind, [-value[0], value[1], value[2]]]
    return [kind, value if kind in ("x", "bx") else -value]


def expand(bones, names):
    """Resolve * names into Left and Right bones; complain about bones that do not exist."""
    out = {}
    for name, steps in bones.items():
        if name.startswith("*"):
            out["Left" + name[1:]] = [list(s) for s in steps]
            out["Right" + name[1:]] = [_mirror(s) for s in steps]
        else:
            out[name] = [list(s) for s in steps]
    missing = sorted(n for n in out if n not in names)
    if missing:
        raise cli.ToolError("the pose names bones the armature does not have: %s" % ", ".join(missing))
    return out


def reset(arm):
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion()
        pb.location = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)
    bpy.context.view_layer.update()


def apply(arm, bones):
    """Put the armature in a pose. bones: {bone: [steps]} as in the pose file."""
    reset(arm)
    for name, steps in expand(bones, set(b.name for b in arm.data.bones)).items():
        pb = arm.pose.bones[name]
        rest = pb.bone.matrix_local.to_3x3()
        inv = rest.inverted()
        q = Quaternion()
        loc = Vector((0.0, 0.0, 0.0))
        for kind, value in steps:
            if kind == "move":
                loc += inv @ Vector(value)
            elif kind in AXES:
                turn = Matrix.Rotation(math.radians(value), 3, Vector(AXES[kind]))
                q = (inv @ turn @ rest).to_quaternion() @ q
            elif kind[:1] == "b" and kind[1:] in AXES:
                q = q @ Quaternion(Vector(AXES[kind[1:]]), math.radians(value))
            else:
                raise cli.ToolError("pose step %r on %s: use x y z, bx by bz or move" % (kind, name))
        pb.rotation_quaternion = q
        pb.location = loc
    bpy.context.view_layer.update()


def apply_named(scene, proj, subject, pose, path=None):
    poses, _ = load_poses(proj, path)
    if pose not in poses:
        raise cli.ToolError("no pose %r in the pose file. Poses: %s" % (pose, ", ".join(poses)))
    apply(armature(scene, subject), poses[pose]["bones"])
    return poses[pose]


# --- what a pose does to the mesh -------------------------------------------------------

def snapshot(objects):
    """World-space vertex positions and edges of the evaluated objects."""
    import numpy as np
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for o in objects:
        if o.type != "MESH":
            continue
        oe = o.evaluated_get(dg)
        me = oe.to_mesh()
        co = np.empty(len(me.vertices) * 3, dtype=np.float32)
        me.vertices.foreach_get("co", co)
        ed = np.empty(len(me.edges) * 2, dtype=np.int32)
        me.edges.foreach_get("vertices", ed)
        m = np.array(oe.matrix_world, dtype=np.float32)
        out[o.name] = (co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3], ed.reshape(-1, 2))
        oe.to_mesh_clear()
    return out


def deformation(rest, posed, over=1.5, under=0.5):
    """How far a pose stretches and squashes edges, against the rest snapshot."""
    import numpy as np
    worst = {"stretch": (1.0, None, None), "squash": (1.0, None, None)}
    n_over = n_under = moved = 0
    for name, (p0, edges) in rest.items():
        p1 = posed[name][0]
        if p1.shape != p0.shape or not len(edges):
            continue
        moved += int((np.linalg.norm(p1 - p0, axis=1) > 1e-5).sum())
        l0 = np.linalg.norm(p0[edges[:, 0]] - p0[edges[:, 1]], axis=1)
        l1 = np.linalg.norm(p1[edges[:, 0]] - p1[edges[:, 1]], axis=1)
        ok = l0 > 1e-6
        ratio = np.where(ok, l1 / np.maximum(l0, 1e-6), 1.0)
        n_over += int((ratio > over).sum())
        n_under += int((ratio < under).sum())
        for key, i in (("stretch", int(ratio.argmax())), ("squash", int(ratio.argmin()))):
            r = float(ratio[i])
            if (key == "stretch" and r > worst[key][0]) or (key == "squash" and r < worst[key][0]):
                mid = (p1[edges[i, 0]] + p1[edges[i, 1]]) / 2
                worst[key] = (r, name, [round(float(v), 3) for v in mid])
    out = {"moved_vertices": moved, "edges_stretched_over_%g" % over: n_over, "edges_squashed_under_%g" % under: n_under}
    for key in ("stretch", "squash"):
        r, name, at = worst[key]
        out["max_" + key] = {"ratio": round(r, 2), "object": name, "at": at} if name else {"ratio": 1.0}
    return out
