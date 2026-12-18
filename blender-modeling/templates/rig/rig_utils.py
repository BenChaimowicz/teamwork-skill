"""Skeleton and skin weights written from source, for a model built by script.

Copy this file into a project's src/ and call it from a src/rig.py that runs
after the geometry is built. Nothing here depends on the blender-modeling
skill: the project still builds with Blender alone.

The idea: the build script already knows where every joint is and which part
each vertex belongs to, so the weights are stated as rules, not painted and
not left to Blender's automatic weights, which have a hard time with a
model made of separate, overlapping parts.

    arm = build_armature("Armature", mirrored(BONES), subject)
    skin(coat, arm, Chain([("Hips", h0), ("Spine", h1), ("Chest", h2)], end=top, blend=0.05))
    skin(hat, arm, "Head")                                  # one bone, rigid
    skin(lines, arm, per_face(lines, from_surface(head)))   # follow the surface underneath

Sides: "Left" is the character's own left. A character that faces -Y has its
left side at +X.
"""

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc
from mathutils.kdtree import KDTree

MAX_INFLUENCES = 4          # what game engines accept per vertex

_WEIGHTS = {}               # object name -> [{bone: weight}] per vertex, as last skinned


# --- skeleton ----------------------------------------------------------------------

def mirrored(bones, left="Left", right="Right"):
    """Add the right-hand twin of every bone whose name starts with `left`.

    bones: [(name, parent, head, tail, up)], parents before children. `up` is
    the direction the bone's local Z should face (it fixes the roll); None
    leaves the roll to Blender.
    """
    flip = lambda v: None if v is None else (-v[0], v[1], v[2])
    twin = lambda n: right + n[len(left):] if n and n.startswith(left) else n
    out = list(bones)
    for name, parent, head, tail, up in bones:
        if name.startswith(left):
            out.append((twin(name), twin(parent), flip(head), flip(tail), flip(up)))
    return out


def build_armature(name, bones, collection):
    """Create an armature object. bones: [(name, parent, head, tail, up)], parents first."""
    data = bpy.data.armatures.new(name)
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    for bname, parent, head, tail, up in bones:
        eb = data.edit_bones.new(bname)
        eb.head, eb.tail = Vector(head), Vector(tail)
        if eb.length < 1e-5:
            raise ValueError("bone %s has no length" % bname)
        if parent:
            if parent not in data.edit_bones:
                raise ValueError("bone %s: parent %s is not defined before it" % (bname, parent))
            eb.parent = data.edit_bones[parent]
            eb.use_connect = False
        if up is not None:
            eb.align_roll(Vector(up))
    bpy.ops.object.mode_set(mode="OBJECT")
    return obj


# --- weight rules ----------------------------------------------------------------------
# A rule is a bone name, or a function (index, position) -> {bone: weight}.

def _smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3.0 - 2.0 * t)


class Chain:
    """Weights along a chain of bones, blended across each joint.

    joints: [(bone, head position)] from the root of the chain outwards; end is
    the far end of the last bone. A vertex is projected onto the chain; at a
    joint it gets half of each bone, and `blend` away from it (measured along
    the chain) it belongs to one bone alone. blend is one distance for every
    joint, or {bone: distance} for the joint at that bone's head.

    A ring of vertices exactly at a joint therefore bends half way: one ring
    gives a hard hinge, three rings (at the joint and `blend` either side) a
    bevelled one.
    """

    def __init__(self, joints, end, blend=0.03):
        self.bones = [b for b, _ in joints]
        self.pts = [Vector(p) for _, p in joints] + [Vector(end)]
        self.arc = [0.0]
        for a, b in zip(self.pts, self.pts[1:]):
            self.arc.append(self.arc[-1] + (b - a).length)
        self.blend = blend

    def _blend(self, k):
        b = self.blend.get(self.bones[k], self.blend.get("default", 0.03)) if isinstance(self.blend, dict) else self.blend
        return max(b, 1e-6)

    def along(self, p):
        """Distance along the chain of the point nearest to p."""
        p = Vector(p)
        best, best_s = None, 0.0
        for i, (a, b) in enumerate(zip(self.pts, self.pts[1:])):
            ab = b - a
            t = min(1.0, max(0.0, (p - a).dot(ab) / ab.length_squared))
            d = (p - (a + ab * t)).length_squared
            if best is None or d < best - 1e-12:
                best, best_s = d, self.arc[i] + t * ab.length
        return best_s

    def __call__(self, index, p):
        s = self.along(p)
        n = len(self.bones)
        step = [1.0] + [_smooth((s - self.arc[k]) / (2.0 * self._blend(k)) + 0.5) for k in range(1, n)] + [0.0]
        return {self.bones[k]: step[k] * (1.0 - step[k + 1]) for k in range(n) if step[k] * (1.0 - step[k + 1]) > 1e-4}


def from_vertices(source):
    """Rule: take the weights of the nearest vertex of an object skinned earlier.
    For parts that sit exactly on another part's edge (lash strips on a lid edge)."""
    tree = KDTree(len(source.data.vertices))
    for v in source.data.vertices:
        tree.insert(source.matrix_world @ v.co, v.index)
    tree.balance()
    table = _WEIGHTS[source.name]
    return lambda index, p: dict(table[tree.find(p)[1]])


def from_surface(source):
    """Rule: take the weights of the nearest point on the surface of an object
    skinned earlier, interpolated across its face. For details that lie on a
    surface (painted lines, buttons, patches), so they move with what is under them."""
    mesh = source.data
    verts = [source.matrix_world @ v.co for v in mesh.vertices]
    polys = [tuple(p.vertices) for p in mesh.polygons]
    tree = BVHTree.FromPolygons(verts, polys)
    table = _WEIGHTS[source.name]

    def rule(index, p):
        hit, _, face, _ = tree.find_nearest(p)
        ids = polys[face]
        out = {}
        for vi, w in zip(ids, poly_3d_calc([verts[i] for i in ids], hit)):
            for bone, bw in table[vi].items():
                out[bone] = out.get(bone, 0.0) + w * bw
        return out
    return rule


def per_face(obj, rule):
    """Rule: evaluate another rule once per face, at its centre, and give the
    face's vertices that result (a vertex shared by several faces gets their
    average). For thin strokes and decals: evaluated per vertex, the two sides
    of a stroke that straddles a moving edge get different weights and the
    stroke shears."""
    world = obj.matrix_world
    total = [dict() for _ in obj.data.vertices]
    count = [0] * len(obj.data.vertices)
    for poly in obj.data.polygons:
        w = rule(-1, world @ poly.center)
        for vi in poly.vertices:
            count[vi] += 1
            for bone, x in w.items():
                total[vi][bone] = total[vi].get(bone, 0.0) + x
    return lambda index, p: {b: x / count[index] for b, x in total[index].items()}


def vertex_materials(obj):
    """Per vertex, the names of the materials of the faces that use it."""
    names = [s.material.name if s.material else "" for s in obj.material_slots]
    out = [set() for _ in obj.data.vertices]
    for poly in obj.data.polygons:
        for vi in poly.vertices:
            out[vi].add(names[poly.material_index] if names else "")
    return out


def vertex_ints(obj, attribute):
    """An integer vertex attribute as a list (for example "loft" and "ring"
    written by scene_utils.loft_group)."""
    att = obj.data.attributes.get(attribute)
    if att is None:
        raise ValueError("%s has no vertex attribute %r" % (obj.name, attribute))
    return [d.value for d in att.data]


def blend(*parts):
    """Combine {bone: weight} dicts by share: blend((0.6, a), (0.4, b))."""
    out = {}
    for share, w in parts:
        total = sum(w.values()) or 1.0
        for bone, v in w.items():
            out[bone] = out.get(bone, 0.0) + share * v / total
    return out


# --- skinning ----------------------------------------------------------------------

def skin(obj, armature, rule):
    """Bind obj to the armature with the weights the rule gives.

    Weights are normalised to sum to 1, cut to the MAX_INFLUENCES largest, and
    every vertex must end up with at least one bone. The object is parented to
    the armature and gets an Armature modifier.
    """
    bones = set(b.name for b in armature.data.bones)
    if isinstance(rule, str):
        name = rule
        rule = lambda index, p: {name: 1.0}
    table = []
    world = obj.matrix_world
    for v in obj.data.vertices:
        w = {b: x for b, x in rule(v.index, world @ v.co).items() if x > 1e-4}
        unknown = set(w) - bones
        if unknown:
            raise ValueError("%s: weights name bones that do not exist: %s" % (obj.name, ", ".join(sorted(unknown))))
        if not w:
            raise ValueError("%s: vertex %d at %s got no weight" % (obj.name, v.index, tuple(round(c, 3) for c in world @ v.co)))
        top = sorted(w.items(), key=lambda kv: -kv[1])[:MAX_INFLUENCES]
        total = sum(x for _, x in top)
        table.append({b: x / total for b, x in top})
    obj.vertex_groups.clear()
    groups = {}
    for i, w in enumerate(table):
        for bone, x in w.items():
            if bone not in groups:
                groups[bone] = obj.vertex_groups.new(name=bone)
            groups[bone].add([i], x, "REPLACE")
    _WEIGHTS[obj.name] = table
    for m in [m for m in obj.modifiers if m.type == "ARMATURE"]:
        obj.modifiers.remove(m)
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = armature
    obj.parent = armature
    obj.matrix_parent_inverse = armature.matrix_world.inverted()
    return table


def weights_of(obj):
    """The table skin() wrote for obj: [{bone: weight}] per vertex."""
    return _WEIGHTS[obj.name]
