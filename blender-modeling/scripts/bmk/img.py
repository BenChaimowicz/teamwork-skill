"""Image I/O and drawing on numpy arrays.

Images are float32 arrays shaped (H, W, 3) or (H, W, 4), display-referred
(the values stored in a PNG, scaled to 0..1), origin at the top-left, with
straight (unassociated) alpha.
"""

import os

import numpy as np

from . import font

try:
    import OpenImageIO as oiio
except ImportError:  # reported by env_check; every other tool needs it
    oiio = None

LINEAR_EXTS = (".exr", ".hdr")


def _need_oiio():
    if oiio is None:
        raise RuntimeError("OpenImageIO is not available in this Blender's Python; "
                           "the image tools need an official Blender build (3.5 or newer)")


def load(path):
    """Read an image as float32 RGBA."""
    _need_oiio()
    cfg = oiio.ImageSpec()
    cfg.attribute("oiio:UnassociatedAlpha", 1)
    buf = oiio.ImageBuf(str(path), 0, 0, cfg)
    if buf.has_error:
        raise IOError("cannot read image %s: %s" % (path, buf.geterror()))
    spec = buf.spec()
    a = np.asarray(buf.get_pixels(oiio.FLOAT), dtype=np.float32)
    a = a.reshape(spec.height, spec.width, spec.nchannels)
    if spec.nchannels == 1:
        a = np.concatenate([a, a, a, np.ones_like(a)], axis=2)
    elif spec.nchannels == 2:
        a = np.concatenate([a[..., :1]] * 3 + [a[..., 1:2]], axis=2)
    elif spec.nchannels == 3:
        a = np.concatenate([a, np.ones_like(a[..., :1])], axis=2)
    else:
        a = a[..., :4]
    if str(path).lower().endswith(LINEAR_EXTS):
        rgb = np.clip(a[..., :3], 0, None)
        rgb = np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * np.power(rgb, 1 / 2.4) - 0.055)
        a = np.concatenate([rgb, a[..., 3:]], axis=2)
    return np.clip(np.nan_to_num(a), 0.0, 1.0).astype(np.float32)


def save(path, a):
    """Write an (H, W, 3|4) float array as an 8-bit PNG."""
    _need_oiio()
    a = np.ascontiguousarray(np.clip(a, 0.0, 1.0), dtype=np.float32)
    if a.ndim == 2:
        a = np.stack([a, a, a], axis=2)
    h, w, c = a.shape
    os.makedirs(os.path.dirname(os.path.abspath(str(path))), exist_ok=True)
    spec = oiio.ImageSpec(w, h, c, oiio.UINT8)
    if c == 4:
        spec.attribute("oiio:UnassociatedAlpha", 1)
    out = oiio.ImageOutput.create(str(path))
    if out is None:
        raise IOError("cannot create image %s: %s" % (path, oiio.geterror()))
    if not out.open(str(path), spec):
        raise IOError("cannot open image for writing %s: %s" % (path, out.geterror()))
    ok = out.write_image(a)
    out.close()
    if not ok:
        raise IOError("cannot write image %s" % path)
    return str(path)


def size(a):
    return (a.shape[1], a.shape[0])


def rgb(a, bg=(0.0, 0.0, 0.0)):
    """Composite RGBA over a flat background colour; RGB passes through."""
    if a.shape[2] == 3:
        return a
    al = a[..., 3:4]
    return a[..., :3] * al + np.asarray(bg, dtype=np.float32) * (1.0 - al)


def resize(a, w, h):
    """Box-filter while more than 2x too large, then bilinear."""
    w, h = max(1, int(round(w))), max(1, int(round(h)))
    H, W = a.shape[:2]
    if (W, H) == (w, h):
        return a
    while W >= 2 * w and H >= 2 * h:
        a = a[:H // 2 * 2, :W // 2 * 2]
        a = (a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) * 0.25
        H, W = a.shape[:2]
    ys = (np.arange(h) + 0.5) * H / h - 0.5
    xs = (np.arange(w) + 0.5) * W / w - 0.5
    y0 = np.clip(np.floor(ys), 0, H - 1).astype(int)
    x0 = np.clip(np.floor(xs), 0, W - 1).astype(int)
    y1 = np.minimum(y0 + 1, H - 1)
    x1 = np.minimum(x0 + 1, W - 1)
    fy = np.clip(ys - y0, 0, 1).astype(np.float32)[:, None, None]
    fx = np.clip(xs - x0, 0, 1).astype(np.float32)[None, :, None]
    squeeze = a.ndim == 2
    if squeeze:
        a = a[..., None]
    top = a[y0][:, x0] * (1 - fx) + a[y0][:, x1] * fx
    bot = a[y1][:, x0] * (1 - fx) + a[y1][:, x1] * fx
    out = (top * (1 - fy) + bot * fy).astype(np.float32)
    return out[..., 0] if squeeze else out


def fit(a, max_side):
    """Scale so the long side equals max_side, keeping the aspect ratio."""
    H, W = a.shape[:2]
    s = max_side / float(max(H, W))
    return resize(a, W * s, H * s)


def crop_norm(a, box):
    """Crop by a normalised (x0, y0, x1, y1) box, origin top-left."""
    H, W = a.shape[:2]
    x0, y0, x1, y1 = box
    xa, xb = int(round(min(x0, x1) * W)), int(round(max(x0, x1) * W))
    ya, yb = int(round(min(y0, y1) * H)), int(round(max(y0, y1) * H))
    xa, ya = max(0, min(W - 1, xa)), max(0, min(H - 1, ya))
    xb, yb = max(xa + 1, min(W, xb)), max(ya + 1, min(H, yb))
    return a[ya:yb, xa:xb]


def luminance(a):
    return a[..., 0] * 0.2126 + a[..., 1] * 0.7152 + a[..., 2] * 0.0722


def edges(a, strength=None):
    """Sobel edge magnitude of the luminance, normalised to 0..1."""
    l = luminance(a)
    p = np.pad(l, 1, mode="edge")
    gx = (p[:-2, 2:] + 2 * p[1:-1, 2:] + p[2:, 2:]) - (p[:-2, :-2] + 2 * p[1:-1, :-2] + p[2:, :-2])
    gy = (p[2:, :-2] + 2 * p[2:, 1:-1] + p[2:, 2:]) - (p[:-2, :-2] + 2 * p[:-2, 1:-1] + p[:-2, 2:])
    mag = np.sqrt(gx * gx + gy * gy)
    ref = strength if strength else max(float(np.percentile(mag, 99.0)), 1e-4)
    return np.clip(mag / ref, 0.0, 1.0).astype(np.float32)


# --- drawing ---------------------------------------------------------------

def canvas(w, h, color=(0.0, 0.0, 0.0)):
    a = np.empty((int(h), int(w), 3), dtype=np.float32)
    a[:] = np.asarray(color, dtype=np.float32)
    return a


def paste(dst, src, x, y):
    H, W = dst.shape[:2]
    h, w = src.shape[:2]
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + w), min(H, y + h)
    if x1 > x0 and y1 > y0:
        dst[y0:y1, x0:x1] = src[y0 - y:y1 - y, x0 - x:x1 - x, :3]
    return dst


def draw_text(a, x, y, text, color=(1, 1, 1), scale=2, bg=None, pad=2):
    m = font.text_mask(text, scale)
    h, w = m.shape
    H, W = a.shape[:2]
    if bg is not None:
        bx0, bx1 = max(0, x - pad), min(W, x + w + pad)
        by0, by1 = max(0, y - pad), min(H, y + h + pad)
        if bx1 > bx0 and by1 > by0:
            a[by0:by1, bx0:bx1, :3] = bg
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + w), min(H, y + h)
    if x1 > x0 and y1 > y0:
        sub = m[y0 - y:y1 - y, x0 - x:x1 - x]
        a[y0:y1, x0:x1, :3][sub] = np.asarray(color, dtype=np.float32)
    return a


def draw_line(a, x0, y0, x1, y1, color=(1, 1, 1), width=1):
    n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    xs = np.round(np.linspace(x0, x1, n)).astype(int)
    ys = np.round(np.linspace(y0, y1, n)).astype(int)
    H, W = a.shape[:2]
    r = max(0, (width - 1) // 2)
    col = np.asarray(color, dtype=np.float32)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            xx, yy = xs + dx, ys + dy
            ok = (xx >= 0) & (xx < W) & (yy >= 0) & (yy < H)
            a[yy[ok], xx[ok], :3] = col
    return a


def draw_cross(a, x, y, color=(1, 1, 1), size=6, width=1, diagonal=False):
    x, y = int(round(x)), int(round(y))
    if diagonal:
        draw_line(a, x - size, y - size, x + size, y + size, color, width)
        draw_line(a, x - size, y + size, x + size, y - size, color, width)
    else:
        draw_line(a, x - size, y, x + size, y, color, width)
        draw_line(a, x, y - size, x, y + size, color, width)
    return a


def draw_rect(a, x0, y0, x1, y1, color=(1, 1, 1), width=1):
    draw_line(a, x0, y0, x1, y0, color, width)
    draw_line(a, x1, y0, x1, y1, color, width)
    draw_line(a, x1, y1, x0, y1, color, width)
    draw_line(a, x0, y1, x0, y0, color, width)
    return a


# --- layout ----------------------------------------------------------------

LABEL_BG = (0.07, 0.07, 0.08)
LABEL_FG = (0.92, 0.92, 0.92)
SHEET_BG = (0.13, 0.13, 0.14)


def labeled(a, label, scale=2):
    """Put a caption bar above an image."""
    a = rgb(a)
    H, W = a.shape[:2]
    bar_h = font.GLYPH_H * scale + 8
    max_chars = max(1, (W - 8) // (font.ADVANCE * scale))
    out = canvas(W, H + bar_h, LABEL_BG)
    draw_text(out, 5, 4, str(label)[:max_chars], LABEL_FG, scale)
    paste(out, a, 0, bar_h)
    return out


def grid(tiles, cols=None, gap=6, bg=SHEET_BG):
    """Lay tiles out in rows; tiles in a row are top-aligned."""
    tiles = [rgb(t) for t in tiles]
    if not tiles:
        raise ValueError("no images to lay out")
    cols = cols or len(tiles)
    rows = [tiles[i:i + cols] for i in range(0, len(tiles), cols)]
    row_h = [max(t.shape[0] for t in r) for r in rows]
    row_w = [sum(t.shape[1] for t in r) + gap * (len(r) - 1) for r in rows]
    W = max(row_w) + 2 * gap
    H = sum(row_h) + gap * (len(rows) + 1)
    out = canvas(W, H, bg)
    y = gap
    for r, h in zip(rows, row_h):
        x = gap
        for t in r:
            paste(out, t, x, y)
            x += t.shape[1] + gap
        y += h + gap
    return out
