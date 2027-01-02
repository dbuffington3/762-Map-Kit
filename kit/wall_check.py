"""Can anyone walk through a wall?  Looks at every wall, partition, window, fence and prop of a map, both ways.

python kit/wall_check.py <layout.json> ... [--jobs 4] [--roofs] [--quick]      builds the sources in a temporary folder
python kit/wall_check.py --installed <map name> ... [--game <dir>]   reads the levels in the game (read only)

Exit 1 when a link runs through something, a roof stays on, a building with a door cannot be entered
or a deck, stair or walkable roof cannot be got to.  Moves through a wall are
listed but fail no map: they come from the game's own sampling (docs/URBAN.md, doors and window glass).  A fighter moves in two ways (read from HLA.exe), and each has its own test:
  links   the stored links between walking points (MARKS.CP).  The game never tests these against the walls: one that
          runs through a wall is a hole in it.  Every link is tested, to and from every point;
  moves   a straight walk from where he is, or to his first point and from his last.  The game samples the floor along
          the way and tests the upright faces near each sample; the same test is made here on random pairs of spots on
          either side of the walls of every building you can go into.  Each pair is tried in both directions.
Nothing is compiled or installed.  Doors are left out: they are meant to be walked through.
"""
import argparse
import collections
import concurrent.futures
import contextlib
import io
import json
import math
import os
import random
import re
import struct
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(HERE, '..', 'scripts'), HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import walk

HALF, LOW, TOP = 0.2, 0.34, 1.75        # the body the game sweeps along a straight walk
CELL = 2.0
PAIRS = 40                              # wall-crossing pairs of spots tried at each building


class Solid:
    """The triangles of a map, and the game's own test of a straight walk of under 20 m (HLA.exe 617ba0)."""

    def __init__(self, tris):
        t = np.asarray(tris, float)
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        size = np.linalg.norm(n, axis=1)
        keep = size > 1e-9
        self.t, self.n = t[keep], n[keep] / size[keep, None]
        self.up = np.abs(self.n[:, 1])
        self.cells = collections.defaultdict(list)
        lo = np.floor(self.t[:, :, [0, 2]].min(1) / CELL).astype(int)
        hi = np.floor(self.t[:, :, [0, 2]].max(1) / CELL).astype(int)
        for k in range(len(self.t)):
            for i in range(lo[k, 0], hi[k, 0] + 1):
                for j in range(lo[k, 1], hi[k, 1] + 1):
                    self.cells[i, j].append(k)

    def near(self, p, q):
        found = set()
        for i in range(int((min(p[0], q[0]) - 0.5) // CELL), int((max(p[0], q[0]) + 0.5) // CELL) + 1):
            for j in range(int((min(p[2], q[2]) - 0.5) // CELL), int((max(p[2], q[2]) + 0.5) // CELL) + 1):
                found.update(self.cells.get((i, j), ()))
        return np.array(sorted(found), int)

    def floors(self, x, z):
        """Heights of everything one could stand on at (x, z)."""
        k = np.array([i for i in self.cells.get((int(x // CELL), int(z // CELL)), ()) if self.up[i] > 0.7071], int)
        if not len(k):
            return np.array([])
        a, b, c = self.t[k, 0], self.t[k, 1], self.t[k, 2]
        d = (b[:, 0] - a[:, 0]) * (c[:, 2] - a[:, 2]) - (c[:, 0] - a[:, 0]) * (b[:, 2] - a[:, 2])
        u = ((x - a[:, 0]) * (c[:, 2] - a[:, 2]) - (c[:, 0] - a[:, 0]) * (z - a[:, 2])) / d
        v = ((b[:, 0] - a[:, 0]) * (z - a[:, 2]) - (x - a[:, 0]) * (b[:, 2] - a[:, 2])) / d
        on = (u >= -1e-5) & (v >= -1e-5) & (u + v <= 1.00001)
        return (a[:, 1] + u * (b[:, 1] - a[:, 1]) + v * (c[:, 1] - a[:, 1]))[on]

    def touches(self, ids, a, b, low):
        """Does the body, swept from feet a to feet b, touch any of these triangles?"""
        if not len(ids):
            return False
        t, n = self.t[ids], self.n[ids]
        a, b = np.asarray(a), np.asarray(b)
        mid, d = (a + b) / 2 + [0, (low + TOP) / 2, 0], b - a
        size, high = np.linalg.norm(d), (TOP - low) / 2
        u = d / size if size > 1e-6 else np.array([1.0, 0, 0])
        w = np.array([-u[2], 0, u[0]])
        w = w / (np.linalg.norm(w) or 1)
        axes = np.array([u, np.cross(w, u), w])
        ext = np.array([(size / 2 if k == 0 else 0) + (abs(axes[k][0]) + abs(axes[k][2])) * HALF + abs(axes[k][1]) * high
                        for k in range(3)])
        p = (t - mid) @ axes.T
        hit = ((p.min(1) <= ext) & (p.max(1) >= -ext)).all(1)
        flat = n @ axes.T
        hit &= np.abs((p[:, 0] * flat).sum(1)) <= np.abs(flat) @ ext
        for i in range(3):
            edge = p[:, (i + 1) % 3] - p[:, i]
            for k in range(3):
                across = np.cross(np.eye(3)[k], edge)
                q, r = np.einsum('ijk,ik->ij', p, across), np.abs(across) @ ext
                hit &= (q.min(1) <= r + 1e-9) & (q.max(1) >= -r - 1e-9)
        return bool(hit.any())

    def walks(self, start, goal):
        """Does the game let a man walk straight from start to goal?  It works from the goal backwards."""
        s, g = np.array(start, float), np.array(goal, float)
        flat = math.hypot(s[0] - g[0], s[2] - g[2])
        if flat < 0.05:
            return True
        n, step = (40, flat / 39) if flat / 39 >= 0.5 else (max(2, int(flat * 2 + 1)), flat / max(1, int(flat * 2)))
        ids = self.near(s, g)
        if not len(ids):
            return False
        wall, steep = ids[self.up[ids] <= 0.866], ids[self.up[ids] <= 0.7071]
        first, second = self.t[steep, 0], self.t[steep, 1]      # a face is filed by where its first edge is crossed
        dz, dx = second[:, 2] - first[:, 2], first[:, 0] - second[:, 0]
        with np.errstate(all='ignore'):
            f = ((second[:, 2] - s[2]) * dx + (second[:, 0] - s[0]) * dz) / ((g[0] - s[0]) * dz + (g[2] - s[2]) * dx)
            slot = np.where(f <= 1, np.minimum(np.ceil((1 - f) * flat / step) + 2, 39), -1)
        slot = np.nan_to_num(slot, nan=-1, posinf=-1, neginf=-1).astype(int)

        def blocked(a, b, faces):
            run, rise = math.hypot(b[0] - a[0], b[2] - a[2]), abs(b[1] - a[1])
            if rise > 0.4 and run < rise:
                return True
            return self.touches(faces, a, b, LOW + (0.3 if run > 0.1 and rise / run > 0.325 else 0))
        way = (s - g) * [1, 0, 1] / flat * step
        probe, top, heights, last, prev, slope, turned = g.copy(), g[1] + TOP + 0.1, [], g.copy(), g.copy(), 0.0, 0
        for i in range(n):
            y = self.floors(probe[0], probe[2])
            y = y[(y <= top) & (y >= top - TOP - 0.5)]
            if not len(y):
                return False
            here = np.array([probe[0], y.max(), probe[2]])
            heights.append(here[1])
            probe, top = (s.copy(), s[1] + TOP + 0.1) if i == n - 2 else (probe + way, here[1] + TOP + 0.1)
            if i == 1:
                slope, prev = heights[1] - heights[0], here
            elif i > 1:
                if turned != i - 1 and blocked(last, prev, steep[slot == i]):    # never looked at just after a turn
                    return False
                change = heights[i] - heights[i - 1]
                if step * 0.035 < abs(change - slope):
                    if turned != i - 1:
                        turned, last = i, prev
                    slope = change
                prev = here
        end = np.array([prev[0], s[1], prev[2]])
        return not blocked(last, end, wall)


def _source_marks(path):
    """(points, links) of the marks.cp build.py writes."""
    with open(path, 'rb') as f:
        m = f.read()
    count, = struct.unpack_from('<i', m, 4)
    points = [struct.unpack_from('<3f', m, 8 + 48 * k) for k in range(count)]
    o = 8 + 48 * count
    groups, = struct.unpack_from('<i', m, o)
    o += 4
    links = [[] for _ in points]
    for _ in range(groups):
        k, many = struct.unpack_from('<ii', m, o)
        o += 8
        for _ in range(many):
            other, named, pairs = struct.unpack_from('<iBi', m, o)
            o += 9 + 8 * pairs + 5
            links[k].append(other)
    assert o == len(m), 'marks.cp: %d bytes left' % (len(m) - o)
    return points, links


def built(path, quick=False):
    """(points, links, [(what, triangles)], building boxes, placed pieces, records) of a layout, as build.py makes it."""
    import build
    kept, real = {}, build.records

    def records(placed, *rest):
        out = real(placed, *rest)
        kept['placed'], kept['records'] = placed, out[0]
        return out
    build.records = records
    makers = build.own_textures.MAKERS
    painted = dict(makers)
    if quick:                                       # the pictures take most of a build, and no check here looks at them
        from PIL import Image
        blank = io.BytesIO()
        Image.new('RGBA', (64, 64), (128, 128, 128, 255)).save(blank, 'TGA')
        for name in makers:
            makers[name] = blank.getvalue
    try:
        with tempfile.TemporaryDirectory() as work, contextlib.redirect_stdout(io.StringIO()) as said:
            if quick:
                with open(path, encoding='utf-8') as f:
                    layout = json.load(f)
                layout['clutter'] = 0
                path = os.path.join(work, os.path.basename(path))
                with open(path, 'w', encoding='utf-8') as f:
                    json.dump(layout, f)
            build.build(path, work)
            marks = next(os.path.join(d, f) for d, _, files in os.walk(work) for f in files if f.lower() == 'marks.cp')
            points, links = _source_marks(marks)
    finally:
        build.records = real
        makers.update(painted)
    move = (build.CX, build.GROUND, build.CZ)
    points = [tuple(p[i] - move[i] for i in range(3)) for p in points]
    solid = []
    for r in kept['records']:
        if not (r['leaf'] or r['far'] or 'open' in r):
            v = r['shape'].verts
            solid.append((r['name'], [tuple(tuple(v[i]) for i in face) for face in r['shape'].faces]))
    boxes = [p.footprint for p in kept['placed'] if p.building and p.footprint]
    lost = re.search(r'cannot be entered: (.*)', said.getvalue())
    houses = [p for p in kept['placed'] if p.building]      # one without a door is meant to be shut
    shut = [n for n in map(int, re.findall(r'\d+', lost.group(1) if lost else '')) if houses[n - 1].doors]
    bare = []                                       # catwalks, flights and roofs made for walking that nobody can get to
    for p in kept['placed']:
        for a, b, wide in p.decks:
            size = math.dist(a, b) or 1e-9
            for spot in points:
                t = sum((v - o) * (e - o) for v, o, e in zip(spot, a, b)) / size ** 2
                if -0.1 < t < 1.1 and math.dist(spot, [o + (e - o) * t for o, e in zip(a, b)]) < wide / 2 + 0.3:
                    break
            else:
                bare.append(tuple(round(float(o + e) / 2, 1) for o, e in zip(a, b)))
    kept['bare'] = bare
    return points, links, solid, boxes, kept, str(shut) if shut else 'none' if lost else '?'


def installed(game, name):
    import azp
    import cpfile
    import maps
    base = os.path.join(game, 'Data', 'Media.pack', name)
    level = azp.Azp(base + '.azp')
    marks, groups, _ = cpfile.read(level.read('MARKS.CP'))
    points, links = [p[0][:3] for p in marks], [[] for _ in marks]
    for k, near in groups:
        links[k] = [n[0] for n in near]
    with open(base + '_phys.mesh', 'rb') as f:
        data = f.read()
    meshes, solid, boxes = iter(maps.meshes(data)), [], {}
    for line in level.read('PHYSICSGEOM\\INDEX.S3P').decode('cp1251', 'replace').splitlines():
        for _ in re.findall(r'\bm\d+\.mesh', line):
            m = next(meshes)
            label = (re.findall(r'"([^"]*)"\s+coord', line) or ['?'])[0]
            if ' DOOR' in ' ' + line or re.search('CamBox|GridEdge|EO5000|Leaf|Door', label):
                continue
            v = np.array([struct.unpack_from('<3f', data, m['vo'] + i * m['stride']) for i in range(m['nv'])])
            many = (m['ao'] - m['io']) // (12 if m['wide'] else 6) * 3
            t = v[np.frombuffer(data, '<u4' if m['wide'] else '<u2', many, m['io']).reshape(-1, 3)]
            solid.append((label, [tuple(map(tuple, f)) for f in t.tolist()]))
            group = re.search(r'comp\s+(\d+)\s+level\s+1\b', line)
            if group and len(v):
                b = boxes.get(group.group(1), (9e9, 9e9, -9e9, -9e9))
                boxes[group.group(1)] = (min(b[0], v[:, 0].min()), min(b[1], v[:, 2].min()),
                                         max(b[2], v[:, 0].max()), max(b[3], v[:, 2].max()))
    return points, links, solid, list(boxes.values())


def through(points, links, solid):
    """[(what, from, to)] of the links that run through something upright."""
    names = [name for name, tris in solid for _ in tris]
    tris = [t for _, ts in solid for t in ts]
    bad = sorted((k, n) for k, n in walk.wall_links(points, links, tris, 0.0) if k < n)
    if not bad:
        return []
    owner = collections.defaultdict(list)           # which thing it was: only to say so
    for t, name in zip(tris, names):
        owner[name].append(t)
    boxes = {name: (min(p[0] for t in ts for p in t), min(p[2] for t in ts for p in t),
                    max(p[0] for t in ts for p in t), max(p[2] for t in ts for p in t)) for name, ts in owner.items() if ts}
    out = []
    for k, n in bad:
        p, q = points[k], points[n]
        near = [name for name, b in boxes.items() if max(p[0], q[0]) >= b[0] and min(p[0], q[0]) <= b[2]
                and max(p[2], q[2]) >= b[1] and min(p[2], q[2]) <= b[3]]
        near.sort(key=lambda s: 'House' not in s)
        what = next((name for name in near if walk.wall_links([p, q], [[1], [0]], owner[name], 0.0)),
                    near[0] if near else '?')               # where two things meet neither of them stops it alone
        out.append((what, p, q))
    return out


def moves(solid, boxes, seed=1, pairs=PAIRS):
    """(how many were tried, [(from, to)] let through a wall)."""
    tris = [t for _, ts in solid for t in ts]
    world, rng = Solid(tris), random.Random(seed)
    tried, bad = 0, []
    for x0, z0, x1, z1 in boxes:
        close = world.near((x0 - 8, 0, z0 - 8), (x1 + 8, 0, z1 + 8))
        walls = [tuple(map(tuple, t)) for t in world.t[close[world.up[close] < 0.3]].tolist()]
        floor = min((min(p[1] for p in t) for t in walls if x0 <= t[0][0] <= x1 and z0 <= t[0][2] <= z1), default=0.0)
        spots = []
        for _ in range(pairs * 30):
            x, z = rng.uniform(x0 - 6, x1 + 6), rng.uniform(z0 - 6, z1 + 6)
            y = world.floors(x, z)
            y = y[(y > floor - 1.5) & (y < floor + 1.2)]
            if len(y):
                spots.append((x, float(y.max()), z))
        couples = []
        for a in spots[:pairs * 10]:
            b = rng.choice(spots)
            if 0.5 < math.dist(a, b) < 19.0:
                couples.append((a, b))
        points = [p for c in couples for p in c]
        links = [[k ^ 1] for k in range(len(points))]
        for k, n in sorted(walk.wall_links(points, links, walls, 0.0))[:pairs * 2]:      # both ways round
            tried += 1
            if world.walks(points[k], points[n]):
                bad.append((points[k], points[n]))
    return tried, bad


def check(path, game=None, roofs=False, quick=False):
    lost = roof = bare = None
    if game:
        points, links, solid, boxes = installed(game, path)
    else:
        points, links, solid, boxes, kept, lost = built(path, quick)
        bare = kept['bare']
        if roofs:
            import roof_check
            roof = roof_check.examine(path, kept['placed'], [r for r in kept['records'] if not r['leaf']])[1]
    tried, bad = moves(solid, boxes)
    return len(points), sum(map(len, links)) // 2, through(points, links, solid), tried, bad, lost, roof, bare


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('maps', nargs='+')
    ap.add_argument('--installed', action='store_true', help='the names are levels in the game')
    ap.add_argument('--game', help='default: see kit/settings.py')
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--roofs', action='store_true', help='kit/roof_check.py on the same build')
    ap.add_argument('--quick', action='store_true', help='no ground clutter, blank pictures: much faster, same walls')
    args = ap.parse_args()
    game = None
    if args.installed:
        import settings
        game = settings.need(args.game, 'game')
    else:
        args.maps = [p for p in args.maps if 'place' in json.load(open(p, encoding='utf-8'))]
    failed = 0
    with concurrent.futures.ProcessPoolExecutor(args.jobs) as pool:
        jobs = {pool.submit(check, p, game, args.roofs, args.quick): p for p in args.maps}
        for job in concurrent.futures.as_completed(jobs):
            name = os.path.splitext(os.path.basename(jobs[job]))[0]
            try:
                points, links, holes, tried, bad, lost, roof, bare = job.result()
            except Exception as e:
                print('%-24s ERROR %s' % (name, repr(e)[:160]), flush=True)
                failed += 1
                continue
            failed += bool(holes or roof or bare or lost not in (None, 'none'))
            kinds = collections.Counter(re.sub(r'\d+', '', w) for w, p, q in holes)
            print('%-24s %6d links, %4d through something %s; %5d moves tried, %d through a wall%s%s' % (
                name, links, len(holes), dict(kinds.most_common(5)) if holes else '', tried, len(bad),
                ('; not enterable: ' + lost if lost else '') +
                ('; DECKS OUT OF REACH %d %s' % (len(bare), bare[:8]) if bare else ''), '; ROOF STAYS ON %s' % (roof,) if roof else ''), flush=True)
            for w, p, q in [h for h in holes if 'House' in h[0]][:6]:
                print('    link  %-18s (%.2f, %.2f) - (%.2f, %.2f)' % (w, p[0], p[2], q[0], q[2]), flush=True)
            for p, q in bad[:4]:
                print('    move  (%.2f, %.2f) to (%.2f, %.2f)' % (p[0], p[2], q[0], q[2]), flush=True)
    print('%d map(s) fail' % failed)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
