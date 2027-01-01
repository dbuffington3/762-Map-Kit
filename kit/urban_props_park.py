"""Playground pieces for a town park."""
import math

import clutter_models as M
from geom import Piece
from urban_textures import T

IRON, WOOD = T('iron'), T('wood_bare')

def bar(p, a, b, t, tex):
    """A square bar from a to b."""
    ax, ay, az = a; bx, by, bz = b
    d = (bx - ax, by - ay, bz - az)
    n = math.sqrt(sum(c * c for c in d))
    u = (0, 0, 1) if abs(d[1]) > 0.9 * n else (0, 1, 0)
    s = (d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0])
    k = math.sqrt(sum(c * c for c in s)); s = tuple(c / k * t / 2 for c in s)
    w = (s[1] * d[2] - s[2] * d[1], s[2] * d[0] - s[0] * d[2], s[0] * d[1] - s[1] * d[0])
    k = math.sqrt(sum(c * c for c in w)); w = tuple(c / k * t / 2 for c in w)
    m = p.mesh(tex, 1, 'trim')
    ring = [(1, 1), (-1, 1), (-1, -1), (1, -1)]
    for i in range(4):
        (i0, j0), (i1, j1) = ring[i], ring[(i + 1) % 4]
        q = [tuple(e[c] + i0 * s[c] + j0 * w[c] for c in range(3)) for e in (a,)]
        q = [tuple(a[c] + i0 * s[c] + j0 * w[c] for c in range(3)), tuple(a[c] + i1 * s[c] + j1 * w[c] for c in range(3)),
             tuple(b[c] + i1 * s[c] + j1 * w[c] for c in range(3)), tuple(b[c] + i0 * s[c] + j0 * w[c] for c in range(3))]
        out = tuple((i0 + i1) * s[c] + (j0 + j1) * w[c] for c in range(3))
        m.poly(q, [(0, 0), (0.3, 0), (0.3, 1), (0, 1)], out)

RED, IRON, WOOD = 'obj_metal@mkp_red', T('iron'), T('wood_bare')

def swings(rng):
    p = Piece()
    p.block(-2.2, -0.9, 2.2, 0.9, 0, 2.5)
    for x in (-2.0, 2.0):
        for z in (-0.9, 0.9):
            bar(p, (x, 0, z), (x, 2.5, 0), 0.1, IRON)
    bar(p, (-2.1, 2.5, 0), (2.1, 2.5, 0), 0.12, IRON)
    for x in (-0.9, 0.9):
        for dx in (-0.25, 0.25):
            bar(p, (x + dx, 2.5, 0), (x + dx, 0.55, 0), 0.03, IRON)
        bar(p, (x - 0.28, 0.53, 0), (x + 0.28, 0.53, 0), 0.2, WOOD)
    return p

def slide(rng):
    p = Piece()
    p.block(-0.4, -1.7, 0.4, 1.7, 0, 1.6)
    for x in (-0.3, 0.3):
        bar(p, (x, 0, -1.6), (x, 1.6, -0.7), 0.06, IRON)
        bar(p, (x, 1.5, -0.7), (x, 0.25, 1.6), 0.08, IRON)
        bar(p, (x, 1.5, -0.7), (x, 2.2, -0.7), 0.05, IRON)
    for k in range(6):
        bar(p, (-0.3, 0.25 * (k + 1), -1.6 + 0.14 * (k + 1)), (0.3, 0.25 * (k + 1), -1.6 + 0.14 * (k + 1)), 0.05, IRON)
    m = p.mesh(IRON, 1, 'trim')
    m.poly([(-0.28, 1.5, -0.7), (0.28, 1.5, -0.7), (0.28, 0.25, 1.6), (-0.28, 0.25, 1.6)],
           [(0, 0), (1, 0), (1, 2), (0, 2)], (0, 1, 0.5))
    return p

def seesaw(rng):
    p = Piece()
    p.block(-1.8, -0.3, 1.8, 0.3, 0, 0.9)
    M.box(p, IRON, 0, 0, 0.25, 0.5, 0.45)
    bar(p, (-1.7, 0.2, 0), (1.7, 0.85, 0), 0.18, WOOD)
    for x, y in ((-1.4, 0.26), (1.4, 0.8)):
        bar(p, (x, y, 0), (x, y + 0.4, 0), 0.05, IRON)
        bar(p, (x, y + 0.4, -0.18), (x, y + 0.4, 0.18), 0.05, IRON)
    return p

def roundabout(rng):
    p = Piece()
    p.block(-1.3, -1.3, 1.3, 1.3, 0, 1.0)
    ring = [(1.3 * math.cos(math.tau * i / 10), 1.3 * math.sin(math.tau * i / 10)) for i in range(10)]
    bar(p, (0, 0, 0), (0, 1.0, 0), 0.12, IRON)
    top = p.mesh(WOOD, 1, 'trim')
    top.poly([(x, 0.35, z) for x, z in ring], [(x / 2, z / 2) for x, z in ring], (0, 1, 0))
    for i, (x, z) in enumerate(ring):
        x2, z2 = ring[(i + 1) % 10]
        bar(p, (x, 0.32, z), (x2, 0.32, z2), 0.08, IRON)
        if i % 2 == 0:
            bar(p, (x, 0.35, z), (x, 0.95, z), 0.05, IRON)
            bar(p, (x, 0.95, z), (0, 1.0, 0), 0.05, IRON)
    return p

PROPS = {f.__name__: f for f in (swings, slide, seesaw, roundabout)}
