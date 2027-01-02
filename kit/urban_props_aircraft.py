"""Aircraft and airfield markings.  The aircraft are models of our own (image-to-3D, see each models/<name>/
CREDIT.txt), read like the delivery lorry from models/<name>/ (mesh.npz, texture.tga) or MAPKIT_MODELS.

    c47_wreck()      a crashed transport, nose towards +x, broken open behind the wing
    mig23()          a parked jet fighter, nose towards +x
    cessna()         a parked light aeroplane, nose towards +x
    runway(length, width)       paint and edge lamps for a runway along x (lay asphalt under it)
    taxi_line(length)           a yellow guide line along x
    parking_bays(bays)          white bay lines along x, cars nose towards +z
"""
import functools
import math
import os
import random

import numpy as np

import urban_props_game
import urban_textures
import textures
from geom import Piece

T = urban_textures.T


def _folder(name):
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(os.environ.get('MAPKIT_MODELS') or os.path.join(here, '..', 'models'), name)


@functools.lru_cache(maxsize=None)
def _mesh(name):
    with np.load(os.path.join(_folder(name), 'mesh.npz')) as d:
        return d['verts'].astype(float), d['uvs'].astype(float), [tuple(map(int, f)) for f in d['faces']]


def _picture(name):
    def read():
        with open(os.path.join(_folder(name), 'texture.tga'), 'rb') as f:
            return f.read()
    return read


def _model(name):
    p = Piece()
    verts, uvs, faces = _mesh(name)
    texture = 'obj_metal@mk_' + name
    urban_props_game._add_part(p.mesh(texture, 1, 'trim'), verts, uvs, faces)
    return p


for _name in ('c47', 'mig23', 'cessna'):
    textures.MAKERS['obj_metal@mk_' + _name] = _picture(_name)


def _turned(p, x, z, half_long, half_wide, high, degrees):
    """A solid half_long x half_wide about (x, z), its long way turned `degrees` from +x towards +z."""
    p.block(x - half_long, z - half_wide, x + half_long, z + half_wide, 0, high, math.radians(-degrees))


def _shell(p, x0, x1, y0, y1, half):
    """Never drawn: a closed box inside a hull, so that no gap in the model lets sight or a bullet through."""
    shell = p.mesh(T('iron'), 1, 'unseen')
    for k in (-1, 1):
        shell.poly([(x0, y0, k * half), (x1, y0, k * half), (x1, y1, k * half), (x0, y1, k * half)],
                   [(0, 0)] * 4, (0, 0, k))
    for x, k in ((x0, -1), (x1, 1)):
        shell.poly([(x, y0, -half), (x, y0, half), (x, y1, half), (x, y1, -half)], [(0, 0)] * 4, (k, 0, 0))
    shell.poly([(x0, y1, -half), (x1, y1, -half), (x1, y1, half), (x0, y1, half)], [(0, 0)] * 4, (0, 1, 0))


def c47_wreck(rng, length=None):
    """A crashed C-47 on its belly at true size (19.4 long, 28 across what is left of the span), nose towards +x,
    broken open behind the wing: walk through the break, shoot from either half.  `length` is taken from older
    layouts and not used."""
    p = _model('c47')
    # the front half of the hull, the wings (the torn outer left wing lies beyond its stub) and the engines
    p.block(-2.9, -1.25, 9.4, 1.25, 0, 2.4)
    p.block(-3.0, 1.25, 2.6, 5.9, 0, 1.4)
    p.block(2.6, 2.6, 5.6, 5.2, 0, 2.3)                 # the engine still on its wing
    p.block(-3.1, 5.9, 0.0, 9.6, 0, 1.0)
    p.block(-3.1, -5.9, 2.4, -1.25, 0, 1.4)
    p.block(-3.1, -9.5, 0.4, -5.9, 0, 1.0)
    p.block(-3.1, -14.4, -1.2, -9.5, 0, 0.9)
    _turned(p, -4.0, 10.4, 1.2, 3.4, 0.5, 24)           # the torn wing on the ground
    _turned(p, 7.2, -5.6, 1.6, 1.4, 1.9, -48)           # the engine thrown clear
    # the tail, kicked sideways about the break
    yaw = math.radians(11.0)
    for x, z, hx, hz, high in ((-8.3, 0.0, 2.1, 1.15, 2.4), (-9.2, 0.0, 0.9, 4.0, 0.7)):
        dx, dz = x - -6.65, z
        cx = -6.65 - 0.25 + math.cos(yaw) * dx - math.sin(yaw) * dz
        cz = math.sin(yaw) * dx + math.cos(yaw) * dz
        _turned(p, cx, cz, hx, hz, high, 11.0)
    _shell(p, -2.4, 6.8, 0.15, 1.6, 0.6)
    # scorched and ploughed ground: soft stains under the break, the engines and back along the way it slid
    import clutter
    for x, z, size, cell in ((-4.9, 0.0, 7.5, 5), (1.5, -4.0, 8.0, 5), (7.2, -5.6, 4.5, 2), (-5.5, 3.5, 4.0, 5),
                             (-11.5, 0.5, 6.0, 0), (-16.0, 0.0, 6.5, 6), (-21.5, -0.4, 6.5, 6), (-26.0, -0.8, 5.0, 0)):
        u, v = cell % 4 / 4, cell // 4 / 2
        a = rng.uniform(-.1, .1) if cell == 6 else rng.uniform(0, math.tau)
        c, s = math.cos(a) * size / 2, math.sin(a) * size / 2
        lift = 0.07 + rng.uniform(0, 0.01)
        p.mesh(clutter.STAINS, 1, 'blend').poly(
            [(x - c + s, lift, z - s - c), (x + c + s, lift, z + s - c),
             (x + c - s, lift, z + s + c), (x - c - s, lift, z - s + c)],
            [(u, v), (u + .25, v), (u + .25, v + .5), (u, v + .5)], (0, 1, 0))
    return p


def mig23(rng):
    """A parked jet fighter on its wheels (wings spread), nose towards +x: walk under the wings."""
    p = _model('mig23')
    p.block(-7.4, -1.0, 6.9, 1.0, 0, 2.6)
    p.block(-3.0, -2.8, -1.3, 2.8, 0, 1.4)              # main wheels and legs
    _shell(p, -6.0, 4.5, 1.2, 2.2, 0.55)
    return p


def cessna(rng):
    """A parked light aeroplane, high wing, nose towards +x: walk under the wings."""
    p = _model('cessna')
    p.block(-3.9, -0.65, 3.9, 0.65, 0, 2.0)
    p.block(0.7, -1.9, 2.5, 1.9, 0, 1.2)                 # the wheels and struts
    p.block(-4.1, -1.7, -2.9, 1.7, 0, 1.5)               # the tailplane
    _shell(p, -1.0, 2.6, 1.0, 1.8, 0.4)
    return p


# ------------------------------------------------------------------------------------------------ markings
def _paint(p, x0, z0, x1, z1, y, texture='paint_white'):
    p.mesh(T(texture), 1, 'road').poly([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)],
                                       [(x0 / 4, z0 / 4), (x1 / 4, z0 / 4), (x1 / 4, z1 / 4), (x0 / 4, z1 / 4)],
                                       (0, 1, 0))


# seven bars a figure can be made of: (x0, z0, x1, z1) in a figure 1 wide and 2 tall, z towards its top
_BARS = {'a': (0, 1.8, 1, 2), 'b': (.8, 1, 1, 2), 'c': (.8, 0, 1, 1), 'd': (0, 0, 1, .2), 'e': (0, 0, .2, 1),
         'f': (0, 1, .2, 2), 'g': (0, .9, 1, 1.1)}
_FIGURES = {'0': 'abcdef', '1': 'bc', '2': 'abged', '3': 'abgcd', '4': 'fgbc', '5': 'afgcd', '6': 'afgedc', '7': 'abc',
            '8': 'abcdefg', '9': 'abfgcd'}


def _number(p, text, x, towards, y, size=3.0):
    """A runway number painted across a runway along x, read by someone rolling `towards` (+1: +x)."""
    for i, ch in enumerate(text):
        left = (i - len(text) / 2) * size * 1.5 + size * .25              # across, from the reader's left
        for bar in _FIGURES[ch]:
            u0, v0, u1, v1 = _BARS[bar]
            xs = [x + towards * v * size * 2.2 for v in (v0, v1)]
            zs = [-towards * (left + u * size) for u in (u0, u1)]
            _paint(p, min(xs), min(zs), max(xs), max(zs), y)


def runway(rng, length=416.0, width=30.0, lift=0.08, lamps=30.0, marks=None):
    """Runway paint along x: edge lines, dashed centre line, threshold bars, numbers, aiming marks and edge lamps.
    Lay the asphalt under it with "paving"."""
    p = Piece()
    h, w = length / 2, width / 2
    m = marks or h                      # the thresholds and numbers stand at +-m: shorter than the paint when the
    for s in (-1, 1):                   # runway carries on past the map into the distance
        _paint(p, -h, min(s * (w - .9), s * (w - .45)), h, max(s * (w - .9), s * (w - .45)), lift)
    for end in (-1, 1):
        # the threshold: a bar across and the "piano keys"
        x = end * (m - 16.0)
        _paint(p, min(x, x - end * 1.2), -w + 1.5, max(x, x - end * 1.2), w - 1.5, lift)
        for k in range(8):
            z = -w + 3.0 + k * (width - 6.0) / 8 + (1.4 if k >= 4 else 0.0)
            a, b = x - end * 3.0, x - end * 14.0
            _paint(p, min(a, b), z, max(a, b), z + 1.5, lift)
        _number(p, '09' if end < 0 else '27', end * (m - 32.0), -end, lift + .002, 3.0)
        for s in (-1, 1):                                              # aiming marks
            a, b = end * (m - 62.0), end * (m - 78.0)
            _paint(p, min(a, b), min(s * 4.0, s * 8.0), max(a, b), max(s * 4.0, s * 8.0), lift)
    x = -h + 4.0
    while x < h - 12.0:
        if abs(x + 6.0) < m - 86.0 or abs(x + 6.0) > m + 4.0:
            _paint(p, x, -.45, x + 12.0, .45, lift)
        x += 20.0
    for i in range(int((length - 8) // lamps) + 1):                     # low edge lamps, walked over
        x = -h + 4 + i * lamps
        for s in (-1, 1):
            z = s * (w + .5)
            p.box(x - .09, z - .09, x + .09, z + .09, 0, .22, T('iron'), solid=False)
            p.box(x - .07, z - .07, x + .07, z + .07, .22, .34, T('paint_yellow'), solid=False)
    return p


def taxi_line(rng, length=20.0, lift=0.085):
    """A yellow guide line on a taxiway or apron, along x."""
    p = Piece()
    _paint(p, -length / 2, -.12, length / 2, .12, lift, 'paint_yellow')
    return p


def parking_bays(rng, bays=6, wide=2.8, deep=5.4, lift=0.085):
    """A row of marked parking bays along x, open towards +z."""
    p = Piece()
    h = bays * wide / 2
    for i in range(bays + 1):
        x = -h + i * wide
        _paint(p, x - .07, -deep / 2, x + .07, deep / 2, lift)
    _paint(p, -h, -deep / 2 - .14, h, -deep / 2, lift)
    for i in range(bays):
        x = -h + (i + .5) * wide
        p.box(x - .8, -deep / 2 + .25, x + .8, -deep / 2 + .42, 0, .14, T('concrete_stained'), solid=False)
    return p


PROPS = {f.__name__: f for f in (mig23, cessna, runway, taxi_line, parking_bays)}
