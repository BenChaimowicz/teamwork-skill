"""Small, dependable building blocks for scripted modeling.

Nothing here depends on the blender-modeling skill: this project builds with
Blender alone.
"""

import math
import os

import bpy


# --- scene ---------------------------------------------------------------------

def reset_scene():
    """Start from an empty, deterministic scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def ensure_collection(name, parent=None):
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(coll)
    return coll


def save_blend(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0  # no .blend1 backups
    bpy.ops.wm.save_as_mainfile(filepath=path, check_existing=False)
    print("saved", os.path.basename(path))


# --- objects -------------------------------------------------------------------

def new_mesh_object(name, verts, faces, collection, smooth=False, edges=()):
    """Create a mesh object from explicit vertices and faces."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [tuple(e) for e in edges], [tuple(f) for f in faces])
    mesh.validate()
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    set_smooth(obj, smooth)
    return obj


def set_smooth(obj, smooth=True, sharp_angle=None):
    """Shade smooth or flat. With sharp_angle (degrees), edges steeper than it stay hard."""
    mesh = obj.data
    if len(mesh.polygons):
        mesh.polygons.foreach_set("use_smooth", [bool(smooth)] * len(mesh.polygons))
    if smooth and sharp_angle is not None and hasattr(mesh, "set_sharp_from_angle"):
        mesh.set_sharp_from_angle(angle=math.radians(sharp_angle))
    mesh.update()


def add_landmark(name, location, collection, parent=None):
    """An empty named LM_<name>, read by landmarks.py through the reference camera.

    `location` is in world space as the scene stands now. With `parent`, the
    landmark then follows that object if it is moved afterwards.
    """
    obj = bpy.data.objects.new("LM_" + name, None)
    obj.empty_display_type = "PLAIN_AXES"
    obj.empty_display_size = 0.03
    obj.location = location
    collection.objects.link(obj)
    if parent is not None:
        bpy.context.view_layer.update()   # parent.matrix_world is stale after a move
        obj.parent = parent
        obj.matrix_parent_inverse = parent.matrix_world.inverted()
    return obj


def add_mirror(obj, axis="X", merge=1e-4):
    """Model one half; the mirror supplies the other. Build the half on +X."""
    mod = obj.modifiers.new("Mirror", "MIRROR")
    mod.use_axis = [a == axis for a in "XYZ"]
    mod.use_clip = True
    mod.merge_threshold = merge
    return mod


def add_subsurf(obj, levels=2):
    mod = obj.modifiers.new("Subdivision", "SUBSURF")
    mod.levels = levels
    mod.render_levels = levels
    return mod


def add_bevel(obj, width, segments=2, angle=30.0):
    """Bevel edges sharper than `angle` degrees; width is in world units."""
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(angle)
    return mod


# --- construction ----------------------------------------------------------------

def ring(cx, cy, z, rx, ry, n=16, power=2.0, start=0.0):
    """A horizontal cross-section: n points on a superellipse at height z.

    power 2 is an ellipse; higher values square the corners (4 is a rounded
    box); values below 2 pinch toward a diamond.
    """
    pts = []
    for i in range(n):
        a = start + 2 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        x = math.copysign(abs(c) ** (2.0 / power), c) * rx
        y = math.copysign(abs(s) ** (2.0 / power), s) * ry
        pts.append((cx + x, cy + y, z))
    return pts


def loft(name, rings, collection, cap_start=True, cap_end=True, smooth=True):
    """Skin a surface through cross-sections that all have the same point count.

    The workhorse for organic forms: describe a limb, torso or head as a stack
    of rings and adjust individual rings to move the silhouette.
    """
    n = len(rings[0])
    if any(len(r) != n for r in rings):
        raise ValueError("every ring needs the same number of points")
    verts = [p for r in rings for p in r]
    faces = []
    for i in range(len(rings) - 1):
        a, b = i * n, (i + 1) * n
        for j in range(n):
            k = (j + 1) % n
            faces.append((a + j, a + k, b + k, b + j))
    if cap_start:
        faces.append(tuple(reversed(range(n))))
    if cap_end:
        last = (len(rings) - 1) * n
        faces.append(tuple(range(last, last + n)))
    return new_mesh_object(name, verts, faces, collection, smooth=smooth)


def lathe(name, profile, collection, segments=24, smooth=True):
    """Revolve a profile of (radius, z) points around the Z axis.

    A radius of 0 at either end closes that end to a single pole vertex.
    """
    verts, faces, rows = [], [], []
    for r, z in profile:
        if r <= 1e-9:
            rows.append([len(verts)])
            verts.append((0.0, 0.0, z))
        else:
            rows.append(list(range(len(verts), len(verts) + segments)))
            for i in range(segments):
                a = 2 * math.pi * i / segments
                verts.append((r * math.cos(a), r * math.sin(a), z))
    for lo, hi in zip(rows, rows[1:]):
        for j in range(segments):
            k = (j + 1) % segments
            if len(lo) == 1 and len(hi) == 1:
                continue
            if len(lo) == 1:
                faces.append((lo[0], hi[k], hi[j]))
            elif len(hi) == 1:
                faces.append((lo[j], lo[k], hi[0]))
            else:
                faces.append((lo[j], lo[k], hi[k], hi[j]))
    return new_mesh_object(name, verts, faces, collection, smooth=smooth)


# --- faceted tubes: fingers, thumbs, horns, tails, straps ---------------------------

# Unit outlines as (across, through), each in -1..1.
HEX = [(-1.0, 0.0), (-0.5, 1.0), (0.5, 1.0), (1.0, 0.0), (0.5, -1.0), (-0.5, -1.0)]
# Upright sides: tubes laid side by side merge through half their depth and
# show only a shallow groove between them (fingers, toes, planks).
OCT = [(-1.0, -0.5), (-1.0, 0.5), (-0.55, 1.0), (0.55, 1.0), (1.0, 0.5), (1.0, -0.5), (0.55, -1.0), (-0.55, -1.0)]


def tube_rings(path, sizes, wdir, section=HEX, tip=None, up=None):
    """Rings for a faceted tube that bends in the plane perpendicular to wdir.

    path: 3D points. sizes: (width, thickness) per point, full extents; width
    runs along wdir. Rings are mitred at the bends, so the tube keeps its
    thickness through them. tip=(scale, length) adds a smaller closing ring
    past the last point, which reads as a chamfered end instead of a sawn-off
    one. Pass the result to loft() or loft_group().

    up: a direction the outline's "through" axis should point along at the
    first ring. Give it whenever the outline is not symmetric or the part is
    mirrored: without it that axis follows wdir x path, which swaps sides on a
    mirrored copy.
    """
    from mathutils import Vector
    pts = [Vector(p) for p in path]
    sizes = [tuple(s) for s in sizes]
    if tip:
        scale, length = tip
        pts.append(pts[-1] + (pts[-1] - pts[-2]).normalized() * length)
        sizes.append((sizes[-1][0] * scale, sizes[-1][1] * scale))
    wd = Vector(wdir).normalized()
    n = len(pts)
    rings, tangent, sign = [], None, 1.0
    for i, p in enumerate(pts):
        a = (p - pts[i - 1]).normalized() if i > 0 else None
        b = (pts[i + 1] - p).normalized() if i < n - 1 else None
        stretch = 1.0
        if tip and i == n - 1:
            pass                                   # the closing ring stays parallel to the one before
        elif a is None or b is None:
            tangent = a if a is not None else b
        else:
            tangent = (a + b).normalized()
            stretch = 1.0 / max(0.55, tangent.dot(a))
        td = wd.cross(tangent).normalized()
        if i == 0 and up is not None and td.dot(Vector(up)) < 0:
            sign = -1.0
        td = td * sign
        w, th = sizes[i]
        rings.append([tuple(p + wd * (u * w / 2) + td * (v * th / 2 * stretch)) for (u, v) in section])
    return rings


def loft_group(name, ring_sets, collection, smooth=False):
    """Several closed lofts as one mesh object, each shell turned to face outward.

    Use it for a part made of pieces that overlap on purpose: a palm, four
    fingers and a thumb are one object, not seven.

    Each vertex records where it came from in two integer attributes: "loft"
    (index into ring_sets) and "ring" (index of its ring in that loft). A rig
    uses them to weight each piece to its own bones.
    """
    verts, faces, loft_of, ring_of = [], [], [], []
    for li, rings in enumerate(ring_sets):
        n = len(rings[0])
        if any(len(r) != n for r in rings):
            raise ValueError("every ring of a loft needs the same number of points")
        base = len(verts)
        verts.extend(tuple(p) for r in rings for p in r)
        loft_of.extend([li] * (n * len(rings)))
        ring_of.extend(ri for ri in range(len(rings)) for _ in range(n))
        shell = []
        for i in range(len(rings) - 1):
            a, b = base + i * n, base + (i + 1) * n
            for j in range(n):
                k = (j + 1) % n
                shell.append((a + j, a + k, b + k, b + j))
        shell.append(tuple(reversed(range(base, base + n))))
        last = base + (len(rings) - 1) * n
        shell.append(tuple(range(last, last + n)))
        volume = 0.0
        for f in shell:                            # signed volume: negative means inside out
            x0, y0, z0 = verts[f[0]]
            for q in range(1, len(f) - 1):
                x1, y1, z1 = verts[f[q]]
                x2, y2, z2 = verts[f[q + 1]]
                volume += x0 * (y1 * z2 - z1 * y2) - y0 * (x1 * z2 - z1 * x2) + z0 * (x1 * y2 - y1 * x2)
        if volume < 0:
            shell = [tuple(reversed(f)) for f in shell]
        faces.extend(shell)
    obj = new_mesh_object(name, verts, faces, collection, smooth=smooth)
    if len(obj.data.vertices) == len(verts):
        for attribute, values in (("loft", loft_of), ("ring", ring_of)):
            obj.data.attributes.new(attribute, "INT", "POINT").data.foreach_set("value", values)
    return obj
