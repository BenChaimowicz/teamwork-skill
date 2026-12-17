"""Registered reference/render comparison panels.

Both images are brought to the same pixel grid without cropping either one
independently, so a shift or scale error in the render stays visible.
"""

import numpy as np

from . import img

PANELS = ("reference", "render", "overlay", "checker", "diff", "edges")
ASPECT_TOLERANCE = 0.01


def register(ref, ren, work_side=1024):
    """Resize both to a common grid. Returns (ref, ren, warnings)."""
    warnings = []
    ref = img.rgb(ref)
    ren = img.rgb(ren)
    rh, rw = ref.shape[:2]
    nh, nw = ren.shape[:2]
    if max(rh, rw) > work_side:
        ref = img.fit(ref, work_side)
        rh, rw = ref.shape[:2]
    ra, na = rw / float(rh), nw / float(nh)
    if abs(ra - na) / ra > ASPECT_TOLERANCE:
        warnings.append(
            "aspect mismatch: reference is %.3f, render is %.3f. The render was scaled to the "
            "reference height and centred, so this comparison is NOT registered. Set the scene "
            "resolution to the reference's aspect ratio." % (ra, na))
        scaled = img.resize(ren, nw * rh / float(nh), rh)
        out = img.canvas(rw, rh, (0.5, 0.0, 0.5))
        sw = scaled.shape[1]
        if sw >= rw:
            x = (sw - rw) // 2
            out = scaled[:, x:x + rw]
        else:
            img.paste(out, scaled, (rw - sw) // 2, 0)
        ren = out
    else:
        ren = img.resize(ren, rw, rh)
    return ref, ren, warnings


def _checker(a, b, cells=8):
    h, w = a.shape[:2]
    size = max(1, max(h, w) // cells)
    yy, xx = np.mgrid[0:h, 0:w]
    m = (((yy // size) + (xx // size)) % 2 == 0)[..., None]
    return np.where(m, a, b)


def _edges(ref, ren):
    """Reference edges in red, render edges in cyan; where they agree, white."""
    er = img.edges(ref) > 0.35
    en = img.edges(ren) > 0.35
    out = img.canvas(ref.shape[1], ref.shape[0], (0.04, 0.04, 0.05))
    out[..., 0][er] = 1.0
    out[..., 1][en] = 1.0
    out[..., 2][en] = 1.0
    return out


def build(ref, ren, panels=("reference", "render", "overlay"), panel_side=512, crop=None,
          labels=None):
    """Returns (sheet, metrics, warnings)."""
    ref, ren, warnings = register(ref, ren)
    if crop:
        ref = img.crop_norm(ref, crop)
        ren = img.crop_norm(ren, crop)
    diff = np.abs(ref - ren)
    metrics = {
        "mean_abs_diff": float(diff.mean()),
        "note": "pixel difference mixes shape, material and lighting error; use it for trend only",
    }
    labels = labels or {}
    tiles = []
    for p in panels:
        if p == "reference":
            t, cap = ref, "reference"
        elif p == "render":
            t, cap = ren, "render"
        elif p == "overlay":
            t, cap = ref * 0.5 + ren * 0.5, "overlay 50%"
        elif p == "checker":
            t, cap = _checker(ref, ren), "checker ref/render"
        elif p == "diff":
            d = np.clip(img.luminance(diff) * 3.0, 0, 1)
            t, cap = np.stack([d, d, d], axis=2), "abs diff x3"
        elif p == "edges":
            t, cap = _edges(ref, ren), "edges: ref red, render cyan"
        else:
            raise ValueError("unknown panel %r (choose from %s)" % (p, ", ".join(PANELS)))
        tiles.append(img.labeled(img.fit(t, panel_side), labels.get(p, cap)))
    return img.grid(tiles), metrics, warnings
