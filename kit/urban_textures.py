"""Textures for urban maps, drawn by code: plaster, brick, concrete, roofs, paving, facades, shop signs.

Importing this module adds every texture to kit.textures.MAKERS, so that build.py copies the ones a map uses.
The part of a name before "@" (or before the first "_") decides how the game treats the surface (bullets,
sounds), by the words in INI/PHYSMATERIALS: stone, metal, wood, ground, cloth.

All textures tile in both directions unless said otherwise.  Every shop name is invented.
"""
import functools
import os
import sys

import numpy as np

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts'))
import images
import textures

SIZE = 256

# --- colour names ---------------------------------------------------------------------------------------
PAINT = {
    'white': (214, 208, 194), 'cream': (214, 190, 142), 'ochre': (194, 146, 72), 'terracotta': (176, 100, 70),
    'rose': (192, 130, 122), 'blue': (110, 142, 160), 'green': (130, 152, 112), 'yellow': (212, 178, 84),
    'grey': (146, 142, 134), 'turquoise': (96, 152, 142),
}
WEAR = ('clean', 'worn', 'wrecked')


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
    out, amp, total = 0.0, 1.0, 0.0
    for k in range(octaves):
        many = cells * 2 ** k
        out = out + amp * _noise(seed * 31 + k, many, w, h)
        total += amp
        amp *= 0.55
    return out / total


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


def _tga(img):
    h, w = img.shape[:2]
    px = np.empty((h, w, 4), np.uint8)
    px[..., :3] = np.clip(img, 0, 255)
    px[..., 3] = 255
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


# --- brick and blocks -----------------------------------------------------------------------------------
def _courses(seed, bw, bh, mortar, face, joint, spread=18.0):
    """A bonded wall of bw x bh pixel units; (picture, mortar mask)."""
    y, x = np.mgrid[0:SIZE, 0:SIZE]
    row = y // bh
    shifted = (x + (row % 2) * (bw // 2)) % SIZE
    col = shifted // bw
    rng = np.random.default_rng(seed)
    tone = rng.normal(0.0, spread, (SIZE // bh + 1, SIZE // bw + 1))[row, col]
    hue = rng.normal(0.0, spread / 2.5, (SIZE // bh + 1, SIZE // bw + 1))[row, col]
    img = _solid(face)
    img = _shade(img, tone)
    img[..., 0] += hue
    img = _shade(img, (_fbm(seed + 1, 16, 3) - 0.5) * 34 + _grain(seed + 2, 5))
    gap = ((y % bh) < mortar) | ((shifted % bw) < mortar)
    img = np.where(gap[..., None], _shade(_solid(joint), _grain(seed + 3, 8)), img)
    return img, gap


def _brick_red(seed=11):
    return _courses(seed, 32, 16, 3, (150, 76, 52), (164, 154, 138))[0]


def brick(kind):
    face, joint, seed = {'red': ((150, 76, 52), (164, 154, 138), 11), 'brown': ((122, 82, 60), (150, 140, 124), 12),
                         'pale': ((188, 148, 108), (178, 168, 150), 13), 'sooty': ((96, 58, 46), (104, 98, 90), 14)}[kind]
    img = _courses(seed, 32, 16, 3, face, joint)[0]
    return _tga(_shade(img, (_fbm(seed + 8, 3, 3) - 0.5) * 36))


def blockwork(painted=False):
    """Concrete block, bare or thinly painted."""
    img = _courses(21, 64, 32, 3, (150, 146, 136), (118, 114, 106), 8.0)[0]
    if painted:
        img = _mix(img, (196, 188, 168), 0.7)
        img = _shade(img, (_fbm(22, 4) - 0.5) * 26)
    return _tga(img)


# --- plaster ---------------------------------------------------------------------------------------------
def _plaster_picture(colour, wear, seed):
    img = _solid(PAINT[colour])
    img = _shade(img, (_fbm(seed, 4, 5) - 0.5) * 26 + _grain(seed + 1, 3.0))
    y = np.arange(SIZE)[:, None] / SIZE                       # 0 top, 1 bottom (the floor)
    if wear == 'clean':
        # a darker painted dado, as on most Latin American street fronts
        img = np.where((y > 0.72)[..., None] & np.ones((SIZE, SIZE, 1), bool), img * 0.74, img)
        _rect(img, 0, int(SIZE * 0.72) - 3, SIZE, int(SIZE * 0.72), (90, 70, 56), 0.7)
        return img
    blotch = _fbm(seed + 2, 5, 4)
    damp = _smooth(y + (blotch - 0.5) * 0.55, 0.66, 0.98)     # rising damp and road grime
    img = _mix(img, (92, 80, 62), damp * 0.62)
    streak = _noise(seed + 3, (40, 3))
    img = _mix(img, (96, 88, 74), _smooth(streak, 0.6, 0.95) * _smooth(1.0 - y, 0.35, 1.0) * 0.45)
    flakes = _fbm(seed + 4, 6, 4)
    edge = 0.68 if wear == 'worn' else 0.57
    bare = _smooth(flakes + (y - 0.6) * 0.14, edge, edge + 0.03)
    under = _shade(_solid((176, 160, 132)), (_fbm(seed + 5, 24, 2) - 0.5) * 40)
    img = _mix(img, under, bare)
    deep = _smooth(flakes + (y - 0.6) * 0.14, edge + 0.07, edge + 0.09)
    img = _mix(img, _brick_red(seed + 6), deep)
    rim = _smooth(flakes + (y - 0.6) * 0.14, edge - 0.015, edge) * (1 - bare)
    img = _mix(img, (70, 60, 48), rim * 0.55)
    if wear == 'wrecked':
        img = _mix(img, (40, 34, 30), _smooth(_fbm(seed + 7, 3, 4), 0.55, 0.78) * 0.8)     # soot
        rng = np.random.default_rng(seed + 8)
        for _ in range(26):                                   # bullet and fragment scars
            cx, cy, r = rng.integers(0, SIZE), rng.integers(40, 240), rng.uniform(2.0, 5.5)
            gy, gx = np.mgrid[0:SIZE, 0:SIZE]
            d = np.hypot(gx - cx, gy - cy)
            img = _mix(img, (190, 170, 140), _smooth(r * 2.0 - d, 0.0, 2.0) * 0.6)
            img = _mix(img, (38, 30, 24), _smooth(r - d, 0.0, 1.5))
    return img


def plaster(colour, wear='worn'):
    return _tga(_plaster_picture(colour, wear, 100 + 7 * list(PAINT).index(colour)))


# --- concrete and floors ----------------------------------------------------------------------------------
def concrete(kind):
    img = _solid((150, 147, 138))
    img = _shade(img, (_fbm(31, 3, 5) - 0.5) * 40 + _grain(32, 5))
    if kind == 'stained':
        img = _mix(img, (80, 70, 54), _smooth(_fbm(33, 4, 4), 0.52, 0.75) * 0.6)
        img = _mix(img, (74, 66, 52), _smooth(_noise(34, (32, 2)), 0.6, 0.95) * 0.35)
    if kind == 'panels':                                      # board-marked slabs with shutter holes
        for k in (0, 128):
            _rect(img, 0, k, SIZE, k + 2, (96, 92, 86))
            _rect(img, k, 0, k + 2, SIZE, (96, 92, 86))
        for x in (20, 108, 148, 236):
            for y in (20, 108, 148, 236):
                _rect(img, x - 2, y - 2, x + 3, y + 3, (86, 82, 76))
    return _tga(img)


def floor_tiles(kind):
    """Cement tiles, one repeat = 2 m."""
    y, x = np.mgrid[0:SIZE, 0:SIZE]
    n = 8
    c = SIZE // n
    i, j = x // c, y // c
    if kind == 'checker':
        img = np.where(((i + j) % 2)[..., None] == 0, np.array((178, 164, 136.0)), np.array((96, 76, 62.0)))
    elif kind == 'red':
        img = _solid((150, 82, 58))
    else:                                                     # 'pattern': four-petal encaustic tile
        u, v = (x % c) / c - 0.5, (y % c) / c - 0.5
        petal = (np.hypot(u - 0.5, v) < 0.42) | (np.hypot(u + 0.5, v) < 0.42) | \
                (np.hypot(u, v - 0.5) < 0.42) | (np.hypot(u, v + 0.5) < 0.42)
        img = np.where(petal[..., None], np.array((108, 92, 74.0)), np.array((182, 166, 134.0)))
        img = np.where((np.abs(u) + np.abs(v) < 0.18)[..., None], np.array((140, 76, 56.0)), img)
    img = _shade(img, (_fbm(41, 5, 4) - 0.5) * 30 + _grain(42, 4))
    img = np.where((((x % c) < 2) | ((y % c) < 2))[..., None], img * 0.68, img)
    return _tga(img)


# --- roofs ------------------------------------------------------------------------------------------------
def roof_tile(old=False):
    """Spanish barrel tiles, seen from above: rows run across, one repeat = 2.5 m."""
    y, x = np.mgrid[0:SIZE, 0:SIZE]
    round_ = np.abs(np.sin(x * np.pi * 10 / SIZE))            # ten columns of tiles
    lap = (y % 32) / 32.0
    rng = np.random.default_rng(51)
    tone = rng.normal(0, 14, (8, 10))[(y // 32) % 8, (x * 10 // SIZE) % 10]
    img = _solid((158, 82, 52))
    img = _shade(img, tone + 46 * round_ - 26 + (lap - 0.5) * 24 + (_fbm(52, 8) - 0.5) * 30)
    img = np.where((lap > 0.9)[..., None], img * 0.55, img)
    if old:
        img = _mix(img, (86, 90, 56), _smooth(_fbm(53, 5, 4), 0.54, 0.72) * 0.75)
        img = _mix(img, (56, 46, 38), _smooth(_fbm(54, 4, 4), 0.55, 0.75) * 0.55)
    return _tga(img)


def corrugated(kind):
    ribs = np.sin(np.arange(SIZE) * (2 * np.pi * 16 / SIZE))[None, :] * np.ones((SIZE, 1))
    base = {'galv': (140, 144, 146), 'rust': (140, 130, 116), 'red': (140, 66, 52), 'green': (86, 112, 84),
            'blue': (84, 108, 134)}[kind]
    img = _shade(_solid(base), 30 * ribs + _grain(61, 4) + (_fbm(62, 3) - 0.5) * 24)
    amount = {'galv': 0.25, 'rust': 0.95, 'red': 0.45, 'green': 0.45, 'blue': 0.45}[kind]
    patch = _smooth(_fbm(63, 4, 5) + _noise(64, (32, 2)) * 0.22, 0.62, 0.78)
    img = _mix(img, _shade(_solid((122, 66, 34)), 16 * ribs + (_fbm(65, 24, 2) - 0.5) * 50), patch * amount)
    for y in (8, 136):                                        # nail rows
        for x in range(8, SIZE, 32):
            _rect(img, x, y, x + 3, y + 3, (60, 52, 44))
    _rect(img, 0, 0, SIZE, 2, (70, 64, 56), 0.6)
    return _tga(img)


def tar_roof():
    img = _shade(_solid((92, 90, 86)), (_fbm(71, 4, 5) - 0.5) * 40 + _grain(72, 9))
    img = _mix(img, (60, 56, 52), _smooth(_fbm(73, 3), 0.6, 0.75) * 0.6)
    for k in (0, 128):
        _rect(img, 0, k, SIZE, k + 3, (62, 58, 54))
    return _tga(img)


# --- ground -----------------------------------------------------------------------------------------------
def _asphalt_picture(seed=81, cracked=False):
    img = _shade(_solid((76, 74, 70)), (_fbm(seed, 4, 5) - 0.5) * 30 + _grain(seed + 1, 9))
    img = _mix(img, (130, 116, 90), _smooth(_fbm(seed + 2, 3, 4), 0.56, 0.76) * 0.42)      # dust
    n = 2 if cracked else 1
    for k in range(n):
        crack = np.abs(_fbm(seed + 3 + k, 5, 5) - 0.5)
        img = _mix(img, (38, 36, 34), _smooth(0.012 - crack, 0.0, 0.008) * (0.85 if cracked else 0.4))
    if cracked:
        holes = _smooth(_fbm(seed + 9, 4, 4), 0.66, 0.70)
        img = _mix(img, _shade(_solid((112, 96, 72)), _grain(seed + 10, 20)), holes)
    return img


def asphalt(kind):
    """'plain', 'cracked', 'line' (dashed yellow along the texture's left edge: a centre line),
    'zebra' (crossing stripes running along v)."""
    img = _asphalt_picture(cracked=kind == 'cracked')
    worn = _smooth(_fbm(89, 12, 3), 0.3, 0.6)
    if kind == 'line':
        # column 0 is the middle of the road: build.road_surface and street() put u = 0 there
        for x0, x1 in ((0, 4), (SIZE - 4, SIZE)):
            for y0 in (16, 144):
                img[y0:y0 + 80, x0:x1] = _mix(img[y0:y0 + 80, x0:x1], (196, 164, 64), worn[y0:y0 + 80, x0:x1])
    if kind == 'zebra':
        for x0 in range(16, SIZE, 64):
            img[:, x0:x0 + 32] = _mix(img[:, x0:x0 + 32], (196, 192, 178), worn[:, x0:x0 + 32] * 0.9)
    return _tga(img)


def sidewalk(kind):
    """Paving for one 2 m repeat.  'slabs' poured concrete squares, 'brick' herringbone-like pavers."""
    if kind == 'brick':
        return _tga(_shade(_courses(91, 32, 16, 2, (156, 108, 84), (122, 112, 96), 14.0)[0],
                           (_fbm(92, 4) - 0.5) * 30))
    img = _shade(_solid((158, 152, 138)), (_fbm(93, 4, 5) - 0.5) * 34 + _grain(94, 6))
    for k in (0, 128):
        _rect(img, 0, k, SIZE, k + 3, (104, 98, 86))
        _rect(img, k, 0, k + 3, SIZE, (104, 98, 86))
    crack = np.abs(_fbm(95, 4, 5) - 0.5)
    img = _mix(img, (90, 82, 68), _smooth(0.01 - crack, 0.0, 0.006) * 0.8)
    return _tga(img)


def kerb():
    img = _shade(_solid((168, 162, 150)), (_fbm(96, 8, 3) - 0.5) * 30 + _grain(97, 6))
    for k in range(0, SIZE, 64):
        _rect(img, k, 0, k + 2, SIZE, (110, 104, 94))
    return _tga(img)


def cobbles():
    """Rounded setts, one repeat = 2 m."""
    n, c = 10, SIZE / 10
    rng = np.random.default_rng(101)
    jitter = rng.uniform(-0.25, 0.25, (n, n, 2))
    tone = rng.normal(0, 16, (n, n))
    y, x = np.mgrid[0:SIZE, 0:SIZE].astype(float)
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
    img = _shade(_solid((138, 128, 112)), which + np.clip(edge, 0, 9) * 3.5 - 18 + (_fbm(102, 16, 2) - 0.5) * 30)
    img = _mix(img, (84, 72, 54), _smooth(4.0 - edge, 0.0, 2.5))
    return _tga(img)


def rubble(kind='masonry'):
    """Broken brick, plaster and grit, for heaps and the floors of ruins."""
    img = _shade(_solid((118, 104, 86)), (_fbm(111, 6, 4) - 0.5) * 60 + _grain(112, 12))
    rng = np.random.default_rng(113)
    y, x = np.mgrid[0:SIZE, 0:SIZE].astype(float)
    colours = [(158, 82, 56), (188, 172, 146), (148, 144, 134), (104, 72, 54), (200, 190, 168)]
    if kind == 'burnt':
        colours = [(70, 52, 44), (96, 90, 80), (46, 42, 38), (110, 74, 54)]
        img *= 0.6
    for _ in range(260):
        cx, cy = rng.uniform(0, SIZE, 2)
        a = rng.uniform(0, np.pi)
        hx, hy = rng.uniform(4, 13), rng.uniform(2.5, 7)
        dx = (x - cx + SIZE / 2) % SIZE - SIZE / 2
        dy = (y - cy + SIZE / 2) % SIZE - SIZE / 2
        u, v = dx * np.cos(a) + dy * np.sin(a), -dx * np.sin(a) + dy * np.cos(a)
        shadow = (np.abs(u - 2.5) < hx) & (np.abs(v - 3) < hy)
        img[shadow] *= 0.72
        piece = (np.abs(u) < hx) & (np.abs(v) < hy)
        img[piece] = np.array(colours[rng.integers(len(colours))], float) + rng.normal(0, 9)
    return _tga(_shade(img, _grain(114, 6)))


# --- wood, metalwork, cloth ---------------------------------------------------------------------------------
def shutters(colour):
    """Louvred wooden shutter or door leaf pair; one repeat = one opening.  Not for tiling."""
    base = {'green': (70, 104, 76), 'blue': (66, 94, 126), 'brown': (110, 76, 48), 'red': (134, 58, 46)}[colour]
    img = _shade(_solid(base), (_fbm(121, 6, 4) - 0.5) * 34 + _grain(122, 4))
    for y in range(20, SIZE - 20, 14):
        _rect(img, 14, y, SIZE - 14, y + 4, (22, 18, 14), 0.55)
        _rect(img, 14, y + 4, SIZE - 14, y + 6, (230, 220, 190), 0.25)
    for x0, x1 in ((0, 14), (SIZE // 2 - 8, SIZE // 2 + 8), (SIZE - 14, SIZE)):
        _rect(img, x0, 0, x1, SIZE, np.array(base) * 0.8)
    for y in (0, SIZE // 2 - 7, SIZE - 16):
        _rect(img, 0, y, SIZE, y + 16, np.array(base) * 0.86)
    _rect(img, SIZE // 2 - 1, 0, SIZE // 2 + 1, SIZE, (30, 24, 18))
    img = _mix(img, (150, 130, 100), _smooth(_fbm(123, 8, 4), 0.62, 0.7) * 0.55)
    return _tga(img)


def roller():
    """A steel roller shutter, pulled down."""
    slat = (np.arange(SIZE) % 16)[:, None] * np.ones((1, SIZE))
    img = _shade(_solid((126, 130, 128)), 20 - slat * 2.6 + (_fbm(131, 4) - 0.5) * 30 + _grain(132, 3))
    img = np.where((slat < 2)[..., None], img * 0.55, img)
    img = _mix(img, (116, 70, 42), _smooth(_fbm(133, 5, 4) + np.arange(SIZE)[:, None] / SIZE * 0.25, 0.66, 0.86) * 0.7)
    _rect(img, 0, SIZE - 14, SIZE, SIZE - 6, (70, 72, 70))
    _rect(img, SIZE // 2 - 18, SIZE - 24, SIZE // 2 + 18, SIZE - 16, (50, 46, 40))
    return _tga(img)


def iron():
    """Painted wrought iron: plain dark metal for railings, gates and grilles."""
    img = _shade(_solid((48, 46, 46)), (_fbm(141, 8, 3) - 0.5) * 26 + _grain(142, 4))
    img = _mix(img, (112, 62, 36), _smooth(_fbm(143, 6, 4), 0.6, 0.74) * 0.7)
    return _tga(img)


def paint_metal(colour):
    base = {'red': (158, 48, 38), 'yellow': (206, 160, 44), 'blue': (58, 92, 136), 'green': (62, 108, 76),
            'white': (200, 198, 190)}[colour]
    img = _shade(_solid(base), (_fbm(151, 4, 4) - 0.5) * 24 + _grain(152, 3))
    img = _mix(img, (112, 66, 40), _smooth(_fbm(153, 6, 4), 0.63, 0.74) * 0.75)
    return _tga(img)


def wood(colour='bare'):
    base = {'bare': (132, 96, 62), 'dark': (88, 62, 42), 'green': (86, 112, 86), 'blue': (80, 108, 132)}[colour]
    y, x = np.mgrid[0:SIZE, 0:SIZE]
    plank = y // 32
    tone = np.random.default_rng(161).normal(0, 10, 8)[plank % 8]
    grain = _noise(162, (6, 128))
    img = _shade(_solid(base), tone + (grain - 0.5) * 46 + (_fbm(163, 6) - 0.5) * 20)
    img = np.where(((y % 32) < 2)[..., None], img * 0.55, img)
    for k in range(8):
        _rect(img, (k * 97) % SIZE, k * 32, (k * 97) % SIZE + 2, k * 32 + 32, (40, 28, 20), 0.7)
    return _tga(img)


def awning(colour):
    """Striped canvas; stripes run down the slope, eight to a repeat."""
    a = {'red': (166, 62, 48), 'blue': (62, 96, 138), 'green': (68, 114, 82), 'yellow': (204, 164, 62)}[colour]
    x = np.arange(SIZE)[None, :] * np.ones((SIZE, 1))
    img = np.where((((x // 32) % 2) == 0)[..., None], np.array(a, float), np.array((200, 190, 166.0)))
    img = _shade(img, (_fbm(171, 5, 4) - 0.5) * 34 + _grain(172, 5) + np.sin(x * np.pi / 32) * 6)
    img = _mix(img, (96, 80, 58), _smooth(_fbm(173, 4, 4), 0.58, 0.76) * 0.5)
    return _tga(img)


def goods():
    """Shelves of bottles, tins and boxes, for counters, stalls and kiosks."""
    img = _shade(_solid((92, 68, 46)), _grain(181, 5))
    rng = np.random.default_rng(182)
    colours = [(150, 56, 44), (64, 112, 74), (190, 150, 60), (70, 96, 140), (196, 190, 174), (120, 74, 40)]
    for row in range(4):
        x, floor = 2, row * 64 + 60
        while x < SIZE - 8:
            w, h = int(rng.integers(8, 22)), int(rng.integers(18, 50))
            c = np.array(colours[rng.integers(len(colours))], float)
            _rect(img, x, floor - h, x + w, floor, c)
            _rect(img, x + 1, floor - h + 2, x + 3, floor - 2, c + 45)
            _rect(img, x, floor - h // 2 - 4, x + w, floor - h // 2 + 4, (204, 196, 172), 0.8)
            x += w + int(rng.integers(1, 5))
        _rect(img, 0, floor, SIZE, floor + 4, (132, 100, 66))
    return _tga(img)


# --- facades: one repeat is one bay, 3 m wide, and one storey, 3 m high -----------------------------------
FACADES = ('windows', 'balcony', 'office', 'boarded', 'burnt', 'shopfront')


def _window(img, x0, y0, x1, y1, seed, frame=(70, 58, 46)):
    glass = _shade(_solid((52, 66, 74), x1 - x0, y1 - y0), 0.0)
    glass += np.linspace(30, -14, y1 - y0)[:, None, None]
    glass += _grain(seed, 4, x1 - x0, y1 - y0)[..., None]
    img[y0:y1, x0:x1] = glass
    _frame(img, x0, y0, x1, y1, 5, frame)
    _rect(img, (x0 + x1) // 2 - 2, y0, (x0 + x1) // 2 + 2, y1, frame)
    _rect(img, x0, y0 + (y1 - y0) // 3, x1, y0 + (y1 - y0) // 3 + 3, frame)


def facade(style, colour='cream'):
    """A painted storey for upper floors and blocks nobody enters.  The floor is the bottom edge."""
    seed = 200 + 13 * list(PAINT).index(colour) + FACADES.index(style)
    wear = {'burnt': 'wrecked', 'boarded': 'worn'}.get(style, 'worn')
    img = _plaster_picture(colour, wear, seed)
    _rect(img, 0, 0, SIZE, 10, (176, 164, 140))               # the string course between storeys
    _rect(img, 0, 10, SIZE, 14, (50, 40, 30), 0.45)
    shutter = ((70, 104, 76), (66, 94, 126), (110, 76, 48), (134, 58, 46))[seed % 4]
    if style == 'windows':
        _rect(img, 66, 54, 190, 204, (186, 176, 154))
        _window(img, 76, 64, 180, 194, seed)
        for x0 in (40, 190):                                  # open shutters
            _rect(img, x0, 58, x0 + 26, 198, shutter)
            for y in range(68, 190, 10):
                _rect(img, x0 + 3, y, x0 + 23, y + 3, (20, 16, 12), 0.5)
        _rect(img, 62, 198, 194, 210, (170, 158, 134))
        _rect(img, 66, 210, 190, 222, (50, 40, 30), 0.3)
    elif style == 'balcony':
        _window(img, 74, 54, 182, 232, seed)
        _rect(img, 30, 232, 226, 248, (168, 158, 138))
        _rect(img, 30, 248, 226, 256, (40, 32, 24), 0.5)
        _rect(img, 34, 160, 222, 166, (44, 42, 42))
        for x in range(36, 222, 14):
            _rect(img, x, 164, x + 4, 232, (44, 42, 42))
    elif style == 'office':
        _rect(img, 0, 48, SIZE, 200, (120, 116, 106))
        for x0 in (8, 134):
            _window(img, x0, 58, x0 + 114, 190, seed + x0, frame=(150, 150, 144))
        _rect(img, 0, 200, SIZE, 214, (172, 166, 152))
    elif style == 'boarded':
        _rect(img, 66, 54, 190, 204, (32, 26, 22))
        rng = np.random.default_rng(seed)
        for y in range(60, 196, 26):
            tilt = int(rng.integers(-6, 7))
            for x in range(62, 196, 4):
                yy = y + tilt * (x - 128) // 70
                _rect(img, x, yy, x + 4, yy + 19, np.array((134, 100, 66)) + rng.normal(0, 4))
    elif style == 'burnt':
        yy, xx = np.mgrid[0:SIZE, 0:SIZE]
        smoke = _smooth(1.0 - np.hypot((xx - 128) / 90.0, (yy - 60) / 90.0) + (_fbm(seed, 6) - 0.5), 0.0, 0.8)
        img = _mix(img, (26, 22, 20), smoke * 0.85)
        _rect(img, 72, 60, 184, 200, (14, 11, 9))
        _rect(img, 72, 60, 80, 120, (60, 48, 38))
        _rect(img, 126, 140, 132, 200, (58, 46, 36))
    elif style == 'shopfront':
        _rect(img, 20, 44, 236, 256, (64, 58, 50))
        slat = (np.arange(202) % 12)[:, None, None] * np.ones((1, 204, 1))
        body = np.array((124, 128, 126.0)) - slat * 3.0 + _grain(seed, 3, 204, 202)[..., None]
        img[54:256, 26:230] = body
        _rect(img, 20, 44, 236, 56, (90, 86, 78))
        _rect(img, 110, 236, 146, 244, (50, 46, 40))
    return _tga(img)


# --- shop signs: an atlas, eight rows of two --------------------------------------------------------------
_GLYPHS = {
    'A': '01110 10001 10001 11111 10001 10001 10001', 'B': '11110 10001 10001 11110 10001 10001 11110',
    'C': '01110 10001 10000 10000 10000 10001 01110', 'D': '11110 10001 10001 10001 10001 10001 11110',
    'E': '11111 10000 10000 11110 10000 10000 11111', 'F': '11111 10000 10000 11110 10000 10000 10000',
    'G': '01110 10001 10000 10111 10001 10001 01110', 'H': '10001 10001 10001 11111 10001 10001 10001',
    'I': '11111 00100 00100 00100 00100 00100 11111', 'J': '00111 00010 00010 00010 00010 10010 01100',
    'K': '10001 10010 10100 11000 10100 10010 10001', 'L': '10000 10000 10000 10000 10000 10000 11111',
    'M': '10001 11011 10101 10101 10001 10001 10001', 'N': '10001 11001 10101 10011 10001 10001 10001',
    'O': '01110 10001 10001 10001 10001 10001 01110', 'P': '11110 10001 10001 11110 10000 10000 10000',
    'Q': '01110 10001 10001 10001 10101 10010 01101', 'R': '11110 10001 10001 11110 10100 10010 10001',
    'S': '01111 10000 10000 01110 00001 00001 11110', 'T': '11111 00100 00100 00100 00100 00100 00100',
    'U': '10001 10001 10001 10001 10001 10001 01110', 'V': '10001 10001 10001 10001 10001 01010 00100',
    'W': '10001 10001 10001 10101 10101 11011 10001', 'X': '10001 10001 01010 00100 01010 10001 10001',
    'Y': '10001 10001 01010 00100 00100 00100 00100', 'Z': '11111 00001 00010 00100 01000 10000 11111',
    '0': '01110 10011 10101 10101 10101 11001 01110', '1': '00100 01100 00100 00100 00100 00100 01110',
    '2': '01110 10001 00001 00110 01000 10000 11111', '3': '11110 00001 00001 01110 00001 00001 11110',
    '4': '00010 00110 01010 10010 11111 00010 00010', '5': '11111 10000 11110 00001 00001 10001 01110',
    '6': '01110 10000 11110 10001 10001 10001 01110', '7': '11111 00001 00010 00100 01000 01000 01000',
    '8': '01110 10001 10001 01110 10001 10001 01110', '9': '01110 10001 10001 01111 00001 00001 01110',
    ' ': '00000 00000 00000 00000 00000 00000 00000', '.': '00000 00000 00000 00000 00000 00000 00100',
    '&': '01100 10010 10100 01000 10101 10010 01101', '-': '00000 00000 00000 11111 00000 00000 00000',
}
# name -> the two words on it.  All invented.
SIGNS = ['PANADERIA LA ESQUINA', 'FARMACIA CENTRAL', 'BAR EL LORO', 'FERRETERIA DEL PUEBLO',
         'TIENDA LA ESTRELLA', 'HOTEL MIRADOR', 'GASOLINA DEL SUR', 'BANCO DEL LITORAL',
         'CAFE LA PLAZA', 'CANTINA EL GALLO', 'COLMADO EL MUELLE', 'TALLER MECANICO',
         'CARNICERIA EL NOVILLO', 'CERVEZA CUMBRE', 'PALACIO MUNICIPAL', 'CINE REX']
try:                                        # your own names: kit/urban_names.py, ignored by git
    from urban_names import SIGNS                  # noqa: F811
except ImportError:
    pass
_SIGN_COLOURS = [((226, 214, 184), (132, 44, 34)), ((206, 208, 200), (36, 96, 62)), ((142, 40, 34), (232, 210, 150)),
                 ((40, 62, 92), (226, 216, 190)), ((214, 168, 60), (54, 38, 24)), ((38, 70, 62), (222, 200, 140)),
                 ((210, 200, 180), (30, 60, 110)), ((52, 46, 40), (206, 174, 96))]


def sign_uv(name):
    """(u0, v0, u1, v1) of one sign in the atlas: v0 is its top."""
    k = SIGNS.index(name)
    row, col = k // 2, k % 2
    return col * 0.5, row / 8.0, col * 0.5 + 0.5, (row + 1) / 8.0


def _write(img, text, x0, y0, x1, y1, colour):
    """Centred block lettering inside the box."""
    wide = 6 * len(text) - 1
    s = max(1, min((x1 - x0) // wide, (y1 - y0) // 7))
    x = x0 + ((x1 - x0) - wide * s) // 2
    y = y0 + ((y1 - y0) - 7 * s) // 2
    for ch in text:
        for j, row in enumerate(_GLYPHS[ch].split()):
            for i, bit in enumerate(row):
                if bit == '1':
                    _rect(img, x + i * s, y + j * s, x + (i + 1) * s, y + (j + 1) * s, colour)
        x += 6 * s


def signs():
    """512 x 512, sixteen signs of 256 x 64.  Not for tiling: use sign_uv(name)."""
    img = _solid((120, 110, 96), 512, 512)
    for k, name in enumerate(SIGNS):
        row, col = k // 2, k % 2
        ground, ink = _SIGN_COLOURS[(k * 3 + k // 8) % 8]
        x, y = col * 256, row * 64
        _rect(img, x, y, x + 256, y + 64, ground)
        _frame(img, x + 3, y + 3, x + 253, y + 61, 2, ink)
        words = name.split(' ', 1)
        if len(name) > 14 and len(words) == 2:
            _write(img, words[0], x + 8, y + 8, x + 248, y + 30, ink)
            _write(img, words[1], x + 8, y + 33, x + 248, y + 56, ink)
        else:
            _write(img, name, x + 8, y + 10, x + 248, y + 54, ink)
    img = _shade(img, (_fbm(191, 6, 4, 512, 512) - 0.5) * 30 + _grain(192, 4, 512, 512))
    img = _mix(img, (104, 82, 58), _smooth(_fbm(193, 9, 4, 512, 512), 0.6, 0.76) * 0.55)
    return _tga(img)


# --- names ------------------------------------------------------------------------------------------------
MAKERS = {}                  # texture name -> maker
NAMES = {}                   # short key -> texture name


def _add(key, name, maker, *args):
    NAMES[key] = name
    MAKERS[name] = functools.partial(maker, *args)


for _c in PAINT:
    for _w in WEAR:
        _add('plaster_%s_%s' % (_c, _w), 'wall_stone@mku_pl_%s_%s' % (_c, _w), plaster, _c, _w)
    for _s in FACADES:
        _add('facade_%s_%s' % (_s, _c), 'wall_stone@mku_fc_%s_%s' % (_s, _c), facade, _s, _c)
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
_add('signs', 'wall_wood@mku_signs', signs)

textures.MAKERS.update(MAKERS)


def T(key):
    """The texture name for a short key such as 'plaster_ochre_worn' or 'brick_red'."""
    return NAMES[key]


def ground_names():
    return [n for n in MAKERS if n.startswith('ground_')]
