"""Write a level source folder for the 7.62 level compiler: a flat floor, a camera box, optional
buildings, trees and rocks copied from a
shipped level, and a walking grid that goes around them.

usage: make_test_level.py <srcdir> [floor texture] [size] [height] [objects centre x] [centre z] [shipped level]

<shipped level> is a path without extension, e.g. "...\\Data\\Media.pack\\ForestCamp". What is copied from it is
game content: keep the output local.
"""
import math, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gamemodels, outpost, autocorners

# optional 3rd argument: edge length of a floor centred on the origin (a full sector is 512)
SIZE = float(sys.argv[3]) if len(sys.argv) > 3 else 40.0
STEPS = max(10, int(SIZE / 8))
LOW = -SIZE / 2 if len(sys.argv) > 3 else 0.0
HEIGHT = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0     # optional floor height
TEXTURE = sys.argv[2] if len(sys.argv) > 2 else 'ground_sand_j03.tga'


# shipped terrain is many small objects: cut a big floor into tiles of about 32 units
TILES = max(1, int(SIZE // 32))


def x_mesh(name, ti=0, tj=0):
    """One tile of the floor, ti-th along x and tj-th along z."""
    span = SIZE / TILES
    cells = max(1, int(round(span / 8))) if TILES > 1 else STEPS
    n = cells + 1
    x0, z0 = LOW + ti * span, LOW + tj * span
    verts = [(x0 + span * i / cells, HEIGHT, z0 + span * j / cells) for i in range(n) for j in range(n)]
    faces = []
    for i in range(cells):
        for j in range(cells):
            a, b, c, d = i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j
            faces += [(a, b, c), (a, c, d)]          # clockwise seen from above (left-handed, Y up)
    uvs = [(x / 8, z / 8) for x, _, z in verts]

    def rows(data):
        return ',\n'.join(''.join('%.6f;' % v for v in r) for r in data) + ';'
    polys = ',\n'.join('3;%d,%d,%d;' % f for f in faces) + ';'
    return '\n'.join([
        'xof 0302txt 0032', '',
        'Mesh %s {' % name, '%d;' % len(verts), rows(verts), '%d;' % len(faces), polys,
        ' MeshNormals {', '%d;' % len(verts), rows([(0, 1, 0)] * len(verts)), '%d;' % len(faces), polys, ' }',
        ' MeshTextureCoords {', '%d;' % len(uvs), rows(uvs), ' }',
        ' MeshMaterialList {', '1;', '%d;' % len(faces), ',\n'.join('0' for _ in faces) + ';',
        '  Material {', '1;1;1;1;;', '10;', '0;0;0;;', '0;0;0;;',
        '   TextureFilename { "%s"; }' % TEXTURE, '  }', ' }', '}', ''])


def camera_box(name, top):
    """Closed box, faces turned inward, that the camera has to stay inside. Flagged
    LEVELCAMPHYS in the physics index; without one the first camera move goes to -1e6."""
    hi = LOW + SIZE
    y0, y1 = HEIGHT - 1, HEIGHT + top
    v = [(x, y, z) for x in (LOW, hi) for y in (y0, y1) for z in (LOW, hi)]     # index = 4x + 2y + z
    quads = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    centre = (LOW + SIZE / 2, (y0 + y1) / 2, LOW + SIZE / 2)
    faces, normals = [], []
    for q in quads:
        for tri in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
            a, b, c = (v[i] for i in tri)
            e, f = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
            n = (e[1] * f[2] - e[2] * f[1], e[2] * f[0] - e[0] * f[2], e[0] * f[1] - e[1] * f[0])
            inward = sum(n[i] * (centre[i] - a[i]) for i in range(3)) > 0
            # same winding rule as the floor, whose cross product points at the side it is seen from
            faces.append(tri if inward else (tri[0], tri[2], tri[1]))
            length = sum(x * x for x in n) ** 0.5
            normals.append(tuple((x if inward else -x) / length for x in n))
    def rows(data):
        return ',\n'.join(''.join('%.6f;' % x for x in r) for r in data) + ';'
    polys = ',\n'.join('3;%d,%d,%d;' % f for f in faces) + ';'
    npolys = ',\n'.join('3;%d,%d,%d;' % (i, i, i) for i in range(len(faces))) + ';'
    return '\n'.join([
        'xof 0302txt 0032', '',
        'Mesh %s {' % name, '%d;' % len(v), rows(v), '%d;' % len(faces), polys,
        ' MeshNormals {', '%d;' % len(normals), rows(normals), '%d;' % len(faces), npolys, ' }',
        ' MeshTextureCoords {', '%d;' % len(v), rows([(0, 0)] * len(v)), ' }',
        ' MeshMaterialList {', '1;', '%d;' % len(faces), ',\n'.join('0' for _ in faces) + ';',
        '  Material {', '1;1;1;1;;', '10;', '0;0;0;;', '0;0;0;;',
        '   TextureFilename { "%s"; }' % TEXTURE, '  }', ' }', '}', ''])


def flat(triangle, low, high):
    """The part of a triangle between two heights, seen from above, as a polygon of (x, z)."""
    poly = list(triangle)
    for level, keep in ((low, 1), (high, -1)):
        out = []
        for i, p in enumerate(poly):
            q = poly[(i + 1) % len(poly)]
            inside, other = (p[1] - level) * keep >= 0, (q[1] - level) * keep >= 0
            if inside:
                out.append(p)
            if inside != other:
                t = (level - p[1]) / (q[1] - p[1])
                out.append(tuple(p[k] + t * (q[k] - p[k]) for k in range(3)))
        poly = out
        if not poly:
            break
    return [(p[0], p[2]) for p in poly]


def point_segment(p, a, b):
    dx, dz = b[0] - a[0], b[1] - a[1]
    long = dx * dx + dz * dz
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / long)) if long else 0.0
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dz)


def cut(a, b, c, d):
    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0


def near(a, b, poly, gap):
    """Does the walk a-b (a point when a == b) come within gap of the polygon?"""
    edges = [(poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly))]
    for c, d in edges:
        if a != b and cut(a, b, c, d):
            return True
        if min(point_segment(a, c, d), point_segment(b, c, d), point_segment(c, a, b)) < gap:
            return True
    turns = [(d[0] - c[0]) * (a[1] - c[1]) - (d[1] - c[1]) * (a[0] - c[0]) for c, d in edges]
    area = sum(c[0] * d[1] - d[0] * c[1] for c, d in edges)
    return abs(area) > 1e-3 and (all(t > 0 for t in turns) or all(t < 0 for t in turns))


class Obstacles:
    CELL = 4.0

    def __init__(self, solid, height):
        self.cells = {}
        for triangle in solid:
            poly = flat(triangle, height + 0.45, height + 1.7)      # what stands in a walker's way
            if poly:
                for cell in self.over([p[0] for p in poly], [p[1] for p in poly]):
                    self.cells.setdefault(cell, []).append(poly)

    def over(self, xs, zs):
        c = self.CELL
        return [(i, j) for i in range(int((min(xs) - 1) // c), int((max(xs) + 1) // c) + 1)
                for j in range(int((min(zs) - 1) // c), int((max(zs) + 1) // c) + 1)]

    def hit(self, a, b, gap):
        return any(near(a, b, poly, gap) for cell in self.over((a[0], b[0]), (a[1], b[1]))
                   for poly in self.cells.get(cell, ()))


def marks_cp(span, height, obstacles, centre, fine=44, grafts=(), rooms=(), covers=()):
    """Control points linked to their neighbours: every 1 unit within `fine` of the objects, every 2
    elsewhere, minus those inside an object and links that would cross one.

    Per point: position, two normals (zero: no cover), building id, animated-name link (-1),
    4 cover flags. Then one group per point: index, neighbour count, and per neighbour
    index, named byte, door-blocker count, visibility-record count, flag byte."""
    half = int(span / 2)
    cx, cz = (2 * round(v / 2) for v in centre) if centre else (0, 0)
    where = {}
    for x in range(-half, half + 1):
        for z in range(-half, half + 1):
            close = centre and abs(x - cx) <= fine and abs(z - cz) <= fine
            if any(r[0] <= x <= r[2] and r[1] <= z <= r[3] for r, _, _ in grafts):
                continue                                    # the copied points cover this ground
            if (close or (x % 2 == 0 and z % 2 == 0)) and not obstacles.hit((x, z), (x, z), 0.35):
                where[x, z] = len(where)
    links = [[] for _ in where]
    for (x, z), k in where.items():
        for di, dj in ((1, -1), (1, 0), (1, 1), (0, 1)):
            for step in (1, 2):
                other = (x + di * step, z + dj * step)
                if other in where:
                    if not obstacles.hit((x, z), other, 0.3):
                        links[k].append(where[other])
                        links[where[other]].append(k)
                    break
    flat = struct.pack('<6f', -0.0, 0.0, -0.0, -0.0, 0.0, -0.0)
    # flags as the shipped levels have them: open ground 01000100, against cover 01010101
    indoors = lambda x, z: next((n for (x0, z0, x1, z1), n in rooms if x0 < x < x1 and z0 < z < z1), 0)
    points = [((x, height, z), flat, indoors(x, z), bytes((1, 0, 1, 0))) for x, z in where]
    links = [[(j, 0) for j in n] for n in links]
    grid = dict(where)
    for rect, copied, copied_links in grafts:
        first = len(points)
        points += copied
        links += [[(first + j, f) for j, f in copied_links.get(i, [])] for i in range(len(copied))]
        # stitch the copied patch to the grid around it, at ground level only
        for i, (p, _, _, _) in enumerate(copied):
            edge = min(p[0] - rect[0], rect[2] - p[0], p[2] - rect[1], rect[3] - p[2])
            if abs(p[1] - height) > 0.6 or edge > 1.0:
                continue
            for x in range(int(p[0]) - 3, int(p[0]) + 4):
                for z in range(int(p[2]) - 3, int(p[2]) + 4):
                    k = grid.get((x, z))
                    if k is not None and math.dist((x, z), (p[0], p[2])) <= 2.4 and not obstacles.hit((x, z), (p[0], p[2]), 0.3):
                        links[first + i].append((k, 0))
                        links[k].append((first + i, 0))
    placed = []
    for (px, pz), normals, building in covers:
        k = len(points)
        points.append(((px, height, pz), normals, building, bytes((1, 1, 1, 1))))
        links.append([])
        near = [(grid[x, z], (x, z)) for x in range(int(px) - 3, int(px) + 4) for z in range(int(pz) - 3, int(pz) + 4)
                if (x, z) in grid] + placed
        for j, q in near:
            if math.dist(q, (px, pz)) <= 2.2 and not obstacles.hit(q, (px, pz), 0.08):
                links[k].append((j, 0))
                links[j].append((k, 0))
        placed.append((k, (px, pz)))
    if covers:
        print('  new cover points: %d, without any link %d, indoors %d' % (
            len(placed), sum(not links[k] for k, _ in placed), sum(bool(points[k][2]) for k, _ in placed)))
    out = [struct.pack('<fi', -1.0, len(points))]
    for position, normals, building, flags in points:
        out.append(struct.pack('<3f', *position) + normals + struct.pack('<ii', building, -1) + flags)
    out.append(struct.pack('<i', len(points)))
    for k, neighbours in enumerate(links):
        out.append(struct.pack('<ii', k, len(neighbours)))
        out += [struct.pack('<iBiiB', j, 0, 0, 0, f) for j, f in neighbours]
    seen, todo = {0}, [0]
    while todo:
        for k, _ in links[todo.pop()]:
            if k not in seen:
                seen.add(k)
                todo.append(k)
    print('walking points: %d, %d reachable' % (len(points), len(seen)))
    for n, (_, copied, _) in enumerate(grafts):
        first = len(points) - sum(len(g[1]) for g in grafts[n:])
        upstairs = [first + i for i, p in enumerate(copied) if p[0][1] > height + 2]
        inside = [first + i for i, p in enumerate(copied) if p[2]]
        print('  copied patch %d: %d points, %d reachable; indoors %d (%d reachable), upstairs %d (%d reachable)' % (
            n, len(copied), sum(first + i in seen for i in range(len(copied))), len(inside), len(seen & set(inside)),
            len(upstairs), len(seen & set(upstairs))))
    return b''.join(out)


def scenery(cx, cz):
    """(object number in Forest Camp, x, z): a small camp around (cx, cz)."""
    spots = [(191, -15, -11), (193, 13, -16), (194, -22, 8),          # three huts
             (192, 1, 8),                                              # tent camp
             (65, 24, 10), (190, -10, 22), (189, 8, -2), (286, 30, -6),     # trees
             (75, -30, -6), (116, 16, 24), (131, -4, -26), (108, 24, -28), (136, -28, 24),
             (196, -24, -22), (672, 34, 2),                             # palms
             (607, 22, -30), (610, -34, 16), (667, -4, 34),                  # leafy trees
             (181, 24, 26), (251, -6, -4), (267, 10, 16), (269, -16, -26),   # stones
             (310, -2, 30), (314, 8, 6)]                                # fallen logs
    return [(number, cx + dx, cz + dz) for number, dx, dz in spots]


def put(root, name, data):
    path = os.path.join(root, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data if isinstance(data, bytes) else data.replace('\n', '\r\n').encode('cp1251'))


root = sys.argv[1]
centre = (float(sys.argv[5]), float(sys.argv[6])) if len(sys.argv) > 6 else None
floor = [{'group': None, 'prefix': 'SELF_ILLUMINATION', 'middle': '', 'name': 'EO%dFloor' % k,
          'mesh': x_mesh('EO%dFloor' % k, i, j)}
         for k, (i, j) in enumerate((i, j) for i in range(TILES) for j in range(TILES))]
geom, phys, solid, grafts = [], [], [], []


def corner_report(what, tris, patch):
    added, doors, stranded = autocorners.augment(tris, patch[1], patch[2])
    print('  %s corners: %d turn points added (%d at doorways), %d with no room to stand' % (
        what, added, doors, len(stranded)))
    for x, y, z, n1, n2 in stranded:
        print('    no room: x %s height %s z %s facing %s leaning %s' % (x, y, z, n1, n2))
if len(sys.argv) > 7:                                   # a shipped level to copy objects from
    camp = gamemodels.Level(sys.argv[7])
    spots, rooms, moves = scenery(*centre), None, {}
    if len(sys.argv) > 8:                               # and one with a building you can go into
        town = gamemodels.Level(sys.argv[8])
        at = (centre[0] + 6, centre[1] + 22)            # the hotel: about 20 x 13
        spots = [s for s in spots if not (abs(s[1] - at[0]) < 14 and abs(s[2] - at[1]) < 11)]
        if len(sys.argv) > 9:                           # leave room for our own building
            spots = [s for s in spots if not (abs(s[1] - (centre[0] - 18)) < 12 and abs(s[2] - (centre[1] + 22)) < 10)]
        rooms = gamemodels.place(town, [(1200,) + at], HEIGHT, first_id=2000, first_building=3, inner=1, moves=moves)
        rooms = gamemodels.draw_always(rooms)
        grafts.append(gamemodels.graft(town, moves.pop(1200), 2.0, inner=1))
        corner_report('hotel', rooms[2], grafts[-1])
    geom, phys, solid = gamemodels.place(camp, spots, HEIGHT, moves=moves)
    for k, patch in enumerate(gamemodels.graft(camp, m, 1.0) for m in moves.values() if m[3]):
        grafts.append(patch)
        r = patch[0]
        around = [t for t in solid if any(r[0] <= v[0] <= r[2] and r[1] <= v[2] <= r[3] for v in t)]
        corner_report('hut %d' % (k + 1), around, patch)
    if rooms:
        geom, phys, solid = geom + rooms[0], phys + rooms[1], solid + rooms[2]
new_rooms, covers = [], []
if len(sys.argv) > 9:                                   # our own building
    at = (centre[0] - 18, centre[1] + 22)
    inside = lambda tris, p, r: Obstacles(tris, HEIGHT).hit(p, p, r)
    built = outpost.build(at[0], at[1], HEIGHT, 4, 2, inside, 4)
    geom, phys, solid = geom + built[0], phys + built[1], solid + built[2]
    new_rooms, covers = [built[3]], built[4]


def index(sub, records, extra=''):
    """Write the records and their meshes; records of one building are nested floor by floor."""
    lines, open_group = [], None
    for k, r in enumerate(records):
        g = r['group']
        if g != open_group:
            if open_group is not None:
                lines += ['GroupEnd'] + ([] if g and g[0] == open_group[0] else ['GroupEnd'])
            if g is not None:
                lines += ([] if open_group and g[0] == open_group[0] else ['GroupStart']) + ['GroupStart']
            open_group = g
        lines.append(' '.join(x for x in (r['prefix'], 'm%d.mesh' % k, r['middle'], '"%s"' % r['name']) if x)
                     + ' coord=0.0 0.0 0.0')
        put(root, os.path.join(sub, 'm%d.mesh' % k), r['mesh'])
    if open_group is not None:
        lines += ['GroupEnd', 'GroupEnd']
    put(root, os.path.join(sub, 'index.s3p'),
        'Version 3\n%d\n' % (len(records) + bool(extra)) + ''.join(x + '\n' for x in lines) + extra)


def floors(records):                                    # building records must be in floor order
    return sorted(records, key=lambda r: (r['group'] is not None, r['group'] or (0, 0)))


index('', floors(floor + geom))
phys = floors(floor + phys)
n = len(phys)
index('PhysicsGeom', phys, 'LEVELCAMPHYS NOCP m%d.mesh "EO%dCamBox" coord=0.0 0.0 0.0\n' % (n, n + 5000))
put(root, os.path.join('PhysicsGeom', 'm%d.mesh' % n), camera_box('EO%dCamBox' % (n + 5000), 60))

put(root, 'LevelBuild.cfg', 'ProcessSamples ' + '1 ' * 16 + '\n')
put(root, os.path.join('Spots', 'Spots.dir'), 'END\n')
put(root, 'Torch.ini', 'ALIF 2\nCount 0\n')
put(root, 'LMInfo', '\n')
put(root, 'StairEdges', 'END\n')
put(root, 'VirtualTris', 'END\n')
put(root, 'grass', 'Grass\nEndGrass\n')
# 240 units covers the area Forest Camp's own points use (about -90..90) and then some
put(root, 'marks.cp', marks_cp(min(SIZE, 240.0), HEIGHT, Obstacles(solid, HEIGHT), centre, grafts=grafts, rooms=new_rooms, covers=covers))
put(root, 'LMPInfo', b'')
