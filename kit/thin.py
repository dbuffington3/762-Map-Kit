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

import terrain as land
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
        rows = land.heights(world.height, np.repeat(coarse, len(coarse)), np.tile(coarse, len(coarse))).reshape(len(coarse), -1)
        across = np.array([np.interp(axis, coarse, row) for row in rows])
        self.height = np.array([np.interp(axis, coarse, col) for col in across.T], np.float32).T
        self.wide = np.zeros((n, n), bool)          # within 0.2 m of something solid
        self.near = np.zeros((n, n), bool)          # within 0.02 m
        for s in {s for solids in world.cells.values() for s in solids}:
            r = s.reach() + 0.3
            i0, i1 = max(0, int((s.cx - r + half) / CELL)), min(n, int((s.cx + r + half) / CELL) + 2)
            j0, j1 = max(0, int((s.cz - r + half) / CELL)), min(n, int((s.cz + r + half) / CELL) + 2)
            h = self.height[i0:i1, j0:j1]
            c, si = math.cos(s.yaw), math.sin(s.yaw)
            dx, dz = axis[i0:i1, None] - s.cx, axis[None, j0:j1] - s.cz
            across_, along = np.abs(c * dx - si * dz), np.abs(si * dx + c * dz)
            tall = (s.y1 > h + np.float32(0.45)) & (s.y0 < h + np.float32(1.7))
            self.wide[i0:i1, j0:j1] |= tall & (across_ < s.hx + 0.2) & (along < s.hz + 0.2)
            self.near[i0:i1, j0:j1] |= tall & (across_ < s.hx + 0.02) & (along < s.hz + 0.02)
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


    def clears(self, a, ends, lengths):
        """clear(a, b) for many b at once, as an array.  Same answers: the samples are cut the same way."""
        out = np.zeros(len(ends), bool)
        if not len(ends):
            return out
        b, lengths = np.array(ends, float), np.array(lengths, float)
        many = np.maximum(2, (lengths / CELL).astype(int) + 1)
        left = np.arange(len(b))
        for stride in (8, 1):                       # every eighth sample first: most walks are blocked, and soon seen to be
            m = many[left]
            count = (m + stride - 1) // stride
            at = np.cumsum(count) - count
            k = (np.arange(count.sum()) - np.repeat(at, count)) * stride
            own = np.repeat(left, count)
            last = np.repeat(m, count) - 1
            t = k * (1.0 / last)
            t[k == last] = 1.0
            i = np.clip(((a[0] + (b[own, 0] - a[0]) * t + self.half) / CELL + 0.5).astype(int), 0, self.n - 1)
            j = np.clip(((a[1] + (b[own, 1] - a[1]) * t + self.half) / CELL + 0.5).astype(int), 0, self.n - 1)
            tips = np.minimum(t, 1 - t) * lengths[own] < 0.6
            bad = np.where(tips, self.near[i, j], self.wide[i, j]) | self.steep[i, j]
            if stride == 1:
                h = self.height[i, j]
                first, final = h[at], h[at + count - 1]
                bad |= np.abs(h - (np.repeat(first, count) + np.repeat(final - first, count) * t)) >= 0.4
            left = left[~np.logical_or.reduceat(bad, at)]
            if not len(left):
                return out
        if not hasattr(self.world.height, 'many'):
            for k in left:
                p = ends[k]
                out[k] = not self.world.steep(a, p) and self._level(a, p, float(lengths[k]))
            return out
        for size, flat in ((0.25, False), (0.4, True)):         # World.steep, then how far the ground sags
            n = np.maximum(1, (lengths[left] / size).astype(int))
            count = n + 1
            at = np.cumsum(count) - count
            k = np.arange(count.sum()) - np.repeat(at, count)
            own, n_ = np.repeat(left, count), np.repeat(n, count)
            h = self.world.height.many(a[0] + (b[own, 0] - a[0]) * k / n_, a[1] + (b[own, 1] - a[1]) * k / n_)
            if flat:
                first, final = h[at], self.world.height.many(b[left, 0], b[left, 1])
                bad = np.abs(h - (np.repeat(first, count) + np.repeat(final - first, count) * k / n_)) > SAG
                bad[at] = bad[at + count - 1] = False
            else:
                bad = np.zeros(len(h), bool)
                bad[1:] = np.abs(h[1:] - h[:-1]) > 0.2
                bad[at] = False
            left = left[~np.logical_or.reduceat(bad, at)]
            if not len(left):
                return out
        out[left] = True
        return out

    def _level(self, a, b, length):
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


def walks(roads, start, limit, want=None):
    """Shortest walking distance from start to every point within limit, and the way there.  roads: for each point,
    {neighbour: metres}.  want: points to stop after, once all of them have been got to."""
    best, came, todo = {start: 0.0}, {}, [(0.0, start)]
    left = None if want is None else set(want)
    while todo:
        d, k = heapq.heappop(todo)
        if d > best[k]:
            continue
        if left is not None:
            left.discard(k)
            if not left:
                break
        for j, far in roads[k].items():
            e = d + far
            if e <= limit and e < best.get(j, limit + 1):
                best[j], came[j] = e, k
                heapq.heappush(todo, (e, j))
    return best, came


def restore_shortcuts(where, links, near, raster):
    """Wherever a short walk on the dense grid became a long way round, put that walk back, in as few links as
    its straight stretches allow."""
    mended = 0

    def lengths(links):
        return {k: {j: math.dist(where[k], where[j]) for j in links[k]} for k in links}
    dense_roads, roads = lengths(dict(enumerate(links))), lengths(near)
    for k in sorted(near):
        dense, came = walks(dense_roads, k, LOCAL)
        wanted = sorted((j for j in dense if j in near and j != k), key=dense.get, reverse=True)
        sparse = None
        for j in wanted:
            if sparse is None:
                sparse = walks(roads, k, LOCAL * DETOUR + 2, wanted)[0]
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
                a, b = route[i], route[far]
                near.setdefault(a, set()).add(b)
                near.setdefault(b, set()).add(a)
                roads.setdefault(a, {})[b] = math.dist(where[a], where[b])
                roads.setdefault(b, {})[a] = math.dist(where[b], where[a])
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
        others = [(d, where[j]) for j in buckets.near(*where[k], OPEN) if (d := math.dist(where[k], where[j])) <= OPEN]
        if not raster.clears(where[k], [p for d, p in others], [d for d, p in others]).any():
            keep(k)

    near = {k: set() for k in kept}

    def join(a, b):
        near[a].add(b)
        near[b].add(a)

    for k in kept:
        others = sorted((math.dist(where[k], where[j]), j) for j in buckets.near(*where[k], REACH) if j != k)
        far_off = {j: d for d, j in others}
        others = [j for d, j in others if d <= REACH]
        close, far = others[:60], others[60:]
        rng.shuffle(far)
        got = 0
        for many, some in ((MANY * 2 // 3, close), (MANY, far)):     # near neighbours, then some far ones
            for at in range(0, len(some), 96):
                if got >= many:
                    break
                part = some[at:at + 96]
                good = raster.clears(where[k], [where[j] for j in part], [far_off[j] for j in part])
                for n in np.nonzero(good)[0][:many - got]:
                    join(k, part[n])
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
