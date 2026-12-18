"""Materials, defined in config.MATERIALS and assigned by config.ASSIGNMENTS.

Geometry comes first: keep these neutral until the clay render is right.
"""

import bpy

import config


def principled(name, color, roughness=0.5, metallic=0.0, paint=None):
    """A principled material. paint="Col" multiplies the base colour by that
    colour attribute of the mesh; use it only on meshes that carry the attribute."""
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
    if paint:
        # Color Attribute -> Mix (Multiply) with the colour as the constant input is the one
        # wiring the glTF exporter reads as "base colour x vertex colour". Others export white.
        attr = mat.node_tree.nodes.new("ShaderNodeVertexColor")
        attr.layer_name = paint
        mix = mat.node_tree.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs["B"].default_value = rgba
        mat.node_tree.links.new(attr.outputs["Color"], mix.inputs["A"])
        mat.node_tree.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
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
