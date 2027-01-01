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


def grid(world, half, footprints, doors, tris, spacing=1):
    """Returns (points, links): point = (x, z, two wall normals, building number, flags).

    footprints: [(number, x0, z0, x1, z1)]; doors: [(x, z, out x, out z)]; tris: wall triangles.
    spacing: 1, or 2 to use one point per 2 x 2 m wherever nothing solid is near (very large maps: a level can
    number only 65535 points).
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

    def open_square(i, j):
        """Is nothing solid in the 2 x 2 m square at (i, j)?"""
        return not any(world.blocked((i + u, j + v), (i + u, j + v), 0.45)
                       or (world.sheer and world.cliff(i + u, j + v))
                       # the middle too, where the one point will stand: a post there is clear of all four
                       for u, v in ((0.5, 0.5), (0.5, 1.5), (1.5, 0.5), (1.5, 1.5), (1.0, 1.0)))

    wide = []
    for i in range(-span, span, spacing):
        for j in range(-span, span, spacing):
            if spacing == 2 and i + 1 < span and j + 1 < span and open_square(i, j):
                wide.append((i + 1.0, j + 1.0))
                continue
            for u in range(i, min(i + spacing, span)):
                for v in range(j, min(j + spacing, span)):
                    x, z = u + 0.5, v + 0.5
                    if not world.blocked((x, z), (x, z), 0.28) and not (world.sheer and world.cliff(x, z)):
                        add(x, z)
    for x, z in wide:                                      # after the fine ones, so that they reach across to them
        add(x, z, reach=2.9)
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


def _gap(a, b, c, d):
    """Distance between the segments a-b and c-d on the ground."""
    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    if side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0:
        return 0.0
    def near(p, u, v):
        dx, dz = v[0] - u[0], v[1] - u[1]
        t = max(0.0, min(1.0, ((p[0] - u[0]) * dx + (p[1] - u[1]) * dz) / (dx * dx + dz * dz or 1.0)))
        return math.dist(p, (u[0] + dx * t, u[1] + dz * t))
    return min(near(a, c, d), near(b, c, d), near(c, a, b), near(d, a, b))


def door_links(positions, links, doors, margin=0.19):
    """{(point, neighbour): [(door number from 1, frame)]}: which links a door is in the way of, shut (frame 0)
    or open (frame 1).  positions: (x, height, z); doors: build.door_lines().  The game's own levels mark every
    link that passes within 0.15 m of the leaf, and open a door (or shut it) to use one."""
    near = collections.defaultdict(list)
    for number, (hinge, shut, swung, foot, tall) in enumerate(doors, 1):
        for i in range(int((hinge[0] - 4) // 4), int((hinge[0] + 4) // 4) + 1):
            for j in range(int((hinge[1] - 4) // 4), int((hinge[1] + 4) // 4) + 1):
                near[i, j].append((number, hinge, shut, swung, foot, tall))
    out = {}
    for k, others in enumerate(links):
        x, y, z = positions[k]
        for n in others:
            u, v, w = positions[n]
            steps = int(math.dist((x, z), (u, w)) / 2) + 1        # however long the link is
            cells = {(int((x + (u - x) * s / steps) // 4), int((z + (w - z) * s / steps) // 4))
                     for s in range(steps + 1)}
            found = set()
            for cell in cells:
                for number, hinge, shut, swung, foot, tall in near.get(cell, ()):
                    if not foot - 1.0 < (y + v) / 2 < foot + tall - 0.5:
                        continue
                    if _gap((x, z), (u, w), hinge, shut) < margin:
                        found.add((number, 0))
                    # the open leaf stands along the jamb: by the hinge it would catch every walk through
                    root = (hinge[0] + (swung[0] - hinge[0]) * 0.35, hinge[1] + (swung[1] - hinge[1]) * 0.35)
                    if math.dist(shut, swung) > 0.01 and _gap((x, z), (u, w), root, swung) < 0.12:  # rolled up: clear
                        found.add((number, 1))
            if found:
                out[k, n] = sorted(found)
    return out


def wall_links(positions, links, tris, longest=8.0):
    """The long links that run through an upright face (a wall, a rock) at body height, both ways round, as a set
    of (from, to).  A face crossed within 12 cm of its corner is let be: that is rounding a jamb."""
    cells = collections.defaultdict(list)
    for t in tris:
        (ax, ay, az), (bx, by, bz), (cx, cy, cz) = t
        u, v = (bx - ax, by - ay, bz - az), (cx - ax, cy - ay, cz - az)
        n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        size = math.sqrt(sum(c * c for c in n))
        if size < 1e-9 or abs(n[1]) / size > 0.3:
            continue
        for i in range(int(min(ax, bx, cx) // 4), int(max(ax, bx, cx) // 4) + 1):
            for j in range(int(min(az, bz, cz) // 4), int(max(az, bz, cz) // 4) + 1):
                cells[i, j].append((t, u, v))

    def crosses(p, q):
        steps = int(math.hypot(q[0] - p[0], q[2] - p[2]) // 2) + 1
        near = {(int((p[0] + (q[0] - p[0]) * s / steps) // 4), int((p[2] + (q[2] - p[2]) * s / steps) // 4))
                for s in range(steps + 1)}
        way = (q[0] - p[0], q[1] - p[1], q[2] - p[2])
        for up in (0.6, 1.2):
            for cell in near:
                for t, u, v in cells.get(cell, ()):
                    h = (way[1] * v[2] - way[2] * v[1], way[2] * v[0] - way[0] * v[2], way[0] * v[1] - way[1] * v[0])
                    det = u[0] * h[0] + u[1] * h[1] + u[2] * h[2]
                    if abs(det) < 1e-9:
                        continue
                    s = (p[0] - t[0][0], p[1] + up - t[0][1], p[2] - t[0][2])
                    a = (s[0] * h[0] + s[1] * h[1] + s[2] * h[2]) / det
                    if a < 0 or a > 1:
                        continue
                    r = (s[1] * u[2] - s[2] * u[1], s[2] * u[0] - s[0] * u[2], s[0] * u[1] - s[1] * u[0])
                    b = (way[0] * r[0] + way[1] * r[1] + way[2] * r[2]) / det
                    if b < 0 or a + b > 1:
                        continue
                    along = (v[0] * r[0] + v[1] * r[1] + v[2] * r[2]) / det
                    if 0.001 < along < 0.999:
                        x, z = p[0] + way[0] * along, p[2] + way[2] * along
                        if min(math.hypot(x - c[0], z - c[2]) for c in t) > 0.12:
                            return True
        return False

    out = set()
    for k in range(len(links)):
        for n in links[k]:
            if k < n and math.dist(positions[k], positions[n]) > longest and crosses(positions[k], positions[n]):
                out |= {(k, n), (n, k)}
    return out


def walled_in(positions, links, faces, floor, start, most=3):
    """Little pockets of ground points (most, or fewer) that can only be got to through an upright face: turn points
    that fell on the far side of a wall or a rock face.  faces: without the doors, whose links are meant to cross
    them."""
    through = wall_links(positions, links, faces, 0.0)
    clean = [[n for n in links[k] if (k, n) not in through] for k in range(len(links))]
    main = reachable(clean, start)
    out, done = set(), set()
    for k in range(floor):
        if k not in main and k not in done:
            part = reachable(clean, k)
            done |= part
            if len(part) <= most and max(part) < floor:
                out |= part
    before = reachable(links, start)
    kept = [[n for n in links[k] if n not in out] for k in range(len(links))]
    return out if before - out <= reachable(kept, start) else set()


def shorten_at_doors(positions, links, doors, start, longest=8.0, also=()):
    """Take out long links that a door is in the way of, wherever the short ones still get there: the game's own
    levels step through a doorway, and are not known to open a door for someone crossing half a street.  links:
    a list
    of lists, sets or {neighbour: flag} dicts, changed in place.  also: more (from, to) pairs to take out on the
    same terms, as wall_links() gives them.  Returns how many were taken out."""
    def cut(k, n):
        if isinstance(links[k], dict):
            return links[k].pop(n)
        links[k].remove(n)

    def join(k, n, flag):
        if isinstance(links[k], dict):
            links[k][n] = flag
        else:
            (links[k].add if isinstance(links[k], set) else links[k].append)(n)

    blockers = door_links(positions, links, doors)
    long = {(k, n) for k, n in blockers if math.dist(positions[k], positions[n]) > longest}
    long |= set(also)
    before = reachable(links, start)
    taken = {}
    for k, n in sorted(long):
        if k > n or (n, k) not in long:
            continue
        taken[k, n] = (cut(k, n), cut(n, k))
    after = reachable(links, start)
    while before - after:                       # put back whatever was the only way somewhere
        for k, n in sorted(taken):
            if (k in after) != (n in after):
                there, back = taken.pop((k, n))
                join(k, n, there)
                join(n, k, back)
                break
        else:
            break
        after = reachable(links, start)
    return len(taken)


def link_record(other, pairs, flag=0):
    """One link in the compiler's source form: neighbour, unnamed, the doors in the way, no middle points."""
    return struct.pack('<iBi', other, 0, len(pairs)) + b''.join(struct.pack('<ii', *p) for p in pairs) \
        + struct.pack('<iB', 0, flag)


def marks(points, links, height, move, blockers={}):
    """move: (dx, dy, dz) from map coordinates to world coordinates."""
    out = [struct.pack('<fi', -1.0, len(points))]
    for x, z, normals, number, flags in points:
        world = (x + move[0], height(x, z) + move[1], z + move[2])
        out.append(struct.pack('<3f6fii', *world, *normals, number, -1) + flags)
    out.append(struct.pack('<i', len(points)))
    for k, near in enumerate(links):
        out.append(struct.pack('<ii', k, len(near)))
        out += [link_record(j, blockers.get((k, j), ())) for j in near]
    return b''.join(out)
