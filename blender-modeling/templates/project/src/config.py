"""Every number worth tuning lives here: dimensions, proportions, camera, colours.

Geometry code reads these values instead of hard-coding its own, so one edit
moves a proportion everywhere it is used.
"""

# --- reference ---------------------------------------------------------------
# Width and height of reference/original.* in pixels. The render resolution
# keeps this aspect ratio so renders and landmarks register with the reference.
REFERENCE_RESOLUTION = (1024, 1024)

# --- colour management -------------------------------------------------------
# "Standard" reproduces flat and stylised reference colours as authored.
# "AgX" or "Filmic" suit physically lit, photographic references.
VIEW_TRANSFORM = "Standard"

# --- reference camera (calibrate once in the camera phase, then leave alone) --
CAMERA = {
    "type": "PERSP",              # "PERSP" or "ORTHO"
    "location": (0.0, -6.0, 1.0),
    "target": (0.0, 0.0, 1.0),
    "lens": 85.0,                 # mm, perspective only
    "ortho_scale": 2.5,           # world units across the long side, orthographic only
}

# --- subject dimensions (world units; the subject faces -Y and stands on Z=0) --
DIMENSIONS = {
    "height": 2.0,
    "width": 0.8,
    "depth": 0.6,
}

# --- materials: name -> principled settings -----------------------------------
MATERIALS = {
    "neutral": {"color": (0.60, 0.60, 0.62), "roughness": 0.6, "metallic": 0.0},
}

# --- object name -> material name ---------------------------------------------
ASSIGNMENTS = {
    "Placeholder": "neutral",
}
