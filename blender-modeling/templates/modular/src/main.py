"""Build one variant from nothing and save variants/<name>/output/model.blend.

    <skill>/scripts/blender.sh src/main.py --variant <name>

Deterministic by construction: it starts from an empty scene every time, so
the .blend is always exactly what the shared source and the variant describe.
"""

import os
import sys

SRC = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(SRC)
sys.path.insert(0, SRC)

import config  # noqa: E402
import variants  # noqa: E402

VARIANT = variants.load(ROOT, config)   # before the modules below read config

import camera  # noqa: E402
import geometry  # noqa: E402
import lighting  # noqa: E402
import materials  # noqa: E402
import scene_utils as su  # noqa: E402


def build():
    su.reset_scene()
    subject = su.ensure_collection("Subject")   # the asset: everything the tools measure
    stage = su.ensure_collection("Stage")       # camera, lights, ground, backdrop
    geometry.build(subject, VARIANT)
    materials.apply()
    lighting.build(stage)
    camera.build(stage)
    su.save_blend(VARIANT.path("output", "model.blend"))


build()
