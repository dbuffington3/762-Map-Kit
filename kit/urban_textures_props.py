"""Textures for the plaza, market, cafe and facade props, drawn by code.

Importing this module adds them to urban_textures (and so to kit.textures.MAKERS).  As there, the start of a name
decides how the game treats the surface: stone, metal, wood, ground, cloth, plant.
"""
import numpy as np

import images
import urban_textures as ut
import urban_textures_paint as pt
from urban_textures import SIZE, _add, _fbm, _frame, _grain, _mix, _rect, _shade, _smooth, _solid, _tga


def _grid():
    return np.mgrid[0:SIZE, 0:SIZE]


def stone(kind):
    """Dressed stone: 'light' limestone, 'dark' basalt, 'rose' marble, 'white' marble."""
    base = {'light': (160, 150, 130), 'dark': (94, 88, 80), 'rose': (144, 112, 98), 'white': (178, 174, 162)}[kind]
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
        base = {'light': (162, 150, 124), 'terra': (132, 94, 76), 'grey': (116, 112, 102)}[kind]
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
        img = np.where(even[..., None], np.array((156, 144, 118.0)), np.array((116, 90, 74.0)))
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
    base = {'cream': (140, 122, 90), 'red': (132, 48, 38), 'green': (52, 86, 62), 'blue': (50, 72, 106),
            'yellow': (164, 126, 52)}[colour]
    y, x = _grid()
    img = _shade(_solid(base), (_fbm(361, 4, 5) - 0.5) * 48 + _grain(362, 7) + ((x + y) % 4 < 2) * 6.0
                 + ut.relief(ut.spec(364, SIZE, SIZE, 3, 24, 1.4, (1.0, 4.0)), 8.0))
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


# --- painted things -------------------------------------------------------------------------------------
def mural(kind):
    """'coast': sunset over sea, hills and palms.  'people': labourers marching under a flag.  Fresco colours,
    brushed, flaking.  Not for tiling."""
    n = 512
    y, x = np.mgrid[0:n, 0:n].astype(float)
    brush = ut.spec(405, n, n, 6, 90, 0.8, (5.0, 1.0))

    def lay(img, mask, colour, shade=14.0):
        rough = pt.warp(mask, ut.spec(406, n, n, 16, 90, 0.7) * 1.2, ut.spec(407, n, n, 16, 90, 0.7) * 1.2)
        pt.put(img, rough, ut._shade(ut._solid(colour, n, n), brush * shade))

    def sky(top, low, horizon):
        t = np.clip(y / horizon, 0, 1)[..., None]
        return ut._shade(np.array(top) * (1 - t) + np.array(low) * t, brush * 8)
    if kind == 'coast':
        img = sky((76, 104, 124), (196, 150, 100), 290)
        lay(img, pt.ellipse(n, n, 344, 214, 56, 56), (210, 160, 82), 6)
        for k in range(5):
            lay(img, pt.ellipse(n, n, 60 + 100 * k, 80 + 37 * (k % 3), 62, 11), (178, 158, 136), 10)
        lay(img, pt.poly(n, n, [(0, 300), (0, 214), (70, 170), (126, 224), (196, 196), (290, 300)]), (86, 92, 104))
        lay(img, pt.poly(n, n, [(0, 306), (0, 260), (90, 236), (170, 280), (250, 306)]), (68, 84, 60))
        sea = sky((60, 90, 104), (44, 66, 80), n)
        rows = ut.spec(408, n, n, 10, 80, 0.5, (14.0, 1.0))
        sea = ut._mix(sea, (176, 148, 108), ut.mask01(rows, 1.0, 0.8) * (0.25 + 0.65 * np.exp(-((x - 344) / 70.0) ** 2)))
        pt.put(img, (y > 298).astype(float), sea)
        lay(img, pt.poly(n, n, [(250, 340), (336, 340), (322, 362), (264, 362)]), (112, 58, 42), 8)
        lay(img, pt.poly(n, n, [(296, 250), (296, 336), (348, 336)]), (196, 184, 154), 8)
        lay(img, pt.poly(n, n, [(0, 432), (150, 404), (330, 444), (512, 424), (512, 512), (0, 512)]), (168, 138, 94), 20)
        for px, top, lean in ((74, 150, 26), (132, 214, -10), (446, 196, -34)):
            trunk = [(px, 450), (px + lean * 0.3, 330), (px + lean, top)]
            lay(img, pt.line(n, n, trunk, 15), (86, 64, 46), 18)
            for a in (-175, -140, -108, -72, -40, -5, 25, 155):
                r, a = 86.0, np.radians(a)
                tip = (px + lean + r * np.cos(a), top + r * np.sin(a) * 0.7 + 34)
                mid = (px + lean + r * 0.55 * np.cos(a), top + r * 0.55 * np.sin(a) - 8)
                lay(img, pt.poly(n, n, [(px + lean, top), (mid[0], mid[1] - 9), tip, (mid[0], mid[1] + 16)]),
                    (58, 88, 52) if np.sin(a) < 0 else (42, 66, 40), 18)
    else:
        img = sky((168, 108, 66), (206, 170, 108), n)
        rays = (np.arctan2(y - 340, x - 256) * 11 / np.pi).astype(int) % 2 == 0
        img = ut._mix(img, (150, 66, 46), rays * 0.55)
        lay(img, pt.ellipse(n, n, 256, 340, 130, 130), (210, 166, 90), 8)
        lay(img, pt.line(n, n, [(262, 40), (240, 300)], 9), (66, 46, 32))
        lay(img, pt.poly(n, n, [(262, 40), (330, 56), (388, 36), (440, 62), (430, 132), (380, 112), (322, 136),
                                (254, 118)]), (140, 42, 34), 22)
        people = ((66, 236, (60, 78, 100)), (446, 224, (86, 96, 70)), (168, 204, (178, 166, 138)),
                  (342, 196, (126, 56, 44)), (256, 262, (98, 76, 56)))
        for k, (px, top, shirt) in enumerate(people):
            dark = tuple(c * 0.62 for c in shirt)
            body = [(px - 62, n), (px - 56, top + 74), (px - 22, top + 40), (px + 22, top + 40), (px + 56, top + 74),
                    (px + 62, n)]
            lay(img, pt.grow(pt.poly(n, n, body), 4), (44, 30, 22), 0)
            lay(img, pt.poly(n, n, body), shirt)
            lay(img, pt.poly(n, n, [(px + 8, top + 48), (px + 56, top + 76), (px + 62, n), (px + 18, n)]), dark)
            lay(img, pt.poly(n, n, [(px - 14, top + 40), (px, top + 70), (px + 14, top + 40)]), (150, 104, 74), 6)
            lay(img, pt.ellipse(n, n, px, top + 6, 31, 39), (44, 30, 22), 0)
            lay(img, pt.ellipse(n, n, px, top + 8, 27, 35), (162, 112, 78), 8)
            lay(img, pt.ellipse(n, n, px + 11, top + 12, 14, 30), (120, 80, 58), 6)
            for s in (-1, 1):
                lay(img, pt.line(n, n, [(px + s * 6, top), (px + s * 18, top - 1)], 5), (40, 26, 18), 0)
            lay(img, pt.line(n, n, [(px - 9, top + 26), (px + 9, top + 26)], 5 if k % 2 else 8), (58, 36, 26), 0)
            if k % 3 == 2:                                     # a headscarf
                lay(img, pt.poly(n, n, [(px - 30, top - 6), (px, top - 40), (px + 30, top - 6), (px + 40, top + 40),
                                        (px + 24, top + 10), (px, top - 18), (px - 26, top + 2)]), (136, 52, 40))
            else:                                              # a straw hat
                lay(img, pt.ellipse(n, n, px, top - 20, 56, 13), (182, 150, 94))
                lay(img, pt.ellipse(n, n, px, top - 34, 27, 20), (168, 136, 84))
                lay(img, pt.line(n, n, [(px - 25, top - 27), (px + 25, top - 27)], 6), (112, 50, 36), 0)
    img = ut._age(img, 411, 13.0, 5.0)
    img = ut._streaks(img, 412, 0.18)
    flake = pt.warp(ut.mask01(ut.spec(413, n, n, 3, 90, 1.5), 1.8, 0.15), ut.spec(414, n, n, 30, 200, 0.4) * 3,
                    ut.spec(415, n, n, 30, 200, 0.4) * 3)
    img = ut._mix(img, (158, 146, 122), flake)
    img = ut._shade(img, -pt.relief(flake, 24.0))
    img = ut._rising_damp(img, 416, 0.2, 0.55)
    border = 1 - pt.rect(n, n, 12, 12, n - 12, n - 12)
    img = ut._mix(img, (92, 68, 48), border * 0.85)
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
for _k in ('coast', 'people'):
    _add('mural_' + _k, 'wall_stone@mkp_mural_' + _k, mural, _k)
_add('clock', 'wall_metal@mkp_clock', clock_face)
_add('rose', 'wall_stone@mkp_rose', rose_window)
_add('grille', 'wall_metal@mkp_grille', grille)

ut.textures.MAKERS.update(ut.MAKERS)
