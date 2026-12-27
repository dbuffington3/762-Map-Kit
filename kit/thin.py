"""Fewer walking points and longer links, the way the game's own levels are laid out.

thin(points, links, world, half, doors) takes the dense grid from walk.grid and keeps: every turn point, the
points in doorways and (spaced) indoors, a point every few metres beside anything solid, and just enough in the
open that all ground stays in sight of one.  Then every two kept points with a clear straight walk between them
are linked, up to a number per point.
"""
import collections
import heapq
import math
import random

import numpy as np

import walk

CELL = 0.15                 # the raster the straight walks are checked on
REACH = 45.0                # longest link
MANY = 32                   # links a point asks for (it gets more when others ask for it)
OPEN, COVER, INDOORS = 10.0, 2.5, 1.5       # spacing: open ground, beside something solid, under a roof
SLOPE = 2.0                 # spacing on ground that is not level (banks, ramps, stairs of earth)
SAG = 0.15                  # furthest the ground may lie from a link's straight line
LOCAL, DETOUR = 14.0, 1.25  # no walk of up to LOCAL metres may get more than DETOUR times longer


class Raster:
    """Where one can stand, and how high the ground is, on a fine square grid."""

    def __init__(self, world, half):
        self.half, self.world = half, world
        self.n = n = int(2 * half / CELL) + 1
        axis = np.arange(n) * CELL - half
        coarse = np.arange(int(2 * half / 0.6) + 2) * 0.6 - half      # the ground, sampled and interpolated
        rows = np.array([[world.height(float(x), float(z)) for z in coarse] for x in coarse])
        across = np.array([np.interp(axis, coarse, row) for row in rows])
        self.height = np.array([np.interp(axis, coarse, col) for col in across.T], np.float32).T
        self.wide = np.zeros((n, n), bool)          # within 0.2 m of something solid
        self.near = np.zeros((n, n), bool)          # within 0.02 m
        for s in {s for solids in world.cells.values() for s in solids}:
            r = s.reach() + 0.3
            i0, i1 = max(0, int((s.cx - r + half) / CELL)), min(n, int((s.cx + r + half) / CELL) + 2)
            j0, j1 = max(0, int((s.cz - r + half) / CELL)), min(n, int((s.cz + r + half) / CELL) + 2)
            for i in range(i0, i1):
                for j in range(j0, j1):
                    h = self.height[i, j]
                    if s.y1 > h + 0.45 and s.y0 < h + 1.7 and s.near(float(axis[i]), float(axis[j]), 0.2):
                        self.wide[i, j] = True
                        self.near[i, j] |= s.near(float(axis[i]), float(axis[j]), 0.02)
        # ground too steep to walk: a step of more than 0.2 m in 0.25 m
        self.steep = np.zeros((n, n), bool)
        for axis_ in (0, 1):
            step = np.abs(np.diff(self.height, axis=axis_)) > 0.2 * CELL / 0.25
            if axis_:
                self.steep[:, :-1] |= step
            else:
                self.steep[:-1, :] |= step

    def at(self, p):
        return self.height[min(self.n - 1, max(0, int((p[0] + self.half) / CELL + 0.5))),
                           min(self.n - 1, max(0, int((p[1] + self.half) / CELL + 0.5)))]

    def clear(self, a, b):
        """Is the straight walk from a to b open, and level enough that a straight line follows the ground?"""
        length = math.dist(a, b)
        t = np.linspace(0.0, 1.0, max(2, int(length / CELL) + 1))
        i = np.clip(((a[0] + (b[0] - a[0]) * t + self.half) / CELL + 0.5).astype(int), 0, self.n - 1)
        j = np.clip(((a[1] + (b[1] - a[1]) * t + self.half) / CELL + 0.5).astype(int), 0, self.n - 1)
        ends = np.minimum(t, 1 - t) * length < 0.6          # turn points stand hard against their corner
        if (self.wide[i, j] & ~ends).any() or (self.near[i, j] & ends).any() or self.steep[i, j].any():
            return False
        h = self.height[i, j]
        if np.abs(h - (h[0] + (h[-1] - h[0]) * t)).max() >= 0.4:      # quick rejection on the raster
            return False
        # a walker may follow the straight line itself, so the real ground must lie close under all of it
        if self.world.steep(a, b):
            return False
        n = max(1, int(length / 0.4))
        first, last = self.world.height(*a), self.world.height(*b)
        return all(abs(self.world.height(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
                       - (first + (last - first) * k / n)) <= SAG for k in range(1, n))


class Buckets:
    def __init__(self, size):
        self.size, self.cells = size, collections.defaultdict(list)

    def add(self, k, x, z):
        self.cells[int(x // self.size), int(z // self.size)].append(k)

    def near(self, x, z, reach):
        for i in range(int((x - reach) // self.size), int((x + reach) // self.size) + 1):
            for j in range(int((z - reach) // self.size), int((z + reach) // self.size) + 1):
                yield from self.cells.get((i, j), ())


def walks(where, links, start, limit):
    """Shortest walking distance from start to every point within limit, and the way there."""
    best, came, todo = {start: 0.0}, {}, [(0.0, start)]
    while todo:
        d, k = heapq.heappop(todo)
        if d > best[k]:
            continue
        for j in links[k]:
            e = d + math.dist(where[k], where[j])
            if e <= limit and e < best.get(j, limit + 1):
                best[j], came[j] = e, k
                heapq.heappush(todo, (e, j))
    return best, came


def restore_shortcuts(where, links, near, raster):
    """Wherever a short walk on the dense grid became a long way round, put that walk back, in as few links as
    its straight stretches allow."""
    mended = 0
    for k in sorted(near):
        dense, came = walks(where, links, k, LOCAL)
        sparse = None
        for j in sorted((j for j in dense if j in near and j != k), key=dense.get, reverse=True):
            if sparse is None:
                sparse = walks(where, near, k, LOCAL * DETOUR + 2)[0]
            if sparse.get(j, 1e9) <= dense[j] * DETOUR + 2:
                continue
            route = [j]
            while route[-1] != k:
                route.append(came[route[-1]])
            route.reverse()
            i = 0
            while i < len(route) - 1:
                far = next((f for f in range(len(route) - 1, i + 1, -1)
                            if raster.clear(where[route[i]], where[route[f]])), i + 1)
                near.setdefault(route[i], set()).add(route[far])
                near.setdefault(route[far], set()).add(route[i])
                i = far
            mended += 1
            sparse = None
    return mended


def thin(points, links, world, half, doors, seed=1):
    raster = Raster(world, half + 1)
    rng = random.Random(seed)
    where = [(p[0], p[1]) for p in points]
    order = list(range(len(points)))
    rng.shuffle(order)
    kept, buckets = [], Buckets(4.0)

    def keep(k):
        kept.append(k)
        buckets.add(k, *where[k])

    def spaced(k, apart):
        return not any(math.dist(where[k], where[j]) < apart for j in buckets.near(*where[k], apart))

    for k, p in enumerate(points):
        if p[4] != walk.PLAIN or any(math.dist(where[k], (d[0], d[1])) < 0.9 for d in doors):
            keep(k)
    for k in order:
        if points[k][3] and spaced(k, INDOORS):
            keep(k)
    for k in order:
        x, z = where[k]
        beside = world.blocked((x, z), (x, z), 1.0)
        if beside and spaced(k, COVER):
            keep(k)
    for k in order:                                 # sloping ground needs its own points: long links skip it
        if any(abs(raster.at(where[k]) - raster.at(where[j])) > 0.2 for j in links[k]) and spaced(k, SLOPE):
            keep(k)
    for k in order:                                 # the open: keep one wherever none is in sight
        seen = any(math.dist(where[k], where[j]) <= OPEN and raster.clear(where[k], where[j])
                   for j in buckets.near(*where[k], OPEN))
        if not seen:
            keep(k)

    near = {k: set() for k in kept}

    def join(a, b):
        near[a].add(b)
        near[b].add(a)

    for k in kept:
        others = sorted((math.dist(where[k], where[j]), j) for j in buckets.near(*where[k], REACH) if j != k)
        others = [j for d, j in others if d <= REACH]
        close, far = others[:60], others[60:]
        rng.shuffle(far)
        got = 0
        for many, some in ((MANY * 2 // 3, close), (MANY, far)):     # near neighbours, then some far ones
            for j in some:
                if got >= many:
                    break
                if raster.clear(where[k], where[j]):
                    join(k, j)
                    got += 1

    # join up any part left on its own, by way of the dense grid
    start = min(kept, key=lambda k: math.dist(where[k], (-half, 0)))
    whole = walk.reachable(links, start)            # what the dense grid could get to
    bridged = 0
    while True:
        seen, todo = {start}, [start]
        while todo:
            for j in near[todo.pop()]:
                if j not in seen:
                    seen.add(j)
                    todo.append(j)
        lost = {k for k in near if k not in seen and k in whole}
        if not lost:
            break
        came, queue, found = {k: None for k in seen}, collections.deque(seen), None
        while queue and found is None:
            a = queue.popleft()
            for b in links[a]:
                if b not in came:
                    came[b] = a
                    if b in lost:
                        found = b
                        break
                    queue.append(b)
        if found is None:
            break
        while came[found] is not None:
            a = came[found]
            near.setdefault(a, set())
            near.setdefault(found, set())
            join(a, found)
            found = a
        bridged += 1

    mended = restore_shortcuts(where, links, near, raster)
    print('shortcuts restored: %d' % mended)

    chosen = sorted(near)
    new = {old: k for k, old in enumerate(chosen)}
    reached = walk.reachable(near, start)           # once: inside the count it ran again for every point
    print('thinned: %d walking points from %d, %.0f links each, %d gaps bridged, %d still cut off'
          % (len(chosen), len(points), sum(map(len, near.values())) / len(chosen), bridged,
             sum(k in whole and k not in reached for k in near)))
    return [points[k] for k in chosen], [sorted(new[j] for j in near[k]) for k in chosen]
