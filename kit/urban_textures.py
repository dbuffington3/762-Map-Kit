"""Textures for urban maps, drawn by code: plaster, brick, concrete, roofs, paving, facades.

Importing this module adds every texture to kit.textures.MAKERS, so that build.py copies the ones a map uses.
(Signs, posters, graffiti and other printed or painted things are in urban_textures_art.py, registered from here.)
The part of a name before "@" (or before the first "_") decides how the game treats the surface (bullets,
sounds), by the words in INI/PHYSMATERIALS: stone, metal, wood, ground, cloth.

All textures tile in both directions unless said otherwise.  Every shop name is invented.

The look to match is the game's own: photographs, muted and lived-in.  Mid-dark walls, little saturation, dirt
rising from the ground and running down from every ledge, mouldings with a lit top and a shadow under them.
urban_textures_score.py measures ours against the game's; docs/ART-DIRECTION.md says what to aim for.
"""
import functools
import os
import sys

import numpy as np

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts'))
import images
import textures
import urban_textures_paint as pt
from urban_textures_paint import mask01, relief, spec

SIZE = 256

# --- colour names ---------------------------------------------------------------------------------------
# limewash after a few rainy seasons: every one a good step greyer and darker than a paint chart
PAINT = {
    'white': (176, 171, 157), 'cream': (174, 153, 116), 'ochre': (160, 128, 88), 'terracotta': (146, 92, 68),
    'rose': (158, 112, 100), 'blue': (104, 122, 132), 'green': (114, 128, 98), 'yellow': (178, 150, 86),
    'grey': (128, 124, 114), 'turquoise': (94, 130, 120),
}
WEAR = ('clean', 'worn', 'wrecked', 'fine')     # fine: freshly painted, a well-kept quarter
# wood and iron paint on doors and shutters
JOINERY = {'green': (58, 82, 64), 'blue': (58, 76, 96), 'brown': (90, 62, 42), 'red': (108, 52, 40)}


# --- tools ----------------------------------------------------------------------------------------------
def _noise(seed, cells, w=SIZE, h=SIZE):
    """Value noise in 0..1 that tiles: `cells` lumps across the picture."""
    rng = np.random.default_rng(seed)
    cx, cy = (cells, cells) if np.isscalar(cells) else cells
    table = rng.random((cy, cx))
    x, y = np.arange(w) * cx / w, np.arange(h) * cy / h
    i, j = x.astype(int), y.astype(int)
    fx, fy = x - i, y - j
    fx, fy = fx * fx * (3 - 2 * fx), (fy * fy * (3 - 2 * fy))[:, None]
    a, b = table[j % cy][:, i % cx], table[j % cy][:, (i + 1) % cx]
    c, d = table[(j + 1) % cy][:, i % cx], table[(j + 1) % cy][:, (i + 1) % cx]
    return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy


def _fbm(seed, cells=4, octaves=4, w=SIZE, h=SIZE):
    """Cloudy noise in 0..1, mean 0.5, lumps from 1/cells of the picture downwards."""
    hi = min(cells * 2 ** octaves, min(w, h) / 2)
    return np.clip(0.5 + 0.17 * spec(seed * 31 + 5, w, h, max(cells * 0.7, 1), hi, 1.5), 0, 1)


def _grain(seed, strength, w=SIZE, h=SIZE):
    return np.random.default_rng(seed).normal(0.0, strength, (h, w))


def _solid(colour, w=SIZE, h=SIZE):
    return np.tile(np.array(colour, float), (h, w, 1))


def _shade(img, amount):
    """amount: array or number added to all three channels."""
    a = np.asarray(amount, float)
    return img + (a[..., None] if a.ndim == 2 else a)


def _mix(img, colour, alpha):
    a = np.clip(alpha, 0, 1)
    a = a[..., None] if getattr(a, 'ndim', 0) == 2 else a
    return img * (1 - a) + np.asarray(colour, float) * a


def _smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def _tga(img, alpha=None):
    h, w = img.shape[:2]
    px = np.empty((h, w, 4), np.uint8)
    px[..., :3] = np.clip(img[..., :3], 0, 255)
    px[..., 3] = 255 if alpha is None else np.clip(alpha, 0, 255)
    return images.tga_write((w, h, px.tobytes()))


def _rect(img, x0, y0, x1, y1, colour, alpha=1.0):
    """Paint a rectangle, pixel coordinates, y down."""
    h, w = img.shape[:2]
    x0, x1 = max(0, int(x0)), min(w, int(x1))
    y0, y1 = max(0, int(y0)), min(h, int(y1))
    if x1 > x0 and y1 > y0:
        img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - alpha) + np.asarray(colour, float) * alpha


def _frame(img, x0, y0, x1, y1, thick, colour):
    _rect(img, x0, y0, x1, y0 + thick, colour)
    _rect(img, x0, y1 - thick, x1, y1, colour)
    _rect(img, x0, y0, x0 + thick, y1, colour)
    _rect(img, x1 - thick, y0, x1, y1, colour)


def _write(img, string, x0, y0, x1, y1, colour, style='block', alpha=1.0):
    """Centred lettering inside the box."""
    h, w = img.shape[:2]
    pt.put(img, pt.text(w, h, string, style, (x0, y0, x1, y1)), colour, alpha)


# --- weather, shared by every wall ------------------------------------------------------------------------
def _age(img, seed, mottle=8.0, grain=4.0, warm=0.0):
    """The unevenness every outdoor surface has: blotches at three sizes, a little colour drift, grit."""
    h, w = img.shape[:2]
    img = _shade(img, spec(seed, w, h, 2, 9, 1.0) * mottle * 0.55 + spec(seed + 1, w, h, 8, 40, 0.8) * mottle * 0.5)
    drift = spec(seed + 2, w, h, 2, 16, 1.0) * mottle * 0.22 + warm
    img[..., 0] += drift
    img[..., 2] -= drift
    return _shade(img, spec(seed + 3, w, h, 30, w / 2.2, 0.2) * grain)


def _streaks(img, seed, amount, top=0, depth=None, colour=(66, 58, 46), fine=1.0):
    """Rain run-off: narrow vertical stains that start at row `top` and fade over `depth` rows."""
    h, w = img.shape[:2]
    n = spec(seed, w, h, 14 * fine, min(110 * fine, w / 2.2), 0.55, (1.0, 11.0))
    y = np.arange(h, dtype=float)[:, None]
    fade = np.ones((h, 1)) if depth is None else np.clip(1.0 - (y - top) / depth, 0, 1) * (y >= top)
    broad = 0.12 + 0.88 * mask01(spec(seed + 77, w, h, 2, 10, 1.0), 0.5, 1.4)
    return _mix(img, colour, mask01(n, 0.7, 1.8) * broad * fade * amount)


def _rising_damp(img, seed, height, amount, colour=(74, 66, 50)):
    """Dirt, splash and green-grey damp climbing from the bottom edge, to `height` (a part of the picture)."""
    h, w = img.shape[:2]
    y = np.arange(h, dtype=float)[:, None] / h
    n = spec(seed, w, h, 3, 40, 1.3)
    reach = _smooth(y + n * height * 0.28, 1.0 - height * 1.25, 1.0)
    img = _mix(img, colour, reach * amount)
    splash = _smooth(y + spec(seed + 1, w, h, 10, 80, 0.6) * 0.02, 1.0 - height * 0.3, 1.0)
    return _mix(img, (52, 46, 36), splash * amount * 0.7)


def _cracks(img, seed, amount, density=0.5, width=0.05):
    h, w = img.shape[:2]
    a, b = spec(seed, w, h, 3, 18, 1.4), spec(seed + 1, w, h, 16, 64, 1.0)
    line = np.clip(1.0 - np.abs(a + 0.22 * b) / width, 0, 1) * mask01(spec(seed + 2, w, h, 2, 8, 1.0), 1.0 - density * 2, 0.6)
    img = _mix(img, (48, 40, 32), line * amount)
    return _shade(img, np.roll(line, 1, 0) * 26 * amount)


# --- brick and blocks -----------------------------------------------------------------------------------
BRICKS = {            # kind -> (brick colours, mortar, seed)
    'red': (((128, 76, 54), (112, 62, 46), (140, 92, 62), (96, 58, 46), (122, 84, 58)), (122, 110, 92), 11),
    'brown': (((104, 76, 56), (86, 66, 52), (118, 92, 62), (74, 58, 48), (108, 72, 52)), (112, 102, 84), 12),
    'pale': (((150, 122, 86), (138, 106, 74), (160, 138, 100), (122, 100, 74), (146, 112, 80)), (138, 128, 106), 13),
    'sooty': (((82, 60, 48), (64, 52, 46), (96, 68, 50), (54, 46, 42), (78, 64, 54)), (88, 82, 70), 14),
}


def _courses(seed, bw, bh, mortar, colours, joint, w=SIZE, h=SIZE):
    """A bonded wall of bw x bh pixel units with worn, uneven edges; (picture, mortar mask)."""
    y, x = np.mgrid[0:h, 0:w].astype(float)
    y += spec(seed + 1, w, h, 12, 60, 0.8) * 0.8
    x += spec(seed + 2, w, h, 12, 60, 0.8) * 1.1
    row = np.floor(y / bh).astype(int) % (h // bh)
    shifted = x + (row % 2) * (bw / 2.0) + np.random.default_rng(seed).uniform(-3, 3, h // bh)[row]
    col = np.floor(shifted / bw).astype(int) % (w // bw)
    rng = np.random.default_rng(seed + 3)
    shape = (h // bh, w // bw)
    which = rng.integers(0, len(colours), shape)[row, col]
    tone = rng.normal(0.0, 7.0, shape)[row, col]
    img = np.asarray(colours, float)[which] + tone[..., None]
    fy, fx = np.mod(y, bh), np.mod(shifted, bw)
    edge = np.minimum(np.minimum(fy - mortar, bh - fy), np.minimum(fx - mortar, bw - fx))
    gap = np.clip(0.5 - edge, 0, 1)
    face = _smooth(edge, -0.5, 2.0) * 3.0 + spec(seed + 4, w, h, 24, 100, 0.5) * 0.55
    img = _shade(img, spec(seed + 5, w, h, 16, 100, 0.6) * 8.0)
    img = _mix(img, _shade(_solid(joint, w, h), spec(seed + 6, w, h, 20, 100, 0.4) * 9.0), gap)
    img = _shade(img, relief(face, 11.0))
    return img, gap


def _brick_red(seed=11):
    colours, joint, _ = BRICKS['red']
    return _courses(seed, 32, 16, 3, colours, joint)[0]


def brick(kind):
    colours, joint, seed = BRICKS[kind]
    img = _courses(seed, 32, 16, 2.5, colours, joint)[0]
    img = _age(img, seed + 20, 6.0, 3.0)
    # white bloom where the wall stays wet, and black where soot settles
    img = _mix(img, (172, 164, 146), mask01(spec(seed + 30, SIZE, SIZE, 3, 40, 1.2), 1.4, 1.2) * 0.4)
    img = _mix(img, (38, 32, 28), mask01(spec(seed + 31, SIZE, SIZE, 2, 30, 1.4), 1.1, 1.4) * 0.4)
    img = _streaks(img, seed + 32, 0.3)
    img = _rising_damp(img, seed + 33, 0.16, 0.45, (62, 58, 40))
    return _tga(img)


def blockwork(painted=False):
    """Concrete block, bare or thinly painted."""
    img, gap = _courses(21, 64, 32, 2.5, ((128, 124, 114), (118, 114, 104), (138, 132, 118)), (100, 96, 86))
    if painted:
        img = _mix(img, (158, 148, 126), 0.62 * (1 - gap * 0.4))
    img = _age(img, 22, 9.0, 5.0)
    img = _streaks(img, 23, 0.35)
    img = _rising_damp(img, 24, 0.2, 0.55)
    return _tga(img)


# --- plaster ---------------------------------------------------------------------------------------------
def _plaster_picture(colour, wear, seed, w=SIZE, h=SIZE, upper=False, holes=True):
    """One storey of rendered wall, floor at the bottom.  upper: no dado and no ground dirt."""
    k = max(1, w // SIZE)
    base = np.array(PAINT[colour], float)
    img = _solid(base, w, h)
    y = np.arange(h, dtype=float)[:, None] / h
    if wear == 'fine':                                 # one even coat: no patches, streaks, cracks or damp
        img = _age(_solid(np.clip(base * 1.14 + 8, 0, 255), w, h), seed + 5, 2.0, 2.0)
        img = _shade(img, relief(spec(seed + 9, w, h, 12, 90, 0.9), 1.2))
        if not upper:                                  # a low dressed plinth, a little darker
            plinth = int(h * 0.86)
            img[plinth:] = img[plinth:] * 0.86
            _rect(img, 0, plinth - 2 * k, w, plinth, (232, 226, 210), 0.5)
        return img
    # old coats showing through, and newer patches that do not match
    old = mask01(spec(seed + 1, w, h, 3, 48, 1.5), 1.0, 0.5)
    img = _mix(img, base * 0.62 + (96, 92, 80) * np.array(0.38), old * 0.55)
    fresh = pt.warp(mask01(spec(seed + 2, w, h, 2, 6, 1.5), 1.5, 0.25), spec(seed + 3, w, h, 16, 80, 0.8) * 3 * k,
                    spec(seed + 4, w, h, 16, 80, 0.8) * 3 * k)
    img = _mix(img, np.clip(base * 1.12 + 6, 0, 255), fresh * 0.6)
    img = _age(img, seed + 5, 8.0, 3.5)
    img = _shade(img, relief(spec(seed + 9, w, h, 12, 90, 0.9), 3.2))        # trowel marks
    img = _streaks(img, seed + 10, 0.10 if wear == 'clean' else 0.18)
    if upper:
        y = y * 0 + 0.45                               # damage no worse at the bottom
    if wear == 'clean' and not upper:
        # a darker painted dado, as on most Latin American street fronts
        dado = y > 0.70
        img = np.where(dado[..., None], img * np.array((0.68, 0.66, 0.66)), img)
        _rect(img, 0, int(h * 0.70) - 2 * k, w, int(h * 0.70), (70, 56, 44), 0.6)
        _rect(img, 0, int(h * 0.70), w, int(h * 0.70) + 2 * k, (196, 184, 160), 0.25)
        return _rising_damp(img, seed + 11, 0.14, 0.55)
    if not upper:
        img = _rising_damp(img, seed + 11, 0.30, 0.62)
    if not holes:                                      # paint and stains only
        return img
    img = _cracks(img, seed + 12, 0.55, {'clean': 0.1, 'worn': 0.3, 'wrecked': 0.55}[wear])
    # render fallen away: cement first, then the brick under it
    flakes = spec(seed + 14, w, h, 2, 70, 2.1) + spec(seed + 19, w, h, 16, 90, 0.8) * 0.09 + (y - 0.62) * 1.7
    edge = {'clean': 9.0, 'worn': 1.95, 'wrecked': 1.3}[wear]
    bare = mask01(flakes, edge, 0.12)
    under = _shade(_solid((134, 124, 104), w, h), spec(seed + 15, w, h, 20, 100, 0.5) * 11)
    deep = mask01(flakes, edge + 0.55, 0.12)
    bricks = _courses(seed + 16, 32 * k, 16 * k, 3 * k, BRICKS['red'][0], BRICKS['red'][1], w, h)[0]
    hole = _mix(under, bricks, deep)
    img = _mix(img, hole, bare)
    img = _shade(img, -relief(bare, 34.0) - relief(deep, 30.0))              # holes: shadow under the upper lip
    if wear == 'wrecked':
        img = _mix(img, (40, 35, 30), mask01(spec(seed + 17, w, h, 5, 60, 1.2), 0.9, 1.3) * 0.55)      # soot
        rng = np.random.default_rng(seed + 18)
        halo, core = np.zeros((h, w)), np.zeros((h, w))
        for burst in range(5):                                # bullet scars, in bursts
            cx, cy = rng.uniform(0, w), rng.uniform(h * 0.3, h * 0.8)
            for _ in range(int(rng.integers(3, 8))):
                cx, cy = cx + rng.normal(0, 11 * k), cy + rng.normal(0, 7 * k)
                r = rng.uniform(1.0, 2.8) * k
                pt.line(w, h, [(cx % w, cy)], r * 4.0, halo)
                pt.line(w, h, [(cx % w, cy)], r * 1.5, core)
        jx, jy = spec(seed + 20, w, h, 24, 120, 0.3) * 2.0 * k, spec(seed + 21, w, h, 24, 120, 0.3) * 2.0 * k
        halo, core = pt.warp(halo, jx, jy), pt.warp(core, jx, jy)
        img = _mix(img, (160, 146, 118), halo * 0.7)
        img = _shade(img, -relief(halo, 20.0))
        img = _mix(img, (44, 36, 28), core * 0.9)
    return img


def plaster(colour, wear='worn', variant=0):
    """variant 1: the same paint with other stains and damage, to break up a long wall."""
    return _tga(_plaster_picture(colour, wear, 100 + 7 * list(PAINT).index(colour) + 1000 * variant))


def plaster_upper(colour, wear='worn'):
    """For wall above the first 3 m: the same paint without the dirty foot, so no second floor line appears."""
    return _tga(_plaster_picture(colour, wear, 2100 + 7 * list(PAINT).index(colour), upper=True))


def plaster_smooth(colour, foot=False):
    """A wall with no holes or cracks and faint stains, so that a high, wide one shows no repeating marks.
    foot: the ground storey, the same paint with a little rising damp."""
    img = _plaster_picture(colour, 'worn', 2100 + 7 * list(PAINT).index(colour), upper=True, holes=False)
    mean = img.mean((0, 1))
    # drop the broad blotches (under 8 to a repeat): they are what the eye sees come round again every 3 m
    near = np.hypot(*np.meshgrid(np.fft.fftfreq(img.shape[1]) * img.shape[1], np.fft.fftfreq(img.shape[0]) * img.shape[0]))
    keep = np.clip((near - 5.0) / 6.0, 0.0, 1.0)[..., None]
    img = mean + np.real(np.fft.ifft2(np.fft.fft2(img - mean, axes=(0, 1)) * keep, axes=(0, 1))) * 0.6
    if foot:
        img = _rising_damp(img, 2111, 0.22, 0.4)
    return _tga(img)


# --- concrete and floors ----------------------------------------------------------------------------------
def concrete(kind):
    img = _solid((122, 118, 106))
    img = _age(img, 31, 11.0 if kind != 'plain' else 9.0, 5.0)
    img = _streaks(img, 32, 0.6 if kind == 'stained' else 0.4, colour=(70, 62, 46))
    img = _streaks(img, 33, 0.3, colour=(160, 154, 138), fine=0.6)
    if kind == 'stained':
        img = _mix(img, (80, 70, 50), mask01(spec(34, SIZE, SIZE, 3, 40, 1.4), 0.6, 1.0) * 0.55)
        img = _cracks(img, 36, 0.6, 0.35)
    if kind == 'panels':                                      # board-marked slabs with shutter holes
        img = _shade(img, spec(37, SIZE, SIZE, 2, 90, 0.7, (14.0, 1.0)) * 4)
        for k in (0, 128):
            _rect(img, 0, k, SIZE, k + 2, (62, 58, 50), 0.8)
            _rect(img, 0, k + 2, SIZE, k + 3, (168, 162, 146), 0.6)
            _rect(img, k, 0, k + 2, SIZE, (62, 58, 50), 0.8)
        for x in (20, 108, 148, 236):
            for y in (20, 108, 148, 236):
                pt.put(img, pt.ellipse(SIZE, SIZE, x, y, 3.5, 3.5), (66, 60, 52))
                pt.put(img, pt.ellipse(SIZE, SIZE, x, y + 2, 3.0, 1.5), (164, 158, 142))
                pt.put(img, pt.rect(SIZE, SIZE, x - 1, y + 4, x + 1.5, y + 34), (100, 68, 44), 0.35)
    img = _rising_damp(img, 38, 0.2, 0.5)
    return _tga(img)


def floor_tiles(kind):
    """Cement tiles, one repeat = 2 m."""
    y, x = np.mgrid[0:SIZE, 0:SIZE]
    n = 8
    c = SIZE // n
    i, j = x // c, y // c
    if kind == 'checker':
        img = np.where(((i + j) % 2)[..., None] == 0, np.array((150, 138, 112.0)), np.array((84, 68, 54.0)))
    elif kind == 'red':
        img = _solid((126, 74, 52))
    else:                                                     # 'pattern': four-petal encaustic tile
        u, v = (x % c) / c - 0.5, (y % c) / c - 0.5
        petal = (np.hypot(u - 0.5, v) < 0.42) | (np.hypot(u + 0.5, v) < 0.42) | \
                (np.hypot(u, v - 0.5) < 0.42) | (np.hypot(u, v + 0.5) < 0.42)
        img = np.where(petal[..., None], np.array((94, 80, 66.0)), np.array((154, 140, 112.0)))
        img = np.where((np.abs(u) + np.abs(v) < 0.18)[..., None], np.array((118, 66, 48.0)), img)
    rng = np.random.default_rng(40)
    img = _shade(img, rng.normal(0, 6, (n, n))[j, i])
    img = _age(img, 41, 8.0, 4.0)
    img = np.where((((x % c) < 2) | ((y % c) < 2))[..., None], img * 0.66, img)
    img = _mix(img, (86, 72, 52), mask01(spec(43, SIZE, SIZE, 3, 30, 1.4), 0.9, 1.3) * 0.45)
    img = _cracks(img, 44, 0.5, 0.2)
    return _tga(img)


# --- roofs ------------------------------------------------------------------------------------------------
def roof_tile(old=False):
    """Spanish barrel tiles, seen from above: rows run across, one repeat = 2.5 m."""
    y, x = np.mgrid[0:SIZE, 0:SIZE].astype(float)
    x = x + spec(50, SIZE, SIZE, 6, 30, 1.0) * 1.2
    y = y + spec(55, SIZE, SIZE, 6, 30, 1.0) * 1.0
    cols, rows = 10, 8
    cw = SIZE / cols
    col = np.floor(x / cw).astype(int) % cols
    y = y + np.random.default_rng(56).uniform(-3, 3, cols)[col]
    row = np.floor(y / 32).astype(int) % rows
    round_ = np.sin(np.mod(x, cw) / cw * np.pi)
    lap = np.mod(y, 32) / 32.0
    rng = np.random.default_rng(51)
    colours = np.array(((128, 70, 48), (108, 56, 40), (142, 88, 56), (92, 54, 44), (122, 82, 58)), float)
    img = colours[rng.integers(0, len(colours), (rows, cols))[row, col]]
    img = img * (0.42 + 0.72 * round_ ** 0.7)[..., None]
    img = _shade(img, (lap - 0.5) * 26)
    img = img * np.where(lap > 0.86, 0.5, 1.0)[..., None] + np.where((lap < 0.1)[..., None], 14.0 * round_[..., None], 0)
    img = _age(img, 52, 8.0, 5.0)
    if old:
        img = _mix(img, (84, 84, 56), mask01(spec(53, SIZE, SIZE, 3, 60, 1.2), 0.7, 0.9) * 0.6)
        img = _mix(img, (48, 42, 36), mask01(spec(54, SIZE, SIZE, 3, 40, 1.3), 0.8, 1.0) * 0.55)
    else:
        img = _mix(img, (60, 50, 40), mask01(spec(54, SIZE, SIZE, 3, 40, 1.3), 1.1, 1.0) * 0.4)
    return _tga(img)


def corrugated(kind):
    ribs = np.sin(np.arange(SIZE) * (2 * np.pi * 16 / SIZE))[None, :] * np.ones((SIZE, 1))
    base = {'galv': (112, 112, 106), 'rust': (108, 92, 78), 'red': (112, 58, 46), 'green': (68, 86, 66),
            'blue': (64, 82, 100)}[kind]
    img = _solid(base)
    y = np.arange(SIZE)
    rng = np.random.default_rng(60)
    for row in range(2):                                      # two courses of sheets, none quite like its neighbour
        for n in range(4):
            x0 = n * 64 + row * 32
            tone, warm = rng.normal(0, 9), rng.normal(0, 5)
            xs = np.arange(x0, x0 + 64) % SIZE
            img[row * 128:(row + 1) * 128, xs] += np.array((tone + warm, tone, tone - warm))
            img[row * 128:(row + 1) * 128, xs[:2]] *= 0.6
    img = _age(img, 61, 9.0, 5.0)
    amount = {'galv': 0.55, 'rust': 0.95, 'red': 0.55, 'green': 0.55, 'blue': 0.55}[kind]
    patch = mask01(spec(63, SIZE, SIZE, 2, 50, 1.4) + spec(64, SIZE, SIZE, 8, 80, 0.6, (1.0, 6.0)) * 0.6,
                   0.45 if kind == 'rust' else 0.9, 0.9)
    rust = _age(_solid((112, 66, 40)), 65, 14.0, 9.0)
    img = _mix(img, rust, patch * amount)
    img = _streaks(img, 66, 0.45, colour=(96, 56, 34))
    img = _shade(img, ribs * 26 + np.roll(ribs, 3, 1) * 6)
    for row in (0, 128):                                      # the lap between courses, and its nails
        _rect(img, 0, row, SIZE, row + 3, (34, 30, 24), 0.7)
        _rect(img, 0, row + 3, SIZE, row + 4, (176, 168, 148), 0.35)
        for x in range(4, SIZE, 32):
            pt.put(img, pt.ellipse(SIZE, SIZE, x, row + 10, 2.2, 2.2), (44, 36, 28))
            pt.put(img, pt.rect(SIZE, SIZE, x - 1, row + 12, x + 1, row + 40), (110, 62, 34), 0.4)
    del y
    return _tga(img)


def tar_roof():
    img = _age(_solid((86, 82, 74)), 71, 10.0, 9.0)
    img = _mix(img, (54, 50, 44), mask01(spec(73, SIZE, SIZE, 2, 30, 1.5), 0.8, 0.5) * 0.55)
    img = _mix(img, (132, 120, 96), mask01(spec(74, SIZE, SIZE, 3, 40, 1.3), 1.0, 1.2) * 0.35)
    for k in (0, 128):
        _rect(img, 0, k, SIZE, k + 3, (44, 40, 34), 0.8)
        _rect(img, 0, k + 3, SIZE, k + 5, (120, 114, 100), 0.4)
    return _tga(img)


# --- ground -----------------------------------------------------------------------------------------------
def _asphalt_picture(seed=81, cracked=False):
    img = _age(_solid((86, 84, 77)), seed, 7.0, 8.0)
    img = _shade(img, mask01(spec(seed + 20, SIZE, SIZE, 60, 127, 0.0), 1.6, 0.6) * 34)        # pale chips
    img = _mix(img, (112, 100, 80), mask01(spec(seed + 2, SIZE, SIZE, 2, 30, 1.6), 0.7, 2.2) * 0.32)      # dust
    img = _mix(img, (58, 55, 49), mask01(spec(seed + 8, SIZE, SIZE, 2, 20, 1.5), 1.7, 0.3) * 0.4)         # patches
    img = _cracks(img, seed + 3, 0.95 if cracked else 0.5, 0.75 if cracked else 0.25, 0.07)
    if cracked:
        img = _cracks(img, seed + 6, 0.8, 0.5, 0.06)
        holes = mask01(spec(seed + 9, SIZE, SIZE, 3, 60, 1.4), 2.4, 0.15)
        img = _mix(img, _age(_solid((112, 94, 68)), seed + 10, 12.0, 14.0), holes)
        img = _shade(img, -relief(holes, 30.0))
    return img


def asphalt(kind):
    """'plain', 'cracked', 'line' (dashed yellow along the texture's left edge: a centre line),
    'zebra' (crossing stripes running along v)."""
    img = _asphalt_picture(cracked=kind == 'cracked')
    worn = mask01(spec(89, SIZE, SIZE, 6, 90, 0.8), -0.5, 1.4) * 0.85
    if kind == 'line':
        # column 0 is the middle of the road: build.road_surface and street() put u = 0 there
        for x0, x1 in ((0, 4), (SIZE - 4, SIZE)):
            for y0 in (16, 144):
                img[y0:y0 + 80, x0:x1] = _mix(img[y0:y0 + 80, x0:x1], (170, 138, 62), worn[y0:y0 + 80, x0:x1])
    if kind == 'zebra':
        for x0 in range(16, SIZE, 64):
            img[:, x0:x0 + 32] = _mix(img[:, x0:x0 + 32], (162, 156, 138), worn[:, x0:x0 + 32] * 0.9)
    return _tga(img)


def sidewalk(kind):
    """Paving for one 2 m repeat.  'slabs' poured concrete squares, 'brick' pavers."""
    if kind == 'brick':
        img = _courses(91, 32, 16, 1.5, ((118, 96, 80), (108, 88, 74), (126, 106, 86), (104, 90, 78)),
                       (100, 90, 72))[0]
        img = img * 0.5 + pt.blur(img[..., 0], 1.0)[..., None] * np.array((0.5, 0.44, 0.38)) + 2
        img = _age(img, 92, 9.0, 4.0)
    else:
        img = _age(_solid((122, 116, 102)), 93, 8.0, 7.0)
        rng = np.random.default_rng(94)
        y, x = np.mgrid[0:SIZE, 0:SIZE]
        img = _shade(img, rng.normal(0, 6, (2, 2))[y // 128, x // 128])
        for k in (0, 128):
            for x0, y0, x1, y1 in ((0, k, SIZE, k + 2), (k, 0, k + 2, SIZE)):
                _rect(img, x0, y0, x1, y1, (62, 56, 44), 0.85)
            _rect(img, 0, k + 2, SIZE, k + 3, (160, 152, 132), 0.6)
        img = _cracks(img, 95, 0.85, 0.35, 0.06)
    img = _mix(img, (84, 72, 52), mask01(spec(96, SIZE, SIZE, 3, 30, 1.5), 0.8, 1.4) * 0.45)
    for k in range(34):                                                      # gum, grit, spots
        r = np.random.default_rng(970 + k)
        pt.put(img, pt.ellipse(SIZE, SIZE, r.uniform(4, 252), r.uniform(4, 252), r.uniform(1, 2.6), r.uniform(1, 2.6)),
               (58, 52, 42), r.uniform(0.3, 0.7))
    return _tga(img)


def kerb():
    img = _age(_solid((136, 130, 116)), 96, 9.0, 6.0)
    img = _streaks(img, 98, 0.35)
    for k in range(0, SIZE, 64):
        _rect(img, k, 0, k + 2, SIZE, (70, 64, 52), 0.8)
        _rect(img, k + 2, 0, k + 3, SIZE, (170, 162, 142), 0.5)
    return _tga(img)


def cobbles():
    """Rounded setts, one repeat = 2 m."""
    n, c = 10, SIZE / 10
    rng = np.random.default_rng(101)
    jitter = rng.uniform(-0.25, 0.25, (n, n, 2))
    tone = rng.normal(0, 9, (n, n))
    y, x = np.mgrid[0:SIZE, 0:SIZE].astype(float)
    x = x + spec(103, SIZE, SIZE, 14, 50, 0.8) * 1.4
    y = y + spec(104, SIZE, SIZE, 14, 50, 0.8) * 1.4
    best, second, which = np.full(x.shape, 1e9), np.full(x.shape, 1e9), np.zeros(x.shape)
    for j in range(n):
        for i in range(n):
            cx, cy = (i + 0.5 + jitter[j, i, 0]) * c, (j + 0.5 + jitter[j, i, 1]) * c
            dx = (x - cx + SIZE / 2) % SIZE - SIZE / 2
            dy = (y - cy + SIZE / 2) % SIZE - SIZE / 2
            d = np.hypot(dx, dy)
            nearer = d < best
            second = np.where(nearer, best, np.minimum(second, d))
            which = np.where(nearer, tone[j, i], which)
            best = np.minimum(best, d)
    edge = second - best
    dome = np.sqrt(np.clip(edge / 9.0, 0, 1))
    img = _shade(_solid((116, 108, 94)), which + relief(dome * 4 + spec(105, SIZE, SIZE, 20, 90, 0.7) * 0.6, 11.0))
    img = _age(img, 102, 7.0, 6.0)
    img = _mix(img, (84, 72, 52), _smooth(3.6 - edge, 0.0, 2.5) * 0.9)
    img = _mix(img, (104, 90, 66), mask01(spec(106, SIZE, SIZE, 2, 20, 1.5), 1.0, 1.4) * 0.4)
    return _tga(img)


def rubble(kind='masonry'):
    """Broken brick, plaster and grit, for heaps and the floors of ruins."""
    img = _age(_solid((100, 88, 70)), 111, 14.0, 12.0)
    rng = np.random.default_rng(113)
    y, x = np.mgrid[0:SIZE, 0:SIZE].astype(float)
    x, y = x + spec(115, SIZE, SIZE, 14, 60, 0.8) * 1.6, y + spec(116, SIZE, SIZE, 14, 60, 0.8) * 1.6
    colours = [(132, 76, 54), (156, 142, 118), (122, 118, 106), (92, 66, 50), (168, 158, 136)]
    if kind == 'burnt':
        colours = [(62, 48, 40), (84, 78, 68), (40, 36, 32), (96, 68, 50)]
        img *= 0.6
    for _ in range(330):
        cx, cy = rng.uniform(0, SIZE, 2)
        a = rng.uniform(0, np.pi)
        big = rng.random() < 0.06
        hx, hy = rng.uniform(4, 11) * (1.8 if big else 1), rng.uniform(2.5, 6) * (1.6 if big else 1)
        dx = (x - cx + SIZE / 2) % SIZE - SIZE / 2
        dy = (y - cy + SIZE / 2) % SIZE - SIZE / 2
        u, v = dx * np.cos(a) + dy * np.sin(a), -dx * np.sin(a) + dy * np.cos(a)
        shadow = (np.abs(u - 2.5) < hx) & (np.abs(v - 3) < hy)
        img[shadow] *= 0.66
        piece = (np.abs(u) / hx + np.abs(v) / hy < 1.45) & (np.abs(u) < hx) & (np.abs(v) < hy)
        img[piece] = np.array(colours[rng.integers(len(colours))], float) + rng.normal(0, 8)
        img[piece & (v < -hy * 0.45)] += 16
    img = _shade(img, spec(114, SIZE, SIZE, 24, 120, 0.4) * 9)
    return _tga(img)


# --- wood, metalwork, cloth ---------------------------------------------------------------------------------
def _timber(seed, colour, plank=32, weather=0.6):
    """Planks running across.  The paint or stain is weathered back to grey wood in places."""
    y, x = np.mgrid[0:SIZE, 0:SIZE]
    row = y // plank
    count = SIZE // plank
    rng = np.random.default_rng(seed)
    wave = spec(seed + 1, SIZE, SIZE, 2, 12, 1.5, (4.0, 1.0)) * 2.2
    grain = pt.warp(spec(seed + 2, SIZE, SIZE, 3, 110, 0.6, (18.0, 1.0)), 0 * wave, wave)
    img = _shade(_solid(colour), rng.normal(0, 9, count)[row] + grain * 13)
    bare = mask01(spec(seed + 3, SIZE, SIZE, 3, 80, 1.0, (5.0, 1.0)) + grain * 0.4, 1.5 - weather, 0.7)
    img = _mix(img, _shade(_solid((112, 102, 86)), grain * 17), bare * 0.8)
    for _ in range(count * 2):                                       # knots
        kx, ky = rng.uniform(0, SIZE), (rng.integers(count) + rng.uniform(0.25, 0.75)) * plank
        pt.put(img, pt.ellipse(SIZE, SIZE, kx, ky, rng.uniform(4, 8), rng.uniform(2, 3.5)), (52, 38, 26), 0.7)
        pt.put(img, pt.ellipse(SIZE, SIZE, kx, ky, 2.0, 1.2), (30, 22, 16), 0.9)
    edge = (y % plank)
    img = np.where((edge < 2)[..., None], img * 0.42, img)
    img = np.where((edge == 2)[..., None], img + 22, img)
    img = np.where((edge >= plank - 3)[..., None], img * 0.82, img)
    for k in range(count):
        x0 = (k * 97 + 30) % SIZE
        _rect(img, x0, k * plank, x0 + 2, (k + 1) * plank, (36, 26, 18), 0.75)
        for nx in (x0 - 7, x0 + 9):
            for ny in (k * plank + plank * 0.28, k * plank + plank * 0.72):
                pt.put(img, pt.ellipse(SIZE, SIZE, nx % SIZE, ny, 1.8, 1.8), (40, 32, 26))
                pt.put(img, pt.rect(SIZE, SIZE, nx % SIZE - 1, ny + 2, nx % SIZE + 1, ny + 12), (106, 62, 36), 0.45)
    img = _age(img, seed + 4, 7.0, 3.0)
    return _streaks(img, seed + 5, 0.25)


def shutters(colour):
    """Louvred wooden shutter or door leaf pair; one repeat = one opening.  Not for tiling."""
    base = np.array(JOINERY[colour], float) * 1.12
    img = _age(_solid(base), 121, 9.0, 3.0)
    for x0, x1 in ((14, SIZE // 2 - 8), (SIZE // 2 + 8, SIZE - 14)):
        for y0, y1 in ((16, SIZE // 2 - 7), (SIZE // 2 + 9, SIZE - 16)):
            for y in range(y0, y1 - 6, 12):                          # slats: lit edge, face, gap
                _rect(img, x0, y, x1, y + 3, (190, 176, 144), 0.15)
                _rect(img, x0, y + 7, x1, y + 12, (16, 12, 10), 0.48)
            _rect(img, x0, y0, x1, y0 + 5, (10, 8, 6), 0.45)
            _rect(img, x0, y0, x0 + 3, y1, (10, 8, 6), 0.3)
    for x in (13, SIZE // 2 + 7):
        _rect(img, x, 0, x + 1, SIZE, (20, 14, 10), 0.6)
    _rect(img, SIZE // 2 - 2, 0, SIZE // 2 + 1, SIZE, (20, 16, 12))
    for y in (26, SIZE - 40):                                          # hinges and their rust
        for x in (1, SIZE - 25):
            _rect(img, x, y, x + 24, y + 8, (44, 38, 34))
            pt.put(img, pt.rect(SIZE, SIZE, x + 4, y + 8, x + 9, y + 34), (112, 64, 36), 0.4)
    peel = mask01(spec(123, SIZE, SIZE, 4, 90, 1.0, (1.0, 2.5)), 1.35, 0.25)
    img = _mix(img, _shade(_solid((122, 108, 86)), spec(124, SIZE, SIZE, 8, 110, 0.6, (1.0, 8.0)) * 14), peel * 0.85)
    img = _streaks(img, 125, 0.35)
    img = _rising_damp(img, 126, 0.16, 0.5)
    return _tga(img)


def roller():
    """A steel roller shutter, pulled down, with the dirt of years.  No lettering: it repeats, and some faces mirror it."""
    slat = (np.arange(SIZE) % 14)[:, None] * np.ones((1, SIZE))
    img = _age(_solid((112, 114, 108)), 131, 10.0, 3.0)
    img = _shade(img, np.where(slat < 7, 20 - slat * 2.5, 2 - (slat - 7) * 4.5))
    img = np.where((slat < 1.5)[..., None], img * 0.5, img)
    img = _streaks(img, 132, 0.45)
    img = _mix(img, (108, 68, 42), mask01(spec(133, SIZE, SIZE, 3, 70, 1.1)
                                          + np.arange(SIZE)[:, None] / SIZE * 1.6, 2.1, 0.8) * 0.75)
    for x in (0, SIZE - 8):                                            # guides
        _rect(img, x, 0, x + 8, SIZE, (58, 56, 50))
    _rect(img, 0, SIZE - 16, SIZE, SIZE - 6, (66, 64, 56))
    _rect(img, 0, SIZE - 17, SIZE, SIZE - 16, (160, 156, 140), 0.7)
    _rect(img, SIZE // 2 - 18, SIZE - 26, SIZE // 2 + 18, SIZE - 18, (40, 36, 30))
    img = _rising_damp(img, 135, 0.14, 0.55)
    return _tga(img)


def iron():
    """Painted wrought iron: dark metal for railings, gates and grilles."""
    img = _age(_solid((52, 49, 46)), 141, 9.0, 4.0)
    img = _mix(img, (104, 62, 40), mask01(spec(143, SIZE, SIZE, 4, 90, 1.0), 0.8, 0.8) * 0.65)
    img = _shade(img, relief(spec(144, SIZE, SIZE, 8, 60, 0.9), 3.0))
    return _tga(img)


def paint_metal(colour):
    base = {'red': (120, 56, 44), 'yellow': (166, 130, 50), 'blue': (54, 76, 106), 'green': (60, 88, 66),
            'white': (130, 126, 112)}[colour]
    img = _age(_solid(base), 151, 9.0, 3.5)
    img = _shade(img, relief(spec(154, SIZE, SIZE, 3, 40, 1.4), 3.0))        # dents
    chips = spec(153, SIZE, SIZE, 4, 100, 0.9)
    img = _mix(img, (172, 160, 134), mask01(chips, 1.25, 0.15) * 0.45)       # primer at the chip's rim
    img = _mix(img, _age(_solid((100, 60, 38)), 155, 14.0, 8.0), mask01(chips, 1.6, 0.2) * 0.9)
    img = _streaks(img, 156, 0.4, colour=(98, 62, 40))
    img = _rising_damp(img, 157, 0.14, 0.45)
    return _tga(img)


def wood(colour='bare'):
    base = {'bare': (118, 94, 66), 'dark': (80, 60, 42), 'green': (78, 96, 72), 'blue': (72, 92, 108)}[colour]
    return _tga(_timber(161 + 7 * sorted(('bare', 'dark', 'green', 'blue')).index(colour), base,
                        weather=0.85 if colour == 'bare' else 0.55))


def awning(colour):
    """Striped canvas; stripes run down the slope, eight to a repeat."""
    a = {'red': (132, 48, 38), 'blue': (48, 70, 102), 'green': (54, 86, 62), 'yellow': (160, 122, 50)}[colour]
    x = np.arange(SIZE)[None, :] * np.ones((SIZE, 1))
    y = np.arange(SIZE, dtype=float)[:, None] / SIZE
    img = np.where((((x // 32) % 2) == 0)[..., None], np.array(a, float), np.array((142, 128, 102.0)))
    img = _age(img, 171, 9.0, 5.0)
    weave = ((x.astype(int) + (y * SIZE).astype(int)) % 3 < 1) * 7.0
    img = _shade(img, weave + np.sin(x * np.pi / 32) * 9 + relief(spec(172, SIZE, SIZE, 3, 24, 1.4, (1.0, 4.0)), 7.0))
    img = _mix(img, (88, 74, 52), mask01(spec(173, SIZE, SIZE, 2, 50, 1.4), 0.6, 1.4) * 0.55)
    img = _streaks(img, 174, 0.35)
    return _tga(img)


def goods():
    """Shelves of bottles, tins and boxes, for counters, stalls and kiosks."""
    img = _shade(_solid((60, 44, 30)), spec(181, SIZE, SIZE, 4, 100, 0.7, (8.0, 1.0)) * 6)
    rng = np.random.default_rng(182)
    colours = [(124, 52, 40), (60, 92, 62), (150, 118, 54), (58, 76, 108), (150, 140, 116), (98, 64, 38),
               (112, 96, 70)]
    for row in range(4):
        x, floor = 2, row * 64 + 59
        while x < SIZE - 8:
            w, h = int(rng.integers(7, 19)), int(rng.integers(18, 48))
            c = np.array(colours[rng.integers(len(colours))], float)
            _rect(img, x + w, floor - h + 4, x + w + 4, floor, (18, 12, 8), 0.65)
            if rng.random() < 0.4:                                     # a bottle
                pt.put(img, pt.rect(SIZE, SIZE, x, floor - h * 0.65, x + min(w, 11), floor, 3), c)
                pt.put(img, pt.rect(SIZE, SIZE, x + 3, floor - h, x + min(w, 11) - 3, floor - h * 0.6, 1), c * 0.8)
            else:
                _rect(img, x, floor - h, x + w, floor, c)
                _rect(img, x, floor - h, x + w, floor - h + 2, c + 40)
            _rect(img, x + 1, floor - h // 2 - 4, x + min(w, 11) - 1, floor - h // 2 + 3, (168, 156, 128), 0.85)
            _rect(img, x + 2, floor - h // 2 - 1, x + min(w, 11) - 2, floor - h // 2 + 1, c * 0.7)
            _rect(img, x + 1, floor - int(h * 0.6), x + 3, floor - 2, c + 50, 0.7)
            x += w + int(rng.integers(2, 6))
        _rect(img, 0, floor, SIZE, floor + 5, (108, 80, 52))
        _rect(img, 0, floor, SIZE, floor + 1, (170, 140, 100))
        _rect(img, 0, floor + 5, SIZE, floor + 12, (16, 10, 6), 0.55)
    img = _age(img, 183, 7.0, 3.0) * 0.82 + 11
    return _tga(img)


# --- facades: one repeat is one bay, 3 m wide, and one storey, 3 m high -----------------------------------
# Drawn at twice the size and shrunk, so mouldings and louvres come out soft as in a photograph.
FACADES = ('windows', 'balcony', 'office', 'boarded', 'burnt', 'shopfront')
_F = 512
_STONE = (150, 140, 116)


def _shadow(img, x0, y0, x1, y1, drop=16, strength=0.5):
    """The shadow a projecting piece casts on the wall under it."""
    if drop > 0:
        m = pt.rect(_F, _F, x0 + 6, y1, x1 + 6, y1 + drop)
        fade = np.clip(1.0 - (np.arange(_F)[:, None] - y1) / float(drop), 0, 1)
        img[:] = _mix(img, (22, 18, 14), m * fade * strength)


def _ledge(img, x0, y0, x1, y1, seed, colour=_STONE, drop=18):
    """A moulding or sill: lit on top, dark beneath, dirty."""
    _shadow(img, x0, y0, x1, y1, drop)
    h = y1 - y0
    for k in range(int(h)):
        t = k / max(h - 1, 1)
        light = 1.24 if t < 0.22 else 1.0 if t < 0.62 else 0.66
        _rect(img, x0, y0 + k, x1, y0 + k + 1, np.array(colour, float) * light)
    y, x = int(y0), slice(max(0, int(x0)), min(_F, int(x1)))
    img[y:int(y1), x] += spec(seed, _F, _F, 8, 120, 0.8)[y:int(y1), x][..., None] * 9


def _drips(img, x0, x1, y, seed, depth=120, strength=0.5):
    """Dark tails below the ends of a sill."""
    n = spec(seed, _F, _F, 20, 120, 0.3, (1.0, 14.0))
    yy = np.arange(_F, dtype=float)[:, None]
    xx = np.arange(_F, dtype=float)[None, :]
    ends = np.clip(1.0 - np.minimum(np.abs(xx - x0 - 8), np.abs(xx - x1 + 8)) / 26.0, 0, 1)
    inside = ((xx > x0) & (xx < x1)) * 0.45
    fade = np.clip(1.0 - (yy - y) / depth, 0, 1) * (yy >= y)
    img[:] = _mix(img, (58, 50, 38), fade * np.maximum(ends, inside) * mask01(n, -0.1, 1.6) * strength)


def _pane(img, x0, y0, x1, y1, seed, curtain=None):
    """Glass seen from the street: dark within, sky at the top, a curtain sometimes."""
    w, h = x1 - x0, y1 - y0
    if w <= 2 or h <= 2:
        return
    g = _solid((34, 40, 42), w, h) + np.linspace(34, -8, h)[:, None, None]
    yy, xx = np.mgrid[0:h, 0:w]
    g += (((xx + yy * 0.7 + seed * 37) % 190) < 46)[..., None] * 12.0
    g += spec(seed, _F, _F, 3, 40, 1.4)[:h, :w, None] * 5.0
    if curtain is not None:
        fold = np.sin(xx / 6.5 + np.sin(yy / 40.0)) * 15
        hang = xx < w * (0.55 - 0.28 * np.sin(yy / h * 2.2))
        g = np.where(hang[..., None], np.array(curtain, float) * 0.72 + fold[..., None], g)
    img[y0:y1, x0:x1] = g


def _window(img, x0, y0, x1, y1, seed, frame=(150, 138, 112), curtain=None, surround=True, arched=False):
    """A casement window in a moulded stone surround, with sill."""
    k = 2
    if surround:
        _ledge(img, x0 - 26, y0 - 40, x1 + 26, y0 - 18, seed + 1, drop=10)            # the hood moulding
        _rect(img, x0 - 18, y0 - 18, x1 + 18, y1 + 4, _STONE)
        _rect(img, x0 - 18, y0 - 18, x0 - 14, y1 + 4, (190, 180, 152), 0.7)
        _rect(img, x1 + 14, y0 - 18, x1 + 18, y1 + 4, (70, 62, 48), 0.7)
    _rect(img, x0 - 5, y0 - 5, x1 + 5, y1 + 5, (44, 38, 30))                           # reveal
    mx, ty = (x0 + x1) // 2, y0 + (y1 - y0) // 3
    _rect(img, x0, y0, x1, y1, frame)
    _pane(img, x0 + 6 * k, y0 + 6 * k, mx - 3 * k, ty - 3 * k, seed)
    _pane(img, mx + 3 * k, y0 + 6 * k, x1 - 6 * k, ty - 3 * k, seed + 1)
    _pane(img, x0 + 6 * k, ty + 3 * k, mx - 3 * k, y1 - 6 * k, seed + 2, curtain)
    _pane(img, mx + 3 * k, ty + 3 * k, x1 - 6 * k, y1 - 6 * k, seed + 3)
    _rect(img, x0, y0, x1, y0 + 12, (16, 12, 10), 0.55)                                 # the lintel's shadow
    _rect(img, x0, y0, x0 + 7, y1, (16, 12, 10), 0.35)
    _rect(img, mx - 1, y0 + 12, mx + 1, y1 - 8, (40, 34, 28), 0.7)
    if arched:
        for t in range(0, x1 - x0 + 37):
            x = x0 - 18 + t
            lift = int(34 * (1 - np.sqrt(max(0.0, 1 - ((t - (x1 - x0 + 36) / 2) / ((x1 - x0 + 36) / 2)) ** 2))))
            _rect(img, x, y0 - 18, x + 1, y0 - 18 + lift + 4, _STONE)
    _ledge(img, x0 - 28, y1 + 4, x1 + 28, y1 + 26, seed + 2)
    _drips(img, x0 - 28, x1 + 28, y1 + 30, seed + 3, 110, 0.5)


def _leaf(img, x0, y0, x1, y1, colour, seed, hang=0):
    """One open louvred shutter; hang: how far it has dropped on a broken hinge."""
    m = pt.poly(_F, _F, [(x0, y0), (x1, y0 + hang), (x1, y1 + hang), (x0, y1)])
    shadow = np.roll(m, (9, 9), (0, 1))
    img[:] = _mix(img, (20, 16, 12), shadow * 0.4)
    face = _age(_solid(colour, _F, _F), seed, 10.0, 3.0)
    yy, xx = np.mgrid[0:_F, 0:_F]
    slat = np.mod(yy - y0 - (xx - x0) * hang / max(x1 - x0, 1), 20)
    face = _shade(face, np.where(slat < 5, 26.0, np.where(slat > 12, -30.0, 0.0)))
    stile = (xx < x0 + 8) | (xx > x1 - 9) | (yy < y0 + 12) | (yy > y1 + hang - 14) | (np.abs(yy - (y0 + y1) / 2) < 7)
    face = np.where(stile[..., None], _shade(_solid(colour, _F, _F), 4.0), face)
    face = _mix(face, (120, 106, 84), mask01(spec(seed + 1, _F, _F, 4, 90, 1.0, (1.0, 3.0)), 1.3, 0.3) * 0.8)
    img[:] = _mix(img, face, m)


def facade(style, colour='cream', variant=0, fine=False):
    """A painted storey for upper floors and blocks nobody enters.  The floor is the bottom edge.
    fine: freshly painted, for a well-kept quarter."""
    return _tga(_facade_picture(style, colour, variant, fine))


_WIDE = {            # the four bays of a wide facade: top left, top right, bottom left, bottom right
    'windows': (('windows', 0), ('balcony', 1), ('windows', 2), ('windows', 1)),
    'balcony': (('balcony', 0), ('windows', 1), ('windows', 3), ('balcony', 2)),
    'office': (('office', 0), ('office', 1), ('office', 2), ('office', 3)),
    'boarded': (('boarded', 0), ('windows', 1), ('boarded', 1), ('boarded', 2)),
    'burnt': (('burnt', 0), ('burnt', 1), ('boarded', 2), ('burnt', 2)),
    'shopfront': (('shopfront', 0), ('shopfront', 1), ('shopfront', 2), ('windows', 1)),
}


def facade_wide(style, colour, fine=False):
    """Two bays by two storeys, no two alike (6 x 6 m): for long walls, where one bay repeated is plain to see."""
    a, b, c, d = (_facade_picture(s, colour, v, fine) for s, v in _WIDE[style])
    return _tga(np.concatenate([np.concatenate([a, b], 1), np.concatenate([c, d], 1)], 0))


def _facade_picture(style, colour, variant, fine=False):
    seed = 200 + 13 * list(PAINT).index(colour) + FACADES.index(style) + 1000 * variant
    wear = {'burnt': 'wrecked'}.get(style, 'fine' if fine else 'worn')
    img = _plaster_picture(colour, wear, seed, _F, _F) * 1.14 + 11      # upper walls catch more sun than the street
    rng = np.random.default_rng(seed)
    joinery = JOINERY[list(JOINERY)[(list(PAINT).index(colour) + variant) % 4]]
    curtains = ((150, 138, 112), (120, 70, 54), (96, 108, 86), None, None)
    curtain = curtains[int(rng.integers(len(curtains)))]
    arched = (list(PAINT).index(colour) + variant) % 3 == 1
    if style == 'windows':
        _window(img, 178, 130, 334, 376, seed, curtain=curtain, arched=arched)
        _leaf(img, 90, 122, 160, 384, joinery, seed + 5)
        _leaf(img, 352, 122, 422, 384, joinery, seed + 6, int(rng.integers(0, 3)) * 9)
    elif style == 'balcony':
        _window(img, 162, 114, 350, 452, seed, curtain=curtain, arched=arched)
        _leaf(img, 92, 108, 146, 448, joinery, seed + 5)
        _leaf(img, 366, 108, 420, 448, joinery, seed + 6)
        _ledge(img, 52, 448, 460, 484, seed + 7, drop=28)
        for bx in (84, 250, 416):                                        # brackets
            _rect(img, bx, 484, bx + 14, 510, (110, 102, 84))
            _rect(img, bx + 10, 484, bx + 14, 510, (50, 44, 34))
        iron_ = np.zeros((_F, _F))
        pt.line(_F, _F, [(64, 318), (448, 318)], 11, iron_)
        pt.line(_F, _F, [(68, 430), (444, 430)], 6, iron_)
        for x in range(70, 448, 27):
            pt.line(_F, _F, [(x, 318), (x, 448)], 6, iron_)
        for x in range(84, 430, 54):                                     # scrolls between the bars
            pt.line(_F, _F, pt.arc(x, 374, 10, 22, 0, 360, 20), 4, iron_)
        img = _mix(img, (20, 16, 12), np.roll(iron_, (12, 10), (0, 1)) * 0.35)
        img = _mix(img, (40, 37, 34), iron_)
        img = _mix(img, (128, 120, 104), np.roll(iron_, -2, 0) * (1 - iron_) * 0.4)
    elif style == 'office':
        _ledge(img, 0, 66, _F, 100, seed + 1)
        _rect(img, 0, 100, _F, 396, (118, 112, 98))
        for n, x0 in enumerate((28, 284)):
            _window(img, x0, 122, x0 + 200, 372, seed + n * 7, frame=(122, 120, 108), surround=False,
                    curtain=(146, 140, 122) if (n + seed) % 3 == 0 else None)
        for x0 in (0, 248, 500):
            _rect(img, x0, 100, x0 + 12 if x0 else 14, 396, (134, 126, 108))
        _ledge(img, 0, 396, _F, 424, seed + 2)
        if seed % 2 == 0:                                                # an air conditioner
            _shadow(img, 300, 300, 440, 376, 40)
            _rect(img, 300, 300, 440, 376, (150, 146, 130))
            for yy in range(310, 370, 9):
                _rect(img, 310, yy, 402, yy + 4, (60, 58, 50))
            _rect(img, 414, 312, 432, 364, (88, 86, 76))
            _drips(img, 300, 440, 376, seed + 9, 130, 0.7)
    elif style == 'boarded':
        _ledge(img, 140, 92, 372, 114, seed + 1, drop=10)
        _rect(img, 160, 114, 352, 396, _STONE)
        _rect(img, 176, 128, 336, 376, (28, 22, 18))
        boards = _timber(seed + 2, (104, 82, 56), 32, 0.9)
        y = 140
        for n in range(5):
            tilt, x0, x1 = rng.uniform(-22, 22), 152 + rng.integers(-8, 12), 360 + rng.integers(-12, 8)
            m = pt.poly(_F, _F, [(x0, y - tilt / 2), (x1, y + tilt / 2), (x1, y + tilt / 2 + 36), (x0, y - tilt / 2 + 36)])
            img = _mix(img, (16, 12, 8), np.roll(m, (10, 6), (0, 1)) * 0.5)
            img = _mix(img, np.tile(boards, (2, 2, 1)), m)
            for nx in (x0 + 12, x1 - 14):
                pt.put(img, pt.ellipse(_F, _F, nx, y + 18 + (tilt / 2 if nx > 250 else -tilt / 2), 4, 4), (36, 30, 24))
            y += 48 + int(rng.integers(-4, 6))
        _ledge(img, 140, 396, 372, 418, seed + 3)
        _drips(img, 140, 372, 422, seed + 4, 90, 0.5)
    elif style == 'burnt':
        yy, xx = np.mgrid[0:_F, 0:_F]
        flame = 1.0 - np.hypot((xx - 256) / 170.0, (yy - 110) / 210.0) + spec(seed + 1, _F, _F, 4, 90, 1.4) * 0.3
        _rect(img, 160, 114, 352, 396, (104, 90, 72))
        _rect(img, 176, 128, 336, 390, (14, 11, 9))
        for x0, y0, x1, y1 in ((176, 128, 192, 260), (250, 280, 262, 390), (176, 300, 300, 312)):
            m = pt.poly(_F, _F, [(x0, y0), (x1, y0 + 8), (x1 - 4, y1), (x0 + 2, y1 - 6)])
            img = _mix(img, (50, 40, 32), m)
        smoke = _smooth(flame, 0.0, 0.85) * (1 - pt.rect(_F, _F, 176, 128, 336, 390))
        img = _mix(img, (24, 20, 18), smoke * 0.9)
        _ledge(img, 144, 396, 368, 418, seed + 3, (70, 62, 52))
    elif style == 'shopfront':
        _ledge(img, 16, 52, 496, 96, seed + 1, drop=14)                   # cornice over the sign band
        _rect(img, 36, 96, 476, _F, (116, 106, 88))
        slat = (np.arange(_F) % 24)[:, None] * np.ones((1, _F))
        body = _age(_solid((100, 104, 98), _F, _F), seed + 2, 12.0, 3.0)
        body = _shade(body, np.where(slat < 12, 18 - slat * 1.5, -(slat - 12) * 2.4))
        body = np.where((slat < 2)[..., None], body * 0.5, body)
        if not fine:                                                      # streaks and rust on the shutter
            body = _streaks(body, seed + 3, 0.5)
            body = _mix(body, (108, 68, 42), mask01(spec(seed + 4, _F, _F, 3, 80, 1.1)
                                                    + np.arange(_F)[:, None] / _F * 2.0, 2.4, 0.9) * 0.7)
        img[108:_F, 52:460] = body[108:_F, 52:460]
        _rect(img, 52, 108, 460, 128, (20, 16, 12), 0.6)
        for x0 in (44, 460):
            _rect(img, x0, 108, x0 + 8, _F, (52, 48, 40))
        _rect(img, 52, 478, 460, 492, (58, 54, 46))
        _rect(img, 220, 462, 292, 476, (40, 36, 30))
        if not fine:
            img = _rising_damp(img, seed + 6, 0.1, 0.6)
    _ledge(img, -8, 0, _F + 8, 26, seed + 90, drop=26)                    # the string course between storeys
    if not fine:
        _drips(img, -40, _F + 40, 28, seed + 91, 120, 0.32)
    return pt.half(img)


def lamp_glass(lit):
    """The glass of a lamp.  Working lamps: clear, pale glass with a soft highlight, which the light map turns bright
    while the lamp is on; unlit: dull and dirty, for dead or broken lamps."""
    y, x = np.mgrid[0:SIZE, 0:SIZE] / SIZE - 0.5
    if not lit:
        return _tga(_age(_solid((74, 80, 78)), 171, 12.0, 5.0))
    glow = np.clip(1.0 - np.hypot(x, y) * 1.6, 0, 1)
    return _tga(_mix(_solid((138, 150, 148)), (206, 208, 196), glow))


# --- names ------------------------------------------------------------------------------------------------
MAKERS = {}                  # texture name -> maker
NAMES = {}                   # short key -> texture name


def _add(key, name, maker, *args):
    NAMES[key] = name
    MAKERS[name] = functools.partial(maker, *args)


for _c in PAINT:
    for _w in WEAR:
        _add('plaster_%s_%s' % (_c, _w), 'wall_stone@mku_pl_%s_%s' % (_c, _w), plaster, _c, _w)
        _add('plaster_%s_%s_b' % (_c, _w), 'wall_stone@mku_pl_%s_%s_b' % (_c, _w), plaster, _c, _w, 1)
        _add('plaster_%s_%s_upper' % (_c, _w), 'wall_stone@mku_pl_%s_%s_up' % (_c, _w), plaster_upper, _c, _w)
    _add('plaster_%s_smooth' % _c, 'wall_stone@mku_sm_%s' % _c, plaster_smooth, _c)
    _add('plaster_%s_smooth_foot' % _c, 'wall_stone@mku_sm_%s_foot' % _c, plaster_smooth, _c, True)
    for _s in FACADES:
        _add('facade_%s_%s' % (_s, _c), 'wall_stone@mku_fc_%s_%s' % (_s, _c), facade, _s, _c)
        _add('facade_wide_%s_%s' % (_s, _c), 'wall_stone@mku_fw_%s_%s' % (_s, _c), facade_wide, _s, _c)
        _add('facade_fine_%s_%s' % (_s, _c), 'wall_stone@mku_ff_%s_%s' % (_s, _c), facade, _s, _c, 0, True)
        _add('facade_fine_wide_%s_%s' % (_s, _c), 'wall_stone@mku_fg_%s_%s' % (_s, _c), facade_wide, _s, _c, True)
for _k in ('red', 'brown', 'pale', 'sooty'):
    _add('brick_' + _k, 'wall_stone@mku_brick_' + _k, brick, _k)
_add('block', 'wall_stone@mku_block', blockwork, False)
_add('block_painted', 'wall_stone@mku_block_paint', blockwork, True)
for _k in ('plain', 'stained', 'panels'):
    _add('concrete_' + _k, 'wall_stone@mku_conc_' + _k, concrete, _k)
for _k in ('checker', 'red', 'pattern'):
    _add('tile_' + _k, 'floor_stone@mku_tile_' + _k, floor_tiles, _k)
_add('rooftile', 'roof_stone@mku_rooftile', roof_tile, False)
_add('rooftile_old', 'roof_stone@mku_rooftile_old', roof_tile, True)
for _k in ('galv', 'rust', 'red', 'green', 'blue'):
    _add('corrugated_' + _k, 'roof_metal@mku_corr_' + _k, corrugated, _k)
_add('tar', 'roof_stone@mku_tar', tar_roof)
for _k in ('plain', 'cracked', 'line', 'zebra'):
    _add('asphalt_' + _k, 'ground_mku_asphalt_' + _k, asphalt, _k)
_add('sidewalk', 'ground_mku_sidewalk', sidewalk, 'slabs')
_add('pavers', 'ground_mku_pavers', sidewalk, 'brick')
_add('kerb', 'wall_stone@mku_kerb', kerb)
_add('cobbles', 'ground_mku_cobbles', cobbles)
_add('rubble', 'obj_stone@mku_rubble', rubble, 'masonry')
_add('rubble_burnt', 'obj_stone@mku_rubble_burnt', rubble, 'burnt')
for _k in ('green', 'blue', 'brown', 'red'):
    _add('shutter_' + _k, 'wall_wood@mku_shutter_' + _k, shutters, _k)
_add('roller', 'wall_metal@mku_roller', roller)
_add('iron', 'wall_metal@mku_iron', iron)
for _k in ('red', 'yellow', 'blue', 'green', 'white'):
    _add('paint_' + _k, 'wall_metal@mku_paint_' + _k, paint_metal, _k)
for _k in ('bare', 'dark', 'green', 'blue'):
    _add('wood_' + _k, 'wall_wood@mku_wood_' + _k, wood, _k)
for _k in ('red', 'blue', 'green', 'yellow'):
    _add('awning_' + _k, 'obj_cloth@mku_awning_' + _k, awning, _k)
_add('goods', 'obj_wood@mku_goods', goods)
_add('lamp_lit', 'obj_misc@mku_lamp_lit', lamp_glass, True)
_add('lamp_off', 'obj_misc@mku_lamp_off', lamp_glass, False)
_add('lamp_bulb', 'obj_misc@mku_lamp_bulb', lamp_glass, True)     # festoon bulbs: lit by the string, not one by one
_add('lamp_gear', 'wall_metal@mku_lamp_gear', paint_metal, 'white')    # named so its own lamp ignores it

textures.MAKERS.update(MAKERS)


def T(key):
    """The texture name for a short key such as 'plaster_ochre_worn' or 'brick_red'."""
    return NAMES[key]


def ground_names():
    return [n for n in MAKERS if n.startswith('ground_')]


# signs, posters, graffiti, adverts, stains, crates: registers its textures and gives SIGNS and sign_uv
from urban_textures_art import SIGNS, sign_uv          # noqa: E402,F401
