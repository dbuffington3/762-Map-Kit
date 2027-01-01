"""The plaza: paving, monuments, fountains, planters, trees, flower beds, hedges, benches and cafe furniture.

Local coordinates: x right, y up, z forward (the front), origin on the ground in the middle.  Sizes in metres.
Cover: HALF (1.05) is crouch-and-fire-over, FULL (2.1) hides a standing fighter (about 1.8 to the top of the head).
"""
import math
import random

import assets
import urban_props_game as game
from geom import Piece
from urban_props_shapes import (FULL, HALF, T, arc, ball, band, box, crown, flat, lathe, octagon_solid, pick, poly,
                                prism, put, rect, regular, sheet, spray, tube)

GRASS = 'ground_grass_j04'                              # the game's own lawn
SHADE = (assets.CANOPY, assets.LEAVES, 'plant_leaves@treetop_002a')
BLOOMS = ('red', 'pink', 'yellow', 'white', 'purple')


# =============================================================================================== paving
def _tiles(p, tex, x0, z0, x1, z1, y, scale=2.0, big=8.0):
    """A rectangle of paving, cut so that no face is longer than `big` (light-map pages are small)."""
    nx, nz = max(1, math.ceil((x1 - x0) / big - 1e-6)), max(1, math.ceil((z1 - z0) / big - 1e-6))
    for i in range(nx):
        for j in range(nz):
            flat(p, tex, rect(x0 + (x1 - x0) * i / nx, z0 + (z1 - z0) * j / nz, x0 + (x1 - x0) * (i + 1) / nx,
                              z0 + (z1 - z0) * (j + 1) / nz), y, scale=scale)


def _ring(p, tex, outer, inner, y, sides=32):
    band(p, tex, regular(sides, outer), regular(sides, inner), y)


def _star(p, tex, long, short, y, points=8, turn=0.0):
    for k in range(points):
        a = math.tau * k / points + turn
        tip = (long * math.sin(a), long * math.cos(a))
        left = (short * math.sin(a - math.pi / points), short * math.cos(a - math.pi / points))
        right = (short * math.sin(a + math.pi / points), short * math.cos(a + math.pi / points))
        flat(p, tex, [(0.0, 0.0), left, tip], y, scale=1.0)
        flat(p, tex, [(0.0, 0.0), tip, right], y + 0.001, scale=1.0)


def _border(p, x0, z0, x1, z1, y, wide, tex):
    _tiles(p, tex, x0, z0, x1, z0 + wide, y)
    _tiles(p, tex, x0, z1 - wide, x1, z1, y)
    _tiles(p, tex, x0, z0 + wide, x0 + wide, z1 - wide, y)
    _tiles(p, tex, x1 - wide, z0 + wide, x1, z1 - wide, y)


def rosette(rng, radius=12.0, lift=0.07):
    """A round paving medallion with an eight-point star, for the middle of a square or under a monument."""
    p = Piece()
    r = radius
    _ring(p, T('paving_dark'), r, r - 0.9, lift)
    _ring(p, T('paving_light'), r - 0.9, r - 1.4, lift + 0.002)
    _ring(p, T('paving_diamond'), r - 1.4, r * 0.68, lift)
    _ring(p, T('paving_dark'), r * 0.68, r * 0.68 - 0.5, lift + 0.002)
    _ring(p, T('paving_fan'), r * 0.68 - 0.5, r * 0.4, lift)
    _ring(p, T('paving_light'), r * 0.4, 0.0, lift)
    _star(p, T('paving_terra'), r * 0.66, r * 0.17, lift + 0.008, 8)
    _star(p, T('paving_dark'), r * 0.42, r * 0.12, lift + 0.014, 8, math.pi / 8)
    return p


def plaza_floor(rng, size=96.0, walk=7.0, lawns=True, medallion=14.0, lift=0.055):
    """The whole square's paving: a dark border, two broad crossing walks edged in setts, four lawns with kerbs
    (walkable), a rosette in the middle.  Flat ground only; lay it over any plain paving."""
    p = Piece()
    h = size / 2
    _border(p, -h, -h, h, h, lift, 2.2, T('paving_dark'))
    _border(p, -h + 2.2, -h + 2.2, h - 2.2, h - 2.2, lift + 0.001, 0.6, T('paving_light'))
    _border(p, -h + 2.8, -h + 2.8, h - 2.8, h - 2.8, lift, 3.4, T('paving_grey'))
    w = walk / 2
    for x0, z0, x1, z1, y in ((-w, -h + 2.2, w, h - 2.2, lift + 0.004), (-h + 2.2, -w, h - 2.2, w, lift + 0.006)):
        _tiles(p, T('paving_light'), x0, z0, x1, z1, y)
    for s in (-1, 1):
        lo, hi = sorted((s * w, s * (w + 0.55)))
        for t in (-1, 1):
            a, b = sorted((t * (w + 0.55), t * (h - 6.2)))
            _tiles(p, T('paving_dark'), lo, a, hi, b, lift + 0.008)
            _tiles(p, T('paving_dark'), a, lo, b, hi, lift + 0.008)
    inner, outer = w + 3.0, h - 9.0
    for sx in (-1, 1):
        for sz in (-1, 1):
            x0, x1 = sorted((sx * inner, sx * outer))
            z0, z1 = sorted((sz * inner, sz * outer))
            _border(p, x0 - 1.6, z0 - 1.6, x1 + 1.6, z1 + 1.6, lift + 0.003, 1.6, T('paving_terra'))
            if not lawns:
                _tiles(p, T('paving_diamond'), x0, z0, x1, z1, lift + 0.002)
                continue
            _tiles(p, GRASS, x0, z0, x1, z1, lift + 0.002, scale=3.0)
            for a0, b0, a1, b1 in ((x0 - 0.18, z0 - 0.18, x1 + 0.18, z0), (x0 - 0.18, z1, x1 + 0.18, z1 + 0.18),
                                   (x0 - 0.18, z0, x0, z1), (x1, z0, x1 + 0.18, z1)):
                box(p, T('stone_light'), a0, b0, a1, b1, 0.0, lift + 0.07)
            cx, cz = (x0 + x1) / 2, (z0 + z1) / 2                  # a flower diamond in each lawn
            for k, (r, tex) in enumerate(((5.0, T('paving_terra')), (3.6, T('soil')))):
                flat(p, tex, regular(4, r, cx, cz, 0.0), lift + 0.012 + k * 0.004)
            for _ in range(46):
                a, k = rng.uniform(0, math.tau), math.sqrt(rng.random()) * 2.3
                spray(p, rng, (cx + k * math.cos(a), lift + 0.16, cz + k * math.sin(a)), 0.62,
                      T('flowers_' + ('red' if (sx * sz) > 0 else 'yellow')), 0.35)
    if medallion:
        put(p, rosette(rng, medallion, lift + 0.012))
    return p


def walkway(rng, length=16.0, width=4.0, surface='paving_fan', edge='paving_dark'):
    """A paved walk along x with an edging, to lead across a lawn or an open square."""
    p = Piece()
    h, w = length / 2, width / 2
    _tiles(p, T(surface), -h, -w, h, w, 0.062)
    for z0, z1 in ((-w - 0.4, -w), (w, w + 0.4)):
        _tiles(p, T(edge), -h, z0, h, z1, 0.064)
    return p


# =============================================================================================== planting
def _palm(p, rng, x, z, base, high, lean=None, fronds=15, long=2.8):
    """A palm: a ringed, slightly swelling trunk and arching fronds, each bent twice."""
    lx, lz = lean if lean is not None else (rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5))
    path = [(x + lx * t * t, base + high * t, z + lz * t * t) for t in (0, 0.25, 0.5, 0.75, 1.0)]
    tube(p, assets.PALMBARK, path, [0.26, 0.2, 0.17, 0.18, 0.15], sides=7, scale=(1.0, 1.6))
    top = (x + lx, base + high, z + lz)
    ball(p, assets.PALMBARK, (top[0], top[1] + 0.1, top[2]), 0.24, sides=7, rings=4, squash=1.5)
    for i in range(fronds):
        a = math.tau * i / fronds + rng.uniform(-0.2, 0.2)
        d, s = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        reach = long * rng.uniform(0.85, 1.1)
        lift = rng.uniform(0.2, 0.9) if i % 2 else rng.uniform(-0.1, 0.35)
        spine = [(top[0] + d[0] * reach * t, top[1] + 0.2 + reach * (lift * t - 0.75 * t * t),
                  top[2] + d[1] * reach * t) for t in (0.0, 0.34, 0.68, 1.0)]
        widths = (0.25, 0.85, 0.75, 0.08)
        for k in range(3):
            (a0, a1), (w0, w1) = (spine[k], spine[k + 1]), (widths[k], widths[k + 1])
            p.card([(a0[0] - s[0] * w0, a0[1] - 0.06, a0[2] - s[1] * w0),
                    (a0[0] + s[0] * w0, a0[1] - 0.06, a0[2] + s[1] * w0),
                    (a1[0] + s[0] * w1, a1[1] - 0.06, a1[2] + s[1] * w1),
                    (a1[0] - s[0] * w1, a1[1] - 0.06, a1[2] - s[1] * w1)], assets.FROND,
                   ((0, 1 - k / 3), (1, 1 - k / 3), (1, 1 - (k + 1) / 3), (0, 1 - (k + 1) / 3)))


def _shade(p, rng, x, z, base, kind, size=1.0):
    """A broadleaf tree with a full head.  kind: 'ceiba' (wide, tall), 'laurel' (round, dense), 'almond' (flat
    tiers), 'flame' (red blossom)."""
    high = {'ceiba': 4.4, 'laurel': 3.2, 'almond': 3.6, 'flame': 3.4}[kind] * size * rng.uniform(0.92, 1.08)
    top = base + high
    tube(p, assets.BARK, [(x, base, z), (x + rng.uniform(-.1, .1), base + high * 0.55, z + rng.uniform(-.1, .1)),
                          (x, top, z)], [0.24 * size, 0.18 * size, 0.13 * size], sides=7)
    heads = []
    for k in range(4):
        a = math.tau * k / 4 + rng.uniform(-0.4, 0.4)
        r = rng.uniform(0.9, 1.5) * size
        end = (x + r * math.cos(a), top + rng.uniform(0.1, 0.8) * size, z + r * math.sin(a))
        tube(p, assets.BARK, [(x, top - 0.7, z), end], [0.12 * size, 0.05], sides=5, cap=False)
        heads.append(end)
    tex = rng.choice(SHADE)
    if kind == 'ceiba':
        crown(p, rng, (x, top + 1.2 * size, z), 3.4 * size, 1.5 * size, 3.4 * size, tex, 74, 1.7 * size)
    elif kind == 'laurel':
        crown(p, rng, (x, top + 1.1 * size, z), 2.4 * size, 1.9 * size, 2.4 * size, assets.CANOPY, 80, 1.3 * size, 0.8)
    elif kind == 'almond':
        for dy, r, n in ((0.2, 2.9, 34), (1.2, 2.2, 24), (2.1, 1.4, 14)):
            crown(p, rng, (x, top + dy * size, z), r * size, 0.35 * size, r * size, tex, n, 1.35 * size, 0.3)
    else:
        crown(p, rng, (x, top + 1.0 * size, z), 3.0 * size, 1.2 * size, 3.0 * size, tex, 40, 1.5 * size, 0.45)
        crown(p, rng, (x, top + 1.3 * size, z), 3.1 * size, 1.2 * size, 3.1 * size, T('flowers_flame'), 34, 1.2 * size,
              0.4)


TREES = ('ceiba', 'laurel', 'almond', 'flame', 'palm')


def _tree(p, rng, x, z, base, kind, size=1.0):
    if kind == 'palm':
        _palm(p, rng, x, z, base, rng.uniform(4.6, 6.6) * size)
    else:
        _shade(p, rng, x, z, base, kind, size)


def shade_tree(rng, kind=None, size=1.0):
    """A broadleaf tree standing on its own.  kind: ceiba, laurel, almond, flame."""
    p = Piece()
    _shade(p, rng, 0, 0, 0.0, pick(rng, kind, TREES[:4]), size)
    p.block(-0.28, -0.28, 0.28, 0.28, 0, 2.6)
    return p


def palm_tree(rng, high=None):
    """A tall palm standing on its own."""
    p = Piece()
    _palm(p, rng, 0, 0, 0.0, high or rng.uniform(5.5, 7.5))
    p.block(-0.28, -0.28, 0.28, 0.28, 0, 2.6)
    return p


def _underplant(p, rng, x0, z0, x1, z1, y, bloom, many):
    for _ in range(many):
        x, z = rng.uniform(x0, x1), rng.uniform(z0, z1)
        tex = T('flowers_' + bloom) if rng.random() < 0.6 else assets.BRANCH
        spray(p, rng, (x, y + rng.uniform(0.04, 0.16), z), rng.uniform(0.45, 0.7), tex, 0.5)


def planter_small(rng, shape=None, tree=None, stone=None, size=2.0):
    """One tree in a raised planter, 1.05 high: half cover all round.  shape: square (turn points at its four
    corners), octagon, round.  tree: ceiba, laurel, almond, flame, palm."""
    shape = pick(rng, shape, ('square', 'square', 'octagon', 'round'))
    kind = pick(rng, tree, TREES)
    skin = T(pick(rng, stone, ('stone_light', 'stone_dark', 'stone_rose', 'brick_pale', 'tile_pattern')))
    cap = T('stone_light' if skin != T('stone_light') else 'stone_dark')
    p = Piece()
    h = size / 2
    if shape == 'square':
        box(p, skin, -h, -h, h, h, 0.0, HALF - 0.12, kind='solid', lid=False)
        box(p, T('stone_dark'), -h - 0.05, -h - 0.05, h + 0.05, h + 0.05, 0.0, 0.14, lid=False)
        for a, b in ((rect(-h - .06, -h - .06, h + .06, -h + .2), None), (rect(-h - .06, h - .2, h + .06, h + .06), None),
                     (rect(-h - .06, -h + .2, -h + .2, h - .2), None), (rect(h - .2, -h + .2, h + .06, h - .2), None)):
            prism(p, cap, a, HALF - 0.12, HALF, bottom=True)
        flat(p, T('soil'), rect(-h + .2, -h + .2, h - .2, h - .2), HALF - 0.08, kind='trim', scale=1.0)
        p.block(-h, -h, h, h, 0, HALF)
    else:
        n = 8 if shape == 'octagon' else 14
        lathe(p, skin, [(h + .06, 0.0), (h + .06, .14), (h, .2), (h * 0.94, HALF - .12), (h + .08, HALF - .1),
                        (h + .08, HALF), (h - .18, HALF), (h - .18, HALF - .1)], sides=n,
              kind='solid' if shape == 'octagon' else 'trim', cap=False)
        flat(p, T('soil'), regular(n, h - .18), HALF - 0.08, kind='trim', scale=1.0)
        octagon_solid(p, 0, 0, h * 0.97, HALF)
    _tree(p, rng, 0, 0, HALF - 0.1, kind, 0.85)
    _underplant(p, rng, -h + .3, -h + .3, h - .3, h - .3, HALF - .08, rng.choice(BLOOMS), 9)
    return p


def grove_planter(rng, trees=None, tree=None, w=None, d=None, stone=None, finial=None):
    """A long raised bed holding two to five trees: walls 1.05 high (half cover along every side) between corner
    piers 2.1 high (full standing cover), turn points at the corners.  finial: ball, urn, lamp."""
    trees = trees or rng.randint(2, 5)
    if not 2 <= trees <= 5:
        raise ValueError('grove_planter holds 2 to 5 trees')
    dw, dd = {2: (5.4, 3.0), 3: (6.6, 3.6), 4: (5.8, 5.4), 5: (7.0, 5.8)}[trees]
    w, d = w or dw, d or dd
    skin = T(pick(rng, stone, ('stone_light', 'stone_rose', 'brick_pale', 'brick_red', 'stone_dark')))
    cap = T('stone_light' if skin != T('stone_light') else 'stone_dark')
    top_kind = pick(rng, finial, ('ball', 'urn', 'urn', 'lamp'))
    p = Piece()
    x, z, pier, t = w / 2, d / 2, 0.8, 0.3
    for x0, z0, x1, z1 in ((-x, -z, x, -z + t), (-x, z - t, x, z), (-x, -z + t, -x + t, z - t),
                           (x - t, -z + t, x, z - t)):
        box(p, skin, x0, z0, x1, z1, 0.0, HALF - 0.1, kind='solid', lid=False)
    for x0, z0, x1, z1 in ((-x, -z - .05, x, -z + t + .05), (-x, z - t - .05, x, z + .05),
                           (-x - .05, -z + t + .05, -x + t + .05, z - t - .05),
                           (x - t - .05, -z + t + .05, x + .05, z - t - .05)):
        box(p, cap, x0, z0, x1, z1, HALF - 0.1, HALF, bottom=True)
    flat(p, T('soil'), rect(-x + t, -z + t, x - t, z - t), HALF - 0.12, kind='trim', scale=1.5)
    p.block(-x, -z, x, z, 0, HALF)
    for sx in (-1, 1):
        for sz in (-1, 1):
            cx, cz = sx * (x - pier / 2 + 0.08), sz * (z - pier / 2 + 0.08)
            h = pier / 2
            box(p, skin, cx - h, cz - h, cx + h, cz + h, 0.0, FULL - 0.14, kind='solid', lid=False)
            box(p, cap, cx - h - .07, cz - h - .07, cx + h + .07, cz + h + .07, FULL - 0.14, FULL, bottom=True)
            box(p, T('stone_dark'), cx - h - .03, cz - h - .03, cx + h + .03, cz + h + .03, 0.0, 0.18)
            p.block(cx - h, cz - h, cx + h, cz + h, 0, FULL)
            if top_kind == 'ball':
                lathe(p, cap, [(.12, FULL), (.1, FULL + .1)], cx, cz, 8, cap=False)
                ball(p, cap, (cx, FULL + 0.34, cz), 0.26, sides=10, rings=6)
            elif top_kind == 'urn':
                _urn(p, rng, cx, cz, FULL, 0.62, cap)
            else:
                tube(p, T('iron'), [(cx, FULL, cz), (cx, FULL + 0.8, cz)], 0.045)
                _lantern(p, cx, FULL + 0.8, cz)
    spots = {2: ((-.5, 0), (.5, 0)), 3: ((-.62, -.1), (0, .25), (.62, -.15)),
             4: ((-.45, -.45), (.45, -.45), (-.45, .45), (.45, .45)),
             5: ((-.6, -.55), (.6, -.55), (-.6, .55), (.6, .55), (0, 0))}[trees]
    main = pick(rng, tree, TREES)
    for k, (u, v) in enumerate(spots):
        kind = main if tree or k % 2 == 0 or main != 'palm' else 'laurel'
        _tree(p, rng, u * (x - 0.6), v * (z - 0.6), HALF - 0.15, kind, rng.uniform(0.68, 0.9))
    bloom = rng.choice(BLOOMS)
    _underplant(p, rng, -x + .5, -z + .5, x - .5, z - .5, HALF - .12, bloom, int(w * d * 1.5))
    return p


def _urn(p, rng, x, z, y, high, tex, bloom=None):
    k = high / 0.62
    lathe(p, tex, [(.2 * k, y), (.2 * k, y + .06 * k), (.08 * k, y + .14 * k), (.1 * k, y + .2 * k),
                   (.3 * k, y + .34 * k), (.34 * k, y + .48 * k), (.29 * k, y + .54 * k), (.38 * k, y + .6 * k),
                   (.38 * k, y + .64 * k), (.3 * k, y + .62 * k)], x, z, 12, top=T('soil'))
    bloom = bloom or rng.choice(BLOOMS)
    for _ in range(7):
        spray(p, rng, (x + rng.uniform(-.2, .2) * k, y + .7 * k + rng.uniform(0, .18) * k, z + rng.uniform(-.2, .2) * k),
              0.55 * k, T('flowers_' + bloom), 0.7)


def urn_planter(rng, bloom=None, tall=False):
    """A stone urn of flowers on a plinth: marks a path's end.  Stops walking, not cover."""
    p = Piece()
    y = 0.75 if tall else 0.35
    box(p, T('stone_light'), -.34, -.34, .34, .34, 0, y - .1)
    box(p, T('stone_dark'), -.4, -.4, .4, .4, y - .1, y, bottom=True)
    _urn(p, rng, 0, 0, y, 0.78, T('stone_light'), bloom)
    p.block(-.4, -.4, .4, .4, 0, y + 0.6)
    return p


def palm_planter(rng, stone=None):
    """A palm in a turned stone pot.  Stops walking; the pot is half cover."""
    p = Piece()
    skin = T(pick(rng, stone, ('stone_light', 'stone_dark', 'brick_red')))
    lathe(p, skin, [(.55, 0), (.55, .12), (.45, .2), (.72, .75), (.75, .95), (.84, 1.0), (.84, HALF), (.66, HALF),
                    (.66, HALF - .1)], sides=12, top=T('soil'))
    flat(p, T('soil'), regular(12, 0.67), HALF - 0.08, kind='trim', scale=1.0)
    _palm(p, rng, 0, 0, HALF - 0.1, rng.uniform(3.4, 5.0), fronds=13, long=2.2)
    octagon_solid(p, 0, 0, 0.72, HALF)
    return p


def flowerbed(rng, shape=None, w=5.0, d=2.4, bloom=None):
    """A low bed with a stone kerb, 0.3 high: colour and pattern, walked over.  shape: rect, round, diamond."""
    shape = pick(rng, shape, ('rect', 'round', 'diamond'))
    bloom = pick(rng, bloom, BLOOMS)
    other = rng.choice([b for b in BLOOMS if b != bloom])
    p = Piece()
    if shape == 'rect':
        outer = rect(-w / 2, -d / 2, w / 2, d / 2)
        inner = rect(-w / 2 + .2, -d / 2 + .2, w / 2 - .2, d / 2 - .2)
    else:
        n = 12 if shape == 'round' else 4
        r = d / 2 if shape == 'round' else w / 2
        phase = math.pi / 12 if shape == 'round' else 0.0
        outer, inner = regular(n, r, phase=phase), regular(n, r - .25, phase=phase)
    for k in range(len(outer)):
        a, b, c, e = outer[k], outer[(k + 1) % len(outer)], inner[(k + 1) % len(outer)], inner[k]
        prism(p, T('stone_light'), [a, b, c, e], 0.0, 0.3)
    flat(p, T('soil'), inner, 0.22, kind='trim', scale=1.0)
    xs, zs = [a for a, _ in inner], [b for _, b in inner]
    many = int((max(xs) - min(xs)) * (max(zs) - min(zs)) * 3.5)
    for _ in range(many):
        x, z = rng.uniform(min(xs), max(xs)), rng.uniform(min(zs), max(zs))
        if shape == 'round' and math.hypot(x, z) > d / 2 - .45:
            continue
        if shape == 'diamond' and abs(x) + abs(z) > w / 2 - .7:
            continue
        core = abs(x) < w / 5 and abs(z) < d / 5
        spray(p, rng, (x, 0.34 + (0.14 if core else 0.0), z), 0.55, T('flowers_' + (other if core else bloom)), 0.4)
    return p


def hedge(rng, length=4.0, high=HALF, flowers=False):
    """A clipped garden border along x, 1.05 high: hides a crouching fighter; bullets go through leaves and the
    stone footing."""
    p = Piece()
    h = length / 2
    box(p, T('stone_light'), -h, -.36, h, .36, 0.0, 0.18)
    body = [(-h + .05, -.3), (-h + .05, .3), (h - .05, .3), (h - .05, -.3)]
    prism(p, T('hedge'), body, 0.18, high - 0.14, kind='solid', lid=False, scale=1.0)
    shoulder = [(-h + .15, -.18), (-h + .15, .18), (h - .15, .18), (h - .15, -.18)]
    for (a, b), (c, e) in zip(zip(body, body[1:] + body[:1]), zip(shoulder, shoulder[1:] + shoulder[:1])):
        poly(p, T('hedge'), [(a[0], high - .14, a[1]), (b[0], high - .14, b[1]), (e[0], high, e[1]),
                             (c[0], high, c[1])], ((a[0] + b[0]) / 2 / max(h, 1), 1, (a[1] + b[1]) * 2), scale=1.0)
    flat(p, T('hedge'), shoulder, high, kind='trim', scale=1.0)
    x = -h + 0.3
    while x < h - 0.2:
        for s in (-1, 1):
            spray(p, rng, (x, rng.uniform(0.45, high - 0.1), s * 0.31), 0.5,
                  T('flowers_red') if flowers and rng.random() < 0.3 else assets.BRANCH, 1.3)
        x += 0.42
    p.block(-h, -.33, h, .33, 0, high)
    return p


def garden_border(rng, w=10.0, d=8.0, gap=2.4, flowers=True):
    """A parterre: hedges round a rectangle with a way in on each side, a tree planter in the middle."""
    p = Piece()
    x, z = w / 2, d / 2
    for s in (-1, 1):
        for t in (-1, 1):
            lx, lz = x - gap / 2, z - gap / 2
            put(p, hedge(rng, lx, 0.95, flowers), t * (gap / 2 + lx / 2), s * (z - .36))
            put(p, hedge(rng, lz - .7, 0.95, flowers), s * (x - .36), t * (gap / 2 + (lz - .7) / 2), 90)
    flat(p, T('soil'), rect(-x + .7, -z + .7, x - .7, z - .7), 0.075, kind='road', scale=2.0)
    put(p, planter_small(rng, 'octagon', rng.choice(('palm', 'flame'))))
    _underplant(p, rng, -x + 1, -z + 1, -1.3, z - 1, 0.1, rng.choice(BLOOMS), 26)
    _underplant(p, rng, 1.3, -z + 1, x - 1, z - 1, 0.1, rng.choice(BLOOMS), 26)
    return p


# =============================================================================================== monuments
def _lantern(p, x, y, z):
    lathe(p, T('iron'), [(.05, y), (.13, y + .08)], x, z, 6, cap=False)
    lathe(p, T('lamp_lit'), [(.13, y + .08), (.19, y + .42)], x, z, 6, cap=False, kind='glow')
    lathe(p, T('iron'), [(.25, y + .42), (.08, y + .56), (.04, y + .66), (0.0, y + .72)], x, z, 6)


def _chain(p, pts, high=0.7):
    """Stone posts with a sagging chain: decoration, walked through between the posts."""
    for k, (x, z) in enumerate(pts):
        lathe(p, T('stone_dark'), [(.15, 0), (.12, .1), (.09, high - .1), (.13, high - .06), (.13, high),
                                   (0.0, high + .12)], x, z, 8)
    for (ax, az), (bx, bz) in zip(pts, pts[1:] + pts[:1]):
        tube(p, T('iron'), [(ax, high - .08, az), ((ax + bx) / 2, high - .28, (az + bz) / 2), (bx, high - .08, bz)],
             0.025, sides=4, cap=False)


def _plinth(p, half, steps=True):
    """The raised base every monument stands on: 1.05 high (half cover round it, corners to lean from)."""
    if steps:
        box(p, T('stone_dark'), -half - .45, -half - .45, half + .45, half + .45, 0, 0.16)
    box(p, T('stone_dark'), -half - .12, -half - .12, half + .12, half + .12, 0.16, 0.34)
    box(p, T('stone_light'), -half, -half, half, half, 0.0, HALF - 0.14, kind='solid', lid=False)
    box(p, T('stone_rose'), -half - .14, -half - .14, half + .14, half + .14, HALF - 0.14, HALF, bottom=True)
    p.block(-half, -half, half, half, 0, HALF)


def plaza_monument(rng, figure=None, chain=True):
    """The square's centrepiece.  figure: 'statue' (the game's own bronze on its pedestal, 10 m), 'obelisk' (9 m),
    'column' (a victory column, 8 m), 'bust' (a founder's bust, 3 m).  Half cover round the plinth, full cover
    behind the shaft."""
    figure = pick(rng, figure, ('statue', 'obelisk', 'column', 'bust'))
    p = Piece()
    half = {'statue': 2.5, 'obelisk': 2.1, 'column': 1.9, 'bust': 1.1}[figure]
    _plinth(p, half)
    if figure == 'statue':
        put(p, game.prop('game_statue_monument')(rng), y=HALF)
        p.solids.pop()
        p.block(-1.7, -1.7, 1.7, 1.7, 0, 5.3)
    elif figure == 'obelisk':
        box(p, T('stone_light'), -1.0, -1.0, 1.0, 1.0, HALF, 2.6, kind='solid')
        box(p, T('stone_rose'), -1.15, -1.15, 1.15, 1.15, 2.6, 2.85, bottom=True)
        for s in (-1, 1):
            sheet(p, T('bronze'), [(-.6, 1.4, s * 1.02), (.6, 1.4, s * 1.02), (.6, 2.3, s * 1.02), (-.6, 2.3, s * 1.02)])
        lathe(p, T('stone_light'), [(.95, 2.85), (.55, 8.0), (0.0, 9.0)], sides=4, phase=math.pi / 4, scale=1.5)
        ball(p, T('bronze'), (0, 9.15, 0), 0.18)
        p.block(-1.0, -1.0, 1.0, 1.0, 0, 6.0)
    elif figure == 'column':
        box(p, T('stone_light'), -.85, -.85, .85, .85, HALF, 2.5, kind='solid')
        box(p, T('stone_rose'), -1.0, -1.0, 1.0, 1.0, 2.5, 2.7, bottom=True)
        lathe(p, T('stone_light'), [(.72, 2.7), (.72, 2.85), (.55, 3.0), (.55, 3.1), (.5, 3.3), (.42, 6.4),
                                    (.5, 6.55), (.45, 6.65), (.68, 7.0), (.68, 7.15)], sides=14)
        for k in range(8):                                      # flutes, as raised ribs
            a = math.tau * k / 8
            tube(p, T('stone_dark'), [(.5 * math.cos(a), 3.3, .5 * math.sin(a)),
                                      (.42 * math.cos(a), 6.4, .42 * math.sin(a))], 0.035, sides=4, cap=False)
        ball(p, T('bronze'), (0, 7.45, 0), 0.34, sides=10, rings=6)
        for s in (-1, 1):                                       # a winged figure
            sheet(p, T('bronze'), [(0, 8.0, 0), (s * 1.0, 8.9, -.1), (s * .85, 8.35, -.1), (s * .5, 7.95, -.05)])
        lathe(p, T('bronze'), [(.24, 7.7), (.12, 8.1), (.16, 8.45), (.07, 8.6)], sides=8)
        ball(p, T('bronze'), (0, 8.73, 0), 0.13)
        p.block(-.85, -.85, .85, .85, 0, 6.0)
    else:
        box(p, T('stone_rose'), -.38, -.38, .38, .38, HALF, 2.15, kind='solid')
        box(p, T('stone_dark'), -.46, -.46, .46, .46, 2.15, 2.28, bottom=True)
        lathe(p, T('bronze'), [(.2, 2.28), (.44, 2.45), (.4, 2.62), (.14, 2.7), (.11, 2.82), (.19, 2.9), (.22, 3.05),
                               (.19, 3.2), (.0, 3.28)], sides=12, squash=0.75)
        sheet(p, T('bronze'), [(-.25, 1.4, .4), (.25, 1.4, .4), (.25, 1.8, .4), (-.25, 1.8, .4)])
    if chain and figure != 'bust':
        r = half + 1.3
        _chain(p, [(-r, -r), (0, -r), (r, -r), (r, 0), (r, r), (0, r), (-r, r), (-r, 0)])
        for k, (x, z) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
            _urn(p, rng, x * (half - .32), z * (half - .32), HALF, 0.55, T('stone_dark'), 'red')
    return p


def stele(rng, width=3.2):
    """A memorial wall with a bronze plaque and a moulded top: full cover in the open."""
    p = Piece()
    h = width / 2
    box(p, T('stone_dark'), -h - .25, -.55, h + .25, .55, 0, 0.22)
    box(p, T('stone_light'), -h, -.3, h, .3, 0.22, 2.2, kind='solid', lid=False)
    box(p, T('stone_rose'), -h - .12, -.42, h + .12, .42, 2.2, 2.38, bottom=True)
    prism(p, T('stone_light'), [(-h * .5, -.2), (-h * .5, .2), (h * .5, .2), (h * .5, -.2)], 2.38, 2.66)
    ball(p, T('bronze'), (0, 2.85, 0), 0.2)
    for s in (-1, 1):
        sheet(p, T('bronze'), [(-h * .65, .9, s * .32), (h * .65, .9, s * .32), (h * .65, 1.85, s * .32),
                               (-h * .65, 1.85, s * .32)])
    p.block(-h, -.3, h, .3, 0, 2.3)
    return p


# =============================================================================================== fountains
def _basin(p, radius, high, sides=8, wall=0.45, water=0.62, stone='stone_light'):
    out = [(radius + .06, 0.0), (radius + .06, .14), (radius - .08, .22), (radius - .08, high - .14),
           (radius + .1, high - .1), (radius + .1, high), (radius - wall, high), (radius - wall, water - .2)]
    lathe(p, T(stone), out, sides=sides, cap=False, scale=1.5,
          kind='solid')
    flat(p, T('water'), regular(sides, radius - wall + .02), water, kind='trim', scale=2.0)


def fountain_grand(rng, radius=4.5, style=None):
    """A large fountain, about 10 m across: a stepped basin with 1.0 m walls (half cover all round) and a high
    centre.  style: 'tiered' (two bowls, 4.6 m), 'figure' (a bronze on a rock of pedestals), 'column'."""
    style = pick(rng, style, ('tiered', 'figure', 'column'))
    p = Piece()
    step = radius + 0.7
    band(p, T('stone_dark'), regular(8, step), regular(8, radius - .1), 0.13, kind='trim')
    lathe(p, T('stone_dark'), [(step + .04, 0.0), (step, 0.13)], sides=8, cap=False, phase=math.pi / 8)
    _basin(p, radius, 1.0)
    if style == 'tiered':
        lathe(p, T('stone_light'), [(1.15, .4), (1.15, .85), (.7, 1.0), (.42, 1.25), (.55, 1.55), (.4, 1.8),
                                    (.5, 2.05), (1.9, 2.3), (2.05, 2.48), (1.9, 2.5), (1.7, 2.42)], sides=16, cap=False)
        flat(p, T('water'), regular(16, 1.82), 2.44, kind='trim')
        lathe(p, T('stone_light'), [(.45, 2.4), (.26, 2.65), (.36, 2.95), (.24, 3.2), (.95, 3.45), (1.05, 3.6),
                                    (.9, 3.56)], sides=14, cap=False)
        flat(p, T('water'), regular(14, .93), 3.54, kind='trim')
        lathe(p, T('stone_light'), [(.24, 3.5), (.14, 3.75), (.24, 4.0), (.1, 4.2), (.16, 4.4), (0.0, 4.65)], sides=10)
        for k in range(8):                                      # falling water
            a = math.tau * (k + .5) / 8
            for r0, y0, r1, y1 in ((1.0, 3.56, 1.5, 2.46), (2.0, 2.46, 2.75, 0.62)):
                c, s = math.cos(a), math.sin(a)
                tube(p, T('water'), [(r0 * c, y0, r0 * s), ((r0 * .3 + r1 * .7) * c, y0 - (y0 - y1) * .3,
                                      (r0 * .3 + r1 * .7) * s), (r1 * c, y1, r1 * s)], [.02, .05, .09], sides=4,
                     cap=False)
        p.block(-1.0, -1.0, 1.0, 1.0, 0, 3.6)
    else:
        for k, (r, y0, y1) in enumerate(((1.5, .4, 1.15), (1.05, 1.15, 1.9), (.7, 1.9, 2.7))):
            lathe(p, T('stone_light' if k % 2 == 0 else 'stone_dark'),
                  [(r + .1, y0), (r, y0 + .1), (r, y1 - .12), (r + .14, y1 - .06), (r + .14, y1)], sides=8)
        if style == 'figure':
            lathe(p, T('bronze'), [(.34, 2.7), (.3, 3.3), (.22, 3.9), (.34, 4.35), (.3, 4.55), (.1, 4.62)], sides=10,
                  squash=0.8)
            ball(p, T('bronze'), (0, 4.82, 0), 0.2)
            tube(p, T('bronze'), [(.25, 4.3, 0), (.75, 4.7, .1), (.85, 5.25, .1)], [.1, .08, .06])
            tube(p, T('bronze'), [(-.25, 4.3, 0), (-.65, 3.95, .25), (-.5, 3.6, .55)], [.1, .08, .06])
            lathe(p, T('bronze'), [(.05, 5.2), (.28, 5.45), (.3, 5.5), (0.0, 5.45)], .85, .1, 10)
        else:
            lathe(p, T('stone_light'), [(.4, 2.7), (.3, 2.9), (.26, 4.9), (.45, 5.15), (.45, 5.3)], sides=12)
            ball(p, T('bronze'), (0, 5.62, 0), 0.34, sides=10, rings=6)
        for k in range(4):                                      # spouting masks
            a = math.tau * k / 4
            c, s = math.cos(a), math.sin(a)
            ball(p, T('bronze'), (1.55 * c, .95, 1.55 * s), 0.17)
            tube(p, T('water'), [(1.65 * c, .95, 1.65 * s), (2.4 * c, 1.0, 2.4 * s), (2.9 * c, .62, 2.9 * s)],
                 [.03, .05, .08], sides=4, cap=False)
        p.block(-1.2, -1.2, 1.2, 1.2, 0, 2.7)
    for k in range(4):                                          # urns on the rim
        a = math.tau * k / 4 + math.pi / 4
        r = (radius - .2) / math.cos(math.pi / 8) * 0.93
        _urn(p, rng, r * math.cos(a), r * math.sin(a), 1.0, 0.5, T('stone_rose'))
    octagon_solid(p, 0, 0, radius, 1.0)
    return p


def fountain_small(rng, radius=1.8):
    """A small fountain for a patio or a street corner: an eight-sided basin and one bowl."""
    p = Piece()
    _basin(p, radius, 0.8, wall=0.3, water=0.55, stone=rng.choice(('stone_light', 'stone_rose')))
    lathe(p, T('stone_light'), [(.42, .4), (.2, .75), (.3, 1.05), (.16, 1.35), (.75, 1.55), (.8, 1.68), (.68, 1.66)],
          sides=12, cap=False)
    flat(p, T('water'), regular(12, .7), 1.63, kind='trim')
    lathe(p, T('bronze'), [(.1, 1.6), (.14, 1.82), (.05, 1.95), (.1, 2.05), (0.0, 2.2)], sides=8)
    for k in range(6):
        a = math.tau * k / 6
        c, s = math.cos(a), math.sin(a)
        tube(p, T('water'), [(.78 * c, 1.66, .78 * s), (1.05 * c, 1.5, 1.05 * s), (1.2 * c, .55, 1.2 * s)],
             [.015, .03, .05], sides=4, cap=False)
    octagon_solid(p, 0, 0, radius, 0.8)
    return p


# =============================================================================================== bandstand
def bandstand(rng, radius=3.6, colour=None):
    """An eight-sided bandstand at ground level: a tiled floor, a 1.05 m balustrade (half cover) with four ways
    in, turned columns and a tin dome, 6 m."""
    paint = T('paint_' + pick(rng, colour, ('green', 'blue', 'red', 'white')))
    p = Piece()
    flat(p, T('tile_pattern'), regular(8, radius), 0.09, kind='road', scale=2.0)
    band(p, T('stone_light'), regular(8, radius + .35), regular(8, radius), 0.08)
    corners = regular(8, radius - .1, phase=0.0 + math.pi / 8)
    for x, z in corners:
        lathe(p, T('stone_light'), [(.22, 0), (.22, .35), (.16, .45)], x, z, 8, cap=False)
        lathe(p, paint, [(.13, .45), (.1, .7), (.08, 2.9), (.15, 3.05), (.17, 3.15)], x, z, 8)
        p.block(x - .18, z - .18, x + .18, z + .18, 0, 3.0)
    for k in range(8):
        (ax, az), (bx, bz) = corners[k], corners[(k + 1) % 8]
        for s in (-1, 1):                                       # scroll brackets under the eaves
            sx, sz = (ax, az) if s < 0 else (bx, bz)
            ex, ez = sx + (bx - ax) * (-s) * .22, sz + (bz - az) * (-s) * .22
            tube(p, T('iron'), [(sx, 2.5, sz), ((sx + ex) / 2, 2.86, (sz + ez) / 2), (ex, 3.02, ez)], .025, sides=4,
                 cap=False)
        tube(p, paint, [(ax, 3.1, az), (bx, 3.1, bz)], .09, sides=6)
        if k % 2 == 0:                                          # every other side is open
            continue
        _balustrade(p, (ax, az), (bx, bz), paint)
    lathe(p, paint, [(radius + .05, 3.15), (radius + .05, 3.4)], sides=8, cap=False)
    lathe(p, T('corrugated_green' if colour != 'green' else 'corrugated_red'),
          [(radius + .45, 3.36), (radius * .86, 3.85), (radius * .62, 4.45), (radius * .34, 4.95), (.35, 5.2)],
          sides=8, level=1)
    poly(p, T('wood_bare'), [(x, 3.35, z) for x, z in regular(8, radius + .45)], (0, -1, 0))     # seen from below
    lathe(p, paint, [(.35, 5.2), (.3, 5.55), (.45, 5.6), (.12, 5.85), (.05, 6.0), (.11, 6.15), (0.0, 6.4)], sides=8)
    return p


def _balustrade(p, a, b, paint, high=HALF):
    (ax, az), (bx, bz) = a, b
    mx, mz, long = (ax + bx) / 2, (az + bz) / 2, math.dist(a, b)
    yaw = math.atan2(-(bz - az), bx - ax)
    part = Piece()
    box(part, T('stone_light'), -long / 2 + .12, -.14, long / 2 - .12, .14, 0, .18)
    box(part, T('stone_light'), -long / 2 + .12, -.16, long / 2 - .12, .16, high - .14, high, kind='trim', bottom=True)
    x = -long / 2 + .34
    while x < long / 2 - .25:
        lathe(part, paint, [(.05, .18), (.1, .34), (.05, .6), (.045, .76), (.08, high - .14)], x, 0, 6, cap=False)
        x += .27
    part.block(-long / 2, -.16, long / 2, .16, 0, high)
    p_yaw = math.degrees(yaw)
    put(p, part, mx, mz, p_yaw)


# =============================================================================================== seating
def _slats(p, tex, x0, x1, profile, thick=0.035, wide=0.09):
    """Planks along x, one at each (z, y) of the profile."""
    for z, y in profile:
        box(p, tex, x0, z - wide / 2, x1, z + wide / 2, y, y + thick, bottom=True, scale=1.0)


def park_bench(rng, style=None, length=None, colour=None):
    """A bench, front +z.  style: 'iron' (cast ends, slats), 'stone', 'wood', 'double' (back to back)."""
    style = pick(rng, style, ('iron', 'iron', 'stone', 'wood', 'double'))
    length = length or rng.choice((1.8, 2.2, 2.6))
    wood = T('wood_' + pick(rng, colour, ('green', 'dark', 'bare', 'blue')))
    p = Piece()
    h = length / 2
    if style == 'stone':
        stone = T(rng.choice(('stone_light', 'stone_rose')))
        for x in (-h + .25, h - .25):
            lathe(p, stone, [(.22, 0), (.12, .1), (.1, .28), (.2, .38)], x, 0, 8, squash=1.2)
        box(p, stone, -h, -.27, h, .27, .38, .48, bottom=True)
        p.block(-h, -.3, h, .3, 0, .5)
        return p
    sides = (1, -1) if style == 'double' else (1,)
    iron = T('iron') if style != 'wood' else wood
    for s in sides:
        part = Piece()
        _slats(part, wood, -h, h, [(z, .42) for z in (-.14, -.03, .08, .19)])
        for y, z in ((.56, -.235), (.68, -.27), (.8, -.3)):
            box(part, wood, -h, z - .018, h, z + .018, y, y + .09, bottom=True, scale=1.0)
        for x in (-h + .08, 0.0, h - .08):
            tube(part, iron, [(x, 0, .27), (x, .16, .2), (x, .42, .22)], .03, sides=4)          # front leg
            tube(part, iron, [(x, 0, -.3), (x, .42, -.2), (x, .62, -.27), (x, .9, -.33)], .03, sides=4)
            tube(part, iron, [(x, .39, -.2), (x, .39, .22)], .026, sides=4)
            if x:                                                                              # curled arms
                tube(part, iron, [(x, .42, .2), (x, .6, .28), (x, .67, .18), (x, .64, -.05), (x, .68, -.26)], .032,
                     sides=4)
        put(p, part, 0.0, 0.34 * s if style == 'double' else 0.0, 0 if s > 0 else 180)
    p.block(-h, -.66 if style == 'double' else -.33, h, .66 if style == 'double' else .28, 0, .8)
    return p


def curved_bench(rng, radius=6.2, degrees=60.0, colour=None):
    """A bench bent round part of a circle, facing its centre: set four round a fountain.  Origin at the centre
    of the circle; the seat is at z = -radius."""
    wood = T('wood_' + pick(rng, colour, ('dark', 'green', 'bare')))
    p = Piece()
    n = max(3, int(degrees / 9))
    for k in range(n):
        a0 = math.radians(-degrees / 2 + degrees * k / n)
        a1 = math.radians(-degrees / 2 + degrees * (k + 1) / n)

        def at(r, a):
            return (r * math.sin(a), -r * math.cos(a))
        prism(p, wood, [at(radius - .22, a0), at(radius + .22, a0), at(radius + .22, a1), at(radius - .22, a1)], .42,
              .48, bottom=True)
        prism(p, wood, [at(radius + .22, a0), at(radius + .3, a0), at(radius + .3, a1), at(radius + .22, a1)], .6, .88,
              bottom=True)
        for r, a in ((radius + .25, a0), (radius + .25, a1)):
            x, z = at(r, a)
            tube(p, T('iron'), [(x * .93, 0, z * .93), (x, .42, z), (x * 1.01, .86, z * 1.01)], .032, sides=4)
        x, z = at(radius, (a0 + a1) / 2)
        half = radius * (a1 - a0) / 2
        p.block(x - half, z - .26, x + half, z + .26, 0, .7, yaw=-(a0 + a1) / 2)
    return p


def _chair(p, style, tex, x, z, yaw):
    part = Piece()
    if style == 'bentwood':
        lathe(part, tex, [(.19, .43), (.22, .455), (.21, .47)], 0, 0, 10, scale=0.6)
        for sx in (-1, 1):
            for sz in (-1, 1):
                tube(part, tex, [(sx * .2, 0, sz * .2), (sx * .15, .44, sz * .14)], .018, sides=4, cap=False)
        hoop = [(-.16, .47, -.16), (-.19, .72, -.21), (-.13, .9, -.23), (0, .95, -.235), (.13, .9, -.23),
                (.19, .72, -.21), (.16, .47, -.16)]
        tube(part, tex, hoop, .017, sides=4, cap=False)
        tube(part, tex, [(-.07, .47, -.18), (-.05, .7, -.215), (0, .78, -.22), (.05, .7, -.215), (.07, .47, -.18)],
             .012, sides=4, cap=False)
        tube(part, tex, arc(0, .18, 0, .17, 0, 360, 8, 'xz'), .01, sides=3, cap=False)
    elif style == 'iron':
        lathe(part, tex, [(.2, .44), (.21, .465)], 0, 0, 10, scale=0.6)
        for sx in (-1, 1):
            tube(part, tex, [(sx * .18, 0, .2), (sx * .12, .22, .12), (sx * .16, .45, .13)], .015, sides=4, cap=False)
            tube(part, tex, [(sx * .18, 0, -.22), (sx * .13, .45, -.14), (sx * .18, .9, -.2)], .016, sides=4,
                 cap=False)
        tube(part, tex, [(-.18, .9, -.2), (0, 1.0, -.21), (.18, .9, -.2)], .016, sides=4, cap=False)
        heart = [(0, .55, -.16), (-.11, .74, -.185), (-.05, .83, -.19), (0, .76, -.188), (.05, .83, -.19),
                 (.11, .74, -.185), (0, .55, -.16)]
        tube(part, tex, heart, .01, sides=3, cap=False)
    else:                                                       # folding slat chair
        for k in range(3):
            box(part, tex, -.2, -.17 + k * .12, .2, -.08 + k * .12, .43, .46, bottom=True, scale=0.6)
        for sx in (-.18, .18):
            tube(part, T('iron'), [(sx, 0, .2), (sx, .44, -.15), (sx, .92, -.23)], .015, sides=4)
            tube(part, T('iron'), [(sx, 0, -.22), (sx, .44, .15)], .015, sides=4)
        for y in (.68, .82):
            box(part, tex, -.2, -.235, .2, -.2, y, y + .08, bottom=True, scale=0.6)
    put(p, part, x, z, yaw)


def _umbrella(p, rng, x, z, colour, radius=1.25, sides=8):
    cloth = T('canvas_' + colour) if rng.random() < 0.6 else T('awning_' + (colour if colour != 'cream' else 'red'))
    tube(p, T('wood_dark'), [(x, 0, z), (x, 2.62, z)], .03, sides=6)
    ring = [(x + radius * math.sin(math.tau * i / sides), z + radius * math.cos(math.tau * i / sides))
            for i in range(sides)]
    top, eave = 2.62, 2.16
    mid = [(x + (a - x) * .55, z + (b - z) * .55) for a, b in ring]
    for i in range(sides):
        j = (i + 1) % sides
        u = i / 3.0
        sheet(p, cloth, [(mid[i][0], 2.45, mid[i][1]), (mid[j][0], 2.45, mid[j][1]), (x, top, z)],
              [(u, .5), (u + .33, .5), (u + .16, 0)])
        sheet(p, cloth, [(ring[i][0], eave, ring[i][1]), (ring[j][0], eave, ring[j][1]), (mid[j][0], 2.45, mid[j][1]),
                         (mid[i][0], 2.45, mid[i][1])], [(u, 1), (u + .33, 1), (u + .33, .5), (u, .5)])
        sheet(p, cloth, [(ring[i][0], eave, ring[i][1]), ((ring[i][0] + ring[j][0]) / 2, eave - .18,
                                                          (ring[i][1] + ring[j][1]) / 2), (ring[j][0], eave, ring[j][1])],
              [(u, 0), (u + .16, .2), (u + .33, 0)])
        tube(p, T('wood_dark'), [(x, 2.3, z), (mid[i][0], 2.42, mid[i][1])], .012, sides=3, cap=False)
    ball(p, T('wood_dark'), (x, 2.68, z), .06, sides=6, rings=3)


def _cafe_table(p, rng, x, z, shape, top, legs):
    if shape == 'round':
        lathe(p, top, [(.34, .715), (.4, .735), (.4, .755)], x, z, 14, scale=0.8)
    else:
        box(p, top, x - .36, z - .36, x + .36, z + .36, .715, .755, bottom=True, scale=0.8)
    lathe(p, legs, [(.09, .06), (.05, .14), (.035, .3), (.055, .4), (.03, .5), (.03, .68), (.08, .715)], x, z, 8,
          cap=False)
    for k in range(3):
        a = math.tau * k / 3
        tube(p, legs, [(x, .14, z), (x + .2 * math.cos(a), .09, z + .2 * math.sin(a)),
                       (x + .3 * math.cos(a), 0, z + .3 * math.sin(a))], .022, sides=4)
    for _ in range(rng.randint(1, 3)):                          # bottles and cups
        bx, bz = x + rng.uniform(-.22, .22), z + rng.uniform(-.22, .22)
        if rng.random() < .5:
            lathe(p, T('paint_green'), [(.035, .755), (.035, .9), (.012, .96), (.012, 1.02)], bx, bz, 6)
        else:
            lathe(p, T('paint_white'), [(.028, .755), (.04, .83)], bx, bz, 6)


CHAIRS = ('bentwood', 'iron', 'slat')


def cafe_set(rng, seats=None, chair=None, table=None, umbrella=None, colour=None):
    """A cafe table with two to four chairs, with or without an umbrella.  chair: bentwood, iron, slat;
    table: round, square; umbrella: True or False; colour: cream red green blue yellow."""
    seats = seats or rng.choice((2, 3, 3, 4))
    style = pick(rng, chair, CHAIRS)
    shape = pick(rng, table, ('round', 'square'))
    wood = {'bentwood': T('wood_dark'), 'iron': T(rng.choice(('paint_white', 'iron', 'paint_green'))),
            'slat': T(rng.choice(('wood_green', 'wood_blue', 'wood_bare')))}[style]
    p = Piece()
    top = T(rng.choice(('stone_white', 'wood_bare', 'paint_green', 'tile_pattern')))
    _cafe_table(p, rng, 0, 0, shape, top, T('iron'))
    first = rng.uniform(0, 360)
    for k in range(seats):
        a = math.radians(first + 360 * k / seats + rng.uniform(-12, 12))
        x, z = 0.68 * math.sin(a), 0.68 * math.cos(a)
        _chair(p, style, wood, x, z, math.degrees(a) + 180 + rng.uniform(-18, 18))
        p.block(x - .2, z - .2, x + .2, z + .2, 0, .75)
    if umbrella if umbrella is not None else rng.random() < 0.6:
        _umbrella(p, rng, 0, 0, pick(rng, colour, ('cream', 'red', 'green', 'blue', 'yellow')))
    p.block(-.4, -.4, .4, .4, 0, .76)
    return p


def menu_board(rng):
    """A chalkboard on an A frame."""
    p = Piece()
    for s in (-1, 1):
        sheet(p, T('wood_dark'), [(-.33, 0, s * .26), (.33, 0, s * .26), (.33, 1.0, s * .02), (-.33, 1.0, s * .02)])
        sheet(p, T('tar'), [(-.26, .2, s * .235), (.26, .2, s * .235), (.26, .86, s * .075), (-.26, .86, s * .075)])
        for y in (.72, .6, .48, .36):
            z = .26 - .24 * y + .006
            sheet(p, T('paint_white'), [(-.18, y, s * z), (rng.uniform(.02, .2), y, s * z),
                                        (rng.uniform(.02, .2), y + .025, s * (z - .006)), (-.18, y + .025, s * (z - .006))])
    return p


def cafe_terrace(rng, w=9.0, d=4.6, colour=None, planters=True):
    """A cafe's pavement terrace to lay in front of a shop front (the front of the house at -z): tables in a row
    under matching umbrellas, a tiled floor, flower boxes at the outer edge with a way through, a menu board."""
    colour = pick(rng, colour, ('cream', 'red', 'green', 'blue', 'yellow'))
    chair = rng.choice(CHAIRS)
    p = Piece()
    x, z = w / 2, d / 2
    _tiles(p, T('tile_checker'), -x, -z, x, z, 0.085)
    n = max(1, int(w // 2.9))
    for i in range(n):
        cx = -x + w * (i + .5) / n
        put(p, cafe_set(rng, chair=chair, umbrella=True, colour=colour, table='round'), cx, -.35 + .3 * (i % 2))
    if planters:
        long = (w - 2.0) / 2
        for s in (-1, 1):
            put(p, flower_box(rng, long), s * (1.0 + long / 2), z - .25)
    put(p, menu_board(rng), 0.0, z + .15, rng.uniform(-20, 20))
    return p


def flower_box(rng, length=2.0):
    """A long wooden trough of flowers on feet: the edge of a terrace."""
    p = Piece()
    h = length / 2
    box(p, T('wood_dark'), -h, -.2, h, .2, .12, .55, top=T('soil'), bottom=True)
    for x in (-h + .06, h - .16):
        box(p, T('iron'), x, -.22, x + .1, .22, 0, .12)
    bloom = rng.choice(BLOOMS)
    x = -h + .2
    while x < h - .1:
        spray(p, rng, (x, .68 + rng.uniform(-.04, .1), rng.uniform(-.08, .08)), .5,
              T('flowers_' + bloom) if rng.random() < .65 else assets.BRANCH, .8)
        x += .28
    p.block(-h, -.22, h, .22, 0, .7)
    return p


def planter_large(rng, trees=None, tree=None, stone=None, finial=None):
    """A big grove_planter (three to five trees), what a layout gets when it asks for 'a large planter'."""
    return grove_planter(rng, trees or rng.randint(3, 5), tree, None, None, stone, finial)


def cafe_umbrella_table(rng, cloth=None, chair=None):
    """A cafe table with chairs and an umbrella of the given colour."""
    return cafe_set(rng, chair=chair, umbrella=True, colour=cloth, table='round')


PLAZA = [plaza_floor, rosette, walkway, plaza_monument, stele, fountain_grand, fountain_small, bandstand]
PLANTING = [planter_large, grove_planter, planter_small, palm_planter, urn_planter, flowerbed, hedge, garden_border, shade_tree,
            palm_tree]
SEATING = [park_bench, curved_bench, cafe_set, cafe_umbrella_table, cafe_terrace, menu_board, flower_box]
