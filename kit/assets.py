"""The asset library: original models in the style of the game's jungle villages and shanty towns.

Every function takes a random.Random plus options and returns a geom.Piece.  Textures are referred to by
the name the game already ships them under; no texture or model file of the game's is copied.
CATALOGUE at the bottom is what layout files and the preview sheet use.
"""
import math

import numpy as np

import gamevehicles
import geom
from geom import Piece

# --- textures (names of files in the player's own Data/Media) -----------------------------------------
PLANKS = ['wall_wood@wood_003n', 'wall_wood@wood_005j', 'wall_wood@fence_001a']
TIN = ['wall_metal@flat_001n', 'wall_metal@flat_002j', 'wall_metal@flat_003n', 'wall_metal@flat_005n']
PLASTER = ['wall_stone@concrete_002j', 'wall_stone@stucco_021a', 'wall_stone@brick_014a']
ROOFS = ['roof_metal@metal_005j', 'roof_metal@metal_003j', 'roof_metal@shifer_01j', 'roof_metal@metal_002j']
FLOOR = 'floor_wood@wood_001a'
BARK, PALMBARK = 'plant_wood@tree_005a', 'plant_wood@palm_001a'
LEAVES, CANOPY, BRANCH = 'plant_leaves@tree_hr_01a', 'plant_leaves@leaves_008', 'plant_leaves@bush_004a'
FROND, BANANA, GRASS = 'plant_leaf@palm_001full', 'plant_leaf@palm_003full', 'plant_grass@grass_001a'
ROCK, STONES = 'ground_stone@rock002j', 'obj_stone@stones_001'
CRATE, DRUM = 'obj_wood@boxes_001j', 'obj_metal@barrel_001j'
RUBBER, SACK = 'obj_stone@rubber_001n', 'obj_stone@sandbag_j001'
CONTAINERS = ['obj_metal@container_001', 'obj_metal@container_002', 'obj_metal@container_004j']
CLOTH = ['obj_misc@cloth_001a', 'obj_misc@tent_002a', 'obj_misc@camonet_01j']

WALL, TALL, DOOR, SILL, HEAD, WIDE = 0.2, 2.8, 2.2, 1.0, 2.0, 1.3


# --- buildings -----------------------------------------------------------------------------------------
def _wall(p, axis, at, a, b, openings, high, skin, base=0.0):
    """A wall along x (axis 0) or z (axis 2) at `at`, from a to b, with openings (from, to, bottom, top)."""
    def piece(p0, p1, y0, y1):
        if p1 - p0 < 0.02 or y1 - y0 < 0.02:
            return
        x0, x1, z0, z1 = (p0, p1, at - WALL / 2, at + WALL / 2) if axis == 0 else (at - WALL / 2, at + WALL / 2, p0, p1)
        p.box(x0, z0, x1, z1, base + y0, base + y1, skin)
    start = a
    for o0, o1, bottom, top in sorted(openings):
        piece(start, o0, 0, high)
        piece(o0, o1, 0, bottom)
        piece(o0, o1, top, high)
        start = o1
    piece(start, b, 0, high)


def _roof(p, x0, z0, x1, z1, eave, rise, skin, gable, kind):
    over = 0.3
    a0, b0, a1, b1 = x0 - over, z0 - over, x1 + over, z1 + over
    roof = p.mesh(skin, 2)

    def sheet(quad, uv):
        roof.poly(quad, uv, (0, 1, 0))
        roof.poly([(q[0], q[1] - 0.05, q[2]) for q in quad], uv, (0, -1, 0))
    if kind == 'gable':
        mid = (z0 + z1) / 2
        for edge in (b0, b1):
            sheet([(a0, eave, edge), (a1, eave, edge), (a1, eave + rise, mid), (a0, eave + rise, mid)],
                  [(a0 / 2.5, 1.6), (a1 / 2.5, 1.6), (a1 / 2.5, 0), (a0 / 2.5, 0)])
        for gx, sign in ((x0, -1), (x1, 1)):
            tri = [(gx, eave, z0), (gx, eave, z1), (gx, eave + rise - 0.1, mid)]
            for out in (sign, -sign):
                p.mesh(gable, 2).poly(tri, [(0, 1), (2, 1), (1, .3)], (out, 0, 0))
    else:                                           # lean-to: one sheet falling to the back
        sheet([(a0, eave + 0.02, b0), (a1, eave + 0.02, b0), (a1, eave + rise, b1), (a0, eave + rise, b1)],
              [(a0 / 2.5, 0), (a1 / 2.5, 0), (a1 / 2.5, (b1 - b0) / 2.5), (a0 / 2.5, (b1 - b0) / 2.5)])
        for gx, sign in ((x0, -1), (x1, 1)):
            tri = [(gx, eave, z0), (gx, eave, z1), (gx, eave + rise - 0.08, z1)]
            for out in (sign, -sign):
                p.mesh(gable, 2).poly(tri, [(0, 1), (2, 1), (2, .3)], (out, 0, 0))
        q = [(x0, eave, z1 - 0.05), (x1, eave, z1 - 0.05), (x1, eave + rise - 0.08, z1 - 0.05),
             (x0, eave + rise - 0.08, z1 - 0.05)]
        for out in (1, -1):
            p.mesh(gable, 2).poly(q, [(0, 1), (2, 1), (2, .6), (0, .6)], (0, 0, out))


def house(rng, w=6.0, d=5.0, skin=None, roof=None, kind=None, porch=None, rooms=None, high=TALL):
    """An enterable building: front door at +z, back door if large, windows, one or two rooms."""
    skin = skin or rng.choice(PLANKS + TIN + PLASTER)
    roof = roof or rng.choice(ROOFS)
    kind = kind or rng.choice(['gable', 'gable', 'lean'])
    porch = rng.random() < 0.35 if porch is None else porch
    rooms = (2 if max(w, d) >= 6.0 else 1) if rooms is None else rooms
    p = Piece(building=True)
    x0, z0, x1, z1 = -w / 2, -d / 2, w / 2, d / 2
    sides = {'front': (0, z1 - WALL / 2, x0, x1, (0, 1)), 'back': (0, z0 + WALL / 2, x0, x1, (0, -1)),
             'left': (2, x0 + WALL / 2, z0 + WALL, z1 - WALL, (-1, 0)),
             'right': (2, x1 - WALL / 2, z0 + WALL, z1 - WALL, (1, 0))}
    split = rng.uniform(-w * 0.08, w * 0.08) if rooms == 2 else None
    openings = {k: [] for k in sides}

    def room_for(axis, a, b, width):
        for _ in range(12):
            c = rng.uniform(a + 0.45 + width / 2, b - 0.45 - width / 2) if b - a > width + 0.9 else None
            if c is not None and not (split is not None and axis == 0 and abs(c - split) < width / 2 + 0.4):
                return c
        return None

    doors = ['front'] + ([rng.choice(['back', 'left', 'right'])] if w * d >= 24 or rooms == 2 else [])
    for side, (axis, at, a, b, out) in sides.items():
        if side in doors:
            c = room_for(axis, a, b, WIDE)
            if c is None:
                c = (a + b) / 2
            openings[side].append((c - WIDE / 2, c + WIDE / 2, 0, DOOR))
            p.doors.append((c, at, *out) if axis == 0 else (at, c, *out))
        elif rng.random() < 0.8:
            c = room_for(axis, a, b, 1.0)
            if c is not None:
                openings[side].append((c - 0.5, c + 0.5, SILL, HEAD))
    for side, (axis, at, a, b, _) in sides.items():
        _wall(p, axis, at, a, b, openings[side], high, skin)
    if split is not None:
        c = rng.uniform(z0 + 0.5 + WIDE / 2, z1 - 0.5 - WIDE / 2)
        _wall(p, 2, split, z0 + WALL, z1 - WALL, [(c - WIDE / 2, c + WIDE / 2, 0, DOOR)], high,
              rng.choice(PLANKS))
        p.doors.append((split, c, 1, 0))
    for level, kind_, y, inset in ((1, 'solid', 0.04, WALL), (1, 'inner', 0.02, 0.9)):
        q = [(x0 + inset, y, z0 + inset), (x1 - inset, y, z0 + inset), (x1 - inset, y, z1 - inset),
             (x0 + inset, y, z1 - inset)]
        p.mesh(FLOOR, level, kind_).poly(q, [(v[0] / 2.5, v[2] / 2.5) for v in q], (0, 1, 0))
    _roof(p, x0, z0, x1, z1, high, rng.uniform(0.5, 1.1) if kind == 'gable' else rng.uniform(0.4, 0.8), roof,
          skin, kind)
    if porch:
        depth = 1.5
        q = [(x0, high - 0.45, z1 + depth), (x1, high - 0.45, z1 + depth), (x1, high - 0.05, z1),
             (x0, high - 0.05, z1)]
        for face in (1, -1):
            p.mesh(roof, 2).poly(q, [(v[0] / 2.5, (v[2] - z1) / 2.5) for v in q], (0, face, 0))
        for x in (x0 + 0.1, x1 - 0.1):
            p.box(x - 0.07, z1 + depth - 0.17, x + 0.07, z1 + depth - 0.03, 0, high - 0.45, rng.choice(PLANKS),
                  scale=(0.6, 2.5))
    # a crate or two to fight from, kept clear of the doors
    for _ in range(rng.randint(0, 2)):
        side = rng.choice((x0 + WALL, x1 - WALL - 0.8))
        deep = rng.choice((z0 + WALL, z1 - WALL - 0.7))
        if all(math.dist((side + 0.4, deep + 0.35), door[:2]) > 1.8 for door in p.doors):
            _crate(p, side + 0.4, deep + 0.35, 0.75, 0.0, rng.uniform(0.85, 1.15))
    p.footprint = (x0, z0, x1, z1)
    return p


def shack(rng):
    return house(rng, w=rng.uniform(3.6, 4.6), d=rng.uniform(3.2, 4.0), skin=rng.choice(TIN + PLANKS), rooms=1)


def longhouse(rng):
    return house(rng, w=rng.uniform(8.5, 10.5), d=rng.uniform(4.6, 5.4), skin=rng.choice(PLANKS), kind='gable',
                 porch=True, rooms=2)


def block_house(rng):
    return house(rng, w=rng.uniform(5.5, 7.0), d=rng.uniform(5.0, 6.0), skin=rng.choice(PLASTER), kind='lean',
                 porch=False)


# --- structures ----------------------------------------------------------------------------------------
def stall(rng):
    p = Piece()
    wood = rng.choice(PLANKS)
    for x in (-1.3, 1.3):
        for z, h in ((-0.8, 2.4), (0.8, 2.05)):
            p.box(x - 0.06, z - 0.06, x + 0.06, z + 0.06, 0, h, wood, scale=(0.5, 2.4))
    q = [(-1.55, 2.05, 1.05), (1.55, 2.05, 1.05), (1.55, 2.45, -1.0), (-1.55, 2.45, -1.0)]
    top = rng.choice(ROOFS + CLOTH[1:])
    for face in (1, -1):
        p.mesh(top, 2).poly(q, [(0, 1), (1.4, 1), (1.4, 0), (0, 0)], (0, face, 0))
    p.box(-1.3, 0.35, 1.3, 0.75, 0, 0.95, wood, scale=(1.2, 1.0))
    for k in range(rng.randint(2, 4)):
        x = -1.0 + k * 0.62
        p.box(x, 0.4, x + 0.45, 0.7, 0.95, 1.18, CRATE, scale=(0.9, 0.9), solid=False)
    return p


def watchtower(rng):
    p = Piece()
    wood = rng.choice(PLANKS)
    for x in (-1.3, 1.3):
        for z in (-1.3, 1.3):
            p.tube([(x, 0, z), (x * 0.8, 4.2, z * 0.8)], [0.11, 0.09], BARK, sides=6)
            p.block(x - 0.15, z - 0.15, x + 0.15, z + 0.15, 0, 3.0)
    p.box(-1.35, -1.35, 1.35, 1.35, 4.2, 4.35, wood, solid=False, bottom=True, level=1)
    for axis in (0, 1):
        for at in (-1.3, 1.22):
            r = (-1.3, at, 1.3, at + 0.08) if axis == 0 else (at, -1.3, at + 0.08, 1.3)
            p.box(*r, 4.35, 5.25, wood, solid=False)
    for x in (-1.25, 1.25):
        for z in (-1.25, 1.25):
            p.box(x - 0.05, z - 0.05, x + 0.05, z + 0.05, 5.25, 6.4, wood, solid=False)
    _roof(p, -1.2, -1.2, 1.2, 1.2, 6.4, 0.6, rng.choice(ROOFS), wood, 'gable')
    return p


def well(rng):
    p = Piece()
    n, r = 9, 0.8
    for i in range(n):
        a, b = math.tau * i / n, math.tau * (i + 1) / n
        for radius, sign in ((r, 1), (r - 0.18, -1)):
            q = [(radius * math.cos(a), 0, radius * math.sin(a)), (radius * math.cos(b), 0, radius * math.sin(b)),
                 (radius * math.cos(b), 0.8, radius * math.sin(b)), (radius * math.cos(a), 0.8, radius * math.sin(a))]
            p.mesh('wall_stone@brick_014a').poly(q, [(i / 3, 0.4), ((i + 1) / 3, 0.4), ((i + 1) / 3, 0), (i / 3, 0)],
                                                (sign * math.cos((a + b) / 2), 0, sign * math.sin((a + b) / 2)))
        top = [(x * math.cos(t), 0.8, x * math.sin(t)) for x, t in ((r - 0.18, a), (r, a), (r, b), (r - 0.18, b))]
        p.mesh('wall_stone@concrete_002j').poly(top, [(0, 0), (.3, 0), (.3, .3), (0, .3)], (0, 1, 0))
    p.block(-r, -r, r, r, 0, 0.8)
    for x in (-r, r):
        p.box(x - 0.07, -0.07, x + 0.07, 0.07, 0.8, 2.3, PLANKS[0], solid=False)
    _roof(p, -r - 0.1, -0.6, r + 0.1, 0.6, 2.3, 0.45, ROOFS[0], PLANKS[0], 'gable')
    return p


# --- walls and fences ----------------------------------------------------------------------------------
def plank_fence(rng, length=4.0):
    p = Piece()
    wood = rng.choice(PLANKS)
    x = -length / 2
    while x < length / 2 - 0.05:
        width = min(rng.uniform(0.2, 0.32), length / 2 - x)
        p.box(x, -0.04, x + width - 0.015, 0.04, 0, rng.uniform(1.65, 1.95), wood, scale=(1.3, 2.2), solid=False)
        x += width
    p.block(-length / 2, -0.06, length / 2, 0.06, 0, 1.8)
    return p


def tin_fence(rng, length=4.0):
    p = Piece()
    x = -length / 2
    while x < length / 2 - 0.05:
        width = min(1.0, length / 2 - x)
        lean = rng.uniform(-0.03, 0.03)
        p.box(x, lean - 0.03, x + width - 0.01, lean + 0.03, 0, rng.uniform(1.7, 2.1), rng.choice(TIN),
              scale=(1.6, 2.2), solid=False)
        x += width
    for x in np.linspace(-length / 2, length / 2, int(length / 2) + 1):
        p.box(x - 0.06, -0.1, x + 0.06, -0.03, 0, 2.15, PLANKS[0], scale=(0.5, 2.0), solid=False)
    p.block(-length / 2, -0.08, length / 2, 0.08, 0, 1.9)
    return p


def stone_wall(rng, length=4.0, high=1.1):
    """Waist high: fire over it, crouch behind it."""
    p = Piece()
    x = -length / 2
    while x < length / 2 - 0.05:
        width = min(rng.uniform(0.5, 1.0), length / 2 - x)
        t = rng.uniform(0.2, 0.26)
        p.box(x, -t, x + width, t, 0, high + rng.uniform(-0.1, 0.08), STONES, scale=(1.4, 1.4), solid=False)
        x += width
    p.block(-length / 2, -0.25, length / 2, 0.25, 0, high)
    return p


def sandbags(rng, length=2.6, rows=4):
    p = Piece()
    for row in range(rows):
        x = -length / 2 + (row % 2) * 0.18
        while x < length / 2 - 0.3:
            _bag(p, rng, x + 0.29, rng.uniform(-0.03, 0.03), row * 0.22)
            x += 0.58
    p.block(-length / 2, -0.25, length / 2, 0.25, 0, rows * 0.22)
    return p


def _bag(p, rng, x, z, y, yaw=0.0):
    m = p.mesh(SACK)
    hx, hz, h = 0.3, 0.2, 0.23
    low = [(-hx, -hz * 0.8), (hx, -hz * 0.8), (hx, hz * 0.8), (-hx, hz * 0.8)]
    mid = [(-hx * 1.05, -hz), (hx * 1.05, -hz), (hx * 1.05, hz), (-hx * 1.05, hz)]
    ring = lambda shape, height: [(x + geom.turn(a, b, yaw)[0], y + height, z + geom.turn(a, b, yaw)[1]) for a, b in shape]
    rings = [ring(low, 0), ring(mid, h * 0.5), ring(low, h)]
    centre = np.array((x, y + h / 2, z))
    for lo, hi, v0, v1 in ((rings[0], rings[1], 1.0, 0.5), (rings[1], rings[2], 0.5, 0.0)):
        for i in range(4):
            q = [lo[i], lo[(i + 1) % 4], hi[(i + 1) % 4], hi[i]]
            m.poly(q, [(0, v0), (1, v0), (1, v1), (0, v1)], np.mean(q, axis=0) - centre)
    m.poly(rings[2], [(0, 0), (1, 0), (1, 1), (0, 1)], (0, 1, 0))


# --- rocks ---------------------------------------------------------------------------------------------
def _rock(p, rng, cx, cz, rx, ry, rz, base=0.0, texture=ROCK):
    """A lumpy, faceted stone: a subdivided octahedron pushed in and out."""
    verts = [np.array(v, float) for v in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
    faces = [(0, 2, 4), (4, 2, 1), (1, 2, 5), (5, 2, 0), (4, 3, 0), (1, 3, 4), (5, 3, 1), (0, 3, 5)]
    seen = {}

    def middle(a, b):
        key = tuple(sorted((a, b)))
        if key not in seen:
            v = verts[a] + verts[b]
            verts.append(v / np.linalg.norm(v))
            seen[key] = len(verts) - 1
        return seen[key]
    for _ in range(2):
        out = []
        for a, b, c in faces:
            ab, bc, ca = middle(a, b), middle(b, c), middle(c, a)
            out += [(a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)]
        faces, seen = out, {}
    lumps = [(np.array([rng.gauss(0, 1) for _ in range(3)]), rng.uniform(-0.28, 0.32)) for _ in range(7)]
    lumps = [(v / np.linalg.norm(v), k) for v, k in lumps]
    shaped = []
    for v in verts:
        r = 1.0 + sum(k * max(0.0, float(v @ d)) ** 3 for d, k in lumps) + rng.uniform(-0.06, 0.06)
        y = max(v[1] * r, -0.25)
        shaped.append((cx + v[0] * r * rx, base + (y + 0.22) * ry, cz + v[2] * r * rz))
    m = p.mesh(texture)
    centre = np.array((cx, base + 0.22 * ry, cz))
    for face in faces:
        q = [shaped[i] for i in face]
        out = np.mean(q, axis=0) - centre
        axis = int(np.argmax(np.abs(out)))
        u, v = [k for k in range(3) if k != axis]
        m.poly(q, [(pt[u] / 3.0, pt[v] / 3.0) for pt in q], out)


def boulder(rng, size=None):
    size = size or rng.uniform(0.9, 1.6)
    p = Piece()
    _rock(p, rng, 0, 0, size, size * rng.uniform(0.7, 1.0), size * rng.uniform(0.7, 1.0))
    p.block(-size * 0.8, -size * 0.7, size * 0.8, size * 0.7, 0, size * 0.9)
    return p


def rock_cluster(rng):
    p = Piece()
    for _ in range(rng.randint(3, 5)):
        r = rng.uniform(0.35, 1.0)
        x, z = rng.uniform(-1.4, 1.4), rng.uniform(-1.0, 1.0)
        _rock(p, rng, x, z, r, r * rng.uniform(0.6, 1.0), r * rng.uniform(0.7, 1.0))
        p.block(x - r * 0.75, z - r * 0.65, x + r * 0.75, z + r * 0.65, 0, r)
    return p


def pebbles(rng):
    p = Piece()
    for _ in range(rng.randint(5, 9)):
        r = rng.uniform(0.07, 0.2)
        _rock(p, rng, rng.uniform(-1, 1), rng.uniform(-1, 1), r, r * 0.7, r, texture=STONES)
    return p


# --- plants --------------------------------------------------------------------------------------------
def _spray(p, rng, centre, size, texture, tilt=0.55):
    """One leaf card with a random heading, lying somewhat flat so it shades the ground below it."""
    a = rng.uniform(0, math.tau)
    u = np.array((math.cos(a), 0.0, math.sin(a)))
    v = np.array((-math.sin(a) * math.cos(tilt), math.sin(tilt) * rng.choice((-1, 1)), math.cos(a) * math.cos(tilt)))
    c = np.array(centre, float)
    h = size / 2
    p.card([tuple(c - u * h - v * h), tuple(c + u * h - v * h), tuple(c + u * h + v * h), tuple(c - u * h + v * h)],
           texture)


def jungle_tree(rng, high=None):
    high = high or rng.uniform(7.0, 10.5)
    p = Piece()
    lean = (rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5))
    trunk = [(0, -0.2, 0), (lean[0] * 0.3, high * 0.35, lean[1] * 0.3), (lean[0], high * 0.7, lean[1]),
             (lean[0] * 1.3, high * 0.88, lean[1] * 1.3)]
    girth = high * 0.032
    p.tube(trunk, [girth, girth * 0.75, girth * 0.5, girth * 0.25], BARK)
    crowns = [(lean[0] * 1.3, high * 0.9, lean[1] * 1.3, high * 0.22)]
    for _ in range(rng.randint(3, 5)):
        a, out = rng.uniform(0, math.tau), rng.uniform(1.2, high * 0.3)
        start = trunk[2] if rng.random() < 0.6 else trunk[1]
        end = (start[0] + math.cos(a) * out, start[1] + rng.uniform(0.8, 2.0), start[2] + math.sin(a) * out)
        p.tube([start, end], [girth * 0.35, girth * 0.12], BARK, sides=5, cap=False)
        crowns.append((end[0], end[1], end[2], high * 0.15))
    for x, y, z, r in crowns:
        for _ in range(int(r * 9)):
            _spray(p, rng, (x + rng.uniform(-r, r), y + rng.uniform(-r * 0.4, r * 0.5), z + rng.uniform(-r, r)),
                   rng.uniform(1.4, 2.2), rng.choice((LEAVES, LEAVES, CANOPY)))
    p.block(-girth, -girth, girth, girth, 0, 2.5)
    return p


def palm(rng, high=None):
    high = high or rng.uniform(5.5, 8.5)
    p = Piece()
    a = rng.uniform(0, math.tau)
    bend = rng.uniform(0.4, 1.6)
    path = [(math.cos(a) * bend * t * t, -0.2 + (high + 0.2) * t, math.sin(a) * bend * t * t)
            for t in (0, 0.25, 0.5, 0.75, 1)]
    p.tube(path, [0.22, 0.17, 0.15, 0.13, 0.11], PALMBARK, scale=(1.0, 2.0))
    top = np.array(path[-1])
    n = rng.randint(9, 12)
    for i in range(n):
        heading = math.tau * i / n + rng.uniform(-0.25, 0.25)
        out = np.array((math.cos(heading), 0.0, math.sin(heading)))
        side = np.array((-out[2], 0.0, out[0]))
        rise = rng.uniform(0.2, 1.0)
        length, width = rng.uniform(2.6, 3.4), 0.55
        dry = 0.5 if rng.random() < 0.15 else 0.0
        u0 = dry + rng.choice((0.0, 0.25))
        spine = [top, top + out * length * 0.45 + (0, rise, 0), top + out * length + (0, rise - 1.5, 0)]
        for k in range(2):
            v0, v1 = 1.0 - k * 0.5, 0.5 - k * 0.5
            w0, w1 = width * (0.6 if k == 0 else 1.0), width * (1.0 if k == 0 else 0.45)
            p.card([tuple(spine[k] - side * w0), tuple(spine[k] + side * w0), tuple(spine[k + 1] + side * w1),
                    tuple(spine[k + 1] - side * w1)], FROND,
                   ((u0, v0), (u0 + 0.25, v0), (u0 + 0.25, v1), (u0, v1)))
    p.block(-0.2, -0.2, 0.2, 0.2, 0, 2.5)
    return p


def banana(rng):
    p = Piece()
    for stem in range(rng.randint(2, 4)):
        x, z = rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5)
        h = rng.uniform(1.0, 2.0)
        p.tube([(x, -0.1, z), (x * 1.1, h, z * 1.1)], [0.09, 0.05], PALMBARK, sides=5, cap=False)
        base = np.array((x * 1.1, h - 0.15, z * 1.1))
        for _ in range(rng.randint(4, 6)):
            a = rng.uniform(0, math.tau)
            out = np.array((math.cos(a), 0.0, math.sin(a)))
            side = np.array((-out[2], 0.0, out[0]))
            length, up = rng.uniform(1.3, 2.0), rng.uniform(0.3, 1.3)
            u0 = rng.randrange(4) * 0.25
            mid = base + out * length * 0.5 + (0, up, 0)
            tip = base + out * length + (0, up * 0.55, 0)
            # the stem of this leaf is at the top of the picture
            p.card([tuple(base - side * 0.2), tuple(base + side * 0.2), tuple(mid + side * 0.32),
                    tuple(mid - side * 0.32)], BANANA, ((u0, 0), (u0 + 0.25, 0), (u0 + 0.25, 0.5), (u0, 0.5)))
            p.card([tuple(mid - side * 0.32), tuple(mid + side * 0.32), tuple(tip + side * 0.12),
                    tuple(tip - side * 0.12)], BANANA, ((u0, 0.5), (u0 + 0.25, 0.5), (u0 + 0.25, 1), (u0, 1)))
    return p


def bush(rng, size=None):
    size = size or rng.uniform(0.8, 1.6)
    p = Piece()
    texture = rng.choice((CANOPY, BRANCH, LEAVES))
    for i in range(rng.randint(7, 11)):
        a = rng.uniform(0, math.tau)
        u = np.array((math.cos(a), 0.0, math.sin(a)))
        x, z = rng.uniform(-size, size) * 0.45, rng.uniform(-size, size) * 0.45
        w, h = size * rng.uniform(0.5, 0.8), size * rng.uniform(0.7, 1.15)
        tip = np.array((-u[2], 0.0, u[0])) * rng.uniform(-0.4, 0.4) * h
        c = np.array((x, -0.05, z))
        p.card([tuple(c - u * w), tuple(c + u * w), tuple(c + u * w + tip + (0, h, 0)),
                tuple(c - u * w + tip + (0, h, 0))], texture)
    return p


def grass_tuft(rng):
    p = Piece()
    for _ in range(rng.randint(6, 12)):
        a = rng.uniform(0, math.pi)
        u = np.array((math.cos(a), 0.0, math.sin(a))) * rng.uniform(0.3, 0.6)
        c = np.array((rng.uniform(-1, 1), -0.05, rng.uniform(-1, 1)))
        h = rng.uniform(0.3, 0.7)
        p.card([tuple(c - u), tuple(c + u), tuple(c + u + (0, h, 0)), tuple(c - u + (0, h, 0))], GRASS)
    return p


def log(rng):
    p = Piece()
    half = rng.uniform(1.2, 2.2)
    p.tube([(-half, 0.28, 0), (0, 0.3, rng.uniform(-0.1, 0.1)), (half, 0.26, 0)], [0.3, 0.29, 0.26], BARK)
    p.block(-half, -0.3, half, 0.3, 0, 0.6)
    return p


def ruin_wall(rng, length=6.0, high=2.6, skin=None):
    """A broken masonry wall: stretches of different height, with gaps to fire through."""
    p = Piece()
    skin = skin or rng.choice(PLASTER[1:])
    x = -length / 2
    while x < length / 2 - 0.3:
        width = min(rng.uniform(0.9, 1.8), length / 2 - x)
        tall = high * rng.choice((0.4, 0.45, 0.75, 1.0, 1.0))
        if rng.random() < 0.12 and x > -length / 2:
            x += 0.9                                  # a breach
            continue
        p.box(x, -0.2, x + width, 0.2, 0, tall, skin)
        x += width
    return p


def ruin(rng, w=9.0, d=7.0, high=2.8, skin=None):
    """The roofless shell of a masonry building, a doorway in two sides and breaches in the others."""
    p = Piece()
    skin = skin or rng.choice(PLASTER[1:])
    for axis, at, a, b, door in ((0, -d / 2, -w / 2, w / 2, 0.0), (0, d / 2, -w / 2, w / 2, w / 5),
                                 (2, -w / 2, -d / 2, d / 2, None), (2, w / 2, -d / 2, d / 2, -d / 6)):
        x = a
        while x < b - 0.05:
            width = min(rng.uniform(1.2, 2.2), b - x)
            if door is not None and x < door + 0.7 and x + width > door - 0.7:
                if x < door - 0.7:
                    width = door - 0.7 - x
                else:
                    x = door + 0.7
                    continue
            tall = high * rng.choice((0.4, 0.7, 1.0, 1.0, 1.0))
            if width > 0.1:
                box = (x, at - 0.2, x + width, at + 0.2) if axis == 0 else (at - 0.2, x, at + 0.2, x + width)
                p.box(*box, 0, tall, skin)
            x += width
    return p


def column(rng, high=None, skin=None):
    p = Piece()
    skin = skin or PLASTER[1]
    top = high or rng.choice((1.1, 2.0, 3.2))
    p.box(-0.45, -0.45, 0.45, 0.45, 0, 0.35, STONES, scale=(1.2, 1.2))
    p.box(-0.3, -0.3, 0.3, 0.3, 0.35, top, skin)
    return p


def logstack(rng, length=4.5, rows=3):
    """Felled trunks piled up: cover too high to see over when standing close."""
    p = Piece()
    for row in range(rows):
        count = rows - row
        for k in range(count):
            z = (k - (count - 1) / 2) * 0.62
            y = 0.3 + row * 0.52
            end = length / 2 - rng.uniform(0, 0.35)
            p.tube([(-end, y, z), (0, y, z), (end, y, z)], [0.3, 0.3, 0.3], BARK)
    p.block(-length / 2, -0.31 * rows, length / 2, 0.31 * rows, 0, 0.3 + rows * 0.52)
    return p


def stump(rng):
    p = Piece()
    r = rng.uniform(0.25, 0.45)
    p.tube([(0, 0, 0), (0, rng.uniform(0.35, 0.7), 0)], [r * 1.2, r], BARK)
    p.block(-r, -r, r, r, 0, 0.5)
    return p


# --- props ---------------------------------------------------------------------------------------------
def _crate(p, x, z, size, y=0.0, high=None, yaw=0.0, texture=CRATE):
    h = high or size
    m = p.mesh(texture)
    half = size / 2
    corners = [(x + geom.turn(a, b, yaw)[0], z + geom.turn(a, b, yaw)[1])
               for a, b in ((-half, -half), (half, -half), (half, half), (-half, half))]
    for i in range(4):
        (ax, az), (bx, bz) = corners[i], corners[(i + 1) % 4]
        out = ((ax + bx) / 2 - x, 0, (az + bz) / 2 - z)
        m.poly([(ax, y, az), (bx, y, bz), (bx, y + h, bz), (ax, y + h, az)], [(0, .5), (.5, .5), (.5, 0), (0, 0)], out)
    m.poly([(c[0], y + h, c[1]) for c in corners], [(.5, .5), (1, .5), (1, 0), (.5, 0)], (0, 1, 0))
    p.solids.append(geom.Solid(x, z, half, half, y, y + h, yaw))


def crates(rng):
    p = Piece()
    _crate(p, -0.45, 0, 0.9, yaw=rng.uniform(-0.2, 0.2))
    _crate(p, 0.55, rng.uniform(-0.15, 0.15), 0.85, yaw=rng.uniform(-0.3, 0.3))
    if rng.random() < 0.75:
        _crate(p, -0.3, 0.05, 0.7, y=0.9, yaw=rng.uniform(-0.5, 0.5))
    return p


def _drum(p, x, z, texture=DRUM, r=0.32, h=0.92):
    m = p.mesh(texture)
    n = 9
    ring = [(x + r * math.cos(math.tau * i / n), z + r * math.sin(math.tau * i / n)) for i in range(n + 1)]
    for i in range(n):
        (ax, az), (bx, bz) = ring[i], ring[i + 1]
        out = ((ax + bx) / 2 - x, 0, (az + bz) / 2 - z)
        u0, u1 = 0.6 * i / n, 0.6 * (i + 1) / n
        m.poly([(ax, 0, az), (bx, 0, bz), (bx, h, bz), (ax, h, az)], [(u0, 1), (u1, 1), (u1, 0), (u0, 0)], out)
    m.poly([(a, h, b) for a, b in ring[:n]],
           [(0.82 + 0.16 * math.cos(math.tau * i / n), 0.2 + 0.16 * math.sin(math.tau * i / n)) for i in range(n)],
           (0, 1, 0))
    p.block(x - r, z - r, x + r, z + r, 0, h)


def drums(rng):
    p = Piece()
    for x, z in rng.sample([(-0.34, 0), (0.34, 0.05), (0, 0.62), (0.7, 0.66)], rng.randint(2, 4)):
        _drum(p, x, z)
    return p


def tyres(rng):
    p = Piece()
    for x, z, n in ((0, 0, rng.randint(2, 4)), (0.85, rng.uniform(-0.2, 0.2), rng.randint(0, 2))):
        for k in range(n):
            y = k * 0.24
            p.tube([(x, y, z), (x, y + 0.22, z)], [0.42, 0.42], RUBBER, sides=10, scale=(0.9, 0.5))
        if n:
            p.block(x - 0.42, z - 0.42, x + 0.42, z + 0.42, 0, n * 0.24)
    return p


def pallets(rng):
    p = Piece()
    wood = rng.choice(PLANKS)
    for k in range(rng.randint(2, 6)):
        y = k * 0.16
        for z in (-0.55, -0.05, 0.45):
            p.box(-0.6, z, 0.6, z + 0.1, y, y + 0.1, wood, scale=(1.2, 0.5), solid=False)
        for x in (-0.6, -0.3, 0.0, 0.3, 0.48):
            p.box(x, -0.55, x + 0.12, 0.55, y + 0.1, y + 0.14, wood, scale=(0.5, 0.5), solid=False)
    top = max(v[1] for m in p.meshes.values() for v in m.verts)
    p.block(-0.6, -0.55, 0.6, 0.55, 0, top)
    return p


def table(rng):
    p = Piece()
    wood = rng.choice(PLANKS)
    p.box(-0.8, -0.45, 0.8, 0.45, 0.74, 0.82, wood, scale=(1.4, 1.0), solid=False, bottom=True)
    for x in (-0.72, 0.64):
        for z in (-0.38, 0.3):
            p.box(x, z, x + 0.08, z + 0.08, 0, 0.74, wood, scale=(0.4, 1.0), solid=False)
    for z in (-0.95, 0.72):
        p.box(-0.75, z, 0.75, z + 0.25, 0.4, 0.46, wood, scale=(1.4, 0.5), solid=False, bottom=True)
        for x in (-0.68, 0.6):
            p.box(x, z + 0.04, x + 0.08, z + 0.2, 0, 0.4, wood, scale=(0.4, 0.6), solid=False)
    p.block(-0.8, -0.45, 0.8, 0.45, 0, 0.82)
    return p


def woodpile(rng):
    p = Piece()
    for row, count in enumerate((6, 5, 4)):
        for i in range(count):
            x = -0.9 + row * 0.16 + i * 0.34
            r = rng.uniform(0.13, 0.17)
            p.tube([(x, 0.15 + row * 0.27, -0.6), (x, 0.15 + row * 0.27, 0.6)], [r, r], BARK, sides=6, scale=(0.8, 1.2))
    p.block(-1.05, -0.6, 1.0, 0.6, 0, 0.85)
    return p


def washing(rng):
    p = Piece()
    for x in (-2.0, 2.0):
        p.box(x - 0.05, -0.05, x + 0.05, 0.05, 0, 2.0, PLANKS[0], scale=(0.4, 2.0))
    p.box(-2.0, -0.01, 2.0, 0.01, 1.86, 1.89, PLANKS[1], solid=False)
    x = -1.8
    while x < 1.5:
        w, drop = rng.uniform(0.4, 0.8), rng.uniform(0.5, 1.0)
        q = [(x, 1.87 - drop, 0.02), (x + w, 1.87 - drop, 0.02), (x + w, 1.87, 0), (x, 1.87, 0)]
        u = rng.uniform(0, 0.5)
        for face in (1, -1):
            p.mesh(rng.choice(CLOTH[:2])).poly(q, [(u, 1), (u + 0.4, 1), (u + 0.4, 0.4), (u, 0.4)], (0, 0, face))
        x += w + rng.uniform(0.08, 0.3)
    return p


def campfire(rng):
    p = Piece()
    for i in range(9):
        a = math.tau * i / 9
        _rock(p, rng, 0.55 * math.cos(a), 0.55 * math.sin(a), 0.16, 0.13, 0.16, texture=STONES)
    for i in range(4):
        a = math.tau * i / 4 + 0.4
        p.tube([(0.42 * math.cos(a), 0.06, 0.42 * math.sin(a)), (0, 0.3, 0)], [0.07, 0.05], BARK, sides=5)
    p.block(-0.6, -0.6, 0.6, 0.6, 0, 0.5)
    return p


# --- vehicles and containers ---------------------------------------------------------------------------
def container(rng):
    p = Piece()
    skin = rng.choice(CONTAINERS)
    m = p.mesh(skin)
    x0, x1, z0, z1, h = -1.2, 1.2, -3.0, 3.0, 2.5
    # the pictures hold the long side on top and the end below
    for x, sign in ((x0, -1), (x1, 1)):
        m.poly([(x, 0, z0), (x, 0, z1), (x, h, z1), (x, h, z0)], [(0, .5), (1, .5), (1, 0), (0, 0)], (sign, 0, 0))
    for z, sign in ((z0, -1), (z1, 1)):
        m.poly([(x0, 0, z), (x1, 0, z), (x1, h, z), (x0, h, z)], [(0, 1), (.5, 1), (.5, .5), (0, .5)], (0, 0, sign))
    m.poly([(x0, h, z0), (x1, h, z0), (x1, h, z1), (x0, h, z1)], [(0, 0), (0, .5), (1, .5), (1, 0)], (0, 1, 0))
    p.block(x0, z0, x1, z1, 0, h)
    return p


def _wheel(p, x, z, r=0.45, w=0.3):
    p.tube([(x - w / 2, r, z), (x + w / 2, r, z)], [r, r], RUBBER, sides=10, scale=(0.9, 0.5))
    n = 10
    for side, sign in ((x - w / 2, -1), (x + w / 2, 1)):
        p.mesh(TIN[1]).poly([(side + sign * 0.005, r + r * 0.55 * math.sin(math.tau * i / n),
                              z + r * 0.55 * math.cos(math.tau * i / n)) for i in range(n)],
                            [(.5 + .3 * math.cos(math.tau * i / n), .5 + .3 * math.sin(math.tau * i / n))
                             for i in range(n)], (sign, 0, 0))


def _slab(p, profile, half, texture, scale=1.6):
    """A body shaped by its side view: profile [(z, y)] going round, extruded to +-half in x."""
    m = p.mesh(texture)
    for i, (z, y) in enumerate(profile):
        z2, y2 = profile[(i + 1) % len(profile)]
        cz = sum(q[0] for q in profile) / len(profile)
        cy = sum(q[1] for q in profile) / len(profile)
        out = np.array((0.0, z2 - z, -(y2 - y)))
        out = np.array((0.0, -(z2 - z), y2 - y))
        if np.dot(out, (0.0, (y + y2) / 2 - cy, (z + z2) / 2 - cz)) < 0:
            out = -out
        length = math.dist((z, y), (z2, y2))
        m.poly([(-half, y, z), (half, y, z), (half, y2, z2), (-half, y2, z2)],
               [(0, 0), (2 * half / scale, 0), (2 * half / scale, length / scale), (0, length / scale)], out)
    for x, sign in ((-half, -1), (half, 1)):
        m.poly([(x, y, z) for z, y in profile], [(z / scale, -y / scale) for z, y in profile], (sign, 0, 0))


def pickup(rng):
    p = Piece()
    paint = rng.choice(TIN)
    _slab(p, [(-2.3, 0.55), (2.3, 0.55), (2.3, 1.05), (1.35, 1.2), (-2.3, 1.2)], 0.9, paint)
    _slab(p, [(-0.35, 1.2), (1.35, 1.2), (0.95, 1.95), (-0.35, 1.95)], 0.86, paint)
    q = [(-0.74, 1.3, 1.34), (0.74, 1.3, 1.34), (0.7, 1.85, 1.04), (-0.7, 1.85, 1.04)]
    p.mesh('glass').poly(q, [(0, 1), (1, 1), (1, 0), (0, 0)], (0, 0.4, 1))
    for x in (-0.9, 0.9):
        p.box(x - 0.05, -2.3, x + 0.05, -0.45, 1.2, 1.55, paint, solid=False)
    p.box(-0.9, -2.33, 0.9, -2.23, 1.2, 1.55, paint, solid=False)
    for x in (-0.92, 0.92):
        for z in (-1.45, 1.45):
            _wheel(p, x, z)
    p.block(-1.0, -2.35, 1.0, 2.35, 0, 1.4)
    p.block(-0.9, -0.35, 0.9, 1.35, 1.4, 1.95)
    return p


def truck(rng):
    p = Piece()
    paint = rng.choice(TIN)
    _slab(p, [(1.2, 0.8), (3.3, 0.8), (3.3, 1.65), (2.55, 1.75), (2.35, 2.55), (1.2, 2.55)], 1.1, paint)
    q = [(-0.95, 1.8, 2.58), (0.95, 1.8, 2.58), (0.95, 2.45, 2.42), (-0.95, 2.45, 2.42)]
    p.mesh('glass').poly(q, [(0, 1), (1, 1), (1, 0), (0, 0)], (0, 0.25, 1))
    p.box(-1.2, -3.4, 1.2, 1.05, 0.95, 1.15, PLANKS[1], solid=False, bottom=True)
    for x in (-1.2, 1.12):
        p.box(x, -3.4, x + 0.08, 1.05, 1.15, 1.75, PLANKS[0], solid=False)
    p.box(-1.2, -3.4, 1.2, -3.32, 1.15, 1.75, PLANKS[0], solid=False)
    if rng.random() < 0.6:
        arch = [(-1.2, 1.75), (-1.1, 2.45), (-0.6, 2.85), (0.6, 2.85), (1.1, 2.45), (1.2, 1.75)]
        m = p.mesh(CLOTH[1], 1)
        for i in range(len(arch) - 1):
            (ax, ay), (bx, by) = arch[i], arch[i + 1]
            quad = [(ax, ay, -3.3), (bx, by, -3.3), (bx, by, 0.95), (ax, ay, 0.95)]
            out = ((ax + bx) / 2, (ay + by) / 2 - 1.6, 0)
            for way in (out, tuple(-v for v in out)):
                m.poly(quad, [(i / 5, 0), ((i + 1) / 5, 0), ((i + 1) / 5, 2), (i / 5, 2)], way)
    for x in (-1.1, 1.1):
        for z in (-2.5, -1.3, 2.5):
            _wheel(p, x, z, 0.55, 0.36)
    p.block(-1.3, -3.45, 1.3, 3.35, 0, 1.8)
    p.block(-1.1, 1.2, 1.1, 2.6, 1.8, 2.55)
    return p


# --- what layout files can name ------------------------------------------------------------------------
CATALOGUE = {
    'buildings': [shack, house, block_house, longhouse],
    'structures': [stall, watchtower, well, container],
    'walls': [plank_fence, tin_fence, stone_wall, sandbags, ruin_wall],
    'ruins': [ruin, column, logstack, stump],
    'rocks': [boulder, rock_cluster, pebbles],
    'plants': [jungle_tree, palm, banana, bush, grass_tuft, log],
    'props': [crates, drums, tyres, pallets, table, woodpile, washing, campfire],
    'vehicles': [pickup, truck],
}
ASSETS = {f.__name__: f for group in CATALOGUE.values() for f in group}
ASSETS.update({name: gamevehicles.vehicle(model) for name, model in gamevehicles.MODELS.items()})
