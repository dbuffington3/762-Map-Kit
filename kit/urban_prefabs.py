"""Urban prefabs: Latin American town buildings, streets, walls and street furniture.

Importing this module adds them all to kit.assets.ASSETS (and CATALOGUE), so layout files can name them; build
with kit/urban_build.py, which imports it first.  Every function takes a random.Random plus options and returns
a geom.Piece, like the rest of the kit.  See docs/URBAN.md.

Local coordinates: x right, y up, z forward; a building's front is +z.

Mesh kinds used here:
    'solid'  level 1: walls.  build.py finds fast turn points from these, so only real walls and cover.
    'trim'   drawn and stops bullets like any mesh, but never makes turn points: frames, rails, stairs, signs.
    'road'   flat paving laid on the ground.
    'inner'  the hidden patch that marks an enterable building.
"""
import math
import importlib
import glob
import os
import sys

import numpy as np

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts'))
import assets
import urban_textures
import clutter_models
from urban_textures_art import map_sign
import geom
from geom import Piece
from urban_textures import PAINT, SIGNS, T, sign_uv

STOREY, THICK = 3.0, 0.2
DOOR_W, DOOR_H, INNER_W = 1.4, 2.3, 1.2
SILL, HEAD = 1.0, 2.2
COLOURS = [c for c in PAINT]
WELL_KEPT = False           # set by kit/tiers.py for the map being built: fresh paint on the painted storeys


# =============================================================================================== helpers
def _upper(tex):
    """The picture for a plaster wall above 3 m; any other texture as it is."""
    if tex.startswith('wall_stone@mku_pl_') and not tex.endswith('_up'):
        return (tex[:-2] if tex.endswith('_b') else tex) + '_up'
    return tex


def _box(p, x0, z0, x1, z1, y0, y1, tex, kind='solid', level=1, solid=None, base=0.0, scale=(3.0, 3.0),
         top=None, bottom=False, lid=True):
    """A box whose texture is measured from `base`, so storeys line up.  Only 'solid' boxes block walking
    unless `solid` says otherwise."""
    if x1 - x0 < 0.01 or z1 - z0 < 0.01 or y1 - y0 < 0.01:
        return
    above = _upper(tex)
    if above != tex and y1 - base > 3.05:                  # plaster: the dirty foot belongs to the ground only
        cut = base + 3.0
        if y0 < cut - 0.01:
            _box(p, x0, z0, x1, z1, y0, cut, tex, kind, level, False, base, scale, top, bottom, lid=False)
        _box(p, x0, z0, x1, z1, max(y0, cut), y1, above, kind, level, False, base, scale, top,
             bottom and y0 >= cut, lid)
        if solid if solid is not None else kind == 'solid':
            p.block(x0, z0, x1, z1, y0, y1)
        return
    su, sv = scale
    m = p.mesh(tex, level, kind)
    for axis, at, sign in ((0, x0, -1), (0, x1, 1), (2, z0, -1), (2, z1, 1)):
        a0, a1 = (z0, z1) if axis == 0 else (x0, x1)
        q = [(at, y0, a0), (at, y0, a1), (at, y1, a1), (at, y1, a0)] if axis == 0 else \
            [(a0, y0, at), (a1, y0, at), (a1, y1, at), (a0, y1, at)]
        facing = [0, 0, 0]
        facing[axis] = sign
        m.poly(q, [((v[2] if axis == 0 else v[0]) / su, -(v[1] - base) / sv) for v in q], facing)
    for y, sign, wanted in ((y1, 1, lid), (y0, -1, bottom)):
        if wanted:
            q = [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]
            p.mesh(top or tex, level, kind).poly(q, [(v[0] / su, v[2] / su) for v in q], (0, sign, 0))
    if solid if solid is not None else kind == 'solid':
        p.block(x0, z0, x1, z1, y0, y1)


def _trim(p, x0, z0, x1, z1, y0, y1, tex, level=1, solid=False, **more):
    _box(p, x0, z0, x1, z1, y0, y1, tex, 'trim', level, solid, **more)


def _quad(p, corners, uvs, tex, level=1, kind='trim', both=True):
    """A flat sheet; corners in order round it."""
    a, b, c = (np.array(corners[k], float) for k in (0, 1, 2))
    n = np.cross(b - a, c - a)
    if n[1] < 0:
        n = -n
    p.mesh(tex, level, kind).poly(list(corners), list(uvs), n)
    if both:
        p.mesh(tex, level, kind).poly(list(corners), list(uvs), -n)


def _flat(p, x0, z0, x1, z1, y, tex, level=1, kind='solid', scale=2.0, up=1):
    q = [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]
    p.mesh(tex, level, kind).poly(q, [(v[0] / scale, v[2] / scale) for v in q], (0, up, 0))


def _panel(p, n, x, z, y0, y1, width, tex, uv=(0, 0, 1, 1), level=1, off=0.025, kind='trim'):
    """A picture on a wall face.  n: the way the wall looks (x, z); (x, z): the middle of the picture on the
    face.  Drawn the right way round for someone looking at it."""
    nx, nz = n
    rx, rz = -nz, nx                                   # the onlooker's right (the game's space is left-handed)
    u0, v0, u1, v1 = uv
    cx, cz, h = x + nx * off, z + nz * off, width / 2
    q = [(cx - rx * h, y0, cz - rz * h), (cx + rx * h, y0, cz + rz * h), (cx + rx * h, y1, cz + rz * h),
         (cx - rx * h, y1, cz - rz * h)]
    p.mesh(tex, level, kind).poly(q, [(u0, v1), (u1, v1), (u1, v0), (u0, v0)], (nx, 0, nz))


def _sign(p, n, x, z, y, name, width=3.2, level=1):
    # a signboard standing 0.15 m off the wall, clear of roof edges and ledges, which reach 0.12
    nx, nz = n
    high, h = width / 4.0, width / 2 + 0.03
    xs, zs = sorted((x - abs(nz) * h, x + abs(nz) * h + nx * 0.15)), sorted((z - abs(nx) * h, z + abs(nx) * h + nz * 0.15))
    _trim(p, xs[0], zs[0], xs[1], zs[1], y - 0.03, y + high + 0.03, T('iron'), level, bottom=True)
    _panel(p, n, x, z, y, y + high, width, T('signs'), sign_uv(map_sign(p, name)), level, off=0.16)


def _wall(p, axis, at, a, b, openings, high, skin, base=0.0, level=1, scale=(3.0, 3.0)):
    """A wall along x (axis 0) or z (axis 2) at `at`, from a to b; openings (from, to, bottom, top)."""
    def part(p0, p1, y0, y1, lid=True):
        if p1 - p0 < 0.02 or y1 - y0 < 0.02:
            return
        r = (p0, at - THICK / 2, p1, at + THICK / 2) if axis == 0 else (at - THICK / 2, p0, at + THICK / 2, p1)
        _box(p, *r, base + y0, base + y1, skin, level=level, base=base, scale=scale, lid=lid)
    start = a
    for o0, o1, bottom, top in sorted(openings):
        part(start, o0, 0, high)
        part(o0, o1, 0, bottom, lid=False)                  # a window sill: no flat top (see _sill_top)
        if bottom > 0.02 and o1 - o0 >= 0.02:
            _sill_top(p, axis, at, o0, o1, base + bottom, THICK, T('concrete_plain'), level)
        part(o0, o1, top, high)
        start = o1
    part(start, b, 0, high)


def _sill_top(p, axis, at, a, b, y, thick, tex, level):
    """A ridged cap on the wall under a window, steeper than 45 degrees.  A level top there is floor to the game,
    which walks a man up onto a waist-high sill and through the opening (kit/window_check.py)."""
    half, ridge = thick / 2, y + thick * 0.6
    point = lambda u, v, h: (u, h, at + v) if axis == 0 else (at + v, h, u)
    for side in (-1, 1):
        q = [point(a, side * half, y), point(b, side * half, y), point(b, 0.0, ridge), point(a, 0.0, ridge)]
        facing = (0, half, side * (ridge - y)) if axis == 0 else (side * (ridge - y), half, 0)
        p.mesh(tex, level, 'solid').poly(q, [(0, 0), ((b - a) / 2, 0), ((b - a) / 2, 0.1), (0, 0.1)], facing)


def _ledge(p, axis, face, out, c, width, y):
    """The sill that juts out below a window: its top falls away from the wall, too steep to stand on."""
    way = out[0] if axis == 2 else out[1]
    far, a, b = face + 0.06 * way, c - width / 2 - 0.1, c + width / 2 + 0.1
    point = lambda u, v, h: (u, h, v) if axis == 0 else (v, h, u)
    front = (0, 0, way) if axis == 0 else (way, 0, 0)
    slope = (0, 0.06, way * 0.1) if axis == 0 else (way * 0.1, 0.06, 0)
    mesh, uv = p.mesh(T('concrete_plain'), 1, 'trim'), [(0, 0), (width / 2, 0), (width / 2, 0.1), (0, 0.1)]
    mesh.poly([point(a, far, y), point(b, far, y), point(b, face, y + 0.1), point(a, face, y + 0.1)], uv, slope)
    mesh.poly([point(a, far, y - 0.03), point(b, far, y - 0.03), point(b, far, y), point(a, far, y)], uv, front)
    under = (0, -0.06, way * 0.09) if axis == 0 else (way * 0.09, -0.06, 0)          # sloped too: no level face
    mesh.poly([point(a, face, y - 0.12), point(b, face, y - 0.12), point(b, far, y - 0.03), point(a, far, y - 0.03)],
              uv, under)


def _sides(x0, z0, x1, z1):
    """name -> (axis, wall centre line, from, to, outward)."""
    h = THICK / 2
    return {'front': (0, z1 - h, x0, x1, (0, 1)), 'back': (0, z0 + h, x0, x1, (0, -1)),
            'left': (2, x0 + h, z0 + THICK, z1 - THICK, (-1, 0)), 'right': (2, x1 - h, z0 + THICK, z1 - THICK, (1, 0))}


def _shell(p, rect, openings, skin, high=STOREY, shutter=None, scale=(3.0, 3.0), door=None):
    """Four outer walls.  openings: {side: [(kind, centre, width[, sill, head])]}, kind 'door' or 'window'.
    Doors are recorded in p.doors and get a leaf that opens (`door`: its texture, or {side: texture}); windows
    get a sill, glass and, if `shutter`, a pair of open leaves."""
    for side, (axis, at, a, b, out) in _sides(*rect).items():
        holes = []
        for o in openings.get(side, ()):
            what, c, width = o[0], o[1], o[2]
            sill = 0.0 if what == 'door' else (o[3] if len(o) > 3 else SILL)
            head = o[4] if len(o) > 4 else (DOOR_H if what == 'door' else HEAD)
            holes.append((c - width / 2, c + width / 2, sill, head))
            face = at + (out[0] if axis == 2 else out[1]) * THICK / 2
            x, z = (c, face) if axis == 0 else (face, c)
            if what == 'door':
                p.doors.append((c, at, *out) if axis == 0 else (at, c, *out))
                _lintel(p, axis, face, out, c, width, head)
                skin_of = door.get(side) if isinstance(door, dict) else door
                _leaves(p, axis, at, out, c, width, head, skin_of or T(DOOR_SKIN))
            else:
                a_, b_ = c - width / 2, c + width / 2
                p.panes.append(((a_, 0.0, at) if axis == 0 else (at, 0.0, a_),
                                (b_, 0.0, at) if axis == 0 else (at, 0.0, b_), sill, head, 1))
                _lintel(p, axis, face, out, c, width, head)
                _ledge(p, axis, face, out, c, width, sill - 0.1)
                if shutter:
                    for k in (-1, 1):
                        off = k * (width / 2 + 0.27)
                        _panel(p, out, x + (off if axis == 0 else 0), z + (off if axis == 2 else 0), sill, head,
                               0.5, shutter)
        _wall(p, axis, at, a, b, holes, high, skin, scale=scale)


DOOR_SKIN = 'shutter_brown'


def _leaves(p, axis, at, out, c, width, head, tex):
    """The door itself, hung in the middle of the wall and swinging inwards; a wide opening gets two."""
    inx, inz = -out[0], -out[1]
    point = lambda v: (v, 0.0, at) if axis == 0 else (at, 0.0, v)
    lo, hi = c - width / 2 + 0.03, c + width / 2 - 0.03
    hung = [(lo, hi)] if width <= 1.8 else [(lo, c - 0.01), (hi, c + 0.01)]
    for hinge, end in hung:
        h, long = point(hinge), abs(end - hinge)
        p.leaves.append((h, point(end), (h[0] + inx * long, 0.0, h[2] + inz * long), head - 0.03, tex))


def _roller(p, axis, at, c, width, head, tex):
    """A roll-up door across a wide opening (take the opening's ordinary leaves away first).  Written as a leaf
    whose open end is its shut end: the build then raises it into the top of the frame instead of swinging it."""
    point = lambda v: (v, 0.0, at) if axis == 0 else (at, 0.0, v)
    lo, hi = c - width / 2 + 0.03, c + width / 2 - 0.03
    p.leaves.append((point(lo), point(hi), point(hi), head - 0.03, tex))


def _gable(p, x0, z0, x1, z1, top, rise, tiles, skin, over=0.3):
    """A pitched roof (ridge along x) sitting on the walls, its end walls filled right up to the sheets."""
    mid = (z0 + z1) / 2
    eave = top - over * rise / ((z1 - z0) / 2)
    for edge in (z0 - over, z1 + over):
        _quad(p, [(x0 - over, eave, edge), (x1 + over, eave, edge), (x1 + over, top + rise, mid),
                  (x0 - over, top + rise, mid)],
              [((x0 - over) / 2.5, 1.6), ((x1 + over) / 2.5, 1.6), ((x1 + over) / 2.5, 0), ((x0 - over) / 2.5, 0)],
              tiles, level=2)
    for gx, sign in ((x0, -1), (x1, 1)):
        for out in (sign, -sign):
            p.mesh(_upper(skin), 2, 'trim').poly([(gx, top, z0), (gx, top, z1), (gx, top + rise, mid)],
                                         [(0, 1), (2, 1), (1, 0.3)], (out, 0, 0))


def _lean_box(p, x, z, back, front, skin, roof, over=0.25, scale=(2.0, 2.0)):
    """A booth 2x by 2z under one sheet, high over the front (+z) and falling to the back; its walls run up to it."""
    su, sv = scale
    for side, high in ((1, front), (-1, back)):
        p.mesh(skin, 1).poly([(-x, 0, side * z), (x, 0, side * z), (x, high, side * z), (-x, high, side * z)],
                             [(0, high / sv), (2 * x / su, high / sv), (2 * x / su, 0), (0, 0)], (0, 0, side))
    for side in (-1, 1):
        p.mesh(skin, 1).poly([(side * x, 0, -z), (side * x, 0, z), (side * x, front, z), (side * x, back, -z)],
                             [(0, front / sv), (2 * z / su, front / sv), (2 * z / su, 0), (0, (front - back) / sv)],
                             (side, 0, 0))
    fall = (front - back) / (2 * z)
    a, b = z + over, -z - over
    ya, yb = front + over * fall + 0.01, back - over * fall + 0.01
    _quad(p, [(-x - over, ya, a), (x + over, ya, a), (x + over, yb, b), (-x - over, yb, b)],
          [(0, 0), ((x + over), 0), ((x + over), (a - b) / 2), (0, (a - b) / 2)], roof)
    p.block(-x, -z, x, z, 0, front)


def _lintel(p, axis, face, out, c, width, y):
    d = 0.06 * (out[0] if axis == 2 else out[1])
    lo, hi = sorted((face, face + d))
    r = (c - width / 2 - 0.1, lo, c + width / 2 + 0.1, hi) if axis == 0 else (lo, c - width / 2 - 0.1, hi, c + width / 2 + 0.1)
    _trim(p, *r, y, y + 0.1, T('concrete_plain'))


def _partition(p, axis, at, a, b, doors, skin, high=STOREY, width=INNER_W):
    """An inner wall with doorways at the given positions along it."""
    _wall(p, axis, at, a, b, [(c - width / 2, c + width / 2, 0, DOOR_H) for c in doors], high, skin)
    for c in doors:
        p.doors.append((c, at, 0, 1) if axis == 0 else (at, c, 1, 0))


def _floor(p, rect, tex, inners=None):
    """The floor, and the hidden patches that mark the building as one you can see into."""
    x0, z0, x1, z1 = rect
    _flat(p, x0 + THICK, z0 + THICK, x1 - THICK, z1 - THICK, 0.04, tex)
    for a0, b0, a1, b1 in inners or [(x0 + 0.9, z0 + 0.9, x1 - 0.9, z1 - 0.9)]:
        _flat(p, a0, b0, a1, b1, 0.02, tex, kind='inner')


def _slab(p, rect, y, tex, under=None, level=2, over=0.0):
    """A flat roof: top, underside and a thin edge."""
    x0, z0, x1, z1 = rect[0] - over, rect[1] - over, rect[2] + over, rect[3] + over
    _flat(p, x0, z0, x1, z1, y + 0.02, tex, level, scale=2.5)          # just clear of the wall tops
    _flat(p, x0, z0, x1, z1, y - 0.16, under or T('concrete_stained'), level, scale=2.5, up=-1)
    for r in ((x0, z0, x1, z0 + 0.04), (x0, z1 - 0.04, x1, z1), (x0, z0, x0 + 0.04, z1), (x1 - 0.04, z0, x1, z1)) \
            if over > 0 else ():                                        # flush with the walls, an edge would flicker
        _trim(p, *r, y - 0.16, y + 0.019, T('concrete_stained'), level, lid=False)


def _parapet(p, rect, y, skin, high=1.0, gaps=None, level=1):
    """The low wall round a roof.  Level 1 'solid', so that its corners get turn points on the roof."""
    x0, z0, x1, z1 = rect
    for side, (axis, at, a, b, _) in _sides(*rect).items():
        start = a
        for g0, g1 in sorted((gaps or {}).get(side, ())) + [(b, b)]:
            if g0 - start > 0.05:
                r = (start, at - 0.1, g0, at + 0.1) if axis == 0 else (at - 0.1, start, at + 0.1, g0)
                _box(p, *r, y, y + high, skin, level=level, base=y)
            start = max(start, g1)


def _facade(p, rect, y0, storeys, style, colour, level=2, front=None, kind='solid'):
    """Upper storeys as painted walls, one texture repeat per 3 m bay and storey; walls of two bays or more take the
    6 x 6 m picture (two bays by two storeys, no two alike).  Scenery: blocks nothing."""
    x0, z0, x1, z1 = rect
    y1 = y0 + storeys * STOREY
    for side, a, b, at, axis, sign in (('front', x0, x1, z1, 2, 1), ('back', x0, x1, z0, 2, -1),
                                       ('left', z0, z1, x0, 0, -1), ('right', z0, z1, x1, 0, 1)):
        name = front if front and side == 'front' else style
        bays = max(1, round((b - a) / 3.0))
        kept = 'fine_' if WELL_KEPT and name != 'burnt' else ''
        key, per = 'facade_%s%s_%s' % (kept, name, colour), 1.0
        if bays >= 2 and 'facade_%swide_%s_%s' % (kept, name, colour) in urban_textures.NAMES:
            key, per = 'facade_%swide_%s_%s' % (kept, name, colour), 2.0
        q = [(a, y0, at), (b, y0, at), (b, y1, at), (a, y1, at)] if axis == 2 else \
            [(at, y0, a), (at, y0, b), (at, y1, b), (at, y1, a)]
        out = [0, 0, 0]
        out[axis] = sign
        # an onlooker's left is at b on the front and left walls (the game's space is left-handed)
        ua, ub = (bays, 0) if (axis == 2) == (sign > 0) else (0, bays)
        slide = 1.0 if per == 2.0 and side in ('back', 'right') else 0.0        # not the same bay round the corner
        floor = y0 / STOREY
        p.mesh(T(key), level, kind).poly(q, [((ua + slide) / per, -floor / per), ((ub + slide) / per, -floor / per),
                                             ((ub + slide) / per, -(floor + storeys) / per),
                                             ((ua + slide) / per, -(floor + storeys) / per)], out)


def _deck_area(p, x0, z0, x1, z1, y):
    """Walking surface over a flat rectangle: strips along x, overlapping, narrow enough to link."""
    wide = min(2.9, z1 - z0)
    many = 1 if z1 - z0 <= wide else int(math.ceil((z1 - z0 - wide) / (wide - 0.1))) + 1
    for i in range(many):
        z = (z0 + z1) / 2 if many == 1 else z0 + wide / 2 + (z1 - z0 - wide) * i / (many - 1)
        p.decks.append(((x0, y, z), (x1, y, z), wide))


def _flight(p, x, z_foot, rise, width=1.2, outer=1):
    """A concrete outside stair climbing towards -z from the ground.  Returns the z of its top.
    outer: which side (+x or -x) gets the guard wall."""
    steps = max(1, round(rise / 0.2))
    up, half = rise / steps, width / 2
    tex = T('concrete_stained')
    for i in range(steps):
        _trim(p, x - half, z_foot - (i + 1) * 0.3, x + half, z_foot - i * 0.3, i * up, (i + 1) * up, tex,
              bottom=True)
    top = z_foot - steps * 0.3
    for at in ([x + half * outer] if outer else []):
        _quad(p, [(at, 0.05, z_foot), (at, rise + 0.05, top), (at, rise + 0.95, top), (at, 0.95, z_foot)],
              [(0, 1), (2, 0), (2, -0.3), (0, 0.7)], tex)
        p.tube([(at, 1.0, z_foot), (at, rise + 1.0, top)], [0.04, 0.04], T('iron'), sides=5)
    p.decks.append(((x, 0.0, z_foot), (x, rise, top), width))
    # entered like a door: keeps the approach clear of scattered things and, on "sparse" maps, keeps walking
    # points at the foot, without which the whole flight and what it leads to is cut off
    p.doors.append((x, z_foot + 0.9, 0.0, -1.0))
    return top


ACCESS_WIDE = 1.35          # how far a roof stair sticks out from the right-hand wall


def _roof_access(p, rect, high, onward=False):
    """An outside stair up the right-hand (+x) side to a flat roof: flight, landing, roof deck and parapet gap.
    onward: no rail on the far side of the landing, for a plank that goes on from there."""
    x0, z0, x1, z1 = rect
    if z1 - z0 < math.ceil(high / 0.2) * 0.3 + 2.4:
        raise ValueError('a roof stair needs %.1f m of side wall' % (math.ceil(high / 0.2) * 0.3 + 2.4))
    x = x1 + 0.7
    top = _flight(p, x, z0 + 1.6 + round(high / 0.2) * 0.3, high)
    zc = top - 0.7
    _trim(p, x1, top - 1.4, x1 + 1.3, top, high - 0.16, high, T('concrete_stained'), bottom=True)
    _trim(p, x1 + 1.16, top - 1.38, x1 + 1.28, top - 1.26, 0, high - 0.16, T('concrete_plain'), solid=True)
    for q in ([(x1 + 1.28, top - 1.4), (x1 + 1.28, top)], [(x1, top - 1.4), (x1 + 1.28, top - 1.4)])[onward:]:
        (ax, az), (bx, bz) = q
        _quad(p, [(ax, high, az), (bx, high, bz), (bx, high + 0.95, bz), (ax, high + 0.95, az)],
              [(0, 1), (1, 1), (1, 0.7), (0, 0.7)], T('concrete_stained'))
    p.decks.append(((x1 - 0.9, high + 0.01, zc), (x1 + 1.25, high + 0.01, zc), 1.4))
    _deck_area(p, x0 + THICK, z0 + THICK, x1 - THICK, z1 - THICK, high + 0.01)
    return {'right': [(top - 1.4, top)]}


def _counter(p, x0, z0, x1, z1, high=1.1, tex=None):
    _box(p, x0, z0, x1, z1, 0, high, tex or T('wood_dark'), scale=(2.0, 1.2))


def _shelves(p, x0, z0, x1, z1, n, high=2.0):
    """A full-height stock rack against a wall; n: the way its front looks."""
    _box(p, x0, z0, x1, z1, 0, high, T('wood_bare'), scale=(2.0, 1.5))
    x = x1 if n[0] > 0 else x0 if n[0] < 0 else (x0 + x1) / 2
    z = z1 if n[1] > 0 else z0 if n[1] < 0 else (z0 + z1) / 2
    _panel(p, n, x, z, 0.15, high - 0.1, (z1 - z0) if n[0] else (x1 - x0), T('goods'), (0, 0, 1.5, 1))


def _table(p, x, z, high=0.76):
    _trim(p, x - 0.4, z - 0.4, x + 0.4, z + 0.4, high - 0.07, high, T('wood_bare'), bottom=True)
    _trim(p, x - 0.05, z - 0.05, x + 0.05, z + 0.05, 0, high - 0.07, T('iron'))
    for dx, dz in ((-0.62, 0), (0.62, 0)):
        _trim(p, x + dx - 0.18, z + dz - 0.18, x + dx + 0.18, z + dz + 0.18, 0.42, 0.48, T('wood_dark'), bottom=True)
        _trim(p, x + dx - 0.04, z + dz - 0.04, x + dx + 0.04, z + dz + 0.04, 0, 0.42, T('iron'))
    p.block(x - 0.45, z - 0.45, x + 0.45, z + 0.45, 0, high)


def _awning(p, n, x, z, width, tex, y=2.75, out=1.2, drop=0.4):
    nx, nz = n
    rx, rz = -nz, nx
    h = width / 2
    q = [(x - rx * h, y, z - rz * h), (x + rx * h, y, z + rz * h),
         (x + rx * h + nx * out, y - drop, z + rz * h + nz * out),
         (x - rx * h + nx * out, y - drop, z - rz * h + nz * out)]
    _quad(p, q, [(0, 0), (width / 2.0, 0), (width / 2.0, 1), (0, 1)], tex)


def _balcony(p, n, x, z, width, y=STOREY, out=0.8, level=2):
    """A slab and an iron rail hanging on a wall face that looks along n."""
    nx, nz = n
    rx, rz = -nz, nx
    h = width / 2
    xs = [x + rx * h, x - rx * h, x + rx * h + nx * out, x - rx * h + nx * out]
    zs = [z + rz * h, z - rz * h, z + rz * h + nz * out, z - rz * h + nz * out]
    _trim(p, min(xs), min(zs), max(xs), max(zs), y - 0.14, y, T('concrete_plain'), level, bottom=True)
    a, b = (x - rx * h + nx * out, z - rz * h + nz * out), (x + rx * h + nx * out, z + rz * h + nz * out)
    ends = [(a, b), ((x - rx * h, z - rz * h), a), (b, (x + rx * h, z + rz * h))]
    for (ax, az), (bx, bz) in ends:
        p.tube([(ax, y + 0.95, az), (bx, y + 0.95, bz)], [0.03, 0.03], T('iron'), sides=4, level=level, cap=False)
        many = max(1, int(math.dist((ax, az), (bx, bz)) / 0.3))
        for i in range(many + 1):
            px, pz = ax + (bx - ax) * i / many, az + (bz - az) * i / many
            _trim(p, px - 0.015, pz - 0.015, px + 0.015, pz + 0.015, y, y + 0.95, T('iron'), level, lid=False)


def _gable_z(p, x0, z0, x1, z1, eave, rise, tex, end_tex, level=2):
    """A pitched roof with its ridge running front to back."""
    over = 0.35
    mid = (x0 + x1) / 2
    for edge in (x0 - over, x1 + over):
        q = [(edge, eave, z0 - over), (edge, eave, z1 + over), (mid, eave + rise, z1 + over), (mid, eave + rise, z0 - over)]
        uv = [(z0 / 2.5, 1.8), (z1 / 2.5, 1.8), (z1 / 2.5, 0), (z0 / 2.5, 0)]
        _quad(p, q, uv, tex, level, 'solid')
    for z, sign in ((z0 + 0.02, -1), (z1 - 0.02, 1)):
        tri = [(x0, eave, z), (x1, eave, z), (mid, eave + rise - 0.06, z)]
        for way in (sign, -sign):
            p.mesh(end_tex, level).poly(tri, [(0, 0), ((x1 - x0) / 3, 0), ((x1 - x0) / 6, -rise / 3)], (0, 0, way))


def _pick(rng, value, among):
    return value if value is not None else rng.choice(among)


def _skin(colour, wear):
    return T('plaster_%s_%s' % (colour, wear))


def _building(rect):
    p = Piece(building=True)
    p.footprint = rect
    return p


# =============================================================================================== buildings
def shop_house(rng, w=7.0, d=9.0, storeys=2, colour=None, wear=None, sign=None, awning=None, roof='flat',
               access=False, side_windows=False):
    """A shop on the ground floor (front door, display window), a store room with a back door behind it, homes
    painted above.  access=True (storeys=1 only): an outside stair to the flat roof."""
    colour, wear = _pick(rng, colour, COLOURS), _pick(rng, wear, ('clean', 'worn', 'worn'))
    sign = _pick(rng, sign, SIGNS)
    awning = _pick(rng, awning, ('red', 'blue', 'green', 'yellow', 'none'))
    skin = _skin(colour, wear)
    x0, z0, x1, z1 = -w / 2, -d / 2, w / 2, d / 2
    p = _building((x0, z0, x1, z1))
    door = x0 + 1.4
    openings = {'front': [('door', door, DOOR_W), ('window', x1 - 2.0, 2.2, 0.9, 2.4)],
                'back': [('door', x1 - 1.3, DOOR_W)]}
    if side_windows:
        openings['left'] = [('window', z1 - 2.0, 1.1)]
        if not access:
            openings['right'] = [('window', z1 - 2.0, 1.1)]
    _shell(p, (x0, z0, x1, z1), openings, skin, shutter=T('shutter_' + rng.choice(('green', 'blue', 'brown'))))
    split = z0 + 3.2
    _partition(p, 0, split, x0 + THICK, x1 - THICK, [x0 + 1.4], _skin('cream', 'worn'))
    _floor(p, (x0, z0, x1, z1), T('tile_' + rng.choice(('red', 'checker', 'pattern'))))
    _counter(p, x1 - 3.0, split + 1.3, x1 - 0.9, split + 1.9)
    _shelves(p, x1 - THICK - 0.5, split + 2.6, x1 - THICK, split + 4.4, (-1, 0))
    _box(p, x0 + THICK, z0 + THICK, x0 + THICK + 0.9, z0 + THICK + 0.9, 0, 0.9, T('wood_bare'))
    if access:
        if storeys != 1:
            raise ValueError('a roof stair is for one-storey shops (storeys=1)')
        gaps = _roof_access(p, (x0, z0, x1, z1), STOREY)
        _slab(p, (x0, z0, x1, z1), STOREY, T('tar'))
        _parapet(p, (x0, z0, x1, z1), STOREY, skin, gaps=gaps)
    else:
        if storeys > 1:
            _facade(p, (x0, z0, x1, z1), STOREY, storeys - 1, 'windows', colour)
            for k in range(1, storeys):
                if rng.random() < 0.7:
                    _balcony(p, (0, 1), x1 - 2.0, z1, 2.6, y=k * STOREY + 0.1)    # over the window, not the sign
        top = storeys * STOREY
        if roof == 'tile':
            _gable(p, x0, z0, x1, z1, top, 1.4, T('rooftile' if wear in ('clean', 'fine') else 'rooftile_old'), skin)
            if storeys == 1:
                _slab(p, (x0, z0, x1, z1), top, T('concrete_stained'))
        else:
            _slab(p, (x0, z0, x1, z1), top, T('tar'))
            _trim(p, x0, z1 - 0.2, x1, z1, top, top + 0.7, skin, 2, base=top - 3.0)
    _sign(p, (0, 1), door, z1, 2.42, sign, 2.1)                   # over the door, under any balcony
    if awning != 'none':
        _awning(p, (0, 1), x1 - 2.0, z1, 2.4, T('awning_' + awning), y=2.75, out=1.0, drop=0.35)
    return p


def roof_house(rng, w=6.0, d=8.0, colour=None, wear=None):
    """A one-storey house of two rooms with a flat roof reached by an outside stair: a firing position."""
    colour, wear = _pick(rng, colour, COLOURS), _pick(rng, wear, ('clean', 'worn', 'worn'))
    skin = _skin(colour, wear)
    x0, z0, x1, z1 = -w / 2, -d / 2, w / 2, d / 2
    p = _building((x0, z0, x1, z1))
    openings = {'front': [('door', x0 + 1.5, DOOR_W), ('window', x1 - 1.6, 1.2)],
                'back': [('door', x1 - 1.5, DOOR_W)], 'left': [('window', z0 + 1.8, 1.1)]}
    _shell(p, (x0, z0, x1, z1), openings, skin, shutter=T('shutter_' + rng.choice(('green', 'blue', 'brown'))))
    _partition(p, 0, -0.4, x0 + THICK, x1 - THICK, [0.0], _skin('cream', 'worn'))
    _floor(p, (x0, z0, x1, z1), T('tile_red'))
    _table(p, x0 + 1.5, z0 + 1.6)
    gaps = _roof_access(p, (x0, z0, x1, z1), STOREY)
    _slab(p, (x0, z0, x1, z1), STOREY, T('tar'))
    _parapet(p, (x0, z0, x1, z1), STOREY, skin, gaps=gaps)
    return p


def colonial_house(rng, w=15.0, d=14.0, colour=None, wear=None):
    """One storey round an open patio: a passage from the street door, rooms in front, at both sides and across
    the back.  Street door, back door and a side door."""
    colour, wear = _pick(rng, colour, ('white', 'cream', 'ochre', 'rose', 'yellow', 'blue')), \
        _pick(rng, wear, ('clean', 'worn'))
    skin, inside = _skin(colour, wear), _skin('white', 'worn')
    wood = T('shutter_' + rng.choice(('green', 'blue', 'brown', 'red')))
    x0, z0, x1, z1 = -w / 2, -d / 2, w / 2, d / 2
    p = _building((x0, z0, x1, z1))
    px0, px1, pz0, pz1 = x0 + 4.0, x1 - 4.0, z0 + 4.0, z1 - 4.2
    midz = (pz0 + pz1) / 2
    openings = {'front': [('door', 0.0, 1.6, 0, 2.5), ('window', x0 + 2.4, 1.2), ('window', x1 - 2.4, 1.2)],
                'back': [('door', x0 + 2.5, DOOR_W), ('window', 1.0, 1.2)],
                'left': [('door', midz, DOOR_W)],
                'right': [('window', midz, 1.2)]}
    _shell(p, (x0, z0, x1, z1), openings, skin, high=3.4, shutter=wood)
    # the passage from the street door, and the front rooms beside it
    for side, x in ((-1, -1.3), (1, 1.3)):
        _partition(p, 2, x, pz1, z1 - THICK, [(pz1 + z1) / 2], inside, high=2.88)
    # walls on the patio: the front range either side of the passage, the back range, the two wings
    for a, b in ((x0 + THICK, -1.4), (1.4, x1 - THICK)):
        _wall(p, 0, pz1, a, b, [], 2.88, inside)
    _partition(p, 0, pz0, x0 + THICK, x1 - THICK, [0.0], inside, high=2.88, width=1.6)
    for x in (px0, px1):
        _wall(p, 2, x, pz0 + 0.1, pz1 - 0.1, [(midz - 0.65, midz + 0.65, 0, DOOR_H)], 2.88, inside)
        p.doors.append((x, midz, 1, 0))
    _floor(p, (x0, z0, x1, z1), T('tile_pattern'), [(x0 + 0.9, z0 + 0.9, x1 - 0.9, pz0 - 0.5),
                                                    (x0 + 0.9, pz1 + 0.5, x1 - 0.9, z1 - 0.9),
                                                    (x0 + 0.9, pz0, px0 - 0.5, pz1), (px1 + 0.5, pz0, x1 - 0.9, pz1)])
    _flat(p, px0 + 0.1, pz0 + 0.1, px1 - 0.1, pz1 - 0.1, 0.05, T('cobbles'))
    # the tiled roof: a ring falling inwards, mitred at the corners
    over = 0.7
    outer = [(x0 - 0.3, 3.45, z0 - 0.3), (x1 + 0.3, 3.45, z0 - 0.3), (x1 + 0.3, 3.45, z1 + 0.3), (x0 - 0.3, 3.45, z1 + 0.3)]
    inner = [(px0 + over, 2.85, pz0 + over), (px1 - over, 2.85, pz0 + over), (px1 - over, 2.85, pz1 - over),
             (px0 + over, 2.85, pz1 - over)]
    tiles = T('rooftile' if wear in ('clean', 'fine') else 'rooftile_old')
    for i in range(4):
        j = (i + 1) % 4
        q = [outer[i], outer[j], inner[j], inner[i]]
        axis = 0 if i % 2 == 0 else 2
        _quad(p, q, [(v[axis] / 2.5, (0.0 if k < 2 else 2.0)) for k, v in enumerate(q)], tiles, 2, 'solid')
    # the arcade's slender posts and some pots
    for x in (px0 + over, 0.0 - 1.6, 1.6, px1 - over):
        for z in (pz0 + over, pz1 - over):
            if abs(x) > 1.0:
                _trim(p, x - 0.09, z - 0.09, x + 0.09, z + 0.09, 0, 2.86, T('wood_dark'))
    _box(p, -0.6, midz - 0.6, 0.6, midz + 0.6, 0, 0.7, T('kerb'), scale=(1.2, 1.2), top=T('tile_checker'))
    _table(p, x0 + 2.0, z0 + 1.6)
    _shelves(p, x1 - THICK - 0.5, z0 + 0.8, x1 - THICK, z0 + 2.6, (-1, 0))
    _table(p, x1 - 2.6, z1 - 1.6)
    return p


def _hall_block(p, rect, skin, inside, back_rooms, lobby=2.4, hall=2.0, front_window=1.2):
    """A ground floor with a hallway running right across, an exit at each end, and a front entrance lobby."""
    x0, z0, x1, z1 = rect
    w = x1 - x0
    h0, h1 = -hall / 2, hall / 2
    wide = (w - 2 * THICK) / back_rooms
    back = [x0 + THICK + wide * (i + 0.5) for i in range(back_rooms)]
    front = [(x0 + THICK - lobby / 2) / 2, (x1 - THICK + lobby / 2) / 2]
    openings = {'left': [('door', 0.0, 1.5)], 'right': [('door', 0.0, 1.5)],
                'front': [('door', 0.0, 1.6)] + [('window', c, front_window) for c in front],
                'back': [('window', c, front_window) for c in back]}
    _shell(p, rect, openings, skin, shutter=None)
    _partition(p, 0, h0, x0 + THICK, x1 - THICK, back, inside)
    for i in range(1, back_rooms):
        x = x0 + THICK + wide * i
        _wall(p, 2, x, z0 + THICK, h0 - 0.1, [], STOREY, inside)
    for a, b, c in ((x0 + THICK, -lobby / 2, front[0]), (lobby / 2, x1 - THICK, front[1])):
        _partition(p, 0, h1, a, b, [c], inside)
    for x in (-lobby / 2, lobby / 2):
        _wall(p, 2, x, h1 + 0.1, z1 - THICK, [], STOREY, inside)
    return back, front


def apartment(rng, w=14.0, d=11.0, storeys=3, colour=None, wear=None):
    """An apartment house: two flats in front, two behind, a hallway with an exit at each end and a front
    entrance; balconies and painted storeys above."""
    colour, wear = _pick(rng, colour, COLOURS), _pick(rng, wear, ('clean', 'worn', 'worn'))
    skin = _skin(colour, wear)
    rect = (-w / 2, -d / 2, w / 2, d / 2)
    x0, z0, x1, z1 = rect
    p = _building(rect)
    back, front = _hall_block(p, rect, skin, _skin('cream', 'worn'), back_rooms=2)
    _floor(p, rect, T('tile_checker'))
    for c in back:
        _table(p, c - 1.6, z0 + 1.5)
    for c in front:
        _box(p, c - 1.0, z1 - THICK - 0.65, c + 1.0, z1 - THICK - 0.05, 0, 0.55, T('wood_dark'))
    if storeys > 1:
        _facade(p, rect, STOREY, storeys - 1, 'windows', colour, front='balcony')
        for k in range(1, storeys):
            for c in front:
                _balcony(p, (0, 1), c, z1, 3.0, y=k * STOREY + 0.08)
    top = storeys * STOREY
    _slab(p, rect, top, T('tar'))
    _trim(p, x0, z1 - 0.2, x1, z1, top, top + 0.6, skin, 2, base=top - 3.0)
    for k in range(rng.randint(1, 3)):
        x = x0 + 1.5 + k * 3.2
        _trim(p, x, z0 + 1.0, x + 1.2, z0 + 2.2, top, top + 1.1, T('paint_' + rng.choice(('blue', 'white'))), 2)
    return p


def office_block(rng, w=16.0, d=12.0, storeys=3, colour=None, wear=None, sign=None):
    """Offices: three rooms behind a through hallway (an exit at each end), two either side of the entrance."""
    colour, wear = _pick(rng, colour, ('grey', 'white', 'cream')), _pick(rng, wear, ('clean', 'worn'))
    skin = _skin(colour, wear) if rng.random() < 0.6 else T('concrete_panels')
    rect = (-w / 2, -d / 2, w / 2, d / 2)
    x0, z0, x1, z1 = rect
    sign = sign or SIGNS[7]
    p = _building(rect)
    back, front = _hall_block(p, rect, skin, _skin('white', 'worn'), back_rooms=3, front_window=2.0)
    _floor(p, rect, T('tile_pattern' if wear in ('clean', 'fine') else 'tile_checker'))
    for c in back + front:
        z = z0 + 1.5 if c in back else z1 - 1.8
        _box(p, c - 0.8, z - 0.35, c + 0.8, z + 0.35, 0, 0.78, T('wood_dark'), scale=(2, 1.5))
    if storeys > 1:
        _facade(p, rect, STOREY, storeys - 1, 'office', colour)
    top = storeys * STOREY
    _slab(p, rect, top, T('tar'), over=0.15)
    _trim(p, x0, z1 - 0.2, x1, z1, top, top + 0.8, T('concrete_panels'), 2)
    _slab(p, (-1.8, z1, 1.8, z1 + 1.4), 2.85, T('concrete_stained'))
    for x in (-1.65, 1.65):
        _trim(p, x - 0.1, z1 + 1.15, x + 0.1, z1 + 1.35, 0, 2.7, T('concrete_plain'), solid=True)
    if sign:
        _sign(p, (0, 1), 0.0, z1, 3.05, sign, 4.4, level=2)
    return p


def brick_warehouse(rng, w=18.0, d=13.0, high=5.0, brick=None, roof=None, sign=None):
    """A godown of brick under corrugated iron: great doors front and back, a side door, stacks inside."""
    skin = T('brick_' + _pick(rng, brick, ('red', 'brown', 'sooty')))
    roof = T('corrugated_' + _pick(rng, roof, ('galv', 'rust', 'rust', 'red', 'green')))
    rect = (-w / 2, -d / 2, w / 2, d / 2)
    x0, z0, x1, z1 = rect
    p = _building(rect)
    openings = {'front': [('door', -w / 6, 3.2, 0, 3.4)], 'back': [('door', w / 6, 3.2, 0, 3.4)],
                'left': [('door', d / 5, DOOR_W)],
                'right': [('window', -d / 5, 1.6, 2.6, 3.8), ('window', d / 5, 1.6, 2.6, 3.8)]}
    _shell(p, rect, openings, skin, high=high, scale=(2.5, 2.5))
    _floor(p, rect, T('concrete_stained'))
    for n, c in (((0, 1), -w / 6), ((0, -1), w / 6)):
        z = z1 if n[1] > 0 else z0
        for k in (-1, 1):
            _panel(p, n, c + k * 2.45, z, 0.0, 3.4, 1.6, T('roller'), off=0.05)
    for x, z in ((x0 + 3.0, z0 + 2.2), (x0 + 3.0, 0.6), (x1 - 3.4, z1 - 3.4), (x1 - 3.4, -0.8)):
        tall = rng.choice((1.1, 2.2, 2.2))
        _box(p, x - 1.3, z - 0.55, x + 1.3, z + 0.55, 0, tall, T('wood_bare'), scale=(1.3, 1.1))
    _gable_z(p, x0, z0, x1, z1, high, 2.0, roof, skin)
    for k in range(1, int(d // 4)):
        z = z0 + k * d / int(d // 4)
        _trim(p, x0 + THICK, z - 0.08, x1 - THICK, z + 0.08, high - 0.2, high - 0.02, T('iron'), 2, bottom=True)
    if sign:
        _sign(p, (0, 1), w / 6, z1, 3.6, sign, 4.0)
    return p


def church(rng, w=10.0, d=18.0, high=6.0, colour=None, wear=None, tower=True):
    """A parish church: great door in front, a door in each side, pews, and a bell tower beside the front."""
    colour, wear = _pick(rng, colour, ('white', 'cream', 'ochre', 'yellow')), _pick(rng, wear, ('clean', 'worn'))
    skin = _skin(colour, wear)
    rect = (-w / 2, -d / 2, w / 2, d / 2)
    x0, z0, x1, z1 = rect
    p = _building(rect)
    high_window = lambda z: ('window', z, 0.9, 2.8, 4.6)
    openings = {'front': [('door', 0.0, 2.4, 0, 3.4)],
                'left': [('door', 1.0, DOOR_W), high_window(-5.0), high_window(-2.0), high_window(4.5)],
                'right': [('door', 1.0, DOOR_W), high_window(-5.0), high_window(-2.0), high_window(4.5)]}
    _shell(p, rect, openings, skin, high=high, scale=(3.0, 3.0))
    _floor(p, rect, T('tile_checker'))
    z = -3.6
    while z < z1 - 3.5:
        if abs(z - 1.0) > 1.3:
            for a, b in ((x0 + 1.4, -1.1), (1.1, x1 - 1.4)):
                _box(p, a, z - 0.2, b, z + 0.2, 0, 0.72, T('wood_dark'), scale=(2, 1))
        z += 1.5
    _box(p, -1.5, z0 + 1.4, 1.5, z0 + 2.2, 0, 1.15, _skin('white', 'clean'))
    _trim(p, -0.08, z0 + THICK, 0.08, z0 + THICK + 0.1, 1.8, 3.8, T('wood_dark'))
    _trim(p, -0.6, z0 + THICK, 0.6, z0 + THICK + 0.1, 3.0, 3.16, T('wood_dark'))
    _gable_z(p, x0, z0, x1, z1, high, 2.4, T('rooftile_old'), skin)
    # the front gable stands above the roof line, with a cross
    _trim(p, x0, z1 - 0.2, x1, z1, high, high + 1.1, skin, 2, base=high - 3.0)
    _trim(p, -w / 4, z1 - 0.2, w / 4, z1, high + 1.1, high + 2.5, skin, 2, base=high - 3.0)
    _trim(p, -0.09, z1 - 0.14, 0.09, z1 - 0.04, high + 2.5, high + 3.9, T('iron'), 2)
    _trim(p, -0.45, z1 - 0.14, 0.45, z1 - 0.04, high + 3.25, high + 3.42, T('iron'), 2)
    for x in (-2.0, 2.0):
        _trim(p, x - 0.2, z1, x + 0.2, z1 + 0.16, 0, high, T('concrete_plain'))
    _panel(p, (0, 1), 0.0, z1, 3.5, 4.6, 2.6, T('shutter_brown'))
    if tower:
        tx0, tx1, tz0, tz1 = x1, x1 + 3.2, z1 - 3.2, z1
        _box(p, tx0, tz0, tx1, tz1, 0, high, skin)
        _box(p, tx0, tz0, tx1, tz1, high, high + 2.2, skin, level=2, solid=False, base=high)
        for a in (tx0, tx1 - 0.5):
            for b in (tz0, tz1 - 0.5):
                _trim(p, a, b, a + 0.5, b + 0.5, high + 2.2, high + 4.4, skin, 2)
        _slab(p, (tx0, tz0, tx1, tz1), high + 4.4, T('concrete_stained'), over=0.2)
        _trim(p, tx0 + 1.2, tz0 + 1.2, tx1 - 1.2, tz1 - 1.2, high + 2.9, high + 3.9, T('iron'), 2)
        _gable(p, tx0, tz0, tx1, tz1, high + 4.4, 1.4, T('rooftile_old'), skin)
    return p


def corner_bar(rng, w=8.0, d=7.5, storeys=2, colour=None, wear=None, sign=None):
    """A bar on a street corner: doors to both streets (front and right) and one to the yard behind."""
    colour, wear = _pick(rng, colour, ('turquoise', 'terracotta', 'yellow', 'blue', 'rose', 'green')), \
        _pick(rng, wear, ('worn', 'worn', 'clean'))
    skin = _skin(colour, wear)
    rect = (-w / 2, -d / 2, w / 2, d / 2)
    x0, z0, x1, z1 = rect
    sign = sign or SIGNS[2]
    p = _building(rect)
    openings = {'front': [('door', x1 - 1.6, DOOR_W), ('window', x0 + 2.4, 1.8, 1.0, 2.3)],
                'right': [('door', z1 - 2.6, DOOR_W), ('window', z0 + 2.0, 1.4)],
                'back': [('door', x0 + 1.4, DOOR_W)]}
    _shell(p, rect, openings, skin, shutter=T('shutter_red' if colour != 'terracotta' else 'shutter_green'))
    _floor(p, rect, T('tile_checker'))
    _counter(p, x0 + 1.9, z0 + 1.5, x0 + 5.2, z0 + 2.1)
    _shelves(p, x0 + 2.6, z0 + THICK, x0 + 5.2, z0 + THICK + 0.4, (0, 1))
    _table(p, x0 + 1.6, 0.9)
    _table(p, 0.9, 1.6)
    if storeys > 1:
        _facade(p, rect, STOREY, storeys - 1, 'balcony', colour)
        _balcony(p, (0, 1), x0 + 2.4, z1, 3.2, y=STOREY + 0.08)
        _slab(p, rect, storeys * STOREY, T('tar'))
    else:
        _gable(p, x0, z0, x1, z1, STOREY, 1.3, T('rooftile_old'), skin)
        _slab(p, rect, STOREY, T('concrete_stained'))
    _sign(p, (0, 1), x1 - 1.6, z1, 2.42, sign, 2.1)
    _sign(p, (1, 0), x1, 0.4, 2.42, SIGNS[13], 2.1)
    _awning(p, (0, 1), x0 + 2.4, z1, 2.6, T('awning_red'), y=2.52, out=0.8, drop=0.22)
    return p


def gas_station(rng, w=8.0, d=5.5, colour='white', wear=None, sign=None):
    """A filling station: a small shop (doors front and left) with a canopy and two pumps on the forecourt in
    front of it (+z).  Only the shop counts as the building."""
    sign = sign or SIGNS[6]
    wear = _pick(rng, wear, ('clean', 'worn'))
    skin = _skin(colour, wear)
    rect = (-w / 2, -d / 2, w / 2, d / 2)
    x0, z0, x1, z1 = rect
    p = _building(rect)
    openings = {'front': [('door', x0 + 1.5, DOOR_W), ('window', x1 - 2.6, 3.2, 0.9, 2.4)],
                'left': [('door', -0.6, DOOR_W)], 'right': [('window', 0.0, 1.4)]}
    _shell(p, rect, openings, skin)
    _floor(p, rect, T('tile_checker'))
    _counter(p, x1 - 2.6, z0 + 1.4, x1 - 0.9, z0 + 2.0)
    _shelves(p, x0 + 2.4, z0 + THICK, x0 + 4.6, z0 + THICK + 0.45, (0, 1))
    _slab(p, rect, STOREY, T('tar'), over=0.2)
    _trim(p, x0, z1 - 0.15, x1, z1, STOREY, STOREY + 0.5, T('paint_red'), 2)
    # forecourt
    cz0, cz1 = z1 + 2.6, z1 + 9.6
    _flat(p, x0 - 2.0, z1, x1 + 2.0, cz1 + 1.5, 0.025, T('concrete_stained'), kind='road')
    for x in (-3.2, 3.2):
        for z in (cz0 + 0.5, cz1 - 0.5):
            _box(p, x - 0.25, z - 0.25, x + 0.25, z + 0.25, 0, 4.2, T('paint_white'))
    _slab(p, (-4.2, cz0 - 0.3, 4.2, cz1 + 0.3), 4.6, T('corrugated_galv'), T('paint_white'))
    for r in ((-4.2, cz1 + 0.2, 4.2, cz1 + 0.34), (-4.2, cz0 - 0.34, 4.2, cz0 - 0.2),
              (-4.34, cz0 - 0.3, -4.2, cz1 + 0.3), (4.2, cz0 - 0.3, 4.34, cz1 + 0.3)):
        _trim(p, *r, 4.2, 4.85, T('paint_red'), 2, bottom=True)
    _sign(p, (0, 1), 0.0, cz1 + 0.34, 4.2, sign, 2.6, level=2)
    mid = (cz0 + cz1) / 2
    for x in (-1.6, 1.6):
        _box(p, x - 0.45, mid - 1.4, x + 0.45, mid + 1.4, 0, 0.18, T('kerb'), kind='trim')
        _box(p, x - 0.3, mid - 0.4, x + 0.3, mid + 0.4, 0, 1.55, T('paint_red'), scale=(1, 1.6))
        for s in (-1, 1):
            _panel(p, (s, 0), x + s * 0.3, mid, 0.95, 1.4, 0.5, T('paint_white'))
    _trim(p, x1 + 2.0, cz1 + 0.6, x1 + 2.3, cz1 + 0.9, 0, 5.0, T('iron'), solid=True)
    for s in (-1, 1):
        _panel(p, (0, s), x1 + 2.15, cz1 + 0.75, 4.2, 5.0, 3.0, T('signs'), sign_uv(map_sign(p, sign)), 1, off=0.17 * 1.0)
    return p


def city_block(rng, w=9.0, d=10.0, storeys=3, colour=None, ground='shopfront', upper=None, roof='flat', signs=1):
    """A building nobody enters, to wall in a street: one solid mass, painted on all sides.  ground:
    'shopfront', 'windows' or 'boarded'; upper: 'windows', 'balcony', 'office' or 'boarded'."""
    colour = _pick(rng, colour, COLOURS)
    upper = _pick(rng, upper, ('windows', 'balcony', 'windows'))
    rect = (-w / 2, -d / 2, w / 2, d / 2)
    x0, z0, x1, z1 = rect
    p = Piece()
    _facade(p, rect, 0.0, 1, ground, colour, level=1)
    if storeys > 1:
        _facade(p, rect, STOREY, storeys - 1, upper, colour, level=1)
    p.block(x0, z0, x1, z1, 0.0, storeys * STOREY)
    _box(p, x0, z0, x1, z1, -1.2, 0.0, T('concrete_stained'), kind='trim', lid=False)
    top = storeys * STOREY
    if roof == 'tile':
        _flat(p, x0, z0, x1, z1, top, T('concrete_stained'), 2)
        _gable(p, x0, z0, x1, z1, top, 1.5, T('rooftile_old' if rng.random() < 0.5 else 'rooftile'), _skin(colour, 'fine' if WELL_KEPT else 'worn'))
    else:
        _slab(p, rect, top, T('tar'), over=0.12)
        for r in ((x0, z0, x1, z0 + 0.2), (x0, z1 - 0.2, x1, z1), (x0, z0 + 0.2, x0 + 0.2, z1 - 0.2),
                  (x1 - 0.2, z0 + 0.2, x1, z1 - 0.2)):
            _trim(p, *r, top, top + 0.6, _skin(colour, 'fine' if WELL_KEPT else 'worn'), 2)
    for k in range(signs):
        x = x0 + (k + 0.5) * w / max(signs, 1)
        _sign(p, (0, 1), x, z1, 2.55, rng.choice(SIGNS), min(3.2, w / max(signs, 1) - 0.4))
    return p


# =============================================================================================== ruins
def _heap(p, rng, x, z, rx, rz, high, tex=None):
    """A mound of rubble: sloped faces only (so no turn points), and a low solid core."""
    tex = tex or T('rubble')
    n = 9
    low, mid = [], []
    for i in range(n):
        a = math.tau * i / n
        k, j = rng.uniform(0.85, 1.15), rng.uniform(0.45, 0.65)
        low.append((x + rx * k * math.cos(a), 0.0, z + rz * k * math.sin(a)))
        mid.append((x + rx * j * math.cos(a), high * rng.uniform(0.6, 0.85), z + rz * j * math.sin(a)))
    peak = (x + rng.uniform(-0.2, 0.2) * rx, high, z + rng.uniform(-0.2, 0.2) * rz)
    m = p.mesh(tex, 1, 'trim')
    for i in range(n):
        j = (i + 1) % n
        for tri in ((low[i], low[j], mid[j]), (low[i], mid[j], mid[i]), (mid[i], mid[j], peak)):
            m.poly(list(tri), [(v[0] / 2.0, v[2] / 2.0 + v[1] / 2.0) for v in tri], (0, 1, 0))
    p.block(x - rx * 0.62, z - rz * 0.62, x + rx * 0.62, z + rz * 0.62, 0, high * 0.85)


def rubble_pile(rng, radius=1.6, high=1.0, burnt=False):
    p = Piece()
    _heap(p, rng, 0.0, 0.0, radius, radius * rng.uniform(0.6, 0.9), high, T('rubble_burnt' if burnt else 'rubble'))
    for _ in range(rng.randint(2, 5)):
        x, z = rng.uniform(-radius, radius), rng.uniform(-radius, radius) * 0.6
        a = rng.uniform(0, math.tau)
        p.tube([(x, 0.05, z), (x + math.cos(a) * 1.3, rng.uniform(0.2, high + 0.4), z + math.sin(a) * 1.3)],
               [0.05, 0.05], T('wood_dark'), sides=4)
    return p


def _broken_wall(p, rng, axis, at, a, b, gaps, full, skin, low=1.7):
    """Stretches of different height with the given gaps (from, to) left open."""
    x = a
    stops = sorted(gaps) + [(b, b)]
    for g0, g1 in stops:
        while g0 - x > 0.05:
            wide = min(rng.uniform(1.8, 3.2), g0 - x)
            if g0 - x - wide < 0.6:
                wide = g0 - x
            tall = rng.uniform(low, full)
            r = (x, at - 0.1, x + wide, at + 0.1) if axis == 0 else (at - 0.1, x, at + 0.1, x + wide)
            _box(p, *r, 0, tall, skin, top=T('brick_red'))
            x += wide
        x = max(x, g1)


def ruined_house(rng, w=8.0, d=9.0, colour=None, high=3.4, corner=6.0):
    """A bombed-out house: broken walls with two doorways and a breach, one corner still standing high,
    rubble.  Open to the sky, so not a building to the game."""
    colour = _pick(rng, colour, COLOURS)
    skin = _skin(colour, 'wrecked')
    x0, z0, x1, z1 = -w / 2, -d / 2, w / 2, d / 2
    p = Piece()
    bx = rng.uniform(x0 + 1.5, x1 - 3.0)
    _broken_wall(p, rng, 0, z1 - 0.1, x0, x1, [(-1.8, -0.4)], high, skin)
    _broken_wall(p, rng, 0, z0 + 0.1, x0, x1, [(bx, bx + 1.5)], high, skin)
    _broken_wall(p, rng, 2, x0 + 0.1, z0 + 0.2, z1 - 0.2, [(-0.8, 1.0)], high, skin)
    _broken_wall(p, rng, 2, x1 - 0.1, z0 + 0.2, z1 - 0.2, [], high, skin)
    if corner:
        _facade(p, (x0, z0, x0 + 3.0, z0 + 0.2), 3.4, 1, 'burnt', colour, level=2)
        _trim(p, x0, z0, x0 + 0.2, z0 + 3.0, 3.4, corner, _skin(colour, 'wrecked'), 2)
        _quad(p, [(x0 + 0.2, 3.4, z0 + 0.2), (x0 + 3.0, 3.4, z0 + 0.2), (x0 + 2.2, 2.6, z0 + 2.4),
                  (x0 + 0.2, 3.0, z0 + 2.8)], [(0, 0), (1.4, 0), (1.1, 1.1), (0, 1.3)], T('concrete_stained'), 2)
    _flat(p, x0, z0, x1, z1, 0.03, T('rubble_burnt'), kind='road')
    _heap(p, rng, x1 - 2.3, z0 + 2.2, 1.2, 1.0, 1.1)              # clear of the corners, so they can be used
    _heap(p, rng, x0 + 2.2, z1 - 2.6, 1.0, 0.9, 0.7)
    for _ in range(4):
        x, z = rng.uniform(x0 + 1, x1 - 1), rng.uniform(z0 + 1, z1 - 1)
        p.tube([(x, 0.1, z), (x + rng.uniform(-2, 2), rng.uniform(0.1, 1.6), z + rng.uniform(-2, 2))], [0.07, 0.06],
               T('wood_dark'), sides=4)
    return p


def ruined_block(rng, w=12.0, d=10.0, colour=None, storeys=3):
    """A gutted apartment house: the ground floor shell with ways in, and a burnt face still standing above."""
    colour = _pick(rng, colour, COLOURS)
    x0, z0, x1, z1 = -w / 2, -d / 2, w / 2, d / 2
    p = ruined_house(rng, w, d, colour, high=3.0, corner=0)
    _facade(p, (x0, z0, x1 - w * 0.4, z0 + 0.2), 3.0, storeys - 1, 'burnt', colour, level=2)
    _facade(p, (x0, z0, x0 + 0.2, z1 - d * 0.5), 3.0, storeys - 1, 'burnt', colour, level=2)
    for k in range(1, storeys):
        _quad(p, [(x0 + 0.2, k * 3.0, z0 + 0.2), (x1 - w * 0.45, k * 3.0, z0 + 0.2),
                  (x1 - w * 0.6, k * 3.0 - 0.5, z0 + 2.0), (x0 + 0.2, k * 3.0, z0 + 1.6)],
              [(0, 0), (3, 0), (2.4, 0.9), (0, 0.7)], T('concrete_stained'), 2)
    return p


def ruined_church(rng, w=10.0, d=16.0, colour='cream'):
    """A shelled church: walls of uneven height, the front still up, the tower a stump."""
    skin = _skin(colour, 'wrecked')
    x0, z0, x1, z1 = -w / 2, -d / 2, w / 2, d / 2
    p = Piece()
    _wall(p, 0, z1 - 0.1, x0, x1, [(-1.2, 1.2, 0, 3.4)], 5.4, skin)
    _trim(p, -w / 4, z1 - 0.2, w / 4, z1, 5.4, 6.8, skin, 2)
    _broken_wall(p, rng, 0, z0 + 0.1, x0, x1, [(-0.9, 0.9)], 4.2, skin, low=2.0)
    for x in (x0 + 0.1, x1 - 0.1):
        _broken_wall(p, rng, 2, x, z0 + 0.2, z1 - 0.2, [(0.3, 1.9), (-5.0, -3.6)], 4.6, skin, low=1.8)
    _box(p, x1, z1 - 3.2, x1 + 3.2, z1, 0, 4.0, skin, top=T('rubble'))
    _flat(p, x0, z0, x1, z1, 0.03, T('rubble'), kind='road')
    _heap(p, rng, -2.2, -1.5, 1.8, 1.5, 1.2)
    _heap(p, rng, 2.4, 3.0, 1.4, 1.2, 0.9)
    _box(p, -1.5, z0 + 1.4, 1.5, z0 + 2.2, 0, 1.15, _skin('white', 'worn'))
    return p


# =============================================================================================== market
def market_stall(rng, cloth=None, wide=2.4):
    """A trader's table under a canvas roof on four poles."""
    p = Piece()
    cloth = T('awning_' + _pick(rng, cloth, ('red', 'blue', 'green', 'yellow')))
    h = wide / 2
    for x in (-h, h):
        for z, top in ((-0.8, 2.15), (0.8, 2.45)):
            _trim(p, x - 0.04, z - 0.04, x + 0.04, z + 0.04, 0, top, T('wood_bare'))
    _quad(p, [(-h - 0.2, 2.5, 1.05), (h + 0.2, 2.5, 1.05), (h + 0.2, 2.1, -1.0), (-h - 0.2, 2.1, -1.0)],
          [(0, 1), (1.3, 1), (1.3, 0), (0, 0)], cloth)
    _box(p, -h + 0.1, 0.0, h - 0.1, 0.7, 0, 0.76, T('wood_bare'), scale=(1.5, 1.0))
    # the canvas hangs in points along the front, on rails; baskets, pots and boxes of the game's make the wares
    n = max(4, int(wide / 0.4))
    for i in range(n):
        a, b = -h - 0.2 + (wide + 0.4) * i / n, -h - 0.2 + (wide + 0.4) * (i + 1) / n
        _quad(p, [(a, 2.5, 1.05), (b, 2.5, 1.05), ((a + b) / 2, 2.26, 1.07)],
              [(1.3 * i / n, 0.4), (1.3 * (i + 1) / n, 0.4), (1.3 * (i + 0.5) / n, 0.7)], cloth)
    for z, y in ((0.8, 2.36), (-0.8, 2.08)):
        _trim(p, -h, z - 0.03, h, z + 0.03, y, y + 0.06, T('wood_bare'))
    for x in (-h, h):
        p.tube([(x, 1.7, 0.8), (x, 2.3, 0.3)], [0.025, 0.025], T('wood_bare'), sides=4)
    x = -h + 0.35
    while x < h - 0.25:
        name = rng.choice(('game_basket', 'game_pot', 'game_box_small', 'game_crate_open'))
        scale = {'game_basket': 0.7, 'game_pot': 0.5, 'game_box_small': 0.6, 'game_crate_open': 0.75}[name]
        assets._stamp(p, name, x, 0.76, 0.36 + rng.uniform(-0.1, 0.1), rng.uniform(-0.4, 0.4), (scale,) * 3)
        x += 0.5
    assets._stamp(p, 'game_crate_open', -h + 0.3, 0.0, 0.95, rng.uniform(-0.3, 0.3))
    assets._stamp(p, 'game_basket', h - 0.3, 0.0, 0.95, rng.uniform(0, 3), (0.8,) * 3)
    _quad(p, [(-h + 0.15, 0.78, 0.02), (h - 0.15, 0.78, 0.02), (h - 0.15, 1.12, -0.04), (-h + 0.15, 1.12, -0.04)],
          [(0, 0.5), (1, 0.5), (1, 0.25), (0, 0.25)], T('goods'))
    return p


def _join(p, other):
    """Add another (already placed) piece into p."""
    for key, mesh in other.meshes.items():
        m = p.mesh(*key)
        base = len(m.verts)
        m.verts += mesh.verts
        m.uvs += mesh.uvs
        m.faces += [tuple(i + base for i in f) for f in mesh.faces]
    p.solids += other.solids
    p.decks += other.decks
    p.doors += other.doors
    p.leaves += other.leaves
    p.panes += other.panes


def market_stalls(rng, count=4, rows=2, spacing=3.4, aisle=3.0):
    """Rows of stalls along x, facing each other across an aisle."""
    p = Piece()
    for row in range(rows):
        z = (row - (rows - 1) / 2) * (aisle + 1.8)
        for i in range(count):
            x = (i - (count - 1) / 2) * spacing
            _join(p, market_stall(rng).place(x, 0.0, z, 0.0 if row % 2 == 0 else math.pi))
    return p


# =============================================================================================== walls and gates
def compound_wall(rng, length=8.0, high=2.4, colour=None, wear=None, top='glass'):
    """A plastered yard wall along x.  top: 'glass' (broken bottles), 'rail' (iron spikes), 'tile', 'coping' (a
    dressed stone course) or 'none'."""
    wear = _pick(rng, wear, ('clean', 'worn', 'worn'))
    skin = _skin(_pick(rng, colour, COLOURS), wear)
    p = Piece()
    h = length / 2
    _box(p, -h, -0.14, h, 0.14, 0, high, skin)
    if top == 'tile':
        for s in (-1, 1):
            _quad(p, [(-h, high + 0.22, 0), (h, high + 0.22, 0), (h, high - 0.02, s * 0.3), (-h, high - 0.02, s * 0.3)],
                  [(-h / 2.5, 0), (h / 2.5, 0), (h / 2.5, 0.25), (-h / 2.5, 0.25)],
                  T('rooftile' if wear in ('clean', 'fine') else 'rooftile_old'))
    elif top == 'coping':
        _trim(p, -h, -0.19, h, 0.19, high, high + 0.1, clutter_models.STONE)
    elif top in ('glass', 'rail'):
        x = -h + 0.12
        while x < h - 0.05:
            tall = rng.uniform(0.08, 0.18) if top == 'glass' else 0.35
            _trim(p, x, -0.02, x + 0.03, 0.02, high, high + tall, T('iron'), lid=False)
            x += rng.uniform(0.1, 0.22) if top == 'glass' else 0.22
    return p


def _bars(p, x0, x1, z, y0, y1, step=0.2):
    n = max(1, int((x1 - x0) / step))
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        _trim(p, x - 0.015, z - 0.015, x + 0.015, z + 0.015, y0, y1, T('iron'), lid=False)
    for y in (y0 + 0.15, y1 - 0.2):
        _trim(p, x0, z - 0.025, x1, z + 0.025, y, y + 0.05, T('iron'), bottom=True)


def gate(rng, width=3.2, open=True, colour=None, high=2.8, wear='worn'):
    """Two gate posts and iron leaves.  open: swung back (towards -z) and walk through; closed: shut."""
    skin = _skin(_pick(rng, colour, COLOURS), wear)
    p = Piece()
    h = width / 2
    for x in (-h - 0.55, h):
        _box(p, x, -0.28, x + 0.55, 0.28, 0, high, skin)
        _trim(p, x - 0.06, -0.34, x + 0.61, 0.34, high, high + 0.14, T('concrete_plain'))
    if open:
        for s in (-1, 1):
            leaf = Piece()
            _bars(leaf, 0.0, h - 0.05, 0.0, 0.08, 2.2)
            _join(p, leaf.place(s * (h - 0.05), 0.0, -0.3, math.pi / 2))
    else:
        _bars(p, -h, h, 0.0, 0.05, 2.3)
        p.block(-h, -0.08, h, 0.08, 0, 2.3)
    return p


def low_wall(rng, length=4.0, high=1.1, colour=None, wear='worn'):
    """Waist high: crouch behind it, fire over it."""
    p = Piece()
    h = length / 2
    skin = _skin(_pick(rng, colour, COLOURS), wear)
    _box(p, -h, -0.15, h, 0.15, 0, high, skin)
    _trim(p, -h, -0.19, h, 0.19, high, high + 0.07, T('concrete_plain'))
    return p


def railing(rng, length=4.0, colour=None, wear='worn'):
    """A knee wall with iron bars: stops walking, not sight."""
    p = Piece()
    h = length / 2
    _box(p, -h, -0.12, h, 0.12, 0, 0.6, _skin(_pick(rng, colour, COLOURS), wear), solid=False, kind='trim')
    _bars(p, -h, h, 0.0, 0.6, 1.8)
    p.block(-h, -0.12, h, 0.12, 0, 1.8)
    return p


# =============================================================================================== stairs, balconies
def balcony(rng, width=3.0, height=3.0):
    """A balcony to hang on a wall: its back is at z = 0, it sticks out towards +z."""
    p = Piece()
    _balcony(p, (0, 1), 0.0, 0.0, width, y=height, level=1)
    return p


def outside_stair(rng, rise=3.0, width=1.2):
    """A concrete flight climbing towards -z from the ground at z = 0, and a landing whose deck reaches 0.9 m
    to -x, to meet a roof or a walkway at the same height."""
    p = Piece()
    top = _flight(p, 0.0, 0.0, rise, width, outer=1)
    h = width / 2
    _trim(p, -h - 0.1, top - 1.4, h, top, rise - 0.16, rise, T('concrete_stained'), bottom=True)
    _trim(p, h - 0.14, top - 1.38, h - 0.02, top - 1.26, 0, rise - 0.16, T('concrete_plain'), solid=True)
    _quad(p, [(h, rise, top - 1.4), (h, rise, top), (h, rise + 0.95, top), (h, rise + 0.95, top - 1.4)],
          [(0, 1), (1, 1), (1, 0.7), (0, 0.7)], T('concrete_stained'))
    p.decks.append(((-h - 0.9, rise + 0.01, top - 0.7), (h - 0.05, rise + 0.01, top - 0.7), 1.4))
    return p


def gallery(rng, length=10.0, width=1.8, height=3.0):
    """A walkway on posts along x with an iron rail on its front (+z) side and a stair down from its right end."""
    p = Piece()
    h, half = length / 2, width / 2
    _trim(p, -h, -half, h, half, height - 0.14, height, T('concrete_stained'), bottom=True)
    for i in range(max(2, round(length / 3.0)) + 1):
        x = -h + 0.1 + (length - 0.2) * i / max(2, round(length / 3.0))
        _trim(p, x - 0.08, half - 0.18, x + 0.08, half - 0.02, 0, height - 0.14, T('wood_dark'), solid=True)
    rail = Piece()
    _bars(rail, -h, h - 1.5, 0.0, height, height + 1.0, step=0.3)
    _join(p, rail.place(0.0, 0.0, half - 0.03, 0.0))
    run = round(height / 0.2) * 0.3
    top = _flight(p, h - 0.7, half + run, height, 1.2, outer=1)          # its top is at z = half
    p.decks.append(((-h, height + 0.01, 0.0), (h, height + 0.01, 0.0), width))
    p.decks.append(((h - 0.7, height + 0.01, top), (h - 0.7, height + 0.01, -0.2), 1.2))
    return p


# =============================================================================================== streets
def mitre(items):
    """Make paving pieces that follow a bend meet flush.  A curve is laid as straight pieces, whose square ends
    stick out as teeth (or, on the pavements beside it, overlap and gap): each such end is moved to where the
    two centre lines cross and cut along the angle's bisector.  Changes the items' 'at' and options."""
    strips = []
    for it in items:
        o = it.get('options', {})
        if it.get('asset') != 'paving' or not it.get('at'):
            continue
        yaw = math.radians(it.get('yaw', 0.0))
        u = (math.sin(yaw), math.cos(yaw))
        half, (x, z) = o.get('d', 8.0) / 2, it['at']
        strips.append((it, o, u, [(x - u[0] * half, z - u[1] * half), (x + u[0] * half, z + u[1] * half)]))
    cuts = {}                                           # (strip, end): (new end point, skew)
    for k, (it, o, u, pts) in enumerate(strips):
        n = (u[1], -u[0])                               # the piece's own +x
        for end in (0, 1):
            near = []
            for j, (_, p, v, q) in enumerate(strips):
                if j == k or (p.get('w'), p.get('surface'), p.get('lift')) != \
                        (o.get('w'), o.get('surface'), o.get('lift')):
                    continue
                for e in (0, 1):
                    way = (-v[0], -v[1]) if e == end else v        # the neighbour, drawn the same way round
                    a, b = (way, u) if end == 0 else (u, way)      # the way into and out of the joint
                    cross = a[0] * b[1] - a[1] * b[0]
                    if abs(cross) < 0.01 or a[0] * b[0] + a[1] * b[1] < 0.6:
                        continue
                    dx, dz = q[e][0] - pts[end][0], q[e][1] - pts[end][1]
                    t = (dx * v[1] - dz * v[0]) / (u[0] * v[1] - u[1] * v[0])      # along u to the crossing
                    joint = (pts[end][0] + u[0] * t, pts[end][1] + u[1] * t)
                    far = max(math.dist(joint, pts[end]), math.dist(joint, q[e]))
                    if far < 1.6 and math.dist(pts[end], q[e]) < 2.5:
                        near.append((far, joint, a, b))
            if not near:
                continue
            _, joint, a, b = min(near)
            side = b[0] * n[0] + b[1] * n[1] if end else -(a[0] * n[0] + a[1] * n[1])
            cuts[k, end] = joint, math.tan(math.atan2(side, a[0] * b[0] + a[1] * b[1]) / 2)
    for k, (it, o, u, pts) in enumerate(strips):
        if (k, 0) not in cuts and (k, 1) not in cuts:
            continue
        ends = [cuts.get((k, e), (pts[e], 0.0)) for e in (0, 1)]
        (p0, s0), (p1, s1) = ends
        it['at'] = [round((p0[0] + p1[0]) / 2, 3), round((p0[1] + p1[1]) / 2, 3)]
        it.setdefault('options', {}).update(d=round(math.dist(p0, p1), 3), skew0=round(s0, 4), skew1=round(s1, 4))


def paving(rng, w=8.0, d=8.0, surface='sidewalk', lift=0.04, skew0=0.0, skew1=0.0):
    """Flat paving for a yard or square (flat ground only).  surface: a ground texture key such as 'sidewalk',
    'pavers', 'cobbles', 'asphalt_plain', 'asphalt_zebra', or 'tile_red'."""
    p = Piece()
    for i in range(max(1, math.ceil(w / 8.0))):
        for j in range(max(1, math.ceil(d / 8.0))):
            a0, a1 = -w / 2 + i * w / math.ceil(w / 8.0), -w / 2 + (i + 1) * w / math.ceil(w / 8.0)
            b0, b1 = -d / 2 + j * d / math.ceil(d / 8.0), -d / 2 + (j + 1) * d / math.ceil(d / 8.0)
            tex = surface if surface.startswith('ground_') else T(surface)      # or one of the game's grounds
            scale = 4.0 if surface.startswith('asphalt') else 2.0
            # skew0, skew1 cut the two ends at an angle, so that the pieces of a bend meet flush (see mitre)
            q = [(x, lift, z + x * (skew0 * (0.5 - z / d) - skew1 * (0.5 + z / d)))
                 for x, z in ((a0, b0), (a1, b0), (a1, b1), (a0, b1))]
            p.mesh(tex, 1, 'road').poly(q, [(v[0] / scale, v[2] / scale) for v in q], (0, 1, 0))
    return p


def street(rng, length=24.0, width=7.0, surface='asphalt_line', walk=2.0, walk_surface='sidewalk', sides='both'):
    """A street along x on flat ground: roadway, kerbs and pavements.  'asphalt_line' puts a dashed centre line
    down the middle (keep width under 8).  sides: 'both', 'front' (+z), 'back' or 'none'."""
    p = Piece()
    half = width / 2
    many = max(1, math.ceil(length / 8.0))
    wanted = {'both': (1, -1), 'front': (1,), 'back': (-1,), 'none': ()}[sides]
    for i in range(many):
        a, b = -length / 2 + length * i / many, -length / 2 + length * (i + 1) / many
        q = [(a, 0.025, -half), (b, 0.025, -half), (b, 0.025, half), (a, 0.025, half)]
        p.mesh(T(surface), 1, 'road').poly(q, [(v[2] / 4.0, v[0] / 4.0) for v in q], (0, 1, 0))
        for s in wanted:
            lo, hi = sorted((s * (half + 0.15), s * (half + 0.15 + walk)))
            _flat(p, a, lo, b, hi, 0.07, T(walk_surface), kind='road')
            lo, hi = sorted((s * half, s * (half + 0.15)))
            _trim(p, a, lo, b, hi, 0.0, 0.09, T('kerb'), scale=(2.0, 1.0))
    return p


# =============================================================================================== street furniture
def bench(rng, length=1.8):
    """The game's own park bench, fitted to the length asked for."""
    p = Piece()
    assets._stamp(p, 'game_bench', 0.0, 0.0, 0.0, 0.0, (length / 2.6, 0.72, 0.55))
    p.block(-length / 2, -0.3, length / 2, 0.3, 0, 0.75)
    return p


def planter(rng, length=2.0):
    p = Piece()
    h = length / 2
    _box(p, -h, -0.4, h, 0.4, 0, 0.72, T('concrete_stained'), top=T('rubble'), scale=(1.5, 1.5))
    for i in range(int(length / 0.45)):
        assets._spray(p, rng, (-h + 0.3 + i * 0.45, 0.95, rng.uniform(-0.15, 0.15)), 0.8, assets.CANOPY, 0.8)
    return p


def utility_pole(rng, height=8.0, span=0.0, lit=True):
    """A pole with a cross arm.  span: wires run that far towards +x (to the next pole)."""
    p = Piece()
    # the game's own pole, lamp arm and insulators, stretched to the height asked for; a second cross arm for wires
    assets._stamp(p, 'game_lamp_arm', scale=(1.0, height / 5.66, 1.0), lit=lit)
    x = -0.38               # where the pole stands in that model: its lamp arm reaches out to +x
    _trim(p, x - 0.05, -0.8, x + 0.05, 0.8, height - 0.45, height - 0.33, T('wood_dark'), bottom=True)
    if span:
        for z in (-0.7, -0.25, 0.3, 0.75):
            sag = rng.uniform(0.3, 0.6)
            p.tube([(x, height - 0.3, z), (x + span / 2, height - 0.3 - sag, z), (x + span, height - 0.3, z)],
                   [0.012] * 3, T('iron'), sides=3, cap=False)
    _trim(p, x + 0.14, -0.22, x + 0.4, 0.22, height - 1.9, height - 1.2, T('lamp_gear'), bottom=True)
    p.block(x - 0.18, -0.18, x + 0.18, 0.18, 0, 3.0)
    p.post = True
    return p


def street_lamp(rng, height=4.5, lit=True):
    """The game's own street lamp.  It gives light from its lantern; lit=False: a dead one."""
    p = Piece()
    assets._stamp(p, 'game_lamp', scale=(1.0, height / 4.76, 1.0), lit=lit)
    p.block(-0.18, -0.18, 0.18, 0.18, 0, 3.0)
    p.post = True
    return p


def kiosk(rng, colour=None, sign=None):
    """A newsstand booth: solid, full cover, with its goods and counter on the front (+z)."""
    p = Piece()
    skin = T('paint_' + _pick(rng, colour, ('green', 'red', 'blue', 'yellow')))
    _lean_box(p, 1.1, 0.8, 2.25, 2.7, skin, T('corrugated_galv'))
    _panel(p, (0, 1), 0.0, 0.8, 1.05, 2.0, 1.8, T('goods'))
    _trim(p, -1.0, 0.8, 1.0, 1.05, 0.98, 1.05, T('wood_bare'), bottom=True)
    iron = T('iron')
    for x0, x1, y0, y1 in ((-.96, -.9, 1.05, 2.0), (.9, .96, 1.05, 2.0), (-.96, .96, 2.0, 2.06),   # hatch frame
                           (-1.1, 1.1, 0.0, 0.14), (-1.12, -1.06, 0.14, 2.25), (1.06, 1.12, 0.14, 2.25)):
        _trim(p, x0, 0.8, x1, 0.84, y0, y1, iron)
    _quad(p, [(-1.0, 2.07, 0.82), (1.0, 2.07, 0.82), (1.0, 1.86, 1.22), (-1.0, 1.86, 1.22)],      # shutter propped up
          [(0, 0), (1, 0), (1, .25), (0, .25)], skin)
    for x in (-.95, .95):
        p.tube([(x, 1.5, 0.82), (x, 1.87, 1.2)], [0.015, 0.015], iron, sides=3)
    for x in (-.55, 0.0, .55):                                                   # papers hung below the counter
        _quad(p, [(x - .2, .92, .815), (x + .2, .92, .815), (x + .2, .42, .815), (x - .2, .42, .815)],
              [(.1, .0), (.35, .0), (.35, .25), (.1, .25)], T('goods'))
    assets._stamp(p, 'game_box_small', 1.45, 0.0, 0.45, rng.uniform(0, 1.5))
    _sign(p, (0, 1), 0.0, 0.8, 2.08, _pick(rng, sign, SIGNS), 2.0)
    return p


def bus_shelter(rng):
    p = Piece()
    _box(p, -1.6, -0.7, 1.6, -0.55, 0, 2.3, T('concrete_panels'))
    _box(p, -1.6, -0.55, -1.45, 0.4, 0, 2.3, T('concrete_panels'))
    _trim(p, 1.45, 0.5, 1.55, 0.6, 0, 2.3, T('iron'), solid=True)
    _trim(p, -1.8, -0.85, 1.8, 0.85, 2.3, 2.42, T('corrugated_rust'), bottom=True)
    _trim(p, -1.2, -0.55, 1.0, -0.2, 0.42, 0.48, T('wood_bare'), bottom=True)
    _panel(p, (0, 1), 0.6, -0.55, 1.1, 1.65, 1.6, T('signs'), sign_uv(map_sign(p, SIGNS[15])))
    iron = T('iron')
    for x in (-1.72, -0.6, 0.55, 1.68):                                          # roof purlins and legs of the bench
        _trim(p, x, -0.82, x + 0.05, 0.82, 2.24, 2.3, iron, bottom=True)
    for z in (-0.85, 0.79):
        _trim(p, -1.8, z, 1.8, z + 0.06, 2.22, 2.3, iron, bottom=True)
    for x in (-1.1, -0.1, 0.9):
        _trim(p, x, -0.5, x + 0.05, -0.25, 0.0, 0.42, iron)
    _trim(p, -1.2, -0.555, 1.0, -0.52, 0.66, 0.82, T('wood_bare'))               # back rail of the bench
    for x, z in ((1.5, 0.55), (-1.52, 0.34)):
        _trim(p, x - .07, z - .07, x + .07, z + .07, 0.0, 0.06, iron)
    return p


def dumpster(rng, colour=None, open=None):
    """The game's own rusty lidded bin, the long side along x: half cover.  open: lid up, rubbish showing
    (left out: one in three).  colour is accepted and ignored: the bin is the game's."""
    p = Piece()
    up = rng.random() < 0.33 if open is None else open
    name = 'game_cargo_crate' if up else 'game_cargo_bin'
    assets._stamp(p, name, 0.0, 0.0, 0.0, math.pi / 2, (0.95, 0.85 if up else 0.9, 0.78))
    p.block(-1.0, -0.65, 1.0, 0.65, 0, 1.25)
    return p


def bollards(rng, count=4, gap=1.5):
    p = Piece()
    for i in range(count):
        x = (i - (count - 1) / 2) * gap
        _trim(p, x - 0.11, -0.11, x + 0.11, 0.11, 0, 0.75, T('concrete_stained'))
        p.block(x - 0.12, -0.12, x + 0.12, 0.12, 0, 0.75)
    return p


def water_tank(rng, height=2.2):
    """A tank on a steel stand."""
    p = Piece()
    for x in (-0.8, 0.68):
        for z in (-0.8, 0.68):
            _trim(p, x, z, x + 0.12, z + 0.12, 0, height, T('iron'), solid=True)
    _trim(p, -0.9, -0.9, 0.9, 0.9, height, height + 0.1, T('iron'), bottom=True)
    p.tube([(0, height + 0.1, 0), (0, height + 1.6, 0)], [0.85, 0.85], T('paint_blue'), sides=10)
    return p


def billboard(rng, sign=None, width=5.0, height=3.0):
    p = Piece()
    h = width / 2
    for x in (-h * 0.6, h * 0.6):
        _trim(p, x - 0.09, -0.09, x + 0.09, 0.09, 0, height, T('iron'), solid=True)
    _trim(p, -h, -0.06, h, 0.06, height, height + width / 4, T('wood_dark'), bottom=True)
    name = _pick(rng, sign, SIGNS)
    for s in (-1, 1):
        _panel(p, (0, s), 0.0, s * 0.06, height, height + width / 4, width - 0.1, T('signs'), sign_uv(map_sign(p, name)), off=0.01)
    return p


def street_cart(rng):
    """The game's own handcart of produce with a vendor's umbrella over it."""
    p = Piece()
    name = rng.choice(('game_hand_cart_a', 'game_hand_cart_b'))
    assets._stamp(p, name, 0.0, 0.0, 0.0, 0.0, (0.82, 0.92, 0.82))
    p.block(-0.8, -0.5, 0.8, 0.5, 0, 0.85)
    p.tube([(0, 0.55, 0.25), (0, 2.2, 0.25)], [0.03, 0.025], T('iron'), sides=5)
    cloth = T('awning_' + rng.choice(('red', 'blue', 'green', 'yellow')))
    ring = [(math.cos(math.tau * i / 8), math.sin(math.tau * i / 8)) for i in range(9)]
    for i in range(8):
        tri = [(1.1 * ring[i][0], 2.0, 0.25 + 1.1 * ring[i][1]), (1.1 * ring[i + 1][0], 2.0, 0.25 + 1.1 * ring[i + 1][1]),
               (0, 2.38, 0.25)]
        for way in (1, -1):
            p.mesh(cloth, 1, 'trim').poly(tri, [(i / 4, 1), ((i + 1) / 4, 1), ((i + 0.5) / 4, 0)], (0, way, 0))
    return p


def fountain(rng, radius=1.8):
    """A square's fountain: a low octagonal basin (knee cover) and a column."""
    p = Piece()
    ring = lambda r: [(r * math.cos(math.tau * (i + 0.5) / 8), r * math.sin(math.tau * (i + 0.5) / 8)) for i in range(8)]
    out, inn = ring(radius), ring(radius - 0.3)
    for i in range(8):
        j = (i + 1) % 8
        for r, sign in ((out, 1), (inn, -1)):
            q = [(r[i][0], 0, r[i][1]), (r[j][0], 0, r[j][1]), (r[j][0], 0.65, r[j][1]), (r[i][0], 0.65, r[i][1])]
            p.mesh(T('concrete_stained'), 1, 'trim').poly(q, [(0, 0), (0.5, 0), (0.5, -0.25), (0, -0.25)],
                                                          (sign * (r[i][0] + r[j][0]), 0, sign * (r[i][1] + r[j][1])))
        top = [(out[i][0], 0.65, out[i][1]), (out[j][0], 0.65, out[j][1]), (inn[j][0], 0.65, inn[j][1]),
               (inn[i][0], 0.65, inn[i][1])]
        p.mesh(T('kerb'), 1, 'trim').poly(top, [(0, 0), (0.7, 0), (0.6, 0.15), (0.1, 0.15)], (0, 1, 0))
    p.mesh(T('tile_checker'), 1, 'trim').poly([(x, 0.2, z) for x, z in inn], [(x / 2, z / 2) for x, z in inn], (0, 1, 0))
    p.tube([(0, 0.2, 0), (0, 1.5, 0)], [0.25, 0.14], T('concrete_plain'), sides=8)
    p.tube([(0, 1.5, 0), (0, 1.65, 0)], [0.6, 0.6], T('concrete_plain'), sides=8)
    p.block(-radius * 0.85, -radius * 0.85, radius * 0.85, radius * 0.85, 0, 0.65)
    return p


def monument(rng):
    """A plinth with a figure: full cover in the middle of a square."""
    p = Piece()
    _box(p, -1.3, -1.3, 1.3, 1.3, 0, 0.4, T('kerb'), kind='trim')
    _box(p, -0.75, -0.75, 0.75, 0.75, 0, 2.1, T('concrete_panels'))
    _panel(p, (0, 1), 0.0, 0.75, 1.0, 1.35, 1.3, T('signs'), sign_uv(map_sign(p, SIGNS[14])))
    p.tube([(0, 2.1, 0), (0, 3.1, 0), (0, 3.55, 0.05)], [0.32, 0.26, 0.12], T('iron'), sides=8)
    p.tube([(0, 3.55, 0.05), (0, 3.9, 0.05)], [0.17, 0.15], T('iron'), sides=8)
    p.tube([(0.25, 3.1, 0), (0.75, 3.6, 0.25)], [0.08, 0.05], T('iron'), sides=5)
    return p


def barricade(rng, length=3.6):
    """A street barricade of whatever was to hand: about chest high."""
    p = Piece()
    x = -length / 2
    skins = ['wood_bare', 'wood_dark', 'corrugated_rust', 'paint_blue', 'block', 'iron']
    while x < length / 2 - 0.3:
        wide = min(rng.uniform(0.5, 1.1), length / 2 - x)
        tall = rng.uniform(0.95, 1.3)
        z = rng.uniform(-0.12, 0.12)
        _box(p, x, z - 0.3, x + wide, z + 0.3, 0, tall, T(rng.choice(skins)), kind='trim', scale=(1.5, 1.5))
        x += wide
    p.block(-length / 2, -0.4, length / 2, 0.4, 0, 1.15)
    for _ in range(3):
        x = rng.uniform(-length / 2, length / 2)
        p.tube([(x, 0.3, 0.6), (x + rng.uniform(-0.8, 0.8), 1.4, -0.3)], [0.06, 0.05], T('wood_dark'), sides=4)
    return p


def burnt_car(rng):
    """A burnt-out car: one of the game's own parked cars in its wrecked skin.  Half cover."""
    p = Piece()
    name = rng.choice(('game_car_sedan', 'game_car_hatch', 'game_car_coupe', 'game_car_hatch_blue'))
    assets._stamp(p, name, yaw=rng.uniform(-0.04, 0.04), wreck=True)
    p.block(-0.95, -2.05, 0.95, 2.05, 0, 1.2)
    return p


def _litter(p, rng, x, z, radius, high, level=1):
    """A low irregular mound of rubbish, its picture the refuse quarter of the game's cargo bin texture."""
    n = 9
    rim = []
    for i in range(n):
        a, k = math.tau * i / n, rng.uniform(0.6, 1.25)
        rim.append((x + radius * k * math.cos(a), 0.015, z + radius * k * math.sin(a) * 0.75))
    top = (x, high, z)
    uv = lambda v: (0.75 + (v[0] - x) / (radius * 5.6), 0.25 + (v[2] - z) / (radius * 5.6))
    m = p.mesh('obj_metal@container_004j', level, 'trim')
    for i in range(n):
        tri = [rim[i], rim[(i + 1) % n], top]
        m.poly(tri, [uv(v) for v in tri], (0, 1, 0))


def _sack(p, rng, x, z, r):
    """A tied rubbish bag."""
    tex = T(rng.choice(('tar', 'tar', 'paint_blue', 'iron')))
    turn = rng.uniform(0, math.tau)
    rings = [(0.0, 0.8), (0.35, 1.05), (0.9, 0.85), (1.35, 0.35), (1.5, 0.12), (1.75, 0.22)]
    n = 7
    jag = [rng.uniform(0.85, 1.15) for _ in range(n)]
    at = lambda ring, i: (x + r * ring[1] * jag[i % n] * math.cos(turn + math.tau * i / n), r * ring[0],
                          z + r * ring[1] * jag[i % n] * math.sin(turn + math.tau * i / n))
    m = p.mesh(tex, 1, 'trim')
    for lo, hi in zip(rings, rings[1:]):
        for i in range(n):
            q = [at(lo, i), at(lo, i + 1), at(hi, i + 1), at(hi, i)]
            out = (sum(v[0] for v in q) / 4 - x, 0.3 * r, sum(v[2] for v in q) / 4 - z)
            m.poly(q, [(i / n, lo[0] / 2), ((i + 1) / n, lo[0] / 2), ((i + 1) / n, hi[0] / 2), (i / n, hi[0] / 2)], out)


def rubbish(rng):
    """Alley litter: a heap of paper and tins (the picture the game shows in its open bin), bags and a box or two.
    Blocks nothing."""
    p = Piece()
    _litter(p, rng, rng.uniform(-0.3, 0.3), rng.uniform(-0.2, 0.2), rng.uniform(0.5, 0.8), rng.uniform(0.1, 0.2))
    for _ in range(rng.randint(1, 3)):
        _sack(p, rng, rng.uniform(-0.8, 0.8), rng.uniform(-0.45, 0.45), rng.uniform(0.2, 0.3))
    if rng.random() < 0.5:
        assets._stamp(p, 'game_box_small', rng.uniform(-0.9, 0.9), 0.0, rng.uniform(-0.5, 0.5), rng.uniform(0, math.tau),
                      (0.6, 0.45, 0.6))
    return p


CATALOGUE = {
    'urban_buildings': [shop_house, roof_house, colonial_house, apartment, office_block, brick_warehouse, church,
                        corner_bar, gas_station, city_block],
    'urban_ruins': [ruined_house, ruined_block, ruined_church, rubble_pile],
    'urban_market': [market_stall, market_stalls, street_cart, kiosk],
    'urban_walls': [compound_wall, gate, low_wall, railing, balcony, outside_stair, gallery],
    'urban_streets': [street, paving],
    'urban_furniture': [bench, planter, utility_pole, street_lamp, bus_shelter, dumpster, bollards, water_tank,
                        billboard, fountain, monument, barricade, burnt_car, rubbish],
}
URBAN = {f.__name__: f for group in CATALOGUE.values() for f in group}
assert not set(URBAN) & set(assets.ASSETS), 'an urban prefab has the name of an existing asset'
assets.CATALOGUE.update(CATALOGUE)
assets.ASSETS.update(URBAN)
ENTERABLE = ('shop_house', 'roof_house', 'colonial_house', 'apartment', 'office_block', 'brick_warehouse', 'church',
             'corner_bar', 'gas_station')
import urban_fit                            # noqa: E402,F401  buildings fitted to footprints (registers itself)
try:
    import urban_plaza                      # noqa: E402,F401  a campaign's own pieces, where there (registers itself)
except ImportError:
    pass
for _found in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'urban_props*.py'))):
    _set = importlib.import_module(os.path.basename(_found)[:-3])  # the asset set, where it is there
    for _name, _build in getattr(_set, 'PROPS', {}).items():
        assets.ASSETS.setdefault(_name, _build)
