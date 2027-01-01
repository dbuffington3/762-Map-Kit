"""Low-poly things that lie about in a town or on a battlefield, each with its own drawn texture.

Every function takes a random.Random and returns a geom.Piece standing on the ground at the origin.  A piece that
should stop a walker carries solids; kit/clutter.py decides whether it is placed to block or only drawn.
The textures are painted by the code here (names with "mk_"); nothing is taken from the game.
"""
import math
import random

import numpy as np

import geom
import textures as own_textures
import urban_textures as ut
import urban_textures_paint as pt
from geom import Piece, turn

S = 256


def _speck(seed, lo=4, hi=60, falloff=1.0):
    return ut.spec(seed, S, S, lo, hi, falloff)


def _base(seed, colour, mottle=10.0, grain=5.0):
    return ut._age(ut._solid(colour, S, S), seed, mottle, grain)


def _mask(x0, y0, x1, y1, radius=0.0):
    return pt.rect(S, S, x0, y0, x1, y1, radius)


def _paint(img, mask, colour, alpha=1.0):
    return ut._mix(img, colour, mask * alpha)


def _rust(img, seed, amount):
    n = _speck(seed, 3, 26, 1.2) + _speck(seed + 1, 20, 90, 0.5) * 0.45
    img = _paint(img, ut.mask01(n, 1.0, 0.7), (112, 66, 38), amount)
    img = _paint(img, ut.mask01(n, 1.7, 0.6), (64, 38, 26), amount)
    return ut._streaks(img, seed + 2, amount * 0.75, colour=(92, 56, 34))


def _stencil(img, words, box, colour, seed, alpha=0.85):
    worn = ut.mask01(_speck(seed, 10, 90, 0.6), -0.7, 1.3)
    return _paint(img, pt.text(S, S, words, 'stencil', box) * worn, colour, alpha)


# --- the pictures.  v = 0 is the top row of each -------------------------------------------------------------------
def drum(colour):
    """A steel drum: rows 0-184 go once round the side, the square at the bottom left is the lid."""
    base = {'blue': (56, 76, 104), 'red': (126, 56, 44), 'olive': (84, 90, 58), 'rust': (112, 82, 58)}[colour]
    img = _base(8100, base, 11, 5)
    for y in (4, 58, 118, 172):                                   # the rolling hoops and the rims
        img = _paint(img, _mask(0, y, S, y + 5), (214, 204, 180), 0.22)
        img = _paint(img, _mask(0, y + 5, S, y + 11), (16, 12, 8), 0.45)
    img = _stencil(img, 'GASOIL' if colour != 'olive' else 'COMB 200L', (24, 70, 112, 106), (206, 196, 166), 8101)
    img = _stencil(img, 'No 318', (150, 130, 222, 154), (206, 196, 166), 8102, 0.6)
    img = _rust(img, 8103, 0.9 if colour == 'rust' else 0.62)
    img[184:] = _base(8104, tuple(c * 0.85 for c in base), 12, 5)[184:]
    for r, shade, a in ((34, (20, 16, 12), 0.6), (31, (190, 180, 160), 0.3), (27, (20, 16, 12), 0.35)):
        img = _paint(img, pt.ellipse(S, S, 36, 220, r, r) - pt.ellipse(S, S, 36, 220, r - 2, r - 2), shade, a)
    img = _paint(img, pt.ellipse(S, S, 48, 210, 6, 6), (30, 24, 18))
    img = _paint(img, pt.ellipse(S, S, 47, 209, 3.5, 3.5), (128, 116, 96))
    return ut._tga(_rust(img, 8105, 0.3))


def cardboard():
    """Top half: a side of a carton with its label.  Bottom half: the top, with the tape."""
    img = _base(8110, (142, 108, 70), 9, 6)
    for x in range(0, S, 5):                                      # the flutes showing through
        img = _paint(img, _mask(x, 0, x + 2, S), (96, 70, 44), 0.1)
    for y in (0, 122, 128, 250):
        img = _paint(img, _mask(0, y, S, y + 5), (74, 52, 32), 0.7)
    for x in (0, 251):
        img = _paint(img, _mask(x, 0, x + 5, S), (74, 52, 32), 0.55)
    img = _paint(img, _mask(150, 28, 232, 88), (206, 198, 174), 0.92)
    for k, y in enumerate((36, 46, 56)):
        img = _paint(img, _mask(158, y, 218 - k * 12, y + 4), (46, 40, 34), 0.75)
    for x in range(160, 224, 5):
        img = _paint(img, _mask(x, 66, x + (x % 3) + 1, 82), (30, 26, 22), 0.85)
    img = _stencil(img, 'CAFE 24', (24, 42, 128, 80), (62, 36, 24), 8111)
    img = _paint(img, _mask(0, 176, S, 206), (178, 146, 94), 0.85)          # tape
    img = _paint(img, _mask(0, 190, S, 193), (60, 42, 26), 0.7)
    img = ut._streaks(img, 8112, 0.3, colour=(84, 62, 40))
    img[:128] = ut._rising_damp(img[:128], 8113, 0.4, 0.5)
    return ut._tga(img)


def ammo():
    """Top half: the long side of an ammunition box.  Bottom left: its lid; bottom right: its end."""
    img = _base(8120, (86, 88, 54), 9, 5)
    for y in range(0, S, 32):
        img = _paint(img, _mask(0, y, S, y + 2), (24, 22, 12), 0.75)
        img = _paint(img, _mask(0, y + 2, S, y + 4), (168, 162, 116), 0.3)
    for x0 in (14, 228):
        img = _paint(img, _mask(x0, 0, x0 + 14, 128), (52, 52, 36))
        for y in (12, 64, 112):
            img = _paint(img, pt.ellipse(S, S, x0 + 7, y, 3, 3), (150, 140, 112))
    img = _stencil(img, '7.62x39  1320', (42, 24, 214, 62), (210, 190, 108), 8121)
    img = _stencil(img, 'LOT 14-72', (70, 76, 186, 102), (204, 196, 166), 8122, 0.7)
    for x0, x1 in ((0, 128), (128, 256)):
        for y in (132, 248):
            img = _paint(img, _mask(x0 + 4, y - 3, x1 - 4, y + 4), (56, 56, 38), 0.9)
    img = _stencil(img, 'CARTUCHOS', (14, 176, 114, 208), (206, 188, 108), 8123)
    img = _paint(img, _mask(164, 172, 220, 196, 10), (40, 36, 26), 0.9)     # rope handle
    img = _paint(img, _mask(170, 178, 214, 188, 5), (126, 104, 70))
    wear = ut.mask01(_speck(8124, 5, 80, 0.8), 1.3, 0.5)
    img = _paint(img, wear, (146, 118, 78), 0.7)
    return ut._tga(img)


def olive():
    img = _base(8130, (80, 86, 56), 10, 4)
    img = _paint(img, _mask(20, 20, 236, 236, 26) - _mask(30, 30, 226, 226, 20), (20, 22, 12), 0.45)
    img = _paint(img, pt.line(S, S, [(44, 44), (212, 212)], 8) + pt.line(S, S, [(212, 44), (44, 212)], 8),
                 (176, 176, 128), 0.16)
    img = _stencil(img, 'M2 A1', (66, 108, 190, 148), (208, 190, 110), 8131, 0.8)
    img = _paint(img, ut.mask01(_speck(8132, 8, 90, 0.6), 1.5, 0.5), (156, 146, 120), 0.8)
    return ut._tga(_rust(img, 8133, 0.3))


def burlap():
    img = _base(8140, (140, 118, 82), 12, 6)
    y, x = np.mgrid[0:S, 0:S]
    weave = np.sin(x * math.pi / 4) * np.sin(y * math.pi / 4)
    img = ut._shade(img, weave * 16)
    img = ut._shade(img, ut.spec(8141, S, S, 2, 60, 0.6, (1.0, 8.0)) * 7)
    img = ut._shade(img, ut.spec(8142, S, S, 2, 60, 0.6, (8.0, 1.0)) * 7)
    img = _paint(img, _mask(0, 124, S, 129), (66, 52, 34), 0.6)             # the seam
    for x0 in range(4, S, 12):
        img = _paint(img, _mask(x0, 121, x0 + 4, 133), (188, 168, 126), 0.5)
    img = _paint(img, ut.mask01(_speck(8143, 2, 14, 1.3), 1.0, 1.0), (86, 68, 44), 0.55)
    return ut._tga(img)


def bag_black():
    img = _base(8150, (42, 42, 46), 4, 3)
    n = ut.spec(8151, S, S, 3, 18, 0.9) + ut.spec(8152, S, S, 14, 40, 0.6) * 0.5
    crease = np.clip(1.0 - np.abs(n) * 3.2, 0, 1)
    img = _paint(img, crease, (128, 132, 144), 0.55)
    img = _paint(img, np.roll(crease, 4, 0), (10, 10, 12), 0.6)
    return ut._tga(ut._rising_damp(img, 8153, 0.3, 0.7, (96, 84, 62)))


def cinder():
    """A hollow block: the top three quarters a long face, the bottom strip the face with the two holes."""
    img = _base(8160, (134, 130, 120), 11, 11)
    img = _paint(img, ut.mask01(_speck(8161, 30, 110, 0.3), 1.2, 0.5), (66, 62, 54), 0.55)
    img = _paint(img, _mask(0, 0, S, 6) + _mask(0, 0, 6, 192) + _mask(S - 6, 0, S, 192), (190, 184, 170), 0.4)
    img = _paint(img, _mask(0, 182, S, 192), (50, 46, 40), 0.6)
    for x0 in (30, 144):
        img = _paint(img, _mask(x0 - 4, 204, x0 + 86, 246, 9), (186, 180, 166), 0.6)
        img = _paint(img, _mask(x0, 208, x0 + 82, 242, 7), (26, 24, 22), 0.95)
    return ut._tga(img)


def brick():
    """Top half: the long face of one brick.  Bottom half: its frogged top."""
    img = _base(8170, (138, 76, 52), 15, 9)
    img = _paint(img, ut.mask01(_speck(8171, 6, 50, 0.8), 1.0, 0.8), (96, 52, 38), 0.7)
    img = _paint(img, ut.mask01(_speck(8172, 40, 110, 0.3), 1.3, 0.4), (196, 172, 138), 0.6)
    img = _paint(img, ut.mask01(_speck(8173, 3, 16, 1.2), 1.1, 0.7), (170, 164, 150), 0.6)      # old mortar
    for y0, y1 in ((0, 128), (128, 256)):
        img = _paint(img, _mask(0, y0, S, y0 + 7), (202, 156, 120), 0.45)
        img = _paint(img, _mask(0, y1 - 8, S, y1), (52, 28, 20), 0.55)
    img = _paint(img, _mask(46, 160, 210, 224, 22), (58, 32, 24), 0.6)
    return ut._tga(img)


def tyre():
    """Rows 0-80 are the tread; the square below is a sidewall seen face on."""
    img = _base(8180, (44, 42, 40), 6, 4)
    for x in range(0, S, 22):
        img = _paint(img, pt.poly(S, S, [(x, 0), (x + 9, 0), (x + 17, 40), (x + 9, 80), (x, 80), (x + 8, 40)]),
                     (8, 8, 8), 0.85)
    img = _paint(img, _mask(0, 36, S, 44), (10, 10, 10), 0.8)
    for r, c, a in ((86, (92, 88, 82), 0.5), (78, (12, 12, 12), 0.7), (70, (80, 76, 70), 0.45),
                    (50, (10, 10, 10), 0.7), (44, (70, 66, 60), 0.6)):
        ring = pt.ellipse(S, S, 128, 168, r, r) - pt.ellipse(S, S, 128, 168, r - 4, r - 4)
        img = _paint(img, ring, c, a)
    img = _stencil(img, 'CAUCHO 750-16', (78, 98, 178, 112), (150, 144, 132), 8181, 0.7)
    dust = ut.mask01(_speck(8182, 3, 30, 1.1), 0.6, 1.2)
    return ut._tga(_paint(img, dust, (122, 104, 76), 0.4))


def timber():
    """Weathered boards running across: four to the picture, with nail heads at the ends."""
    img = _base(8190, (128, 104, 74), 12, 6)
    img = ut._shade(img, ut.spec(8191, S, S, 2, 70, 0.7, (12.0, 1.0)) * 17)
    img = _paint(img, ut.mask01(ut.spec(8192, S, S, 2, 20, 1.2, (6.0, 1.0)), 0.7, 0.9), (128, 124, 112), 0.6)
    for y in range(0, S, 64):
        img = _paint(img, _mask(0, y, S, y + 3), (30, 22, 14), 0.85)
        img = _paint(img, _mask(0, y + 3, S, y + 6), (196, 170, 126), 0.35)
        for x in (10, 120, 244):
            img = _paint(img, pt.ellipse(S, S, x, y + 32, 4, 4), (30, 22, 18), 0.9)
            img = _paint(img, pt.ellipse(S, S, x, y + 31, 2, 2), (150, 128, 108))
    for k, (x, y) in enumerate(((70, 40), (190, 104), (40, 168), (160, 226))):
        img = _paint(img, pt.ellipse(S, S, x, y, 9, 5), (66, 46, 30), 0.8)
    return ut._tga(img)


def rust():
    img = _base(8200, (100, 74, 56), 16, 9)
    img = _rust(img, 8201, 0.95)
    img = _paint(img, ut.mask01(_speck(8204, 4, 30, 1.0), 1.4, 0.6), (126, 128, 126), 0.6)
    for x in range(8, S, 64):
        img = _paint(img, pt.ellipse(S, S, x, 12, 4, 4), (40, 28, 20), 0.9)
    return ut._tga(img)


def gas():
    img = _base(8210, (150, 92, 42), 10, 4)
    img = _paint(img, _mask(0, 30, S, 70), (188, 180, 160), 0.85)
    img = _stencil(img, 'GAS  15 kg', (40, 38, 216, 62), (60, 40, 30), 8211)
    for y in (0, 214):
        img = _paint(img, _mask(0, y, S, y + 8), (20, 14, 10), 0.5)
    img = _paint(img, ut.mask01(_speck(8212, 8, 80, 0.7), 1.4, 0.5), (90, 70, 56), 0.8)
    return ut._tga(_rust(img, 8213, 0.45))


def bottlecrate():
    """Top half: the side of a plastic bottle crate.  Bottom half: seen from above, with the bottles."""
    img = _base(8220, (134, 56, 42), 7, 3)
    for x in range(18, 240, 38):
        img = _paint(img, _mask(x, 52, x + 24, 108, 6), (24, 12, 10), 0.85)
    img = _paint(img, _mask(78, 14, 178, 40, 12), (20, 10, 8), 0.9)
    img = _paint(img, _mask(0, 0, S, 7) + _mask(0, 118, S, 128), (206, 140, 116), 0.4)
    top = _base(8221, (36, 22, 18), 5, 3)
    for i in range(5):
        for j in range(3):
            x, y = 28 + i * 50, 150 + j * 42
            top = _paint(top, pt.ellipse(S, S, x, y, 18, 16), (44, 74, 48))
            top = _paint(top, pt.ellipse(S, S, x, y, 9, 8), (150, 142, 122))
            top = _paint(top, pt.ellipse(S, S, x - 4, y - 4, 3, 3), (196, 206, 190))
    img[128:] = top[128:]
    img = _paint(img, _mask(0, 128, S, 135) + _mask(0, 249, S, 256) + _mask(0, 128, 7, 256) + _mask(249, 128, 256, 256),
                 (150, 68, 50))
    return ut._tga(img)


DRUMS = {c: 'obj_metal@mk_drum_' + c for c in ('blue', 'red', 'olive', 'rust')}
CARD, AMMO, OLIVE = 'obj_wood@mk_cardboard', 'obj_wood@mk_ammo', 'obj_metal@mk_olive'
BURLAP, BAG = 'obj_stone@mk_burlap', 'obj_stone@mk_bagblack'
CINDER, BRICK = 'wall_stone@mk_cinder', 'wall_stone@mk_brick'
TYRE, TIMBER = 'obj_stone@mk_tyre', 'wall_wood@mk_timber'
RUST, GAS, BOTTLES = 'wall_metal@mk_rust', 'obj_metal@mk_gas', 'obj_wood@mk_bottlecrate'
MAKERS = {name: (lambda c=c: drum(c)) for c, name in DRUMS.items()}
MAKERS.update({CARD: cardboard, AMMO: ammo, OLIVE: olive, BURLAP: burlap, BAG: bag_black, CINDER: cinder,
               BRICK: brick, TYRE: tyre, TIMBER: timber, RUST: rust, GAS: gas, BOTTLES: bottlecrate})
own_textures.MAKERS.update(MAKERS)


# --- shapes --------------------------------------------------------------------------------------------------------
def quad(p, tex, pts, uv=(0, 0, 1, 1), out=(0, 1, 0), kind='trim'):
    """Four corners going round a face, showing the rectangle uv the right way round from outside (the game's
    world is left-handed, so u runs from the second corner to the first)."""
    u0, v0, u1, v1 = uv
    p.mesh(tex, 1, kind).poly(pts, [(u1, v1), (u0, v1), (u0, v0), (u1, v0)], out)


def box(p, tex, x, z, w, d, h, y=0.0, yaw=0.0, side=(0, 0, 1, 1), top=None, end=None, kind='trim', bottom=False):
    """A box w along x and d along z.  side: the uv of the long faces, end: of the short ones, top: of the lid."""
    def at(a, b, up):
        dx, dz = turn(a * w / 2, b * d / 2, yaw)
        return (x + dx, y + up * h, z + dz)
    for a, b, uv in ((( -1, 1), (1, 1), side), ((1, -1), (-1, -1), side), ((1, 1), (1, -1), end or side),
                     ((-1, -1), (-1, 1), end or side)):
        dx, dz = turn((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, yaw)
        quad(p, tex, [at(*a, 0), at(*b, 0), at(*b, 1), at(*a, 1)], uv, (dx, 0, dz), kind)
    quad(p, tex, [at(-1, 1, 1), at(1, 1, 1), at(1, -1, 1), at(-1, -1, 1)], top or side, (0, 1, 0), kind)
    if bottom:
        quad(p, tex, [at(-1, -1, 0), at(1, -1, 0), at(1, 1, 0), at(-1, 1, 0)], top or side, (0, -1, 0), kind)


def lathe(p, tex, profile, n=10, x=0.0, y=0.0, z=0.0, kind='trim', around=1.0, jitter=None, squash=1.0):
    """A shape turned about the upright.  profile: [(radius, height, v)] from the bottom; around: uv once round."""
    rings = []
    for r, h, _ in profile:
        ring = []
        for i in range(n):
            k = 1.0 + (jitter.uniform(-0.12, 0.12) if jitter else 0.0)
            ring.append((x + r * k * math.cos(math.tau * i / n), y + h * (k if jitter else 1.0),
                         z + r * k * squash * math.sin(math.tau * i / n)))
        rings.append(ring)
    mesh = p.mesh(tex, 1, kind)
    mid = (x, y + (profile[0][1] + profile[-1][1]) / 2, z)
    for k in range(len(profile) - 1):
        for i in range(n):
            j = (i + 1) % n
            q = [rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]]
            u0, u1 = around * (1 - i / n), around * (1 - (i + 1) / n)
            out = np.mean(q, axis=0) - mid
            if abs(profile[k + 1][1] - profile[k][1]) < 0.02:
                out = (0, 1 if profile[k + 1][0] <= profile[k][0] else -1, 0)
            mesh.poly(q, [(u0, profile[k][2]), (u1, profile[k][2]), (u1, profile[k + 1][2]), (u0, profile[k + 1][2])], out)
    return rings


def lid(p, tex, ring, centre=(0.5, 0.5), radius=(0.5, 0.5), kind='trim', up=1):
    n = len(ring)
    p.mesh(tex, 1, kind).poly(ring, [(centre[0] + radius[0] * math.cos(math.tau * i / n),
                                      centre[1] + radius[1] * math.sin(math.tau * i / n)) for i in range(n)],
                              (0, up, 0))


def moved(p, part, x=0.0, y=0.0, z=0.0, yaw=0.0, tip=0.0, lean=0.0):
    """Add `part` to p: tipped about its x axis, leant about its z axis, turned, then carried to (x, y, z)."""
    def move(v):
        a, b, c = v
        b, c = b * math.cos(tip) - c * math.sin(tip), b * math.sin(tip) + c * math.cos(tip)
        a, b = a * math.cos(lean) - b * math.sin(lean), a * math.sin(lean) + b * math.cos(lean)
        dx, dz = turn(a, c, yaw)
        return (x + dx, y + b, z + dz)
    for key, mesh in part.meshes.items():
        m = p.mesh(*key)
        base = len(m.verts)
        m.verts += [move(v) for v in mesh.verts]
        m.uvs += mesh.uvs
        m.faces += [tuple(i + base for i in f) for f in mesh.faces]


# --- things of the ordinary world ----------------------------------------------------------------------------------
def cardboard_boxes(rng):
    p = Piece()
    spots = [(-0.3, 0.0, 0.0), (0.3, 0.05, 0.0), (-0.22, 0.02, 0.36), (0.72, -0.1, 0.0)]
    for i, (x, z, y) in enumerate(spots[:rng.randint(3, 4)]):
        w, d, h = rng.uniform(0.42, 0.56), rng.uniform(0.34, 0.46), 0.36 if i < 2 else rng.uniform(0.26, 0.34)
        box(p, CARD, x, z, w, d, h, y, rng.uniform(-0.3, 0.3), (0, 0, 1, 0.5), (0, 0.5, 1, 1))
    flap = Piece()                                      # a flattened carton beside them
    quad(flap, CARD, [(-0.35, 0, 0.25), (0.35, 0, 0.25), (0.35, 0, -0.25), (-0.35, 0, -0.25)], (0, 0.5, 1, 1))
    moved(p, flap, 0.2, 0.015, 0.55, rng.uniform(-1, 1))
    p.block(-0.6, -0.28, 0.6, 0.3, 0, 0.65)
    return p


def wooden_crates(rng):
    p = Piece()
    side, stencil, top = ut.T('crate'), ut.T('crate_stencil'), ut.T('crate_lid')

    def crate(x, y, z, size, yaw):
        box(p, rng.choice((side, stencil)), x, z, size, size, size, y, yaw, kind='solid')
        quad(p, top, [(x + turn(a, b, yaw)[0], y + size + 0.004, z + turn(a, b, yaw)[1])
                      for a, b in ((-size / 2, size / 2), (size / 2, size / 2), (size / 2, -size / 2),
                                   (-size / 2, -size / 2))], kind='solid')
    crate(-0.38, 0, 0.0, 0.72, rng.uniform(-0.15, 0.15))
    crate(0.42, 0, 0.04, 0.62, rng.uniform(-0.35, 0.35))
    crate(-0.34, 0.72, 0.0, 0.52, rng.uniform(-0.5, 0.5))
    p.block(-0.76, -0.38, 0.75, 0.38, 0, 1.2)
    return p


def _drum(colour):
    p = Piece()
    tex = DRUMS[colour]
    rings = lathe(p, tex, [(0.285, 0.0, 0.72), (0.3, 0.035, 0.69), (0.29, 0.06, 0.66), (0.29, 0.86, 0.04),
                           (0.3, 0.885, 0.02), (0.285, 0.92, 0.0)], 12)
    lid(p, tex, rings[-1], (36 / 256, 220 / 256), (34 / 256, 34 / 256))
    lid(p, tex, rings[0], (36 / 256, 220 / 256), (34 / 256, 34 / 256), up=-1)
    return p


def oil_drums(rng):
    p = Piece()
    colours = ('blue', 'red', 'olive', 'rust')
    for x, z in ((-0.36, 0.0), (0.3, -0.04)):
        moved(p, _drum(rng.choice(colours)), x, 0, z, rng.uniform(0, 6.28))
        p.block(x - 0.3, z - 0.3, x + 0.3, z + 0.3, 0, 0.92)
    moved(p, _drum(rng.choice(colours)), 0.2, 0.3, 0.66, rng.uniform(1.2, 1.9), tip=math.pi / 2)     # one on its side
    p.block(-0.3, 0.36, 0.75, 0.96, 0, 0.58)
    return p


def _tyre():
    p = Piece()
    profile = [(0.19, 0.03), (0.3, 0.0), (0.385, 0.03), (0.4, 0.07), (0.4, 0.17), (0.385, 0.21), (0.3, 0.24),
               (0.19, 0.21)]
    n = 12
    mesh = p.mesh(TYRE, 1, 'trim')
    for k in range(len(profile)):
        (r0, h0), (r1, h1) = profile[k], profile[(k + 1) % len(profile)]
        tread = k in (2, 3, 4)
        for i in range(n):
            a, b = math.tau * i / n, math.tau * (i + 1) / n
            q = [(r * math.cos(t), h, r * math.sin(t)) for r, h, t in
                 ((r0, h0, a), (r0, h0, b), (r1, h1, b), (r1, h1, a))]
            mid = np.array((0.29 * math.cos((a + b) / 2), 0.12, 0.29 * math.sin((a + b) / 2)))
            if tread:
                u0, u1 = 3.0 * i / n, 3.0 * (i + 1) / n
                uv = [(u0, h0 / 0.24 * 0.31), (u1, h0 / 0.24 * 0.31), (u1, h1 / 0.24 * 0.31), (u0, h1 / 0.24 * 0.31)]
            else:
                uv = [(0.5 + q_[0] / 0.4 * 86 / 256, 168 / 256 + q_[2] / 0.4 * 86 / 256) for q_ in q]
            mesh.poly(q, uv, np.mean(q, axis=0) - mid)
    return p


def tyre_pile(rng):
    p = Piece()
    for k in range(rng.randint(2, 3)):
        moved(p, _tyre(), rng.uniform(-0.04, 0.04), k * 0.235, rng.uniform(-0.04, 0.04), rng.uniform(0, 6.28))
    moved(p, _tyre(), 0.72, 0.0, 0.18, rng.uniform(0, 6.28))
    moved(p, _tyre(), -0.62, 0.36, 0.05, math.pi / 2 + rng.uniform(-0.3, 0.3), tip=math.pi / 2 - 0.28)
    p.block(-0.75, -0.4, 1.1, 0.6, 0, 0.7)
    return p


def _pallet(rng):
    p = Piece()
    for x in (-0.54, 0.0, 0.54):
        box(p, TIMBER, x, 0, 0.1, 0.9, 0.09, 0, 0, (0, 0, 0.6, 0.22), (0, 0.25, 0.3, 0.5), kind='solid')
    for k, z in enumerate((-0.39, -0.195, 0.0, 0.195, 0.39)):
        v = (k % 4) * 0.25
        box(p, TIMBER, rng.uniform(-0.01, 0.01), z, 1.2, 0.12, 0.028, 0.09, 0, (0, v, 1, v + 0.1), (0, v, 1, v + 0.24),
            kind='solid')
    return p


def pallet_stack(rng):
    p = Piece()
    high = rng.randint(3, 5)
    for k in range(high):
        moved(p, _pallet(rng), rng.uniform(-0.05, 0.05), k * 0.125, rng.uniform(-0.04, 0.04), rng.uniform(-0.12, 0.12))
    moved(p, _pallet(rng), 0.0, 0.42, 0.66, rng.uniform(-0.1, 0.1), tip=-math.pi / 2 + 0.3)     # one leant on it
    p.block(-0.65, -0.48, 0.65, 0.75, 0, high * 0.125)
    return p


def _lump(p, tex, rng, x, z, y, r, high, neck=True):
    profile = [(r * 0.8, 0.0, 1.0), (r, high * 0.28, 0.72), (r * 0.86, high * 0.66, 0.34), (r * 0.36, high * 0.94, 0.1)]
    rings = lathe(p, tex, profile, 8, x, y, z, around=2.0, jitter=rng)
    lid(p, tex, rings[-1], radius=(0.1, 0.1))
    if neck:
        knot = lathe(p, tex, [(r * 0.14, high * 0.9, 0.1), (r * 0.3, high * 1.16, 0.0)], 5, x, y, z)
        lid(p, tex, knot[-1], radius=(0.1, 0.1))


def bin_bags(rng):
    p = Piece()
    for x, z, r, y in ((-0.3, 0.0, 0.3, 0.0), (0.24, 0.08, 0.27, 0.0), (0.02, -0.22, 0.25, 0.0),
                       (-0.02, 0.02, 0.22, 0.3))[:rng.randint(3, 4)]:
        _lump(p, BAG, rng, x + rng.uniform(-0.05, 0.05), z, y, r, r * rng.uniform(1.35, 1.6))
    p.block(-0.6, -0.45, 0.52, 0.36, 0, 0.7)
    return p


def _sack(p, rng, x, z, y, yaw, lean=0.0):
    part = Piece()
    # a filled sack lying down: a pinched, rounded section run along x
    xs = [(-0.34, 0.45), (-0.27, 0.9), (0.0, 1.0), (0.27, 0.9), (0.34, 0.4)]
    ring = [(-0.17, 0.0), (-0.21, 0.07), (-0.14, 0.17), (0.0, 0.2), (0.14, 0.17), (0.21, 0.07), (0.17, 0.0)]
    m = part.mesh(BURLAP, 1, 'trim')
    pts = [[(a, h * k, b * k) for b, h in ring] for a, k in xs]
    for i in range(len(xs) - 1):
        for j in range(len(ring) - 1):
            q = [pts[i][j], pts[i + 1][j], pts[i + 1][j + 1], pts[i][j + 1]]
            u0, u1 = (xs[i][0] + 0.34) / 0.68, (xs[i + 1][0] + 0.34) / 0.68
            m.poly(q, [(u0, j / 6), (u1, j / 6), (u1, (j + 1) / 6), (u0, (j + 1) / 6)],
                   np.mean(q, axis=0) - (np.mean(q, axis=0)[0], 0.08, 0))
    for i, way in ((0, -1), (len(xs) - 1, 1)):
        m.poly(pts[i], [(0.5 + b * 2, h * 3) for _, h, b in pts[i]], (way, 0, 0))
    moved(p, part, x, y, z, yaw, lean=lean)


def sacks(rng):
    p = Piece()
    for x, y, z in ((-0.36, 0, 0), (0.36, 0, 0.02), (-0.34, 0, 0.42), (0.02, 0.19, 0.04), (0.3, 0.19, 0.36)):
        _sack(p, rng, x, z, y, rng.uniform(-0.25, 0.25))
    _sack(p, rng, 0.82, 0.25, 0.06, 1.3, 0.35)
    p.block(-0.72, -0.22, 0.95, 0.62, 0, 0.45)
    return p


def _cinder_block():
    p = Piece()
    box(p, CINDER, 0, 0, 0.4, 0.2, 0.2, side=(0, 0, 1, 0.75), top=(0, 0.75, 1, 1), end=(0, 0, 0.5, 0.75), bottom=True)
    return p


def cinder_blocks(rng):
    p = Piece()
    for row, count in enumerate((3, 3, 2)):
        for i in range(count):
            moved(p, _cinder_block(), -0.42 + i * 0.42 + row * 0.02, row * 0.2, rng.uniform(-0.02, 0.02),
                  rng.uniform(-0.08, 0.08))
    moved(p, _cinder_block(), 0.55, 0.0, 0.42, 0.7)
    moved(p, _cinder_block(), -0.45, 0.0, 0.36, -0.4, tip=math.pi / 2)
    p.block(-0.64, -0.12, 0.64, 0.12, 0, 0.6)
    return p


def _brick():
    p = Piece()
    box(p, BRICK, 0, 0, 0.22, 0.105, 0.065, side=(0, 0, 1, 0.5), top=(0, 0.5, 1, 1), end=(0, 0, 0.5, 0.5), bottom=True)
    return p


def brick_pile(rng):
    p = Piece()
    for row in range(5):
        for i in range(4 if row < 3 else rng.randint(2, 3)):
            moved(p, _brick(), -0.34 + i * 0.228 + (row % 2) * 0.1, row * 0.066, rng.uniform(-0.01, 0.01),
                  rng.uniform(-0.06, 0.06))
    for _ in range(9):
        moved(p, _brick(), rng.uniform(-0.6, 0.6), 0.0, rng.uniform(0.14, 0.55), rng.uniform(0, 6.28),
              lean=rng.uniform(-0.15, 0.15))
    p.block(-0.46, -0.07, 0.55, 0.07, 0, 0.34)
    return p


def gas_bottles(rng):
    p = Piece()
    for k, x in enumerate((-0.22, 0.14, 0.46)[:rng.randint(2, 3)]):
        part = Piece()
        rings = lathe(part, GAS, [(0.13, 0.0, 0.98), (0.155, 0.03, 0.95), (0.155, 0.46, 0.25), (0.12, 0.55, 0.12),
                                  (0.05, 0.59, 0.05)], 10)
        lid(part, GAS, rings[-1], radius=(0.05, 0.05))
        collar = lathe(part, RUST, [(0.09, 0.56, 1.0), (0.09, 0.66, 0.75)], 8)
        box(part, RUST, 0, 0, 0.05, 0.05, 0.1, 0.57, 0.4, (0, 0, 0.2, 0.2))
        if k < 2:
            moved(p, part, x, 0, rng.uniform(-0.04, 0.04), rng.uniform(0, 6.28))
        else:
            moved(p, part, x + 0.05, 0.16, 0.2, rng.uniform(0.8, 2.0), tip=math.pi / 2)
    p.block(-0.38, -0.17, 0.3, 0.17, 0, 0.62)
    return p


def _jerrycan(tex):
    p = Piece()
    box(p, tex, 0, 0, 0.34, 0.15, 0.4, end=(0.3, 0, 0.6, 1), top=(0.1, 0.1, 0.9, 0.4), bottom=True)
    for x in (-0.09, 0.0, 0.09):                        # three handles
        box(p, tex, x, 0, 0.025, 0.11, 0.05, 0.4, 0, (0.4, 0.4, 0.5, 0.5))
    box(p, tex, 0.0, 0, 0.22, 0.03, 0.02, 0.45, 0, (0.4, 0.4, 0.9, 0.5))
    box(p, RUST, -0.13, 0, 0.05, 0.05, 0.055, 0.4, 0.5, (0, 0, 0.2, 0.2))
    return p


def jerrycans(rng):
    p = Piece()
    moved(p, _jerrycan(OLIVE), -0.2, 0, 0.0, rng.uniform(-0.2, 0.2))
    moved(p, _jerrycan(OLIVE), 0.18, 0, 0.03, rng.uniform(-0.4, 0.4))
    moved(p, _jerrycan(OLIVE), 0.55, 0.075, 0.2, rng.uniform(-1.0, 1.0), tip=math.pi / 2)
    p.block(-0.38, -0.1, 0.36, 0.1, 0, 0.45)
    return p


def buckets(rng):
    p = Piece()
    for tex, x, z, tip, y in ((RUST, -0.22, 0.0, 0.0, 0.0), (OLIVE, 0.2, 0.12, math.pi / 2 - 0.12, 0.15)):
        part = Piece()
        rings = lathe(part, tex, [(0.11, 0.0, 1.0), (0.145, 0.28, 0.1), (0.16, 0.29, 0.0)], 9, around=2.0)
        inside = lathe(part, tex, [(0.145, 0.29, 0.0), (0.1, 0.04, 1.0)], 9, around=2.0)
        lid(part, tex, inside[-1], radius=(0.2, 0.2))
        lid(part, tex, rings[0], radius=(0.2, 0.2), up=-1)
        moved(p, part, x, y, z, rng.uniform(0, 6.28), tip=tip)
    basin = Piece()
    rings = lathe(basin, RUST, [(0.2, 0.0, 1.0), (0.3, 0.12, 0.3), (0.32, 0.13, 0.2)], 10, around=2.0)
    inside = lathe(basin, RUST, [(0.3, 0.13, 0.2), (0.19, 0.02, 0.9)], 10, around=2.0)
    lid(basin, RUST, inside[-1], radius=(0.3, 0.3))
    moved(p, basin, 0.0, 0.0, -0.45)
    return p


def broken_chair(rng):
    p = Piece()
    part = Piece()
    for x, z, h in ((-0.19, -0.19, 0.92), (0.19, -0.19, 0.92), (-0.19, 0.19, 0.45), (0.19, 0.19, 0.2)):
        box(part, TIMBER, x, z, 0.045, 0.045, h, 0, 0, (0, 0.04, 0.3, 0.2), (0, 0, 0.1, 0.1))
    box(part, TIMBER, -0.07, 0, 0.3, 0.44, 0.03, 0.45, 0, (0, 0.3, 0.6, 0.34), (0, 0.27, 0.5, 0.73), bottom=True)
    for y in (0.62, 0.8):
        box(part, TIMBER, 0, -0.19, 0.38, 0.025, 0.08, y, 0, (0, 0.55, 0.7, 0.7), (0, 0.5, 0.5, 0.55), bottom=True)
    moved(p, part, 0.0, 0.22, 0.0, rng.uniform(0, 6.28), tip=-math.pi / 2 - 0.1)          # thrown over on its back
    loose = Piece()
    box(loose, TIMBER, 0, 0, 0.45, 0.045, 0.04, 0, 0, (0, 0.04, 0.8, 0.2), (0, 0, 0.8, 0.1))
    moved(p, loose, 0.45, 0, 0.3, 0.9)
    moved(p, loose, -0.35, 0, 0.42, -0.4)
    return p


def plank_pile(rng):
    p = Piece()
    for k in range(rng.randint(8, 11)):
        part = Piece()
        long = rng.uniform(1.4, 2.2)
        v = rng.randrange(4) * 0.25 + 0.02
        box(part, TIMBER, 0, 0, long, rng.uniform(0.11, 0.17), 0.035, side=(0, v, long / 1.6, v + 0.08),
            top=(0, v, long / 1.6, v + 0.22), end=(0, v, 0.1, v + 0.08))
        moved(p, part, rng.uniform(-0.2, 0.2), (k // 4) * 0.037, rng.uniform(-0.3, 0.3), rng.uniform(-0.18, 0.18),
              lean=rng.uniform(-0.03, 0.03))
    p.block(-1.0, -0.36, 1.0, 0.36, 0, 0.14)
    return p


def _bottle_crate():
    p = Piece()
    box(p, BOTTLES, 0, 0, 0.45, 0.32, 0.3, side=(0, 0, 1, 0.5), top=(0, 0.5, 1, 1), end=(0.15, 0, 0.85, 0.5))
    return p


def bottle_crates(rng):
    p = Piece()
    for x, y, z, yaw in ((-0.25, 0, 0, 0), (0.24, 0, 0.02, 0.1), (-0.23, 0.3, 0.0, -0.12), (-0.22, 0.6, 0.01, 0.2)):
        moved(p, _bottle_crate(), x, y, z, yaw + rng.uniform(-0.05, 0.05))
    moved(p, _bottle_crate(), 0.62, 0.16, 0.25, 0.8, tip=math.pi / 2)
    p.block(-0.48, -0.17, 0.47, 0.19, 0, 0.9)
    return p


# --- things of the battlefield -------------------------------------------------------------------------------------
def _ammo_box(p, x, y, z, yaw, open_=False):
    w, d, h = 0.74, 0.34, 0.24
    box(p, AMMO, x, z, w, d, h, y, yaw, side=(0, 0, 1, 0.5), top=(0, 0.5, 0.5, 1), end=(0.5, 0.5, 1, 1))
    if open_:                                                   # the cartons inside, the lid stood against it
        quad(p, CARD, [(x + turn(a, b, yaw)[0], y + h + 0.003, z + turn(a, b, yaw)[1])
                       for a, b in ((-w / 2 + 0.03, d / 2 - 0.03), (w / 2 - 0.03, d / 2 - 0.03),
                                    (w / 2 - 0.03, -d / 2 + 0.03), (-w / 2 + 0.03, -d / 2 + 0.03))], (0, 0.5, 1, 1))


def ammo_crates(rng):
    p = Piece()
    _ammo_box(p, -0.05, 0.0, 0.0, rng.uniform(-0.08, 0.08))
    _ammo_box(p, 0.0, 0.24, 0.0, rng.uniform(-0.12, 0.12))
    _ammo_box(p, -0.03, 0.48, -0.01, rng.uniform(-0.2, 0.2))
    _ammo_box(p, 0.88, 0.0, 0.08, rng.uniform(0.2, 0.6), open_=True)
    top = Piece()
    box(top, AMMO, 0, 0, 0.74, 0.34, 0.035, side=(0, 0.9, 1, 1), top=(0, 0.5, 0.5, 1))
    moved(p, top, 0.82, 0.17, 0.42, 0.35, tip=-math.pi / 2 + 0.45)
    p.block(-0.42, -0.19, 1.28, 0.3, 0, 0.72)
    return p


def _can():
    p = Piece()
    box(p, OLIVE, 0, 0, 0.3, 0.16, 0.19, end=(0.25, 0.2, 0.7, 0.8), top=(0.1, 0.05, 0.9, 0.3), bottom=True)
    box(p, RUST, 0, 0, 0.18, 0.02, 0.02, 0.215, 0, (0, 0, 0.5, 0.1))
    for x in (-0.08, 0.08):
        box(p, RUST, x, 0, 0.015, 0.02, 0.025, 0.19, 0, (0, 0, 0.1, 0.1))
    return p


def ammo_cans(rng):
    p = Piece()
    for x, y, z, yaw, tip in ((-0.2, 0, 0.0, 0.1, 0), (0.14, 0, 0.02, -0.15, 0), (-0.18, 0.215, 0.0, 0.3, 0),
                              (0.45, 0.08, 0.2, 1.1, math.pi / 2)):
        moved(p, _can(), x, y, z, yaw + rng.uniform(-0.1, 0.1), tip=tip)
    casings(p, rng, 0.15, 0.4, 16)
    return p


def casings(p, rng, x, z, count):
    """Spent brass, each a tiny three-sided sliver."""
    for _ in range(count):
        cx, cz, a = x + rng.gauss(0, 0.22), z + rng.gauss(0, 0.16), rng.uniform(0, math.tau)
        dx, dz = math.cos(a) * 0.028, math.sin(a) * 0.028
        quad(p, GAS, [(cx - dx, 0.012, cz - dz), (cx + dx, 0.012, cz + dz),
                      (cx + dx - dz * 0.35, 0.02, cz + dz + dx * 0.35), (cx - dx - dz * 0.35, 0.02, cz - dz + dx * 0.35)],
             (0.3, 0.6, 0.5, 0.7))


def sandbag_pile(rng):
    p = Piece()
    for row, count in enumerate((3, 2)):
        for i in range(count):
            _sack(p, rng, -0.64 + i * 0.64 + row * 0.32, rng.uniform(-0.04, 0.04), row * 0.17, rng.uniform(-0.12, 0.12))
    _sack(p, rng, 0.55, 0.42, 0.0, 0.7)
    _sack(p, rng, -0.3, 0.44, 0.0, -0.4)
    p.block(-0.98, -0.22, 0.98, 0.22, 0, 0.38)
    return p


def hedgehog(rng):
    """Three angle irons bolted at the middle: stops a vehicle."""
    p = Piece()
    for tip, lean, yaw in ((0.0, 0.95, 0.0), (0.0, 0.95, 2.094), (0.0, 0.95, 4.189)):
        beam = Piece()
        box(beam, RUST, 0, 0, 0.11, 0.025, 1.5, -0.75, 0, (0, 0, 0.3, 1.0), (0, 0, 0.2, 0.1), bottom=True)
        box(beam, RUST, 0.043, 0.045, 0.025, 0.09, 1.5, -0.75, 0, (0.3, 0, 0.55, 1.0), (0, 0, 0.1, 0.1), bottom=True)
        moved(p, beam, 0.0, 0.46, 0.0, yaw, lean=lean)
    p.block(-0.5, -0.5, 0.5, 0.5, 0, 0.9)
    return p


def wire_coil(rng, long=2.6):
    """Barbed wire in a loose coil along x."""
    p = Piece()
    m = p.mesh(RUST, 1, 'trim')
    turns, per = 9, 10
    pts = []
    for i in range(turns * per + 1):
        a = math.tau * i / per
        r = 0.36 + rng.uniform(-0.04, 0.04)
        pts.append((-long / 2 + long * i / (turns * per), 0.37 + r * math.sin(a), r * math.cos(a)))
    for k, (a, b) in enumerate(zip(pts, pts[1:])):
        for off in ((0.012, 0, 0),):
            q = [a, b, tuple(np.add(b, off)), tuple(np.add(a, off))]
            for way in (1, -1):
                out = (0, (a[1] - 0.37) * way, a[2] * way)
                m.poly(q, [(0, 0.5), (0.2, 0.5), (0.2, 0.55), (0, 0.55)], out)
        if k % 2 == 0:                                   # a barb
            for way in (1, -1):
                m.poly([tuple(np.add(a, (-0.03, -0.02, 0))), tuple(np.add(a, (0.03, 0.02, 0))),
                        tuple(np.add(a, (0, 0.012, 0.035)))], [(0, 0), (0.1, 0), (0.05, 0.1)], (0, way, way))
    for x in (-long / 2, 0.0, long / 2):                  # pickets
        box(p, RUST, x, 0, 0.04, 0.04, 0.85, 0, 0.6, (0, 0, 0.2, 1))
    p.block(-long / 2, -0.38, long / 2, 0.38, 0, 0.75)
    return p


def _helmet():
    p = Piece()
    rings = lathe(p, OLIVE, [(0.175, 0.0, 0.9), (0.14, 0.02, 0.85), (0.133, 0.08, 0.6), (0.095, 0.14, 0.35),
                             (0.04, 0.163, 0.2)], 10, around=2.0, squash=1.12)
    lid(p, OLIVE, rings[-1], radius=(0.1, 0.1))
    lid(p, OLIVE, rings[0], radius=(0.2, 0.2), up=-1)
    return p


def dropped_kit(rng):
    """A helmet, a water bottle and spent brass: someone was here."""
    p = Piece()
    moved(p, _helmet(), -0.2, 0.02, 0.0, rng.uniform(0, 6.28), lean=0.2)
    flask = Piece()
    rings = lathe(flask, OLIVE, [(0.07, 0.0, 1), (0.085, 0.03, 0.9), (0.08, 0.17, 0.2), (0.03, 0.21, 0.05),
                                 (0.028, 0.24, 0)], 9, squash=0.55)
    lid(flask, OLIVE, rings[-1], radius=(0.1, 0.1))
    moved(p, flask, 0.22, 0.045, 0.1, rng.uniform(0, 6.28), tip=math.pi / 2)
    _ammo = Piece()
    box(_ammo, AMMO, 0, 0, 0.16, 0.1, 0.07, side=(0, 0, 0.5, 0.3))
    moved(p, _ammo, 0.02, 0.0, 0.3, 0.8)
    casings(p, rng, -0.05, -0.25, 22)
    return p


def stretcher(rng):
    p = Piece()
    for z in (-0.3, 0.3):
        box(p, TIMBER, 0, z, 2.25, 0.045, 0.045, 0.11, 0, (0, 0.02, 1.4, 0.1), (0, 0, 1.4, 0.1), bottom=True)
    m = p.mesh(BURLAP, 1, 'trim')
    for i in range(4):
        x0, x1 = -0.9 + i * 0.45, -0.45 + i * 0.45
        sag = lambda x: 0.135 - 0.05 * (1 - (x / 0.9) ** 2)
        for z0, z1, h0, h1 in ((-0.28, 0.0, 0.135, None), (0.0, 0.28, None, 0.135)):
            q = [(x0, h0 or sag(x0), z0), (x1, h0 or sag(x1), z0), (x1, h1 or sag(x1), z1), (x0, h1 or sag(x0), z1)]
            m.poly(q, [(i * 0.5, 0), (i * 0.5 + 0.5, 0), (i * 0.5 + 0.5, 0.5), (i * 0.5, 0.5)], (0, 1, 0))
    for x in (-0.8, 0.8):
        for z in (-0.28, 0.28):
            box(p, RUST, x, z, 0.04, 0.04, 0.12, 0.0, 0, (0, 0, 0.2, 0.2))
    return p


def brick_rubble(rng):
    """A spill of broken masonry: whole bricks, halves and lumps of block."""
    p = Piece()
    for _ in range(26):
        x, z = rng.gauss(0, 0.36), rng.gauss(0, 0.26)
        high = max(0.0, 0.14 - (x * x + z * z) * 0.4)
        part = Piece()
        if rng.random() < 0.7:
            box(part, BRICK, 0, 0, rng.choice((0.22, 0.12, 0.09)), 0.105, 0.065, side=(0, 0, 1, 0.5),
                top=(0, 0.5, 1, 1), end=(0, 0, 0.5, 0.5), bottom=True)
        else:
            box(part, CINDER, 0, 0, rng.uniform(0.14, 0.3), rng.uniform(0.1, 0.22), rng.uniform(0.06, 0.13),
                side=(0, 0, 0.6, 0.6), top=(0, 0, 0.6, 0.6), bottom=True)
        moved(p, part, x, rng.uniform(0, high), z, rng.uniform(0, 6.28), tip=rng.uniform(-0.5, 0.5),
              lean=rng.uniform(-0.3, 0.3))
    return p


def scrap_sheets(rng):
    """Torn roofing: bent sheets lying over one another."""
    p = Piece()
    for k in range(3):
        part = Piece()
        w, d = rng.uniform(0.9, 1.4), rng.uniform(0.6, 0.9)
        bend = rng.uniform(0.04, 0.22)
        for a, b, h0, h1 in ((-w / 2, 0.0, 0.0, 0.02), (0.0, w / 2, 0.02, bend)):
            quad(part, RUST, [(a, h0, d / 2), (b, h1, d / 2), (b, h1, -d / 2), (a, h0, -d / 2)],
                 (a / 1.2, 0, b / 1.2, 1))
        moved(p, part, rng.uniform(-0.3, 0.3), 0.02 + k * 0.03, rng.uniform(-0.25, 0.25), rng.uniform(0, 6.28))
    return p


ORDINARY = [cardboard_boxes, wooden_crates, oil_drums, tyre_pile, pallet_stack, bin_bags, sacks, cinder_blocks,
            brick_pile, gas_bottles, jerrycans, buckets, broken_chair, plank_pile, bottle_crates]
BATTLE = [ammo_crates, ammo_cans, sandbag_pile, hedgehog, wire_coil, dropped_kit, stretcher, brick_rubble,
          scrap_sheets]


# ================================================================================ things of a well-kept quarter
def terracotta():
    img = _base(8300, (168, 92, 58), 8, 4)
    img = _paint(img, _mask(0, 0, S, 30), (188, 112, 72), 0.8)              # the rim
    img = _paint(img, _mask(0, 30, S, 38), (90, 46, 30), 0.6)
    for y in (96, 110):
        img = _paint(img, _mask(0, y, S, y + 4), (122, 64, 40), 0.7)
    return ut._tga(img)


def dressed_stone():
    """Pale cut stone: urns, planter troughs, the coping of a good wall."""
    img = _base(8310, (188, 180, 160), 7, 5)
    img = _paint(img, ut.mask01(_speck(8311, 40, 110, 0.3), 1.4, 0.5), (150, 140, 120), 0.5)
    for x in range(0, S, 128):
        img = _paint(img, _mask(x, 0, x + 2, S), (130, 122, 106), 0.7)      # a joint
    img = _paint(img, _mask(0, 0, S, 10), (214, 208, 192), 0.6)
    img = _paint(img, _mask(0, S - 8, S, S), (140, 132, 114), 0.6)
    return ut._tga(img)


def hedge():
    """Close-clipped box leaves, edge to edge."""
    img = _base(8320, (46, 70, 32), 10, 6)
    rng = np.random.default_rng(8321)
    for colour in ((34, 54, 24), (62, 92, 40), (84, 114, 50), (104, 132, 62)):
        for _ in range(230):
            x, y = rng.uniform(4, S - 4), rng.uniform(4, S - 4)
            img = _paint(img, pt.ellipse(S, S, x, y, rng.uniform(4, 8), rng.uniform(2.5, 4), rng.uniform(0, 3.1)),
                         colour, 0.95)
    return ut._tga(img)


FLOWER_COLOURS = ((188, 36, 30), (208, 62, 136), (232, 228, 212), (128, 78, 164))


def flowers():
    """2 x 2 cut-outs, one colour each: a mound of leaves with flower heads on it, its foot at the bottom."""
    img = np.zeros((S * 2, S * 2, 3))
    img[:] = (60, 90, 36)
    alpha = np.zeros((S * 2, S * 2))
    rng = np.random.default_rng(8330)
    for k, bloom in enumerate(FLOWER_COLOURS):
        ox, oy = k % 2 * S, k // 2 * S
        cell, a = img[oy:oy + S, ox:ox + S].copy(), np.zeros((S, S))

        def dot(x, y, rx, ry, colour, turn_=0.0):
            nonlocal cell, a
            m = pt.ellipse(S, S, x, y, rx, ry, turn_)
            cell = _paint(cell, m, colour)
            a = np.maximum(a, m)
        for i in range(150):                                    # leaves, thick at the foot
            r, t = math.sqrt(rng.random()), rng.uniform(0, math.pi)
            x, y = 128 + 108 * r * math.cos(t), 244 - 170 * r * math.sin(t)
            dot(x, y, rng.uniform(10, 18), rng.uniform(6, 10), ((48, 76, 30), (70, 104, 40), (92, 126, 52))[i % 3],
                rng.uniform(0, 3.1))
        for _ in range(34):                                     # flower heads, mostly on top
            r, t = math.sqrt(rng.random()), rng.uniform(0.15, math.pi - 0.15)
            x, y = 128 + 100 * r * math.cos(t), 222 - 172 * r * math.sin(t)
            size = rng.uniform(8, 14)
            for j in range(5):
                u = math.tau * j / 5 + x
                dot(x + size * 0.55 * math.cos(u), y + size * 0.55 * math.sin(u), size * 0.6, size * 0.6,
                    tuple(int(c * (0.86 + 0.07 * j / 2)) for c in bloom))
            dot(x, y, size * 0.3, size * 0.3, (226, 180, 60))
        img[oy:oy + S, ox:ox + S], alpha[oy:oy + S, ox:ox + S] = cell, a
    return ut._tga(img, alpha * 255)


def petals():
    """2 x 2 cut-outs of fallen blossom."""
    img = np.zeros((S * 2, S * 2, 3))
    img[:] = (200, 110, 150)
    alpha = np.zeros((S * 2, S * 2))
    rng = np.random.default_rng(8340)
    for k, colour in enumerate(((214, 84, 150), (150, 110, 180), (226, 180, 60), (232, 214, 208))):
        ox, oy = k % 2 * S, k // 2 * S
        cell, a = img[oy:oy + S, ox:ox + S].copy(), np.zeros((S, S))
        for _ in range(120):
            x, y = rng.normal(128, 46), rng.normal(128, 46)
            if not (8 < x < 248 and 8 < y < 248):
                continue
            m = pt.ellipse(S, S, x, y, rng.uniform(3.5, 6), rng.uniform(2, 3.5), rng.uniform(0, 3.1))
            cell = _paint(cell, m, tuple(int(c * rng.uniform(0.8, 1.05)) for c in colour))
            a = np.maximum(a, m)
        img[oy:oy + S, ox:ox + S], alpha[oy:oy + S, ox:ox + S] = cell, a
    return ut._tga(img, alpha * 255)


def varnished():
    """Four varnished slats."""
    img = _base(8350, (130, 82, 44), 7, 4)
    img = ut._shade(img, ut.spec(8351, S, S, 2, 70, 0.7, (12.0, 1.0)) * 12)
    for y in range(0, S, 64):
        img = _paint(img, _mask(0, y, S, y + 5), (50, 28, 14), 0.9)
        img = _paint(img, _mask(0, y + 5, S, y + 10), (196, 144, 92), 0.45)
    return ut._tga(img)


def black_iron():
    img = _base(8360, (34, 38, 36), 4, 3)
    img = _paint(img, _mask(40, 0, 70, S), (110, 118, 114), 0.3)            # the light down one side
    return ut._tga(img)


def table_top():
    img = _base(8370, (224, 220, 208), 4, 3)
    for r, c in ((124, (150, 140, 120)), (108, (224, 220, 208))):
        img = _paint(img, pt.ellipse(S, S, 128, 128, r, r), c, 0.9)
    return ut._tga(img)


POT, STONE, HEDGE = 'obj_stone@mk_terracotta', 'wall_stone@mk_dressed', 'obj_wood@mk_hedge'
FLOWERS, PETALS = 'plant_grass@mk_flowers', 'ground_mk_petals'
SLATS, BLACK, TABLE = 'obj_wood@mk_varnished', 'obj_metal@mk_blackiron', 'obj_metal@mk_tabletop'
_GOOD = {POT: terracotta, STONE: dressed_stone, HEDGE: hedge, FLOWERS: flowers, PETALS: petals, SLATS: varnished,
         BLACK: black_iron, TABLE: table_top}
MAKERS.update(_GOOD)
own_textures.MAKERS.update(_GOOD)


def _bloom(p, rng, x, y, z, wide, high, colour=None):
    """Flowers: two crossed cut-outs, seen from both sides."""
    k = rng.randrange(4) if colour is None else colour
    u, v = k % 2 / 2, k // 2 / 2
    uv = [(u, v + 0.5), (u + 0.5, v + 0.5), (u + 0.5, v), (u, v)]
    mesh = p.mesh(FLOWERS, 1, 'decal')
    start = rng.uniform(0, math.pi)
    for i in range(2):
        a = start + i * math.pi / 2
        dx, dz = math.cos(a) * wide / 2, math.sin(a) * wide / 2
        q = [(x - dx, y, z - dz), (x + dx, y, z + dz), (x + dx, y + high, z + dz), (x - dx, y + high, z - dz)]
        for side in (1, -1):
            mesh.poly(q, uv, (-dz * side, 0, dx * side))


def _pot(p, rng, x, z, r, high, colour):
    rings = lathe(p, POT, [(r * 0.62, 0.0, 1.0), (r, high * 0.84, 0.16), (r * 1.12, high * 0.86, 0.1),
                           (r * 1.12, high, 0.0)], 8, x, 0.0, z, around=2.0)
    lid(p, HEDGE, rings[-1], radius=(0.2, 0.2))
    _bloom(p, rng, x, high * 0.92, z, r * 3.0, r * 2.4, colour)


def flower_pots(rng):
    p = Piece()
    colour = rng.randrange(4)
    for x, z, r, high in ((-0.34, 0.0, 0.2, 0.42), (0.1, -0.02, 0.16, 0.32), (0.45, 0.03, 0.12, 0.24),
                          (-0.04, 0.3, 0.11, 0.2))[:rng.randint(3, 4)]:
        _pot(p, rng, x, z, r, high, colour if rng.random() < 0.7 else rng.randrange(4))
    p.block(-0.58, -0.22, 0.6, 0.42, 0, 0.5)
    return p


def planter_box(rng, length=1.8):
    """A dressed stone trough of flowers."""
    p = Piece()
    h = length / 2
    box(p, STONE, 0, 0, length, 0.6, 0.5, side=(0, 0, length / 1.5, 1), top=(0, 0, length / 1.5, 0.4),
        end=(0, 0, 0.4, 1), kind='solid')
    quad(p, HEDGE, [(-h + 0.07, 0.505, 0.23), (h - 0.07, 0.505, 0.23), (h - 0.07, 0.505, -0.23),
                    (-h + 0.07, 0.505, -0.23)], (0, 0, length, 0.5))
    colour = rng.randrange(4)
    n = max(2, int(length / 0.55))
    for i in range(n):
        _bloom(p, rng, -h + (i + 0.5) * length / n, 0.48, rng.uniform(-0.05, 0.05), 0.62, 0.42, colour)
    p.block(-h, -0.3, h, 0.3, 0, 0.72)
    return p


SPRIGS = ('plant_leaves@bush_007a', 'plant_leaves@bush_007a', 'plant_leaves@bush_001a')     # the game's own bushes


def _leafy(p, rng, length, high, deep):
    """Cut-out sprigs packed along x: what is seen.  Inside, a thin undrawn core of wood, which is what sight and
    bullets meet: it hides what is below its top (a crouching man behind a tall row) and a bullet goes through with
    less force.  The game's own Leaves material will not do: sight ignores it altogether."""
    each = max(4, int(length / 0.25))
    for row, at in enumerate((-deep / 3, deep / 3)):
        for i in range(each):
            cx = -length / 2 + (i + 0.5) * length / each + rng.uniform(-0.05, 0.05)
            cz = at + rng.uniform(-0.07, 0.07)
            a = rng.uniform(-0.7, 0.7)
            half, top = 0.36, high * rng.uniform(0.9, 1.04)
            ux, uz = math.cos(a) * half, math.sin(a) * half
            corners = [(cx - ux, -0.05, cz - uz), (cx + ux, -0.05, cz + uz), (cx + ux, top, cz + uz),
                       (cx - ux, top, cz - uz)]
            mesh = p.mesh(rng.choice(SPRIGS), 1, 'decal')
            for side in (1, -1):
                mesh.poly(corners, [(0, 1), (1, 1), (1, 0), (0, 0)], (-uz * side, 0, ux * side))
    box(p, HEDGE, 0, 0, length, 0.1, high * 0.85, side=(0, 0, length, 1), kind='unseen')
    p.block(-length / 2, -deep / 2, length / 2, deep / 2, 0, high)


def clipped_hedge(rng, length=None):
    p = Piece()
    _leafy(p, rng, length or rng.choice((1.6, 2.0, 2.4)), 0.85, 0.5)
    return p


def hedge_row(rng, length=2.0, high=1.3):
    """One stretch of a tall clipped hedge; stretches laid end to end make a row."""
    p = Piece()
    _leafy(p, rng, length, high, 0.6)
    return p


def stone_urn(rng):
    p = Piece()
    box(p, STONE, 0, 0, 0.5, 0.5, 0.45, side=(0, 0, 0.5, 1), kind='solid')
    rings = lathe(p, STONE, [(0.12, 0.45, 1.0), (0.09, 0.56, 0.8), (0.27, 0.72, 0.4), (0.33, 0.9, 0.1),
                             (0.36, 0.93, 0.0)], 10, around=2.0)
    lid(p, HEDGE, rings[-1], radius=(0.3, 0.3))
    _bloom(p, rng, 0.0, 0.9, 0.0, 0.9, 0.55)
    p.block(-0.3, -0.3, 0.3, 0.3, 0, 1.0)
    return p


def topiary(rng):
    """A clipped ball on a short stem in a square stone tub."""
    p = Piece()
    box(p, STONE, 0, 0, 0.55, 0.55, 0.48, side=(0, 0, 0.5, 1), kind='solid')
    quad(p, HEDGE, [(-0.22, 0.485, 0.22), (0.22, 0.485, 0.22), (0.22, 0.485, -0.22), (-0.22, 0.485, -0.22)])
    box(p, SLATS, 0, 0, 0.07, 0.07, 0.3, 0.48, side=(0, 0, 0.1, 0.5))
    ball = [(0.34 * math.sin(math.pi * k / 6), 1.02 - 0.34 * math.cos(math.pi * k / 6), 1.0 - k / 6) for k in range(7)]
    lathe(p, HEDGE, ball, 10, around=2.0)
    p.block(-0.32, -0.32, 0.32, 0.32, 0, 1.35)
    return p


def garden_bench(rng):
    p = Piece()
    for z, y in ((-0.14, 0.42), (0.02, 0.42), (0.18, 0.42)):
        box(p, SLATS, 0, z, 1.7, 0.13, 0.04, y, side=(0, 0.04, 2, 0.2), top=(0, 0.04, 2, 0.22), bottom=True)
    for y in (0.6, 0.76):
        box(p, SLATS, 0, -0.25, 1.7, 0.035, 0.12, y, side=(0, 0.04, 2, 0.22), bottom=True)
    for x in (-0.82, 0.82):                             # iron ends
        box(p, BLACK, x, 0.0, 0.06, 0.5, 0.06, 0.6)
        box(p, BLACK, x, 0.22, 0.06, 0.06, 0.6)
        box(p, BLACK, x, -0.24, 0.06, 0.06, 0.9)
    p.block(-0.86, -0.28, 0.86, 0.26, 0, 0.9)
    p.keep = (-0.86, 0.26, 0.86, 1.5)                   # the ground in front of the seat: nothing may stand there
    return p


def bench_set(rng):
    """A bench between two matching big stone pots, placed as one thing: the pots flank it, never front it."""
    p = garden_bench(rng)
    flank = rng.choice((stone_urn, topiary))
    for x in (-1.3, 1.3):
        other = flank(random.Random(rng.randrange(1 << 30))).place(x, 0.0, -0.02, 0.0)
        for key, mesh in other.meshes.items():
            m = p.mesh(*key)
            base = len(m.verts)
            m.verts += mesh.verts
            m.uvs += mesh.uvs
            m.faces += [tuple(i + base for i in f) for f in mesh.faces]
        p.solids += other.solids
    return p


def bollard_row(rng):
    p = Piece()
    for x in (-1.3, 0.0, 1.3):
        rings = lathe(p, BLACK, [(0.1, 0.0, 1.0), (0.075, 0.08, 0.9), (0.065, 0.72, 0.2), (0.095, 0.78, 0.1),
                                 (0.05, 0.86, 0.0)], 8, x)
        lid(p, BLACK, rings[-1], radius=(0.1, 0.1))
        p.block(x - 0.1, -0.1, x + 0.1, 0.1, 0, 0.86)
    return p


def _chair():
    p = Piece()
    box(p, SLATS, 0, 0, 0.4, 0.4, 0.035, 0.44, bottom=True)
    for y in (0.66, 0.8):
        box(p, SLATS, 0, -0.19, 0.4, 0.03, 0.09, y, bottom=True)
    for x in (-0.17, 0.17):
        box(p, BLACK, x, 0.17, 0.03, 0.03, 0.44)
        box(p, BLACK, x, -0.19, 0.03, 0.03, 0.89)
    return p


def cafe_table(rng):
    """A round table laid with nothing but a flower, and two chairs pushed in to it."""
    p = Piece()
    rings = lathe(p, BLACK, [(0.22, 0.0, 1.0), (0.035, 0.05, 0.8), (0.03, 0.7, 0.2)], 8)
    top = lathe(p, BLACK, [(0.38, 0.7, 1.0), (0.38, 0.74, 0.0)], 12)
    lid(p, TABLE, top[-1])
    lid(p, BLACK, top[0], up=-1)
    _pot(p_ := Piece(), rng, 0.0, 0.0, 0.05, 0.1, rng.randrange(4))
    moved(p, p_, 0.0, 0.74, 0.0)
    moved(p, _chair(), 0.0, 0.0, -0.55, rng.uniform(-0.2, 0.2))
    moved(p, _chair(), 0.0, 0.0, 0.55, math.pi + rng.uniform(-0.2, 0.2))
    p.block(-0.4, -0.75, 0.4, 0.75, 0, 0.75)
    return p


def blossom(rng):
    """Fallen blossom: flat, walked over."""
    p = Piece()
    mesh = p.mesh(PETALS, 1, 'decal')
    colour = rng.choice((0, 0, 1, 2, 3))
    u, v = colour % 2 / 2, colour // 2 / 2
    for k in range(rng.randint(2, 3)):
        x, z, r, a = rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), rng.uniform(0.45, 0.75), rng.uniform(0, math.tau)
        q = []
        for i, j in ((-1, 1), (1, 1), (1, -1), (-1, -1)):
            dx, dz = turn(i * r, j * r, a)
            q.append((x + dx, 0.05 + k * 0.004, z + dz))
        mesh.poly(q, [(u + 0.5, v + 0.5), (u, v + 0.5), (u, v), (u + 0.5, v)], (0, 1, 0))
    return p


AFFLUENT = [hedge_row, bench_set, flower_pots, planter_box, clipped_hedge, stone_urn, topiary, garden_bench, bollard_row, cafe_table,
            blossom]
