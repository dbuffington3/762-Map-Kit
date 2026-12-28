"""The strategic map's travel graph, WorldINI\\TerrainPaths.grf.

The file is a list of points; every point holds, for every other point, the cost of going there in a straight
line (-1000 where the line crosses water or a wall of mountains) and a second number for how exposed that trip
is.  In the game's own file a paved road costs about 15 per world unit and open country about 200, so the game's
path finder follows the roads by itself.  Built here from the same table as the picture.
"""
import heapq
import math
import struct

import numpy as np
from PIL import Image

import worldmap_draw as draw

WORLD = 500.0
CELL = 0.5                                  # raster cell in world units
N = int(WORLD / CELL)
BLOCKED = -1000.0
STEP = 500.0 / 1024                         # the game's points sit on this grid
COST = {'roads': 15.0, 'ferries': 30.0, 'tracks': 60.0}
SEEN = {'roads': 225.0, 'ferries': 150.0, 'tracks': 170.0}


def _down(mask):
    im = Image.fromarray((np.clip(mask, 0, 1) * 255).astype(np.uint8), 'L').resize((N, N), Image.BOX)
    return np.asarray(im, np.float32) / 255


def rasters(t):
    """(cost per unit, or -1 where nobody can go; exposure per unit)."""
    water = _down(np.maximum((t['sea'] | t['lakes']).astype(np.float32), (t['rivers'] > .5).astype(np.float32)))
    height = np.asarray(Image.fromarray(t['height'], 'F').resize((N, N), Image.BOX), np.float32)
    cost = np.full((N, N), 195.0, np.float32)
    seen = np.full((N, N), 105.0, np.float32)
    hill = height > .18
    cost[hill], seen[hill] = 230.0, 70.0
    cost[height > .72] = -1
    cost[water > .5] = -1
    for key in ('tracks', 'ferries', 'roads'):              # later ones win; they also bridge water
        lane = draw.line_mask(t['lines'][key], 2.6 / CELL, N) > .5
        cost[lane], seen[lane] = COST[key], SEEN[key]
    return cost, seen


def _simplify(line, tol):
    if len(line) < 3:
        return line
    a, b = np.array(line[0]), np.array(line[-1])
    ab = b - a
    p = np.array(line[1:-1]) - a
    length = max(np.hypot(*ab), 1e-6)
    off = np.abs(p[:, 0] * ab[1] - p[:, 1] * ab[0]) / length
    k = int(off.argmax())
    if off[k] <= tol:
        return [line[0], line[-1]]
    return _simplify(line[:k + 2], tol)[:-1] + _simplify(line[k + 1:], tol)


def _way_points(line, anchors, tol, longest):
    """Points along a wiggled line: every table point, every bend, and no stretch longer than `longest`."""
    cuts = [0]
    for a in anchors[1:-1]:
        cuts.append(min(range(len(line)), key=lambda k: math.dist(line[k], a)))
    cuts.append(len(line) - 1)
    out = [line[0]]
    for i, j in zip(cuts, cuts[1:]):
        kept = _simplify(line[i:j + 1], tol)
        for a, b in zip(kept, kept[1:]):
            n = max(1, math.ceil(math.dist(a, b) / longest))
            out += [(a[0] + (b[0] - a[0]) * s / n, a[1] + (b[1] - a[1]) * s / n) for s in range(1, n + 1)]
    return out


def _snap(p):
    return (round(min(max(p[0], 6.8), 495.1) / STEP) * STEP, round(min(max(p[1], 5.9), 494.1) / STEP) * STEP)


def nodes(table, t, cost, total=400, seed=1):
    def passable(p):
        return cost[int(p[1] / CELL), int(p[0] / CELL)] >= 0

    out = []

    def add(p, near):
        p = _snap(p)
        if passable(p) and all(math.dist(p, q) >= near for q in out):
            out.append(p)

    for key, tol, longest, near in (('roads', 1.0, 30.0, 4.0), ('tracks', 1.1, 34.0, 4.5), ('ferries', 1.0, 34.0, 3.0)):
        for item, line in zip(table.get(key, []), t['lines'][key]):
            for p in _way_points(line, item, tol, longest):
                if 0 <= p[0] <= WORLD and 0 <= p[1] <= WORLD:
                    add(p, near)
    for place in table.get('places', []) + table.get('sites', []) + table.get('towns', []):
        add(place['at'], 8.0)
    rng = np.random.default_rng(seed)
    total = max(total, len(out) + 100)          # never so road-heavy that open country has no points
    for spacing in (24.0, 19.0, 15.0, 11.0):
        for _ in range(12000):
            if len(out) >= total:
                return out
            add(tuple(rng.uniform(7, 493, 2)), spacing)
    return out


def costs(points, cost, seen):
    """The two n x n tables."""
    pts = np.array(points, np.float32)
    n = len(points)
    weight, vis = np.zeros((n, n), np.float32), np.zeros((n, n), np.float32)
    for i in range(n - 1):
        d = pts[i + 1:] - pts[i]
        length = np.hypot(d[:, 0], d[:, 1])
        count = np.ceil(length / .4).astype(np.int64) + 1
        owner = np.repeat(np.arange(len(d)), count)
        first = np.repeat(np.cumsum(count) - count, count)
        f = (np.arange(count.sum()) - first + .5) / count[owner]
        xy = pts[i] + d[owner] * f[:, None]
        ix = np.clip((xy[:, 0] / CELL).astype(np.int64), 0, N - 1)
        iy = np.clip((xy[:, 1] / CELL).astype(np.int64), 0, N - 1)
        c, s = cost[iy, ix], seen[iy, ix]
        mean_c = np.bincount(owner, np.where(c < 0, 0, c), len(d)) / count
        wall = np.bincount(owner, c < 0, len(d)) > 0
        weight[i, i + 1:] = np.where(wall, BLOCKED, mean_c * length)
        vis[i, i + 1:] = np.bincount(owner, s, len(d)) / count * length
    weight += weight.T
    vis += vis.T
    return weight, vis


def dijkstra(weight, start):
    best = np.full(len(weight), np.inf)
    best[start] = 0
    came = np.full(len(weight), -1)
    queue = [(0.0, start)]
    while queue:
        d, i = heapq.heappop(queue)
        if d > best[i]:
            continue
        nd = np.where(weight[i] > 0, d + weight[i], np.inf)
        for j in np.nonzero(nd < best - 1e-3)[0]:
            best[j], came[j] = nd[j], i
            heapq.heappush(queue, (float(nd[j]), int(j)))
    return best, came


def pack(points, weight, vis):
    def text(s):
        return bytes((1, len(s))) + s.encode('ascii')

    def number(i):
        return b'\x04' + struct.pack('<i', i)

    def floats(a):
        out = np.empty(len(a), dtype=[('t', 'u1'), ('v', '<f4')])
        out['t'], out['v'] = 8, a
        return out.tobytes()

    out = [text('VerticesNum:'), number(len(points))]
    for i, p in enumerate(points):
        out += [text('Vertex:'), number(i), text('Pos:'), floats(np.array(p, np.float32)),
                text('PassWeights:'), floats(weight[i]), text('VisWeights:'), floats(vis[i])]
    return b''.join(out)


def parse(data):
    """(points, weight, vis) of a TerrainPaths.grf."""
    at = 0

    def token():
        nonlocal at
        kind = data[at]
        if kind == 1:
            size = data[at + 1]
            value = data[at + 2:at + 2 + size].decode('ascii')
            at += 2 + size
        else:
            value = struct.unpack_from('<i' if kind == 4 else '<f', data, at + 1)[0]
            at += 5
        return value

    token()
    n = token()
    points = []
    weight, vis = np.zeros((n, n), np.float32), np.zeros((n, n), np.float32)
    record = np.dtype([('t', 'u1'), ('v', '<f4')])
    for i in range(n):
        token(), token(), token()
        points.append((token(), token()))
        for table in (weight, vis):
            token()
            table[i] = np.frombuffer(data, record, n, at)['v']
            at += 5 * n
    return points, weight, vis


def build(table, t):
    """The file's bytes and a short report."""
    cost, seen = rasters(t)
    points = nodes(table, t, cost, seed=table.get('seed', 1))
    weight, vis = costs(points, cost, seen)
    best, _ = dijkstra(weight, 0)
    lost = [i for i in range(len(points)) if not np.isfinite(best[i])]
    if lost:                                    # points cut off by water or mountains only confuse the game
        keep = [i for i in range(len(points)) if i not in set(lost)]
        points = [points[i] for i in keep]
        weight, vis = weight[np.ix_(keep, keep)], vis[np.ix_(keep, keep)]

    def node(at):
        return min(range(len(points)), key=lambda k: math.dist(points[k], at))

    far = [p['id'] + ' ' + p['name'] for p in table.get('places', [])
           if math.dist(points[node(p['at'])], p['at']) > 12]
    return pack(points, weight, vis), {'points': points, 'weight': weight, 'vis': vis, 'node': node,
                                       'dropped': len(lost), 'unreached_places': far}
