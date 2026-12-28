"""Textures for the plaza, market, cafe and facade props, drawn by code.

Importing this module adds them to urban_textures (and so to kit.textures.MAKERS).  As there, the start of a name
decides how the game treats the surface: stone, metal, wood, ground, cloth, plant.
"""
import numpy as np

import images
import urban_textures as ut
from urban_textures import SIZE, _add, _fbm, _frame, _grain, _mix, _rect, _shade, _smooth, _solid, _tga, _write


def _grid():
    return np.mgrid[0:SIZE, 0:SIZE]


def stone(kind):
    """Dressed stone: 'light' limestone, 'dark' basalt, 'rose' marble, 'white' marble."""
    base = {'light': (188, 178, 158), 'dark': (108, 102, 94), 'rose': (172, 128, 112), 'white': (210, 206, 196)}[kind]
    img = _shade(_solid(base), (_fbm(301, 5, 5) - 0.5) * 34 + _grain(302, 6))
    if kind in ('rose', 'white'):
        vein = np.abs(_fbm(303, 4, 5) - 0.5)
        img = _mix(img, (120, 104, 100), _smooth(0.02 - vein, 0.0, 0.015) * 0.6)
    img = _mix(img, (96, 98, 70), _smooth(_fbm(304, 6, 4), 0.6, 0.76) * 0.35)            # damp
    img = _mix(img, (86, 78, 64), _smooth(ut._noise(305, (36, 3)), 0.62, 0.95) * 0.22)   # rain streaks
    return _tga(img)


def bronze():
    img = _shade(_solid((74, 74, 56)), (_fbm(311, 8, 4) - 0.5) * 40 + _grain(312, 4))
    img = _mix(img, (94, 138, 118), _smooth(_fbm(313, 6, 5), 0.52, 0.7) * 0.8)            # verdigris
    img = _mix(img, (132, 104, 60), _smooth(_fbm(314, 10, 3), 0.62, 0.75) * 0.6)
    return _tga(img)


def soil():
    img = _shade(_solid((78, 58, 40)), (_fbm(321, 10, 4) - 0.5) * 50 + _grain(322, 16))
    rng = np.random.default_rng(323)
    for _ in range(160):                                       # mulch and fallen leaves
        x, y = rng.integers(0, SIZE, 2)
        _rect(img, x, y, x + rng.integers(2, 7), y + rng.integers(2, 4),
              ((122, 100, 52), (86, 96, 48), (132, 78, 44))[rng.integers(3)], 0.85)
    return _tga(img)


def water():
    y, x = _grid()
    ripple = np.sin((x + 18 * _fbm(331, 4)) * np.pi / 16) * np.sin((y + 18 * _fbm(332, 4)) * np.pi / 20)
    img = _shade(_solid((74, 118, 118)), (_fbm(333, 4, 4) - 0.5) * 44 + ripple * 14)
    img = _mix(img, (196, 214, 208), _smooth(ripple + _fbm(334, 16, 2), 1.25, 1.55) * 0.8)
    return _tga(img)


def paving(kind):
    """Plaza paving, one repeat = 2 m.  'light', 'terra' and 'grey' square flags, 'dark' setts for borders,
    'fan' cobbles laid in arcs, 'diamond' two tones on the diagonal."""
    y, x = _grid()
    rng = np.random.default_rng(341)
    if kind in ('light', 'terra', 'grey'):
        base = {'light': (196, 184, 156), 'terra': (164, 96, 70), 'grey': (138, 134, 124)}[kind]
        c = SIZE // 4
        tone = rng.normal(0, 9, (4, 4))[(y // c) % 4, (x // c) % 4]
        img = _shade(_solid(base), tone + (_fbm(342, 5, 4) - 0.5) * 30 + _grain(343, 5))
        gap = ((x % c) < 3) | ((y % c) < 3)
        img = np.where(gap[..., None], img * 0.66, img)
    elif kind == 'dark':
        c = SIZE // 8
        row = y // c
        sx = (x + (row % 2) * c // 2) % SIZE
        tone = rng.normal(0, 13, (8, 9))[row % 8, (sx // c) % 8]
        img = _shade(_solid((92, 84, 78)), tone + (_fbm(344, 8) - 0.5) * 24 + _grain(345, 6))
        img = np.where((((y % c) < 3) | ((sx % c) < 3))[..., None], img * 0.62, img)
    elif kind == 'diamond':
        u, v = (x + y) % SIZE, (x - y) % SIZE
        c = SIZE // 4
        even = ((u // c) + (v // c)) % 2 == 0
        img = np.where(even[..., None], np.array((192, 178, 148.0)), np.array((138, 94, 74.0)))
        img = _shade(img, (_fbm(346, 5, 4) - 0.5) * 28 + _grain(347, 5))
        img = np.where((((u % c) < 3) | ((v % c) < 3))[..., None], img * 0.68, img)
    else:                                                      # fan
        px, py = (x % 128) - 64, (y % 64) + 4
        r = np.hypot(px, py)
        ring = (r // 12).astype(int)
        turn = np.arctan2(py, px) * (ring + 2) * 2.2
        tone = rng.normal(0, 12, (16, 64))[ring % 16, turn.astype(int) % 64]
        img = _shade(_solid((150, 140, 122)), tone + _grain(348, 7) + (_fbm(349, 6) - 0.5) * 24)
        img = np.where((((r % 12) < 2) | ((turn % 1.0) < 0.12))[..., None], img * 0.6, img)
    img = _mix(img, (104, 90, 66), _smooth(_fbm(350, 3, 5), 0.58, 0.8) * 0.4)
    return _tga(img)


def canvas(colour):
    """Plain sun-faded canvas for umbrellas and awnings."""
    base = {'cream': (212, 198, 164), 'red': (160, 58, 46), 'green': (60, 104, 76), 'blue': (58, 90, 134),
            'yellow': (206, 164, 62)}[colour]
    y, x = _grid()
    img = _shade(_solid(base), (_fbm(361, 4, 5) - 0.5) * 32 + _grain(362, 6) + ((x + y) % 4 < 2) * 4.0)
    img = _mix(img, (110, 96, 74), _smooth(_fbm(363, 5, 4), 0.6, 0.78) * 0.45)
    return _tga(img)


def produce(kind):
    """A heap of fruit or vegetables seen from above."""
    base = {'orange': (214, 128, 34), 'green': (112, 140, 52), 'red': (160, 48, 36), 'yellow': (214, 184, 64),
            'brown': (130, 92, 56)}[kind]
    img = _shade(_solid(np.array(base) * 0.4), _grain(371, 6))
    rng = np.random.default_rng(372)
    y, x = _grid()
    y, x = y.astype(float), x.astype(float)
    for _ in range(150):
        cx, cy = rng.uniform(0, SIZE, 2)
        r = rng.uniform(13, 19)
        dx = (x - cx + SIZE / 2) % SIZE - SIZE / 2
        dy = (y - cy + SIZE / 2) % SIZE - SIZE / 2
        inside = np.hypot(dx, dy) < r
        light = 1.15 - 0.55 * np.hypot(dx + r * 0.35, dy + r * 0.35) / r
        tint = np.array(base, float) + rng.normal(0, 12, 3)
        img[inside] = tint * light[inside][:, None]
    return _tga(img)


def flowers(kind):
    """A clump of leaves and blossom with holes between: for flat cards seen as cut-outs."""
    blossom = {'red': (196, 44, 40), 'pink': (214, 96, 150), 'yellow': (232, 190, 40), 'white': (226, 222, 210),
               'purple': (140, 72, 170), 'flame': (222, 92, 26)}[kind]
    img = np.zeros((SIZE, SIZE, 3))
    alpha = np.zeros((SIZE, SIZE), np.uint8)
    rng = np.random.default_rng(381)
    y, x = _grid()

    def blob(cx, cy, rx, ry, a, colour):
        dx, dy = x - cx, y - cy
        u, v = dx * np.cos(a) + dy * np.sin(a), -dx * np.sin(a) + dy * np.cos(a)
        inside = (u / rx) ** 2 + (v / ry) ** 2 < 1
        img[inside] = colour
        alpha[inside] = 255
    for _ in range(420):
        r, a = 112 * np.sqrt(rng.random()), rng.uniform(0, 6.283)
        green = np.array((58, 96, 40)) + rng.normal(0, 14)
        blob(128 + r * np.cos(a), 128 + r * np.sin(a), 14, 7, rng.uniform(0, 3.14), np.clip(green, 0, 255))
    for _ in range(95 if kind == 'flame' else 55):
        r, a = 100 * np.sqrt(rng.random()), rng.uniform(0, 6.283)
        cx, cy = 128 + r * np.cos(a), 128 + r * np.sin(a)
        tint = np.clip(np.array(blossom) + rng.normal(0, 14), 0, 255)
        for k in range(5):
            blob(cx + 5 * np.cos(k * 1.256), cy + 5 * np.sin(k * 1.256), 6, 4, k * 1.256, tint)
        blob(cx, cy, 2.5, 2.5, 0, (240, 200, 60))
    px = np.zeros((SIZE, SIZE, 4), np.uint8)
    px[..., :3] = np.clip(img, 0, 255)
    px[..., 3] = alpha
    return images.tga_write((SIZE, SIZE, px.tobytes()))


def hedge():
    """Solid clipped foliage for hedge bodies."""
    img = _shade(_solid((52, 80, 36)), (_fbm(391, 8, 4) - 0.5) * 50)
    rng = np.random.default_rng(392)
    for _ in range(1100):
        x, y = rng.integers(0, SIZE, 2)
        _rect(img, x, y, x + rng.integers(3, 8), y + rng.integers(2, 5),
              np.clip(np.array((70, 108, 44)) + rng.normal(0, 26), 0, 255))
    return _tga(img)


# --- printed things -------------------------------------------------------------------------------------
POSTERS = (('VOTA', 'HOY'), ('CINE', 'HOY'), ('GRAN', 'FIESTA'), ('CERVEZA', 'CUMBRE'),
           ('PAZ Y', 'ORDEN'), ('LOTERIA', 'SABADO'), ('CIRCO', 'ROMANI'), ('BAILE', 'DOMINGO'))
try:                                        # your own names: kit/urban_names.py, ignored by git
    from urban_names import POSTERS                  # noqa: F811
except ImportError:
    pass


def posters():
    """Eight bills, four across and two down, 512 x 512."""
    img = _solid((150, 140, 120), 512, 512)
    grounds = ((222, 208, 170), (176, 54, 40), (54, 80, 120), (214, 170, 62))
    inks = ((140, 40, 32), (232, 222, 196), (232, 222, 196), (50, 36, 26))
    yy, xx = np.mgrid[0:512, 0:512]
    for k, (a, b) in enumerate(POSTERS):
        x, y = (k % 4) * 128, (k // 4) * 256
        g, ink = grounds[(k * 3) % 4], inks[(k * 3) % 4]
        _rect(img, x + 4, y + 4, x + 124, y + 252, g)
        _frame(img, x + 10, y + 10, x + 118, y + 246, 3, ink)
        _write(img, a, x + 14, y + 24, x + 114, y + 56, ink)
        _write(img, b, x + 14, y + 200, x + 114, y + 232, ink)
        if k % 2 == 0:                                        # a face
            img[((xx - x - 64) / 30.0) ** 2 + ((yy - y - 108) / 38.0) ** 2 < 1] = (158, 112, 84)
            img[((xx - x - 64) / 44.0) ** 2 + ((yy - y - 180) / 26.0) ** 2 < 1] = ink
        else:                                                 # a sunburst
            d = np.hypot(xx - x - 64, yy - y - 128)
            ray = (np.arctan2(yy - y - 128, xx - x - 64) * 8 / np.pi).astype(int) % 2 == 0
            img[(d < 48) & (ray | (d < 22))] = ink
    img = _shade(img, (_fbm(401, 7, 4, 512, 512) - 0.5) * 34 + _grain(402, 4, 512, 512))
    img = _mix(img, (128, 114, 90), _smooth(_fbm(403, 8, 4, 512, 512), 0.64, 0.72) * 0.8)     # torn
    return _tga(img)


def mural(kind):
    """'coast': sun, sea, hills and palms.  'people': figures under flags.  Not for tiling."""
    y, x = _grid()
    if kind == 'coast':
        img = _solid((122, 170, 190))
        img[np.hypot(x - 180, y - 70) < 34] = (232, 186, 70)
        for h, amp, freq, colour in ((118, 18, 38.0, (96, 124, 90)), (140, 14, 26.0, (66, 100, 66))):
            img[y > h + amp * np.sin(x / freq + h)] = colour
        img[y > 168] = (52, 104, 132)
        img[(y > 168) & ((y + (6 * np.sin(x / 13.0)).astype(int)) % 18 < 3)] = (150, 188, 196)
        img[y > 216] = (206, 170, 110)
        for px in (46, 70):
            _rect(img, px, 130, px + 6, 224, (110, 78, 50))
            for dx, dy in ((-26, 8), (26, 8), (-20, -8), (20, -8), (0, -16)):
                img[((x - px - 3 - dx * 0.6) / 20.0) ** 2 + ((y - 128 - dy * 0.6) / 7.0) ** 2 < 1] = (48, 104, 52)
    else:
        img = _solid((198, 160, 90))
        d = np.hypot(x - 128, y - 250)
        img[((np.arctan2(y - 250, x - 128) * 12 / np.pi).astype(int) % 2 == 0) & (d < 300)] = (176, 78, 48)
        for k, (px, shirt) in enumerate(((40, (58, 90, 134)), (100, (196, 190, 172)), (156, (70, 110, 76)),
                                         (212, (140, 60, 52)))):
            top = 108 + 14 * (k % 2)
            _rect(img, px - 22, top + 28, px + 22, 256, shirt)
            img[np.hypot(x - px, y - top) < 24] = (146, 100, 70)
            _rect(img, px - 26, top - 26, px + 26, top - 14, (206, 176, 104))
            _rect(img, px - 14, top - 44, px + 14, top - 22, (206, 176, 104))
            _rect(img, px + 18, top - 60, px + 22, top + 60, (80, 56, 38))
            _rect(img, px + 22, top - 60, px + 58, top - 36, (176, 40, 34))
    img = _shade(img, (_fbm(411, 6, 4) - 0.5) * 36 + _grain(412, 5))
    img = _mix(img, (176, 166, 144), _smooth(_fbm(413, 7, 4), 0.63, 0.7) * 0.85)              # flaking
    _frame(img, 0, 0, SIZE, SIZE, 6, (90, 70, 50))
    return _tga(img)


def clock_face():
    y, x = _grid()
    d = np.hypot(x - 128, y - 128)
    img = _solid((64, 56, 46))
    img[d < 122] = (222, 214, 192)
    img[(d > 108) & (d < 112)] = (60, 48, 36)
    for k in range(12):
        a = k * np.pi / 6
        for r in range(88, 106):
            cx, cy = 128 + r * np.sin(a), 128 - r * np.cos(a)
            _rect(img, cx - 3, cy - 3, cx + 3, cy + 3, (44, 34, 26))
    for a, length, wide in ((-1.05, 56, 7), (1.05, 90, 5)):       # ten past ten
        for r in range(length):
            cx, cy = 128 + r * np.sin(a), 128 - r * np.cos(a)
            _rect(img, cx - wide / 2, cy - wide / 2, cx + wide / 2, cy + wide / 2, (30, 24, 20))
    img[d < 9] = (30, 24, 20)
    return _tga(img)


def rose_window():
    y, x = _grid()
    d, a = np.hypot(x - 128, y - 128), np.arctan2(y - 128, x - 128)
    colours = np.array([(150, 48, 40), (52, 76, 140), (196, 150, 52), (62, 110, 82)], float)
    pane = colours[((a + np.pi) * 6 / np.pi).astype(int) % 4]
    img = np.where((d < 112)[..., None], pane, _solid((176, 164, 140)))
    lead = (np.abs(((a * 6 / np.pi) % 1.0) - 0.5) > 0.44) | (np.abs(d - 56) < 4) | (np.abs(d - 112) < 7)
    img = np.where((lead & (d < 120))[..., None], np.array((150, 140, 120.0)), img)
    img[d < 22] = (196, 150, 52)
    return _tga(_shade(img, (_fbm(421, 8, 3) - 0.5) * 30))


def grille():
    """The face of a window air conditioner."""
    y, x = _grid()
    img = _shade(_solid((176, 176, 166)), (_fbm(431, 4) - 0.5) * 26 + _grain(432, 3))
    img[((y % 14) < 5) & (x > 20) & (x < 190) & (y > 24) & (y < 232)] = (60, 62, 60)
    _rect(img, 204, 40, 236, 120, (90, 92, 88))
    img = _mix(img, (130, 90, 56), _smooth(_fbm(433, 6, 4) + y / SIZE * 0.3, 0.72, 0.9) * 0.7)
    return _tga(img)


# --- names ------------------------------------------------------------------------------------------------
for _k in ('light', 'dark', 'rose', 'white'):
    _add('stone_' + _k, 'wall_stone@mkp_stone_' + _k, stone, _k)
_add('bronze', 'wall_metal@mkp_bronze', bronze)
_add('soil', 'ground_mkp_soil', soil)
_add('water', 'obj_stone@mkp_water', water)
for _k in ('light', 'terra', 'grey', 'dark', 'diamond', 'fan'):
    _add('paving_' + _k, 'ground_mkp_pave_' + _k, paving, _k)
for _k in ('cream', 'red', 'green', 'blue', 'yellow'):
    _add('canvas_' + _k, 'obj_cloth@mkp_canvas_' + _k, canvas, _k)
for _k in ('orange', 'green', 'red', 'yellow', 'brown'):
    _add('produce_' + _k, 'obj_wood@mkp_produce_' + _k, produce, _k)
for _k in ('red', 'pink', 'yellow', 'white', 'purple', 'flame'):
    _add('flowers_' + _k, 'plant_leaves@mkp_flowers_' + _k, flowers, _k)
_add('hedge', 'obj_wood@mkp_hedge', hedge)
_add('posters', 'wall_wood@mkp_posters', posters)
for _k in ('coast', 'people'):
    _add('mural_' + _k, 'wall_stone@mkp_mural_' + _k, mural, _k)
_add('clock', 'wall_metal@mkp_clock', clock_face)
_add('rose', 'wall_stone@mkp_rose', rose_window)
_add('grille', 'wall_metal@mkp_grille', grille)

ut.textures.MAKERS.update(ut.MAKERS)
