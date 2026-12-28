"""Drawing tools for the urban textures: tileable noise, relief shading, anti-aliased shapes and lettering.

Only numpy is needed.  Lettering uses a system font through Pillow when both are there; otherwise a stroke alphabet
drawn here, so the textures can be built anywhere (Blender's Python has no Pillow).  No font is shipped.
"""
import functools
import os

import numpy as np

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    Image = None


# --- noise --------------------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=96)
def _spectrum(seed, w, h, lo, hi, beta, ax, ay):
    rng = np.random.default_rng(seed)
    fy = np.fft.fftfreq(h, 1.0 / h)[:, None] * ay
    fx = np.fft.rfftfreq(w, 1.0 / w)[None, :] * ax
    f = np.hypot(fx, fy)
    amp = np.where(f > 0, np.maximum(f, 1e-6) ** -beta, 0.0) * np.exp(-(f / hi) ** 4) * (1 - np.exp(-(f / lo) ** 4))
    spec = amp * (rng.normal(size=f.shape) + 1j * rng.normal(size=f.shape))
    out = np.fft.irfft2(spec, s=(h, w))
    out = (out - out.mean()) / (out.std() or 1.0)
    out.setflags(write=False)
    return out


def spec(seed, w, h, lo=2, hi=64, beta=1.6, stretch=(1.0, 1.0)):
    """Tileable noise with standard deviation 1: features from 1/lo down to 1/hi of the picture, the larger the
    stronger (beta).  stretch > 1 along an axis makes the features longer along it.  No grid shows through, unlike
    value noise, which is why stains and grain look photographed."""
    return _spectrum(int(seed), int(w), int(h), float(lo), float(hi), float(beta), float(stretch[0]),
                     float(stretch[1]))


def mask01(n, level, soft=0.25):
    """0..1 where unit noise is above `level`."""
    t = np.clip((n - level) / soft + 0.5, 0, 1)
    return t * t * (3 - 2 * t)


def warp(a, dx, dy):
    """Shift every pixel of a by (dx, dy) pixels, wrapping: ragged edges for straight things."""
    h, w = a.shape[:2]
    y, x = np.mgrid[0:h, 0:w]
    return a[(y + np.rint(dy).astype(int)) % h, (x + np.rint(dx).astype(int)) % w]


def relief(height, strength=1.0, light=(-1, -2)):
    """Shading of a height field lit from above and a little to the left, as the game's pictures are."""
    lx, ly = light
    lit = height - np.roll(height, (-ly, -lx), (0, 1))
    return (lit + 0.5 * (height - np.roll(height, (-2 * ly, -2 * lx), (0, 1)))) * strength


def blur(a, sigma):
    fy, fx = np.fft.fftfreq(a.shape[0])[:, None], np.fft.rfftfreq(a.shape[1])[None, :]
    k = np.exp(-2 * (np.pi * sigma) ** 2 * (fx * fx + fy * fy))
    return np.fft.irfft2(np.fft.rfft2(a) * k, s=a.shape)


def half(img):
    """Box-average to half size: draw big, then shrink, and the edges are soft."""
    return (img[0::2, 0::2] + img[1::2, 0::2] + img[0::2, 1::2] + img[1::2, 1::2]) / 4.0


# --- compositing ----------------------------------------------------------------------------------------------
def put(img, mask, colour, alpha=1.0, at=(0, 0)):
    """Lay `colour` (rgb, or a picture the size of mask) over img through mask, its corner at `at` (x, y)."""
    h, w = img.shape[:2]
    x, y = int(at[0]), int(at[1])
    mh, mw = mask.shape
    x0, y0, x1, y1 = max(0, x), max(0, y), min(w, x + mw), min(h, y + mh)
    if x1 <= x0 or y1 <= y0:
        return
    part = mask[y0 - y:y1 - y, x0 - x:x1 - x]
    rows, cols = np.nonzero(part.any(1))[0], np.nonzero(part.any(0))[0]        # most masks are mostly empty
    if not len(rows):
        return
    x0, x1, y0, y1 = x0 + cols[0], x0 + cols[-1] + 1, y0 + rows[0], y0 + rows[-1] + 1
    a = np.clip(mask[y0 - y:y1 - y, x0 - x:x1 - x] * alpha, 0, 1)[..., None]
    c = np.asarray(colour, float)
    if c.ndim == 3:
        c = c[y0 - y:y1 - y, x0 - x:x1 - x]
    img[y0:y1, x0:x1, :3] = img[y0:y1, x0:x1, :3] * (1 - a) + c * a


def grow(mask, r):
    """Thicken a mask by r pixels in every direction (for outlines)."""
    out = mask.copy()
    r = int(r)
    for k in range(12):
        dx, dy = int(round(r * np.cos(k * np.pi / 6))), int(round(r * np.sin(k * np.pi / 6)))
        out = np.maximum(out, np.roll(mask, (dy, dx), (0, 1)))
    return out


# --- shapes (each returns a full-size coverage mask) ------------------------------------------------------------
def rect(w, h, x0, y0, x1, y1, radius=0.0):
    y, x = np.mgrid[0:h, 0:w] + 0.5
    cx, cy, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    qx, qy = np.abs(x - cx) - hx + radius, np.abs(y - cy) - hy + radius
    d = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - radius
    return np.clip(0.5 - d, 0, 1)


def ellipse(w, h, cx, cy, rx, ry, angle=0.0):
    out = np.zeros((h, w))
    r = max(rx, ry) + 2
    x0, x1, y0, y1 = max(0, int(cx - r)), min(w, int(cx + r) + 1), max(0, int(cy - r)), min(h, int(cy + r) + 1)
    if x1 <= x0 or y1 <= y0:
        return out
    y, x = np.mgrid[y0:y1, x0:x1] + 0.5
    dx, dy = x - cx, y - cy
    u, v = dx * np.cos(angle) + dy * np.sin(angle), -dx * np.sin(angle) + dy * np.cos(angle)
    d = (np.hypot(u / rx, v / ry) - 1.0) * min(rx, ry)
    out[y0:y1, x0:x1] = np.clip(0.5 - d, 0, 1)
    return out


def line(w, h, pts, width, out=None):
    """A polyline with round ends."""
    out = np.zeros((h, w)) if out is None else out
    r = width / 2.0
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]) if len(pts) > 1 else [(pts[0], pts[0])]:
        x0, x1 = max(0, int(min(ax, bx) - r - 2)), min(w, int(max(ax, bx) + r + 3))
        y0, y1 = max(0, int(min(ay, by) - r - 2)), min(h, int(max(ay, by) + r + 3))
        if x1 <= x0 or y1 <= y0:
            continue
        y, x = np.mgrid[y0:y1, x0:x1] + 0.5
        vx, vy = bx - ax, by - ay
        t = np.clip(((x - ax) * vx + (y - ay) * vy) / max(vx * vx + vy * vy, 1e-9), 0, 1)
        d = np.hypot(x - ax - t * vx, y - ay - t * vy)
        out[y0:y1, x0:x1] = np.maximum(out[y0:y1, x0:x1], np.clip(r + 0.5 - d, 0, 1))
    return out


def poly(w, h, pts):
    """A filled polygon (even-odd), anti-aliased by drawing it twice as large."""
    out = np.zeros((h, w))
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, x1 = max(0, int(min(xs)) - 1), min(w, int(max(xs)) + 2)
    y0, y1 = max(0, int(min(ys)) - 1), min(h, int(max(ys)) + 2)
    if x1 <= x0 or y1 <= y0:
        return out
    y, x = (np.mgrid[2 * y0:2 * y1, 2 * x0:2 * x1] + 0.5) / 2.0
    inside = np.zeros(x.shape, bool)
    for (ax, ay), (bx, by) in zip(pts, list(pts[1:]) + [pts[0]]):
        if ay == by:
            continue
        cross = (ay > y) != (by > y)
        inside ^= cross & (x < ax + (y - ay) * (bx - ax) / (by - ay))
    out[y0:y1, x0:x1] = half(inside.astype(float))
    return out


def arc(cx, cy, rx, ry, a0, a1, n=16):
    """Points along an arc, angles in degrees, 0 = right, 90 = down."""
    return [(cx + rx * np.cos(a), cy + ry * np.sin(a)) for a in np.radians(np.linspace(a0, a1, n))]


# --- lettering -------------------------------------------------------------------------------------------------
_FONT_FILES = {            # style -> system fonts to try, first found wins
    'serif': ('georgiab.ttf', 'timesbd.ttf', 'DejaVuSerif-Bold.ttf', 'LiberationSerif-Bold.ttf'),
    'poster': ('ELEPHNT.TTF', 'BOD_BLAR.TTF', 'timesbd.ttf', 'georgiab.ttf', 'DejaVuSerif-Bold.ttf'),
    'block': ('impact.ttf', 'ariblk.ttf', 'framd.ttf', 'DejaVuSans-Bold.ttf'),
    'condensed': ('BOD_CB.TTF', 'FRAMDCN.TTF', 'impact.ttf', 'DejaVuSansCondensed-Bold.ttf'),
    'slab': ('ROCKEB.TTF', 'ROCKB.TTF', 'COOPBL.TTF', 'georgiab.ttf', 'DejaVuSerif-Bold.ttf'),
    'round': ('COOPBL.TTF', 'ARLRDBD.TTF', 'ariblk.ttf', 'DejaVuSans-Bold.ttf'),
    'script': ('BRUSHSCI.TTF', 'FORTE.TTF', 'segoescb.ttf', 'georgiaz.ttf', 'DejaVuSerif-BoldItalic.ttf'),
    'hand': ('Inkfree.ttf', 'segoeprb.ttf', 'comicbd.ttf', 'DejaVuSans-Oblique.ttf'),
    'old': ('ALGER.TTF', 'CASTELAR.TTF', 'georgiab.ttf', 'DejaVuSerif-Bold.ttf'),
    'stencil': ('STENCIL.TTF', 'impact.ttf', 'DejaVuSans-Bold.ttf'),
}
_FONT_DIRS = (os.path.join(os.environ.get('WINDIR', r'C:\Windows'), 'Fonts'), '/usr/share/fonts/truetype/dejavu',
              '/usr/share/fonts/truetype/liberation', '/Library/Fonts')


@functools.lru_cache(maxsize=None)
def _font_path(style):
    for name in _FONT_FILES[style]:
        for folder in _FONT_DIRS:
            if os.path.exists(os.path.join(folder, name)):
                return os.path.join(folder, name)
    return None


# the fallback alphabet: strokes on a grid 4 wide and 6 high, points "xy", strokes split by spaces
_STROKES = {
    'A': '06,02,11,31,42,46 04,44', 'B': '00,06,36,45,44,33,03 33,42,41,30,00', 'C': '41,30,10,01,05,16,36,45',
    'D': '00,06,26,44,42,20,00', 'E': '40,00,06,46 03,33', 'F': '40,00,06 03,33', 'G': '41,30,10,01,05,16,36,45,43,23',
    'H': '00,06 40,46 03,43', 'I': '10,30 20,26 16,36', 'J': '40,45,36,16,05', 'K': '00,06 40,04 13,46',
    'L': '00,06,46', 'M': '06,00,23,40,46', 'N': '06,00,46,40', 'O': '10,30,41,45,36,16,05,01,10',
    'P': '06,00,30,41,42,33,03', 'Q': '10,30,41,45,36,16,05,01,10 24,46', 'R': '06,00,30,41,42,33,03 23,46',
    'S': '41,30,10,01,02,13,33,44,45,36,16,05', 'T': '00,40 20,26', 'U': '00,05,16,36,45,40', 'V': '00,26,40',
    'W': '00,16,23,36,40', 'X': '00,46 40,06', 'Y': '00,23,40 23,26', 'Z': '00,40,06,46',
    '0': '10,30,41,45,36,16,05,01,10', '1': '11,20,26 16,36', '2': '01,10,30,41,42,06,46',
    '3': '00,40,22,33,44,45,36,16,05', '4': '36,30,04,44', '5': '40,00,02,32,43,45,36,06',
    '6': '30,10,01,05,16,36,45,44,33,03', '7': '00,40,16', '8': '10,30,41,42,33,13,02,01,10 13,04,05,16,36,45,44,33',
    '9': '43,13,02,01,10,30,41,45,36,16', '.': '26,26', ',': '26,17', '-': '13,33', "'": '20,21', '!': '20,24 26,26',
    ':': '22,22 25,25', '&': '46,12,11,20,31,32,04,05,16,26,44', '/': '06,40', '?': '01,10,30,41,42,23,24 26,26',
    '+': '21,25 03,43', ' ': '',
}


def _stroke_text(text, size, bold):
    s = size / 6.0
    wide = 5.6 * s
    pad = int(s * 1.2) + 2
    w, h = int(wide * len(text)) + pad * 2, int(size) + pad * 2
    out = np.zeros((h, w))
    for i, ch in enumerate(text):
        for stroke in _STROKES.get(ch, '').split():
            pts = [(pad + i * wide + int(p[0]) * s, pad + int(p[1]) * s) for p in stroke.split(',')]
            line(w, h, pts, max(1.5, s * bold), out)
    return out


@functools.lru_cache(maxsize=512)
def _raw_text(text, style, size):
    path = _font_path(style) if Image is not None else None
    if path is None:
        out = _stroke_text(text.upper(), size, {'script': 0.8, 'hand': 0.7, 'block': 1.45}.get(style, 1.1))
    else:
        font = ImageFont.truetype(path, size)
        box = font.getbbox(text)
        pic = Image.new('L', (max(1, box[2] - box[0]) + 8, max(1, box[3] - box[1]) + 8), 0)
        ImageDraw.Draw(pic).text((4 - box[0], 4 - box[1]), text, font=font, fill=255)
        out = np.asarray(pic, float) / 255.0
    ys, xs = np.nonzero(out > 0.02)
    if len(xs):
        out = out[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    out.setflags(write=False)
    return out


def resize(mask, w, h):
    """Bilinear, for fitting lettering to its box."""
    mh, mw = mask.shape
    while mw > w * 2 and mh > h * 2:
        mask = half(mask[:mh // 2 * 2, :mw // 2 * 2])
        mh, mw = mask.shape
    x, y = (np.arange(w) + 0.5) * mw / w - 0.5, (np.arange(h) + 0.5) * mh / h - 0.5
    x, y = np.clip(x, 0, mw - 1), np.clip(y, 0, mh - 1)
    i, j = x.astype(int), y.astype(int)
    i1, j1 = np.minimum(i + 1, mw - 1), np.minimum(j + 1, mh - 1)
    fx, fy = x - i, (y - j)[:, None]
    return ((mask[j][:, i] * (1 - fx) + mask[j][:, i1] * fx) * (1 - fy)
            + (mask[j1][:, i] * (1 - fx) + mask[j1][:, i1] * fx) * fy)


def text(img_w, img_h, string, style, box, align=0.5, squeeze=0.55, arch=0.0):
    """A full-size mask of `string` as large as fits in box (x0, y0, x1, y1).  Long words are narrowed (down to
    `squeeze`) before being made smaller, as a sign painter does.  arch bends the baseline up by that many pixels."""
    x0, y0, x1, y1 = [int(v) for v in box]
    bw, bh = x1 - x0, y1 - y0 - int(abs(arch))
    raw = _raw_text(string, style, 96)
    rh, rw = raw.shape
    scale = bh / rh
    wide = rw * scale
    if wide > bw:
        narrow = max(squeeze, bw / wide)
        wide *= narrow
        scale *= min(1.0, bw / wide)
        wide = min(wide, bw)
    tw, th = max(1, int(wide)), max(1, int(rh * scale))
    small = resize(raw, tw, th)
    out = np.zeros((img_h, img_w))
    ox = x0 + int((bw - tw) * align)
    oy = y0 + (bh - th) // 2 + int(max(arch, 0))
    lift = np.rint(arch * np.sin(np.pi * (np.arange(tw) + 0.5) / tw)).astype(int)
    for c in range(tw):
        a, x, y = small[:, c], ox + c, oy - lift[c]
        if 0 <= x < img_w:
            y0c, y1c = max(0, y), min(img_h, y + th)
            out[y0c:y1c, x] = a[y0c - y:y1c - y]
    return out
