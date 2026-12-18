"""A relaxed, loosely curled low-poly hand, built from faceted tubes.

Copy this file into a project's src/components/ and call build() once per
side. It needs only the project's scene_utils (tube_rings, loft_group, OCT).

Every piece is a tapered tube with a six- or eight-sided outline, so its planes
meet at obtuse angles: a palm, four fingers that overlap sideways and start
inside the palm, the ball of the thumb, and the thumb. Lengths in SPEC are in
palm lengths (wrist to knuckle row), so one number scales the whole hand.

Local axes of a hand:
  r  along the knuckle row, index finger (-) to little finger (+)
  n  out of the back of the hand
  d  down the hand, wrist to fingertips
"""

import math

from mathutils import Vector

import scene_utils as su

# A chunky stylised hand. A realistic hand is about half as thick: halve the
# palm's half-thickness, the finger "thickness" and the second number of each
# thumb and thenar size.
SPEC = {
    # turn: 0 points the knuckle row straight back (+Y), so a camera in front
    # sees the thumb edge; 90 turns the back of the hand to the camera.
    # tilt: how far the hand leans outward from vertical.
    "turn_deg": 18.0, "tilt_deg": 9.0,
    # palm stations: d, half width (r), half thickness (n), shift along n
    "palm": [(-0.50, 0.36, 0.37, -0.03), (0.00, 0.38, 0.40, -0.02), (0.50, 0.44, 0.35, 0.13),
             (1.00, 0.46, 0.30, 0.30), (1.18, 0.45, 0.28, 0.30)],
    "palm_section": [(-1.0, -0.15), (-0.62, 0.90), (0.55, 1.00), (1.0, 0.10), (0.60, -0.90), (-0.55, -1.00)],
    "finger": {
        "overlap": 1.18,                    # width as a multiple of the finger spacing; above 1 they merge
        "thickness": 0.55,
        "angles": [6.0, 55.0, 92.0],        # direction of each segment, in degrees from d towards the palm side
        "lengths": [0.55, 0.58, 0.26],
        "taper": [1.0, 0.92, 0.80, 0.66],   # size at the root, the two joints and the end
        "root": 0.85,                       # shrinks the root ring so it stays inside the palm
        "tip": (0.5, 0.10),                 # closing ring: scale, length
    },
    "finger_length": [0.90, 1.00, 0.94, 0.76],     # index first
    "finger_curl": [0.0, 2.0, 5.0, 9.0],           # extra degrees per finger
    "finger_drop": [0.00, 0.04, 0.00, -0.08],      # the knuckle arc
    # the ball of the thumb fills the web, so the gap between thumb and fingers starts low
    "thenar": [(-0.26, -0.12, -0.05), (-0.40, -0.16, 0.45), (-0.46, -0.14, 0.76)],     # (r, n, d)
    "thenar_size": [(0.70, 0.46), (0.66, 0.44), (0.40, 0.26)],                          # (along n, along r)
    "thenar_tip": (0.6, 0.08),
    "thumb": [(-0.30, -0.18, 0.05), (-0.52, -0.36, 0.50), (-0.66, -0.44, 0.93), (-0.70, -0.50, 1.23)],
    "thumb_size": [(0.56, 0.46), (0.54, 0.44), (0.44, 0.38), (0.32, 0.30)],
    "thumb_tip": (0.6, 0.10),
}


def frame(side, turn_deg, tilt_deg):
    """(R, N, D): the hand's axes in world space, orthonormal. side is +1 for
    the hand on +X, -1 for the one on -X."""
    th, tl = math.radians(turn_deg), math.radians(tilt_deg)
    R = Vector((side * math.sin(th), math.cos(th), 0.0))
    D = Vector((side * math.sin(tl), 0.0, -math.cos(tl)))
    D = (D - R * D.dot(R)).normalized()
    N = D.cross(R).normalized()
    if N.x * side < 0:
        N = -N
    return R, N, D


def _finger_paths(sp, at, R, N, D, L):
    """Joint positions of the four fingers, index first: root, two joints, end."""
    kd, kw, kt, koff = sp["palm"][-2]
    f = sp["finger"]
    pitch = 2 * kw / 4
    paths = []
    for i, rel in enumerate(sp["finger_length"]):
        p = at(-kw + pitch * (i + 0.5), koff + 0.01, kd - 0.06 + sp["finger_drop"][i])
        path = [p]
        for angle, length in zip(f["angles"], f["lengths"]):
            a = math.radians(angle + sp["finger_curl"][i])
            p = p + (D * math.cos(a) - N * math.sin(a)) * (length * rel * L)
            path.append(p)
        paths.append(path)
    return paths


def joints(wrist, side, palm_len, spec=None):
    """Where a rig's bones go, for the hand build() makes from the same arguments.

    Returns world positions: "wrist", "knuckles" (middle of the knuckle row),
    "fingers" (four paths, index first: root, two joints, end), "thumb" (root,
    two joints, end) and the hand's axes "R", "N", "D". The lofts of the built
    object are, by their "loft" attribute: 0 palm, 1-4 fingers (index first),
    5 ball of the thumb, 6 thumb.
    """
    sp = dict(SPEC, **(spec or {}))
    L = palm_len
    R, N, D = frame(side, sp["turn_deg"], sp["tilt_deg"])
    wrist = Vector(wrist)
    at = lambda r, n, d: wrist + (R * r + N * n + D * d) * L
    kd, kw, kt, koff = sp["palm"][-2]
    return {"wrist": wrist, "knuckles": at(0.0, koff, kd), "fingers": _finger_paths(sp, at, R, N, D, L),
            "thumb": [at(*q) for q in sp["thumb"]], "R": R, "N": N, "D": D}


def build(name, collection, wrist, side, palm_len, spec=None):
    """Build one hand. wrist is the world position of the wrist's centre.

    Returns (object, landmarks): landmarks maps "hand_bottom" (lowest point of
    the fingers), "thumb_tip" and "knuckle_outer" (outer corner of the knuckle
    row) to world positions, ready for add_landmark.
    """
    sp = dict(SPEC, **(spec or {}))
    L = palm_len
    R, N, D = frame(side, sp["turn_deg"], sp["tilt_deg"])
    wrist = Vector(wrist)
    at = lambda r, n, d: wrist + (R * r + N * n + D * d) * L
    lofts = []

    palm = sp["palm"]
    lofts.append(su.tube_rings([at(0.0, off, d) for (d, w, t, off) in palm],
                               [(2 * w * L, 2 * t * L) for (d, w, t, off) in palm], R, section=sp["palm_section"], up=N))
    kd, kw, kt, koff = palm[-2]
    knuckle = at(kw, koff + kt * 0.6, kd)

    f = sp["finger"]
    pitch = 2 * kw / 4
    low = None
    for path in _finger_paths(sp, at, R, N, D, L):
        sizes = [(pitch * f["overlap"] * k * L, f["thickness"] * k * L) for k in f["taper"]]
        sizes[0] = (sizes[0][0] * f["root"], sizes[0][1] * f["root"])
        rings = su.tube_rings(path, sizes, R, section=su.OCT, tip=(f["tip"][0], f["tip"][1] * L), up=N)
        lofts.append(rings)
        for ring in rings:
            for q in ring:
                if low is None or q[2] < low[2]:
                    low = q

    scaled = lambda sizes: [(a * L, b * L) for (a, b) in sizes]
    lofts.append(su.tube_rings([at(*q) for q in sp["thenar"]], scaled(sp["thenar_size"]), N,
                               tip=(sp["thenar_tip"][0], sp["thenar_tip"][1] * L), up=-R))
    thumb = su.tube_rings([at(*q) for q in sp["thumb"]], scaled(sp["thumb_size"]), N,
                          tip=(sp["thumb_tip"][0], sp["thumb_tip"][1] * L), up=-R)
    lofts.append(thumb)
    tip = sum((Vector(q) for q in thumb[-1]), Vector()) / len(thumb[-1])

    obj = su.loft_group(name, lofts, collection, smooth=False)
    return obj, {"hand_bottom": tuple(low), "thumb_tip": tuple(tip), "knuckle_outer": tuple(knuckle)}


def paint_planes(obj, back_dir, back=0.09, up=0.05, palm=(0.86, 0.76, 0.78), vary=0.03, attribute="Col"):
    """Paint each plane one tone, by the way it faces: lighter on the back of
    the hand and on top, darker and redder on the palm side. back_dir is the
    hand's N axis (frame()[1]).

    Writes a face-corner colour attribute of multipliers around 1.0. It shows
    only if the material multiplies its base colour by that attribute.
    """
    mesh = obj.data
    attr = mesh.color_attributes.get(attribute) or mesh.color_attributes.new(attribute, "FLOAT_COLOR", "CORNER")
    N = Vector(back_dir).normalized()
    data = []
    for poly in mesh.polygons:
        out = poly.normal.dot(N)
        c = poly.center
        h = math.sin(c.x * 127.1 + c.y * 311.7 + c.z * 74.7) * 43758.5453
        v = 1.0 + back * max(out, 0.0) + up * poly.normal.z + vary * (2.0 * (h - math.floor(h)) - 1.0)
        k = min(1.0, max(0.0, (-out - 0.15) / 0.5))
        rgb = [v * (1.0 + (palm[i] - 1.0) * k) for i in range(3)]
        for _ in poly.vertices:
            data.extend(rgb + [1.0])
    attr.data.foreach_set("color", data)
    mesh.update()
