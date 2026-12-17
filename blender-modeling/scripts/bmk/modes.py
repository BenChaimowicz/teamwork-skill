"""Render styles. Every change here is made in memory; the .blend is never saved.

Diagnostic styles show the subject alone, on a transparent film that is then
composited over a flat colour, with the Standard (or Raw) view transform so
they look the same in every project. Beauty styles (preview, final) keep the
project's own materials, lights, world, backdrop and colour management.
"""

import os

import bpy
from mathutils import Vector

from . import img

DIAGNOSTIC = ("clay", "silhouette", "wireframe", "normals", "depth", "ids")
BEAUTY = ("preview", "final")
STYLES = BEAUTY + DIAGNOSTIC

BACKDROP = {
    "clay": (0.20, 0.21, 0.23),
    "wireframe": (0.92, 0.92, 0.92),
    "ids": (0.12, 0.12, 0.13),
    "silhouette": (0.0, 0.0, 0.0),
    "normals": (0.0, 0.0, 0.0),
    "depth": (0.0, 0.0, 0.0),
    "preview": (0.20, 0.21, 0.23),
    "final": (0.20, 0.21, 0.23),
}


def safe_set(obj, attr, value, warnings=None):
    """Set a property that may not exist in every Blender version."""
    try:
        setattr(obj, attr, value)
        return True
    except (AttributeError, TypeError, ValueError) as e:
        if warnings is not None:
            warnings.append("could not set %s.%s=%r (%s)" % (type(obj).__name__, attr, value, str(e)[:80]))
        return False


def _view_transform(scene, name, warnings):
    vs = scene.view_settings
    if not safe_set(vs, "view_transform", name):
        safe_set(vs, "view_transform", "Standard", warnings)
    safe_set(vs, "look", "None")
    safe_set(vs, "exposure", 0.0)
    safe_set(vs, "gamma", 1.0)
    safe_set(vs, "use_curve_mapping", False)


def _workbench(scene, warnings, light, color_type, color=(0.8, 0.8, 0.8), cavity=True):
    scene.render.engine = "BLENDER_WORKBENCH"
    sh = scene.display.shading
    safe_set(sh, "light", light, warnings)
    safe_set(sh, "color_type", color_type, warnings)
    safe_set(sh, "single_color", color, warnings)
    safe_set(sh, "show_cavity", cavity)
    safe_set(sh, "cavity_type", "BOTH")
    safe_set(sh, "show_shadows", False)
    safe_set(sh, "show_xray", False)
    safe_set(sh, "show_object_outline", False)
    safe_set(sh, "show_backface_culling", False)
    safe_set(sh, "show_specular_highlight", light == "STUDIO")
    safe_set(scene.display, "render_aa", "8")
    _view_transform(scene, "Standard", warnings)


def _eevee(scene, warnings, samples):
    try:
        scene.render.engine = "BLENDER_EEVEE"
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE_NEXT"  # Blender 4.2 - 4.5
    safe_set(scene.eevee, "taa_render_samples", samples, warnings)


def _emission_material(name, build):
    mat = bpy.data.materials.new(name)
    safe_set(mat, "use_nodes", True)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs[0], out.inputs[0])
    build(nt, em.inputs["Color"])
    return mat


def _override_all(scene, mat):
    for vl in scene.view_layers:
        vl.material_override = mat


def _normals_material():
    def build(nt, color):
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        tr = nt.nodes.new("ShaderNodeVectorTransform")
        tr.vector_type = "NORMAL"
        tr.convert_from = "WORLD"
        tr.convert_to = "CAMERA"
        ma = nt.nodes.new("ShaderNodeVectorMath")
        ma.operation = "MULTIPLY_ADD"
        ma.inputs[1].default_value = (0.5, 0.5, -0.5)
        ma.inputs[2].default_value = (0.5, 0.5, 0.5)
        nt.links.new(geo.outputs["Normal"], tr.inputs[0])
        nt.links.new(tr.outputs[0], ma.inputs[0])
        nt.links.new(ma.outputs[0], color)
    return _emission_material("bmk_normals", build)


def _depth_material(near, far):
    def build(nt, color):
        cd = nt.nodes.new("ShaderNodeCameraData")
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.clamp = True
        mr.inputs["From Min"].default_value = near
        mr.inputs["From Max"].default_value = max(far, near + 1e-6)
        mr.inputs["To Min"].default_value = 1.0
        mr.inputs["To Max"].default_value = 0.05
        nt.links.new(cd.outputs["View Z Depth"], mr.inputs["Value"])
        nt.links.new(mr.outputs[0], color)
    return _emission_material("bmk_depth", build)


def _depth_range(camera, subject):
    from . import scene as sc
    dg = sc.depsgraph()
    inv = camera.matrix_world.inverted()
    zs = []
    for o in subject:
        oe = o.evaluated_get(dg)
        for c in oe.bound_box:
            zs.append(-(inv @ (oe.matrix_world @ Vector(c))).z)
    return max(min(zs), 0.0), max(zs)


def _wireframe(scene, subject, radius, thickness, cage, warnings):
    base = bpy.data.materials.new("bmk_wire_base")
    base.diffuse_color = (0.78, 0.78, 0.78, 1.0)
    line = bpy.data.materials.new("bmk_wire_line")
    line.diffuse_color = (0.02, 0.02, 0.03, 1.0)
    done = set()
    skipped = 0
    for o in subject:
        if o.type != "MESH":
            skipped += 1
            continue
        me = o.data
        if me.name not in done:
            done.add(me.name)
            me.materials.clear()
            me.materials.append(base)
            me.materials.append(line)
            if len(me.polygons):
                me.polygons.foreach_set("material_index", [0] * len(me.polygons))
            me.update()
        if cage:
            for m in o.modifiers:
                if m.type in {"SUBSURF", "MULTIRES"}:
                    m.show_render = False
        scale = max(sum(abs(s) for s in o.matrix_world.to_scale()) / 3.0, 1e-9)
        mod = o.modifiers.new("bmk_wire", "WIREFRAME")
        mod.thickness = radius * 0.005 * thickness / scale
        mod.use_replace = False
        mod.use_even_offset = False
        mod.use_relative_offset = False
        mod.use_boundary = True
        mod.material_offset = 1
    if skipped:
        warnings.append("%d non-mesh object(s) drawn without wires" % skipped)
    _workbench(scene, warnings, "STUDIO", "MATERIAL", cavity=False)


def _default_lights(scene, center, radius):
    """A neutral key and fill, used when the project has no lights yet."""
    made = []
    for name, energy, direction in (("bmk_key", 3.0, (-0.6, -0.8, 1.0)), ("bmk_fill", 1.0, (0.9, -0.5, 0.3))):
        data = bpy.data.lights.new(name, "SUN")
        data.energy = energy
        safe_set(data, "angle", 0.25)
        ob = bpy.data.objects.new(name, data)
        scene.collection.objects.link(ob)
        d = Vector(direction).normalized()
        ob.location = center + d * radius * 4
        ob.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        made.append(ob)
    if scene.world is None:
        scene.world = bpy.data.worlds.new("bmk_world")
        scene.world.color = (0.25, 0.25, 0.27)
    return made


def _cycles(scene, samples, warnings):
    scene.render.engine = "CYCLES"
    cy = scene.cycles
    safe_set(cy, "samples", samples, warnings)
    safe_set(cy, "use_denoising", True)
    safe_set(cy, "seed", 0)
    safe_set(cy, "use_animated_seed", False)
    device = "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA", "METAL", "HIP", "ONEAPI"):
            try:
                prefs.compute_device_type = kind
            except TypeError:
                continue
            if hasattr(prefs, "refresh_devices"):
                prefs.refresh_devices()
            else:
                prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type == kind]
            if gpus:
                for d in prefs.devices:
                    d.use = d.type == kind
                cy.device = "GPU"
                device = "%s (%s)" % (kind, gpus[0].name)
                break
    except Exception as e:  # noqa: BLE001 - fall back to CPU on any driver trouble
        warnings.append("GPU setup failed, rendering on CPU (%s)" % str(e)[:80])
    return device


def _is_transparent(mat):
    if mat is None or not getattr(mat, "node_tree", None):
        return False
    for node in mat.node_tree.nodes:
        if node.type == "BSDF_PRINCIPLED":
            alpha = node.inputs.get("Alpha")
            if alpha is not None and not alpha.is_linked and alpha.default_value < 0.5:
                return True
    return False


def _drop_transparent(subject):
    """Remove see-through faces (lenses, glass) in memory, so that shape
    renders show what is behind them. Returns the number of faces removed."""
    import bmesh
    removed = 0
    for obj in subject:
        if obj.type != "MESH":
            continue
        slots = [i for i, m in enumerate(obj.data.materials) if _is_transparent(m)]
        if not slots:
            continue
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        faces = [f for f in bm.faces if f.material_index in slots]
        removed += len(faces)
        bmesh.ops.delete(bm, geom=faces, context="FACES")
        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()
    return removed


def prepare(scene, style, subject, camera, opts, warnings):
    """Configure `scene` for a style. Returns info for the result JSON."""
    from . import scene as sc
    info = {"style": style}
    lo, hi = sc.bounds(subject)
    center, radius = sc.sphere(lo, hi)

    if style in DIAGNOSTIC:
        for o in sc.staging_objects(scene, subject):
            o.hide_render = True
        scene.render.film_transparent = True
        if style != "silhouette":
            dropped = _drop_transparent(subject)
            if dropped:
                info["transparent_faces_hidden"] = dropped

    if style == "clay":
        _workbench(scene, warnings, "STUDIO", "SINGLE", (0.8, 0.8, 0.8), cavity=True)
    elif style == "silhouette":
        _workbench(scene, warnings, "FLAT", "SINGLE", (1.0, 1.0, 1.0), cavity=False)
    elif style == "ids":
        _workbench(scene, warnings, "STUDIO", "RANDOM", cavity=True)
    elif style == "wireframe":
        _wireframe(scene, subject, radius, opts.get("wire_thickness", 1.0), opts.get("cage", False), warnings)
    elif style == "normals":
        _eevee(scene, warnings, 8)
        _override_all(scene, _normals_material())
        _view_transform(scene, "Raw", warnings)
    elif style == "depth":
        _eevee(scene, warnings, 8)
        near, far = _depth_range(camera, subject)
        _override_all(scene, _depth_material(near, far))
        _view_transform(scene, "Raw", warnings)
        info["depth_range"] = [near, far]
    elif style in BEAUTY:
        if not any(o.type == "LIGHT" and not o.hide_render for o in scene.objects):
            _default_lights(scene, center, radius)
            info["lighting"] = "toolkit default (the scene has no lights)"
        if style == "preview":
            _eevee(scene, warnings, int(opts.get("samples") or 16))
            info["engine"] = scene.render.engine
        else:
            info["device"] = _cycles(scene, int(opts.get("samples") or 256), warnings)
            info["engine"] = "CYCLES"
    else:
        raise ValueError("unknown style %r" % style)
    info.setdefault("engine", scene.render.engine)
    return info


def render(scene, camera, width, height, style="preview", bg=None):
    """Render through `camera`; returns (rgb, alpha) arrays."""
    r = scene.render
    scene.camera = camera
    r.resolution_x, r.resolution_y, r.resolution_percentage = int(width), int(height), 100
    r.use_border = False
    safe_set(r, "use_crop_to_border", False)
    s = r.image_settings
    safe_set(s, "media_type", "IMAGE")
    s.file_format = "PNG"
    s.color_mode = "RGBA"
    safe_set(s, "color_depth", "8")
    safe_set(s, "compression", 15)
    tmp = os.path.join(bpy.app.tempdir, "bmk_render.png")
    r.filepath = tmp
    bpy.ops.render.render(write_still=True)
    if not os.path.isfile(tmp):
        raise RuntimeError("Blender finished the render but wrote no image")
    a = img.load(tmp)
    alpha = a[..., 3].copy()
    if style == "silhouette":
        return img.canvas(a.shape[1], a.shape[0]) + alpha[..., None], alpha
    return img.rgb(a, bg if bg is not None else BACKDROP.get(style, BACKDROP["preview"])), alpha
