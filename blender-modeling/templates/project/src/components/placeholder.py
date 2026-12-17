"""A stand-in so the project builds and renders before any real modeling.

Replace this module with the subject's real components.
"""

import config
import scene_utils as su


def build(subject):
    d = config.DIMENSIONS
    h, w, dp = d["height"], d["width"] / 2, d["depth"] / 2
    rings = [
        su.ring(0, 0, 0.00 * h, w * 0.70, dp * 0.70),
        su.ring(0, 0, 0.30 * h, w * 1.00, dp * 1.00),
        su.ring(0, 0, 0.70 * h, w * 0.85, dp * 0.90),
        su.ring(0, 0, 1.00 * h, w * 0.45, dp * 0.50),
    ]
    obj = su.loft("Placeholder", rings, subject)
    su.add_landmark("subject_top", (0, 0, h), subject, parent=obj)
    su.add_landmark("subject_bottom", (0, 0, 0), subject, parent=obj)
    return obj
