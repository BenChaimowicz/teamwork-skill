"""Subject masks: from alpha, from a flat background, and their comparison."""

import numpy as np

from . import img

WORK_SIDE = 512
FLAT_BORDER_STD = 0.04
SOFT_BOUNDARY_LIMIT = 0.08


def from_alpha(a, threshold=0.5):
    """Mask from an RGBA image's alpha, or None when the alpha carries nothing."""
    if a.shape[2] < 4:
        return None
    al = a[..., 3]
    if float(al.min()) > 0.98:
        return None
    return al > threshold


def from_mask_image(a, threshold=0.5):
    """Mask from a black/white image (or its alpha when it has one)."""
    m = from_alpha(a, threshold)
    return m if m is not None else img.luminance(a) > threshold


def _border_connected(cand):
    reg = np.zeros_like(cand)
    reg[0, :], reg[-1, :], reg[:, 0], reg[:, -1] = cand[0, :], cand[-1, :], cand[:, 0], cand[:, -1]
    count = int(reg.sum())
    while True:
        for _ in range(8):
            grow = reg.copy()
            grow[1:, :] |= reg[:-1, :]
            grow[:-1, :] |= reg[1:, :]
            grow[:, 1:] |= reg[:, :-1]
            grow[:, :-1] |= reg[:, 1:]
            reg = grow & cand
        new = int(reg.sum())
        if new == count:
            return reg
        count = new


def _range5(d):
    """Local contrast: max minus min over a 5x5 neighbourhood."""
    def sweep(a, fn):
        out = a.copy()
        for k in (1, 2):
            out[k:, :] = fn(out[k:, :], a[:-k, :])
            out[:-k, :] = fn(out[:-k, :], a[k:, :])
        b = out.copy()
        for k in (1, 2):
            out[:, k:] = fn(out[:, k:], b[:, :-k])
            out[:, :-k] = fn(out[:, :-k], b[:, k:])
        return out
    return sweep(d, np.maximum) - sweep(d, np.minimum)


def _soft_boundary_fraction(mask, dist, tolerance):
    """Share of the mask outline that does not sit on a crisp colour step.

    A true silhouette is a sharp jump away from the background colour. Where
    the key leaked into a subject of similar colour, or swallowed a soft
    shadow, the outline runs through a gentle gradient instead.
    """
    inner = mask.copy()
    inner[1:, :] &= mask[:-1, :]
    inner[:-1, :] &= mask[1:, :]
    inner[:, 1:] &= mask[:, :-1]
    inner[:, :-1] &= mask[:, 1:]
    outline = mask & ~inner
    outline[:3, :] = outline[-3:, :] = False
    outline[:, :3] = outline[:, -3:] = False
    n = int(outline.sum())
    if n == 0:
        return 0.0
    return float((_range5(dist)[outline] < 1.5 * tolerance).sum()) / n


def key_background(a, tolerance=0.08, color=None):
    """Mask of everything not connected to the border through background colour.

    Returns (mask, info). info["reliable"] is False when the border is not a
    flat colour, in which case the mask should not be used for metrics.
    """
    rgb = a[..., :3]
    h, w = rgb.shape[:2]
    b = max(1, int(round(min(h, w) * 0.02)))
    border = np.concatenate([rgb[:b].reshape(-1, 3), rgb[-b:].reshape(-1, 3),
                             rgb[:, :b].reshape(-1, 3), rgb[:, -b:].reshape(-1, 3)])
    bg = np.asarray(color, dtype=np.float32) if color is not None else np.median(border, axis=0)
    spread = float(np.abs(border - bg).max(axis=1).mean())
    off = float((np.abs(border - bg).max(axis=1) > tolerance).mean())
    dist = np.abs(rgb - bg).max(axis=2)
    background = _border_connected(dist <= tolerance)
    mask = ~background
    soft = _soft_boundary_fraction(mask, dist, tolerance)
    area = float(mask.mean())
    why = []
    if spread >= FLAT_BORDER_STD or off >= 0.10:
        why.append("the image border is not one flat colour")
    if not 0.005 < area < 0.98:
        why.append("the keyed subject covers %.1f%% of the image" % (area * 100))
    if soft > SOFT_BOUNDARY_LIMIT:
        why.append("%.0f%% of the outline runs through a soft gradient instead of a crisp edge: the key "
                   "probably leaked into a subject close to the background colour, or kept a shadow"
                   % (soft * 100))
    info = {
        "method": "background key",
        "background_color": [float(v) for v in bg],
        "tolerance": tolerance,
        "border_fraction_off_background": off,
        "soft_outline_fraction": soft,
        "reliable": not why,
    }
    if why:
        info["why"] = "; ".join(why)
    return mask, info


def to_work(mask, w, h):
    """Resample a boolean mask to (w, h)."""
    f = img.resize(mask.astype(np.float32), w, h)
    return f > 0.5


def bbox(mask):
    """Normalised (x0, y0, x1, y1) of a mask, or None when it is empty."""
    ys = np.where(mask.any(axis=1))[0]
    xs = np.where(mask.any(axis=0))[0]
    if not len(ys) or not len(xs):
        return None
    h, w = mask.shape
    return [xs[0] / w, ys[0] / h, (xs[-1] + 1) / w, (ys[-1] + 1) / h]


def compare(ref_mask, ren_mask):
    """IoU and bounding-box discrepancies between two same-sized masks."""
    inter = float((ref_mask & ren_mask).sum())
    union = float((ref_mask | ren_mask).sum())
    out = {
        "iou": inter / union if union else None,
        "reference_area": float(ref_mask.mean()),
        "model_area": float(ren_mask.mean()),
        "reference_only": float((ref_mask & ~ren_mask).mean()),
        "model_only": float((ren_mask & ~ref_mask).mean()),
    }
    rb, nb = bbox(ref_mask), bbox(ren_mask)
    out["reference_bbox"], out["model_bbox"] = rb, nb
    if rb and nb:
        rw, rh = rb[2] - rb[0], rb[3] - rb[1]
        nw, nh = nb[2] - nb[0], nb[3] - nb[1]
        size = max(rw, rh)
        out["bbox"] = {
            "width_ratio": nw / rw if rw else None,
            "height_ratio": nh / rh if rh else None,
            "center_dx_pct": ((nb[0] + nb[2]) - (rb[0] + rb[2])) / 2 / size * 100,
            "center_dy_pct": ((nb[1] + nb[3]) - (rb[1] + rb[3])) / 2 / size * 100,
            "note": "ratios are model/reference; offsets are % of the reference subject size, "
                    "+x right, +y down",
        }
    return out


def overlap_image(ref_mask, ren_mask):
    """White where both agree, red where only the reference, blue where only the render."""
    h, w = ref_mask.shape
    out = img.canvas(w, h, (0.04, 0.04, 0.05))
    both = ref_mask & ren_mask
    out[both] = (0.92, 0.92, 0.92)
    out[ref_mask & ~ren_mask] = (0.95, 0.22, 0.18)
    out[ren_mask & ~ref_mask] = (0.20, 0.45, 1.0)
    return out


def as_image(mask):
    f = mask.astype(np.float32)
    return np.stack([f, f, f], axis=2)
