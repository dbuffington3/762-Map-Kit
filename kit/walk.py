"""The walking grid and the turn points of a map, in the game's marks.cp format.

Turn points are found from the finished geometry, so every corner sharper than about 80 degrees gets them,
whichever asset or arrangement of assets made it.
"""
import collections
import math
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts'))
import autocorners

PLAIN, CORNER = bytes((1, 0, 1, 0)), bytes((1, 1, 1, 1))


class World:
    sheer = False                 # leave no walking points on cliff faces

    def __init__(self, height, solids):
        self.height = height
        self.cells = collections.defaultdict(list)
        for s in solids:
            r = s.reach() + 0.6
            for i in range(int((s.cx - r) // 2), int((s.cx + r) // 2) + 1):
                for j in range(int((s.cz - r) // 2), int((s.cz + r) // 2) + 1):
                    self.cells[i, j].append(s)

    def blocked(self, a, b, gap):
        """Does the walk a-b (a point when a == b) pass within gap of something solid at body height?"""
        steps = max(1, int(math.dist(a, b) / 0.1))
        for k in range(steps + 1):
            t = k / steps
            x, z = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            near = self.cells.get((int(x // 2), int(z // 2)), ())
            if near:
                h = self.height(x, z)
                if any(s.y1 > h + 0.45 and s.y0 < h + 1.7 and s.near(x, z, gap) for s in near):
                    return True
        return False

    def cliff(self, x, z):
        h = self.height
        return max(abs(h(x + 0.35, z) - h(x - 0.35, z)), abs(h(x, z + 0.35) - h(x, z - 0.35))) > 0.65

    def steep(self, a, b):
        steps = max(1, int(math.dist(a, b) / 0.25))
        last = self.height(*a)
        for k in range(1, steps + 1):
            h = self.height(a[0] + (b[0] - a[0]) * k / steps, a[1] + (b[1] - a[1]) * k / steps)
            if abs(h - last) > 0.2:
                return True
            last = h
        return False


def grid(world, half, footprints, doors, tris):
    """Returns (points, links): point = (x, z, two wall normals, building number, flags).

    footprints: [(number, x0, z0, x1, z1)]; doors: [(x, z, out x, out z)]; tris: wall triangles.
    """
    points, links = [], []
    zero = (0.0,) * 6
    where = collections.defaultdict(list)

    def inside(x, z):
        return next((n for n, x0, z0, x1, z1 in footprints if x0 < x < x1 and z0 < z < z1), 0)

    def add(x, z, normals=zero, flags=PLAIN, reach=1.5, gap=0.18):
        k = len(points)
        points.append((x, z, normals, inside(x, z), flags))
        links.append([])
        for i in range(int((x - reach) // 2), int((x + reach) // 2) + 1):
            for j in range(int((z - reach) // 2), int((z + reach) // 2) + 1):
                for q in where.get((i, j), ()):
                    px, pz = points[q][0], points[q][1]
                    if math.dist((x, z), (px, pz)) <= reach and not world.steep((x, z), (px, pz)) and \
                            not world.blocked((x, z), (px, pz), 0.02 if points[q][4] == CORNER else gap):
                        links[k].append(q)
                        links[q].append(k)
        where[int(x // 2), int(z // 2)].append(k)
        return k

    span = int(half)
    for i in range(-span, span):
        for j in range(-span, span):
            x, z = i + 0.5, j + 0.5
            if not world.blocked((x, z), (x, z), 0.28) and not (world.sheer and world.cliff(x, z)):
                add(x, z)
    for x, z, ox, oz in doors:                             # a narrow door needs its own points
        for far in (-0.6, 0.0, 0.6):
            px, pz = x + ox * far, z + oz * far
            if not world.blocked((px, pz), (px, pz), 0.2):
                add(px, pz, reach=1.6, gap=0.12)

    taken, corners, stranded = [], 0, 0
    found = []
    if tris:
        heights = [world.height(0.5 * (t[0][0] + t[1][0]), 0.5 * (t[0][2] + t[1][2])) for t in tris]
        # cut through the walls at a few floor levels; each cut only serves ground near that level
        level = math.floor(min(heights)) - 0.5
        while level < max(heights) + 1.0:
            found += [(p, a, b, 0.1, level) for p, a, b in autocorners.doorways(tris, level)]
            for cut in (1.3, 0.8):
                found += [(p, a, b, 0.4, level) for p, a, b in autocorners.corners(tris, level + cut)]
            level += 0.5
    for (x, z), n1, n2, reach, level in found:
        if abs(x) > half or abs(z) > half or abs(world.height(x, z) - level) > 0.3:
            continue
        if any(abs(u - x) < reach and abs(v - z) < reach and autocorners._same(a, b, n1, n2) for u, v, a, b in taken):
            continue
        if world.blocked((x, z), (x, z), 0.02):
            continue
        taken.append((x, z, n1, n2))
        k = add(x, z, (n1[0], 0.0, n1[1], n2[0], 0.0, n2[1]), CORNER, 1.7, 0.02)
        corners += 1
        stranded += not links[k]
    print('turn points: %d, %d of them with no way in' % (corners, stranded))
    return points, links


def reachable(links, start):
    seen, todo = {start}, [start]
    while todo:
        for k in links[todo.pop()]:
            if k not in seen:
                seen.add(k)
                todo.append(k)
    return seen


def marks(points, links, height, move):
    """move: (dx, dy, dz) from map coordinates to world coordinates."""
    out = [struct.pack('<fi', -1.0, len(points))]
    for x, z, normals, number, flags in points:
        world = (x + move[0], height(x, z) + move[1], z + move[2])
        out.append(struct.pack('<3f6fii', *world, *normals, number, -1) + flags)
    out.append(struct.pack('<i', len(points)))
    for k, near in enumerate(links):
        out.append(struct.pack('<ii', k, len(near)))
        out += [struct.pack('<iBiiB', j, 0, 0, 0, 0) for j in near]
    return b''.join(out)
