"""Lighting. Start neutral and readable; match the reference's lighting late."""

import math

import bpy


def _sun(name, energy, rotation_deg, collection, angle_deg=12.0):
    data = bpy.data.lights.new(name, "SUN")
    data.energy = energy
    data.angle = math.radians(angle_deg)   # larger = softer shadows
    obj = bpy.data.objects.new(name, data)
    obj.rotation_euler = [math.radians(v) for v in rotation_deg]
    collection.objects.link(obj)
    return obj


def _world(color, strength):
    scene = bpy.context.scene
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    try:
        world.use_nodes = True
    except AttributeError:
        pass
    nodes = world.node_tree.nodes
    bg = next((n for n in nodes if n.type == "BACKGROUND"), None)
    if bg is None:
        nodes.clear()
        bg = nodes.new("ShaderNodeBackground")
        out = nodes.new("ShaderNodeOutputWorld")
        world.node_tree.links.new(bg.outputs[0], out.inputs[0])
    bg.inputs["Color"].default_value = tuple(color) + (1.0,)
    bg.inputs["Strength"].default_value = strength
    return world


def build(stage):
    _world((0.22, 0.22, 0.24), 1.0)
    _sun("Key", 3.0, (50, 0, -35), stage)
    _sun("Fill", 0.8, (65, 0, 60), stage, angle_deg=40.0)
