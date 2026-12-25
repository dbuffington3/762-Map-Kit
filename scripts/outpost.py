"""An original building: a two-room roadside outpost with its own textures and walking points.

Nothing here is copied from the game.  write_textures(folder) makes the .dds files; build(cx, cz, ground, ...)
returns level records, solid triangles and the walking points for make_test_level.py.
"""
import math, os, random, struct
import gamemodels

# the part of a texture's name before "@..." is what tells the game the material (bullets, footsteps)
OUTSIDE, INSIDE = 'wall_stone@mk_stucco', 'wall_stone@mk_cream'
PLANKS, ROOF, TIMBER = 'floor_wood@mk_planks', 'roof_metal@mk_iron', 'wall_wood@mk_timber'


# ---------------------------------------------------------------- textures
def _noise(size, cell, rng):
    n = size // cell
    g = [[rng.random() for _ in range(n)] for _ in range(n)]
    out = []
    for y in range(size):
        fy = y / cell; j = int(fy) % n; ty = fy - int(fy); a, b = g[j], g[(j + 1) % n]
        row = []
        for x in range(size):
            fx = x / cell; i = int(fx) % n; tx = fx - int(fx); k = (i + 1) % n
            row.append((a[i] * (1 - tx) + a[k] * tx) * (1 - ty) + (b[i] * (1 - tx) + b[k] * tx) * ty)
        out.append(row)
    return out


def _paint(size, seed, pixel):
    rng = random.Random(seed)
    coarse, fine, grain = _noise(size, 64, rng), _noise(size, 8, rng), _noise(size, 2, rng)
    return [[tuple(max(0, min(255, int(v))) for v in pixel(x, y, coarse[y][x], fine[y][x], grain[y][x]))
             for x in range(size)] for y in range(size)]


def _mix(a, b, t):
    return tuple(p + (q - p) * t for p, q in zip(a, b))


def _textures(size=256):
    def stucco(x, y, c, f, g):
        base = (196, 188, 168)
        if y > size * 0.68:                                   # painted lower band, chipped along its top edge
            base = (62, 112, 116) if y > size * 0.70 + (f - 0.5) * 22 else (150, 140, 122)
        shade = (c - 0.5) * 44 + (f - 0.5) * 26 + (g - 0.5) * 18
        damp = max(0.0, (y / size - 0.86) * 5) * (0.5 + c)     # splashed earth at the foot
        return _mix(tuple(v + shade for v in base), (105, 82, 58), min(0.75, damp))

    def cream(x, y, c, f, g):
        shade = (c - 0.5) * 30 + (f - 0.5) * 20 + (g - 0.5) * 14
        base = (150, 134, 104) if y < size * 0.72 else (104, 84, 62)
        return tuple(v + shade for v in base)

    def planks(x, y, c, f, g):
        board = x * 8 // size
        joint = x % (size // 8) < 2 or (y + board * 97) % size < 2
        tone = ((board * 37) % 11 - 5) * 4 + (c - 0.5) * 20 + math.sin(y * 0.11 + f * 9 + board) * 9 + (g - 0.5) * 16
        return (40, 28, 18) if joint else (122 + tone, 88 + tone, 56 + tone * 0.7)

    def iron(x, y, c, f, g):
        ridge = math.cos(x * math.tau * 16 / size)
        rust = max(0.0, min(1.0, (c * 0.7 + f * 0.5 - 0.55) * 3))
        metal = _mix((122, 128, 130), (130, 66, 34), rust)
        lap = -30 if y % (size // 2) < 3 else 0
        return tuple(v + ridge * 30 + (g - 0.5) * 22 + lap for v in metal)

    def timber(x, y, c, f, g):
        w = size // 8
        frame = x < w or x >= size - w or y < w or y >= size - w or abs(x - y) < w // 2
        tone = math.sin((x if not frame else y) * 0.23 + f * 8) * 10 + (c - 0.5) * 22 + (g - 0.5) * 16
        base = (112, 76, 44) if frame else (146, 106, 64)
        edge = -40 if (abs(x - y) == w // 2 or x in (w, size - w) or y in (w, size - w)) else 0
        return tuple(v + tone + edge for v in base)

    return {OUTSIDE: _paint(size, 1, stucco), INSIDE: _paint(size, 2, cream), PLANKS: _paint(size, 3, planks),
            ROOF: _paint(size, 4, iron), TIMBER: _paint(size, 5, timber)}


def _dds(image):
    """Uncompressed 32-bit DDS with its smaller copies."""
    levels = [image]
    while len(levels[-1]) > 1:
        a = levels[-1]
        h = len(a) // 2
        levels.append([[tuple(sum(a[2 * y + j][2 * x + i][k] for i in (0, 1) for j in (0, 1)) // 4 for k in range(3))
                        for x in range(h)] for y in range(h)])
    size = len(image)
    head = struct.pack('<4s7I44x8I5I', b'DDS ', 124, 0x2100F, size, size, size * 4, 0, len(levels),
                       32, 0x40, 0, 32, 0xff0000, 0xff00, 0xff, 0, 0x401008, 0, 0, 0, 0)
    return head + b''.join(bytes((b, g, r, 255)[k] for row in a for r, g, b in row for k in range(4)) for a in levels)


def write_textures(folder):
    os.makedirs(folder, exist_ok=True)
    paths = []
    for name, image in _textures().items():
        paths.append(os.path.join(folder, name + '.dds'))
        with open(paths[-1], 'wb') as f:
            f.write(_dds(image))
    return paths


# ---------------------------------------------------------------- geometry
class Mesh:
    def __init__(self):
        self.verts, self.faces, self.uvs = [], [], []

    def poly(self, corners, uvs, out):
        """A flat polygon seen from the side `out` points to."""
        a, b, c = corners[:3]
        e, f = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
        n = (e[1] * f[2] - e[2] * f[1], e[2] * f[0] - e[0] * f[2], e[0] * f[1] - e[1] * f[0])
        if sum(n[i] * out[i] for i in range(3)) < 0:
            corners, uvs = corners[::-1], uvs[::-1]
        first = len(self.verts)
        self.verts += corners
        self.uvs += uvs
        self.faces += [(first, first + k, first + k + 1) for k in range(1, len(corners) - 1)]


def box(lo, hi, pick, scale=(3.0, 3.2), base=0.0):
    """Six faces; pick(axis, sign) gives the Mesh a face goes into (or None to leave it out).
    Upright faces map v from the height above `base`, so painted bands stay level from piece to piece."""
    for axis in range(3):
        for sign in (-1, 1):
            mesh = pick(axis, sign)
            if mesh is None:
                continue
            u, v = [k for k in range(3) if k != axis]
            quad = []
            for p, q in ((0, 0), (1, 0), (1, 1), (0, 1)):
                point = [0.0, 0.0, 0.0]
                point[axis] = hi[axis] if sign > 0 else lo[axis]
                point[u], point[v] = (hi if p else lo)[u], (hi if q else lo)[v]
                quad.append(tuple(point))
            if axis == 1:
                uvs = [(p[0] / scale[0], p[2] / scale[0]) for p in quad]
            else:
                uvs = [(p[2 - axis] / scale[0], 1 - (p[1] - base) / scale[1]) for p in quad]
            out = [0, 0, 0]
            out[axis] = sign
            mesh.poly(quad, uvs, out)


HIGH, THICK = 3.2, 0.3
HALF_X, HALF_Z = 5.0, 3.5
DOOR, SILL, HEAD = 2.3, 1.0, 2.2

# (axis the wall runs along, its position on the other axis, from, to, openings (from, to, bottom, top),
#  which side of it is outdoors: -1, +1, or 0 for a wall between rooms)
WALLS = [
    (0, -HALF_Z, -HALF_X - THICK / 2, HALF_X + THICK / 2, [(-3.6, -2.4, SILL, HEAD), (-0.8, 0.8, 0, DOOR), (2.9, 4.1, SILL, HEAD)], -1),
    (0, HALF_Z, -HALF_X - THICK / 2, HALF_X + THICK / 2, [(-3.0, -1.8, SILL, HEAD), (2.6, 4.2, 0, DOOR)], 1),
    (2, -HALF_X, -HALF_Z + THICK / 2, HALF_Z - THICK / 2, [(-0.6, 0.6, SILL, HEAD)], -1),
    (2, HALF_X, -HALF_Z + THICK / 2, HALF_Z - THICK / 2, [(-0.6, 0.6, SILL, HEAD)], 1),
    (2, 2.0, -HALF_Z + THICK / 2, HALF_Z - THICK / 2, [(-0.8, 0.8, 0, DOOR)], 0),
]
# crates and a counter: (x0, z0, x1, z1, height), inside the building if |x| < HALF_X and |z| < HALF_Z
BLOCKS = [(-4.6, 1.3, -1.6, 2.0, 1.1), (3.3, -2.6, 4.5, -1.4, 1.2), (6.6, -1.2, 7.8, 1.2, 1.2),
          (-8.0, -4.5, -6.8, -3.3, 1.2)]


def _wall_boxes():
    """(lo, hi, wall) for every solid piece of the walls, around the openings."""
    for wall in WALLS:
        axis, at, a, b, openings, _ = wall
        pieces, start = [], a
        for o0, o1, bottom, top in openings:
            pieces.append((start, o0, 0, HIGH))
            if bottom > 0:
                pieces.append((o0, o1, 0, bottom))
            pieces.append((o0, o1, top, HIGH))
            start = o1
        pieces.append((start, b, 0, HIGH))
        for p0, p1, y0, y1 in pieces:
            lo, hi = [0, y0, 0], [0, y1, 0]
            lo[axis], hi[axis] = p0, p1
            lo[2 - axis], hi[2 - axis] = at - THICK / 2, at + THICK / 2
            yield lo, hi, wall


def _meshes():
    """{(floor, indoors, texture): Mesh}, in building coordinates."""
    out = {}
    get = lambda floor, inner, texture: out.setdefault((floor, inner, texture), Mesh())
    for lo, hi, (axis, at, a, b, openings, outdoors) in _wall_boxes():
        def pick(face_axis, sign, lo=lo, hi=hi, axis=axis, outdoors=outdoors):
            if face_axis == 2 - axis:                          # the two broad faces
                return get(1, False, OUTSIDE) if sign == outdoors else get(1, False, INSIDE)
            return get(1, False, TIMBER)                        # jambs, sills, ends
        box(lo, hi, pick)
    for axis, at, a, b, openings, outdoors in WALLS:            # wooden surrounds, both sides
        for o0, o1, bottom, top in openings:
            trim = [(o0 - 0.1, o0, bottom, top), (o1, o1 + 0.1, bottom, top), (o0 - 0.1, o1 + 0.1, top, top + 0.1)]
            if bottom > 0:
                trim.append((o0 - 0.15, o1 + 0.15, bottom - 0.1, bottom))
            for p0, p1, y0, y1 in trim:
                lo, hi = [0, y0, 0], [0, y1, 0]
                lo[axis], hi[axis] = p0, p1
                lo[2 - axis], hi[2 - axis] = at - THICK / 2 - 0.05, at + THICK / 2 + 0.05
                box(lo, hi, lambda *_: get(1, False, TIMBER), (1.0, 1.0))
    floor = get(1, False, PLANKS)
    x, z = HALF_X - THICK / 2, HALF_Z - THICK / 2
    floor.poly([(-x, 0.03, -z), (x, 0.03, -z), (x, 0.03, z), (-x, 0.03, z)],
               [(-x / 3, -z / 3), (x / 3, -z / 3), (x / 3, z / 3), (-x / 3, z / 3)], (0, 1, 0))
    # one patch hidden under the floor keeps the building known to the game as one that can be entered
    get(1, True, PLANKS).poly([(-1, 0.01, -1), (1, 0.01, -1), (1, 0.01, 1), (-1, 0.01, 1)],
                              [(0, 0), (1, 0), (1, 1), (0, 1)], (0, 1, 0))
    for x0, z0, x1, z1, h in BLOCKS:
        indoors = abs(x0) < HALF_X and abs(z0) < HALF_Z
        for axis in range(3):
            for sign in (-1, 1):
                if axis == 1 and sign < 0:
                    continue
                u, v = [k for k in range(3) if k != axis]
                lo, hi = (x0, 0.0, z0), (x1, h, z1)
                quad = []
                for p, q in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    point = [0, 0, 0]
                    point[axis] = hi[axis] if sign > 0 else lo[axis]
                    point[u], point[v] = (hi if p else lo)[u], (hi if q else lo)[v]
                    quad.append(tuple(point))
                outward = [0, 0, 0]
                outward[axis] = sign
                get(1, False, TIMBER).poly(quad, [(0, 0), (1, 0), (1, 1), (0, 1)], outward)
    # a low corrugated roof with its ridge along x, over the walls and a little beyond
    over, eave, ridge = 0.5, HIGH, HIGH + 1.3
    x, z = HALF_X + over, HALF_Z + over
    for side in (-1, 1):
        quad = [(-x, eave, side * z), (x, eave, side * z), (x, ridge, 0), (-x, ridge, 0)]
        uvs = [(-x / 2, 2), (x / 2, 2), (x / 2, 0), (-x / 2, 0)]
        get(2, False, ROOF).poly(quad, uvs, (0, 1, side))
        get(2, False, ROOF).poly([(p[0], p[1] - 0.06, p[2]) for p in quad], uvs, (0, -1, -side))
    for side in (-1, 1):                                        # gable ends
        gx = side * HALF_X
        tri = [(gx, HIGH, -HALF_Z), (gx, HIGH, HALF_Z), (gx, ridge - 0.17, 0)]
        uvs = [(-HALF_Z / 3, 0.5), (HALF_Z / 3, 0.5), (0, 0.1)]
        get(2, False, OUTSIDE).poly(tri, uvs, (side, 0, 0))
        get(2, False, OUTSIDE).poly(tri, uvs, (-side, 0, 0))
    return out


# ---------------------------------------------------------------- walking points
def _covers():
    """(x, z, away from the wall, along the wall towards where one can lean out), measured from the shipped
    levels: the point stands just short of the edge, about 0.6 off the face."""
    out = []

    def face(axis, at, normal, a, b, ends):
        """A straight face from a to b along `axis`, at `at` on the other axis, looking along `normal`.
        ends: [(position along it, direction to open space)]."""
        def add(along, towards, off=0.55):
            p = [0.0, 0.0]
            k = 0 if axis == 0 else 1
            p[k], p[1 - k] = along, at + normal * off
            n1, n2 = [0, 0], [0, 0]
            n1[1 - k], n2[k] = normal, towards
            out.append((p[0], p[1], (n1[0], n1[1]), (n2[0], n2[1])))
        for edge, towards in ends:
            add(edge - towards * 0.03, towards, 0.14)
        s = a + 1.1
        while s < b - 1.0:                                      # ordinary cover along the face
            if min(abs(s - e) for e, _ in ends) > 0.7:
                add(s, min(ends, key=lambda e: abs(s - e[0]))[1])
            s += 1.0

    for axis, at, a, b, openings, outdoors in WALLS:
        for side in (-1, 1):
            if outdoors and side == outdoors:
                lo, hi = a, b
                if axis == 2:                                   # side walls reach the outer corners
                    lo, hi = -HALF_Z - THICK / 2, HALF_Z + THICK / 2
                ends = [(lo, -1), (hi, 1)]
            else:
                lo, hi = max(a, -HALF_X + THICK / 2) if axis == 0 else a, min(b, HALF_X - THICK / 2) if axis == 0 else b
                ends = []
            for o0, o1, _, _ in openings:
                ends += [(o0, 1), (o1, -1)]
            face(axis, at + side * THICK / 2, side, lo, hi, ends)
    # inside each doorway, against the jamb: the second turn, from the door into the room
    for axis, at, a, b, openings, _ in WALLS:
        for o0, o1, bottom, _ in openings:
            if bottom > 0:
                continue
            for edge, towards in ((o0, 1), (o1, -1)):
                for side in (-1, 1):
                    p, n1, n2 = [0.0, 0.0], [0, 0], [0, 0]
                    k = 0 if axis == 0 else 1
                    p[k], p[1 - k] = edge + towards * 0.14, at + side * (THICK / 2 - 0.03)
                    n1[k], n2[1 - k] = towards, side
                    out.append((p[0], p[1], tuple(n1), tuple(n2)))
    for x0, z0, x1, z1, _ in BLOCKS:
        face(0, z0, -1, x0, x1, [(x0, -1), (x1, 1)])
        face(0, z1, 1, x0, x1, [(x0, -1), (x1, 1)])
        face(2, x0, -1, z0, z1, [(z0, -1), (z1, 1)])
        face(2, x1, 1, z0, z1, [(z0, -1), (z1, 1)])
    return out


def build(cx, cz, ground, group, number, solid_test, comp):
    """Returns (geom records, phys records, solid triangles, (rectangle indoors, building number), cover points).

    group: index for the level's GroupStart nesting; number: "Building <number> INNER"; comp: "comp <n>"."""
    move = lambda p: (p[0] + cx, p[1] + ground, p[2] + cz)
    records, solid = [], []
    for k, ((floor, inner, texture), mesh) in enumerate(sorted(_meshes().items())):
        verts = [move(p) for p in mesh.verts]
        name = 'EO3000Outpost%d' % k
        words = 'comp %d level %d%s SELF_ILLUMINATION' % (comp, floor, ' Building %d INNER' % number if inner else '')
        records.append({'group': (group, floor), 'prefix': words, 'middle': '', 'name': name,
                        'mesh': gamemodels._mesh_text(name, verts, mesh.faces, mesh.uvs, texture + '.tga')})
        solid += [tuple(verts[i] for i in f) for f in mesh.faces]
    room = (cx - HALF_X, cz - HALF_Z, cx + HALF_X, cz + HALF_Z)
    covers = []
    for x, z, n1, n2 in _covers():
        p = (round(x + cx, 3), round(z + cz, 3))
        if not solid_test(solid, p, 0.05):                             # not inside another wall or crate
            indoors = abs(x) < HALF_X and abs(z) < HALF_Z
            covers.append((p, struct.pack('<6f', n1[0], 0, n1[1], n2[0], 0, n2[1]), number if indoors else 0))
    return records, [dict(r) for r in records], solid, (room, number), covers
