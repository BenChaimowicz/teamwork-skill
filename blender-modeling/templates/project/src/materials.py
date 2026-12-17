"""Materials, defined in config.MATERIALS and assigned by config.ASSIGNMENTS.

Geometry comes first: keep these neutral until the clay render is right.
"""

import bpy

import config


def principled(name, color, roughness=0.5, metallic=0.0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    try:
        mat.use_nodes = True
    except AttributeError:
        pass
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        mat.node_tree.nodes.clear()
        bsdf = mat.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
        out = mat.node_tree.nodes.new("ShaderNodeOutputMaterial")
        mat.node_tree.links.new(bsdf.outputs[0], out.inputs[0])
    rgba = tuple(color) + (1.0,) if len(color) == 3 else tuple(color)
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    mat.diffuse_color = rgba  # what solid-mode viewports and the ids render show
    return mat


def apply():
    made = {name: principled(name, **spec) for name, spec in config.MATERIALS.items()}
    for obj_name, mat_name in config.ASSIGNMENTS.items():
        obj = bpy.data.objects.get(obj_name)
        if obj is None or obj.type != "MESH":
            continue
        obj.data.materials.clear()
        obj.data.materials.append(made[mat_name])
