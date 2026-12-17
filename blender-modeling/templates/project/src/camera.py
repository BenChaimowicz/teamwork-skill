"""The reference camera, CAM_reference, built from config.CAMERA.

Calibrate it against the reference once, then stop touching it: geometry that
looks wrong through a calibrated camera is wrong geometry.
"""

import bpy
from mathutils import Vector

import config


def build(stage):
    scene = bpy.context.scene
    c = config.CAMERA
    data = bpy.data.cameras.new("CAM_reference")
    obj = bpy.data.objects.new("CAM_reference", data)
    stage.objects.link(obj)
    loc, target = Vector(c["location"]), Vector(c["target"])
    obj.location = loc
    obj.rotation_euler = (target - loc).to_track_quat("-Z", "Y").to_euler()
    data.type = c["type"]
    if c["type"] == "ORTHO":
        data.ortho_scale = c["ortho_scale"]
    else:
        data.lens = c["lens"]
    scene.camera = obj

    w, h = config.REFERENCE_RESOLUTION
    scene.render.resolution_x, scene.render.resolution_y = int(w), int(h)
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = config.VIEW_TRANSFORM
    return obj
