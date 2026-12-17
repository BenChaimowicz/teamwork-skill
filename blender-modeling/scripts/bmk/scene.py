"""Scene conventions: what the subject is, where cameras and landmarks live.

Conventions (see references/toolkit.md):
  * The asset lives in a collection named "Subject". Lights, ground and
    backdrops live elsewhere. Without that collection, every visible
    geometry object counts as subject.
  * The camera calibrated against the reference is the object "CAM_reference".
  * 3D landmarks are objects named "LM_<name>" (normally empties).
  * The subject faces -Y and stands on +Z, like Blender's own front view.
"""

import math
import os

import bpy
from mathutils import Vector

from . import LANDMARK_PREFIX, REFERENCE_CAMERA, SUBJECT_COLLECTION, cli

GEOMETRY_TYPES = {"MESH", "CURVE", "SURFACE", "META", "FONT", "CURVES", "POINTCLOUD", "VOLUME", "GREASEPENCIL"}

# name: (azimuth, elevation, orthographic). Azimuth 0 puts the camera at -Y
# (Blender's front view), 90 at +X (Blender's right view), 180 at +Y (back).
VIEWS = {
    "front": (0, 0, True),
    "right": (90, 0, True),
    "back": (180, 0, True),
    "left": (-90, 0, True),
    "top": (0, 90, True),
    "bottom": (0, -90, True),
    "three_quarter": (35, 20, False),
    "three_quarter_left": (-35, 20, False),
    "three_quarter_back": (145, 20, False),
    "three_quarter_back_left": (-145, 20, False),
    "high": (35, 50, False),
    "low": (35, -15, False),
}
DEFAULT_MULTIVIEW = ("front", "right", "back", "left", "three_quarter", "three_quarter_back")
INSPECT_LENS = 50.0
MARGIN = 1.08


def open_blend(path):
    if not os.path.isfile(path):
        raise cli.ToolError("blend file not found: %s" % cli.host(path))
    bpy.ops.wm.open_mainfile(filepath=path)
    return bpy.context.scene


def subject_objects(scene, names=None):
    """Renderable geometry objects that make up the asset."""
    in_scene = set(scene.objects)
    if names:
        out = []
        for n in names:
            o = bpy.data.objects.get(n)
            c = bpy.data.collections.get(n)
            if o is not None and o in in_scene:
                out.append(o)
            elif c is not None:
                out.extend(x for x in c.all_objects if x in in_scene)
            else:
                raise cli.ToolError("no object or collection named %r. Objects: %s"
                                    % (n, ", ".join(sorted(x.name for x in scene.objects))[:600]))
        return [o for o in dict.fromkeys(out) if o.type in GEOMETRY_TYPES]
    coll = bpy.data.collections.get(SUBJECT_COLLECTION)
    pool = coll.all_objects if coll is not None else scene.objects
    return [o for o in pool if o in in_scene and o.type in GEOMETRY_TYPES and not o.hide_render]


def staging_objects(scene, subject):
    keep = set(subject)
    return [o for o in scene.objects if o.type in GEOMETRY_TYPES and o not in keep]


def depsgraph():
    bpy.context.view_layer.update()
    return bpy.context.evaluated_depsgraph_get()


def bounds(objects):
    """World-space (min, max) of the evaluated objects."""
    if not objects:
        raise cli.ToolError("no subject geometry found: put the asset's objects in a collection "
                            "named 'Subject' (or check that they are not hidden from render)")
    dg = depsgraph()
    lo = Vector((math.inf,) * 3)
    hi = Vector((-math.inf,) * 3)
    for o in objects:
        oe = o.evaluated_get(dg)
        for c in oe.bound_box:
            p = oe.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, p))
            hi = Vector(map(max, hi, p))
    return lo, hi


def sphere(lo, hi):
    """Bounding-sphere (centre, radius) of a box."""
    return (lo + hi) / 2, max((hi - lo).length / 2, 1e-6)


def landmark_objects(scene):
    return {o.name[len(LANDMARK_PREFIX):]: o for o in scene.objects if o.name.startswith(LANDMARK_PREFIX)}


def focus_sphere(scene, names, subject_radius, size):
    """Bounding sphere of the named objects, collections or landmarks."""
    pts, geo = [], []
    for n in names:
        o = bpy.data.objects.get(n) or bpy.data.objects.get(LANDMARK_PREFIX + n)
        if o is not None and o.type not in GEOMETRY_TYPES:
            pts.append(o.matrix_world.translation.copy())
        else:
            geo.extend(subject_objects(scene, [n]))
    if geo:
        lo, hi = bounds(geo)
        c, r = sphere(lo, hi)
        for p in pts:
            r = max(r, (p - c).length)
        return c, r
    if not pts:
        raise cli.ToolError("--focus matched nothing: %s" % ", ".join(names))
    c = sum(pts, Vector()) / len(pts)
    r = max([(p - c).length for p in pts] + [0.0]) + subject_radius * size
    return c, r


def reference_camera(scene, name=None, required=True):
    if name:
        o = bpy.data.objects.get(name)
        if o is None or o.type != "CAMERA":
            cams = [c.name for c in scene.objects if c.type == "CAMERA"]
            raise cli.ToolError("no camera named %r. Cameras: %s" % (name, ", ".join(cams) or "none"))
        return o
    o = bpy.data.objects.get(REFERENCE_CAMERA)
    if o is not None and o.type == "CAMERA":
        return o
    if scene.camera is not None:
        return scene.camera
    if required:
        raise cli.ToolError("no reference camera: create a camera object named %r "
                            "(calibrate it once, then leave it alone)" % REFERENCE_CAMERA)
    return None


def _new_camera(scene, name):
    data = bpy.data.cameras.new(name)
    ob = bpy.data.objects.new(name, data)
    scene.collection.objects.link(ob)
    return ob


def _aim(ob, location, target):
    d = (target - location)
    ob.location = location
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def parse_view(view):
    """A view name or 'orbit:AZ:EL' -> (azimuth, elevation, orthographic)."""
    if view in VIEWS:
        return VIEWS[view]
    if view.startswith("orbit:"):
        try:
            _, az, el = view.split(":")
            return (float(az), float(el), False)
        except ValueError:
            pass
    raise cli.ToolError("unknown view %r. Use one of: %s, or orbit:AZIMUTH:ELEVATION"
                        % (view, ", ".join(VIEWS)))


def view_camera(scene, view, center, radius, like=None, box=None):
    """An inspection camera framing a bounding sphere. Assumes a square frame.

    view "ref" looks from the direction of camera `like`, with its projection.
    With box=(lo, hi), an orthographic view is fitted to the box as seen from
    that direction instead of to the sphere, so a wide flat subject (a hat brim,
    a table top) does not shrink the whole figure in the tile.
    """
    ob = _new_camera(scene, "bmk_view_" + view.replace(":", "_"))
    cam = ob.data
    if view == "ref":
        if like is None:
            raise cli.ToolError("view 'ref' needs a reference camera in the scene")
        direction = (like.matrix_world.translation - center)
        if direction.length < 1e-9:
            direction = Vector((0, -1, 0))
        direction.normalize()
        ortho = like.data.type == "ORTHO"
        lens = like.data.lens
        sensor = like.data.sensor_width
    else:
        az, el, ortho = parse_view(view)
        a, e = math.radians(az), math.radians(el)
        direction = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
        lens, sensor = INSPECT_LENS, 36.0
    r = radius * MARGIN
    if ortho and box is not None:
        right = Vector((0, 0, 1)).cross(direction)
        right = right.normalized() if right.length > 1e-6 else Vector((1, 0, 0))
        up = direction.cross(right).normalized()
        lo, hi = box
        corners = [Vector((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
        fit = max(max(abs((c - center).dot(right)), abs((c - center).dot(up))) for c in corners)
        r = max(fit, 1e-6) * MARGIN
    if ortho:
        cam.type = "ORTHO"
        cam.ortho_scale = 2 * r
        dist = radius * 4 + 1.0
    else:
        cam.type = "PERSP"
        cam.lens = lens
        cam.sensor_width = sensor
        half = math.atan(sensor / 2 / lens)
        dist = r / math.sin(half)
    _aim(ob, center + direction * dist, center)
    cam.clip_start = max(dist - radius * 3, dist / 1000.0, 1e-4)
    cam.clip_end = dist + radius * 6 + 1.0
    return ob


def project(scene, camera, point):
    """World point -> (u, v, depth); u, v in 0..1 with the origin top-left."""
    from bpy_extras.object_utils import world_to_camera_view
    co = world_to_camera_view(scene, camera, Vector(point))
    return co.x, 1.0 - co.y, co.z


def render_aspect(scene):
    r = scene.render
    return (r.resolution_x * r.pixel_aspect_x) / float(r.resolution_y * r.pixel_aspect_y)
