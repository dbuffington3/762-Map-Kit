"""The walking grid and the turn points of a map, in the game's marks.cp format.

Turn points are found from the finished geometry, so every corner sharper than about 80 degrees gets them,
whichever asset or arrangement of assets made it.
"""
import collections
import math
import os
import struct
import sys

import numpy as np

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

    taken, corners, stranded = collections.defaultdict(list), 0, 0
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
        if any(abs(u - x) < reach and abs(v - z) < reach and autocorners._same(a, b, n1, n2)
               for i in range(int((x - reach) // 1), int((x + reach) // 1) + 1)
               for j in range(int((z - reach) // 1), int((z + reach) // 1) + 1) for u, v, a, b in taken.get((i, j), ())):
            continue
        if world.blocked((x, z), (x, z), 0.02):
            continue
        taken[int(x // 1), int(z // 1)].append((x, z, n1, n2))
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


def _spread(count):
    """0..count[0]-1, 0..count[1]-1, ... end to end."""
    return np.arange(count.sum()) - np.repeat(np.cumsum(count) - count, count)


class _Faces:
    """The upright ones of a list of triangles, sorted by the 4 m squares their boxes touch."""

    def __init__(self, tris):
        t = np.array(tris, float).reshape(-1, 3, 3)
        u, v = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
        n = (u[:, 1] * v[:, 2] - u[:, 2] * v[:, 1], u[:, 2] * v[:, 0] - u[:, 0] * v[:, 2],
             u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0])
        size = np.sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2])
        up = (size >= 1e-9) & (np.abs(n[1]) / np.where(size > 0, size, 1.0) <= 0.3)
        self.t, self.u, self.v = t, u, v = t[up], u[up], v[up]
        if not len(t):
            return
        self.low, self.high = t.min(1), t.max(1)
        first, last = (self.low[:, ::2] // 4).astype(int), (self.high[:, ::2] // 4).astype(int)
        self.corner, self.over = first.min(0), last.max(0) - first.min(0) + 1
        wide = last - first + 1
        many = wide[:, 0] * wide[:, 1]
        k, face = _spread(many), np.repeat(np.arange(len(t)), many)
        square = (first[face, 0] - self.corner[0] + k // wide[face, 1]) * self.over[1] \
            + first[face, 1] - self.corner[1] + k % wide[face, 1]
        order = np.argsort(square, kind='stable')
        self.square, self.face = square[order], face[order]

    def crossed(self, p, q, batch=3000000):
        """For each way from p to q, at body height: (does it cross a face more than 12 cm from its corners, does it
        cross one at all)."""
        firm, touched = np.zeros(len(p), bool), np.zeros(len(p), bool)
        if not len(p) or not len(self.t):
            return firm, touched
        t, way, over = self.t, q - p, self.over
        # the squares each way passes, each once
        steps = np.array([int(math.hypot(x, z) // 2) + 1 for x, z in way[:, ::2].tolist()])
        k, own = _spread(steps + 1), np.repeat(np.arange(len(p)), steps + 1)
        i = ((p[own, 0] + way[own, 0] * k / steps[own]) // 4).astype(int) - self.corner[0]
        j = ((p[own, 2] + way[own, 2] * k / steps[own]) // 4).astype(int) - self.corner[1]
        inside = (i >= 0) & (i < over[0]) & (j >= 0) & (j < over[1])
        passed = np.unique((own[inside] * over[0] + i[inside]) * over[1] + j[inside])
        link, passed = np.divmod(passed, over[0] * over[1])
        start = np.searchsorted(self.square, passed)
        many = np.searchsorted(self.square, passed, 'right') - start

        a, b = np.minimum(p, q) - 1e-6, np.maximum(p, q) + 1e-6     # no crossing without the boxes meeting
        ahead, done = np.cumsum(many), 0
        while done < len(link):
            stop = max(done + 1, int(np.searchsorted(ahead, (ahead[done - 1] if done else 0) + batch)))
            own = np.repeat(link[done:stop], many[done:stop])
            on = self.face[np.repeat(start[done:stop], many[done:stop]) + _spread(many[done:stop])]
            done = stop
            keep = (self.low[on, 0] <= b[own, 0]) & (self.high[on, 0] >= a[own, 0]) \
                & (self.low[on, 2] <= b[own, 2]) & (self.high[on, 2] >= a[own, 2]) \
                & (self.low[on, 1] <= b[own, 1] + 1.2) & (self.high[on, 1] >= a[own, 1] + 0.6)
            own, on = own[keep], on[keep]
            w, u, v, c = way[own].T, self.u[on].T, self.v[on].T, t[on]
            h = (w[1] * v[2] - w[2] * v[1], w[2] * v[0] - w[0] * v[2], w[0] * v[1] - w[1] * v[0])
            det = u[0] * h[0] + u[1] * h[1] + u[2] * h[2]
            ok = np.abs(det) >= 1e-9
            det = np.where(ok, det, 1.0)
            for up in (0.6, 1.2):
                s = (p[own, 0] - c[:, 0, 0], p[own, 1] + up - c[:, 0, 1], p[own, 2] - c[:, 0, 2])
                r = (s[1] * u[2] - s[2] * u[1], s[2] * u[0] - s[0] * u[2], s[0] * u[1] - s[1] * u[0])
                l1 = (s[0] * h[0] + s[1] * h[1] + s[2] * h[2]) / det
                l2 = (w[0] * r[0] + w[1] * r[1] + w[2] * r[2]) / det
                along = (v[0] * r[0] + v[1] * r[1] + v[2] * r[2]) / det
                good = np.nonzero(ok & (l1 >= 0) & (l1 <= 1) & (l2 >= 0) & (l1 + l2 <= 1)
                                  & (along > 0.001) & (along < 0.999))[0]
                x = p[own[good], 0] + w[0][good] * along[good]
                z = p[own[good], 2] + w[2][good] * along[good]
                clear = np.hypot(x[:, None] - c[good, :, 0], z[:, None] - c[good, :, 2]).min(1) > 0.12
                touched[own[good]] = True
                firm[own[good[clear]]] = True
        return firm, touched


def wall_links(positions, links, tris, longest=8.0):
    """The long links that run through an upright face (a wall, a rock) at body height, both ways round, as a set
    of (from, to).  A face crossed within 12 cm of its corner is let be only if there is room to step round that
    corner.  The game never tests a stored link against the walls: one that hugs an outer wall and clips the end of a
    partition built against it is a hole in the partition."""
    pairs = [(k, n) for k in range(len(links)) for n in links[k]
             if k < n and math.dist(positions[k], positions[n]) > longest]
    if not pairs or not len(tris):
        return set()
    faces = _Faces(tris)
    at, ends = np.array([tuple(map(float, p)) for p in positions]), np.array(pairs)
    p, q = at[ends[:, 0]], at[ends[:, 1]]
    hit, touched = faces.crossed(p, q)
    left = np.nonzero(touched & ~hit)[0]                    # only corners clipped: is there a clear way to one side?
    hit[left] = True
    for off in (0.05, -0.05, 0.1, -0.1, 0.15, -0.15):
        if not len(left):
            break
        a, b = p[left], q[left]
        dx, dz = b[:, 0] - a[:, 0], b[:, 2] - a[:, 2]
        size = np.array([math.hypot(x, z) for x, z in zip(dx.tolist(), dz.tolist())])
        far = size >= 1e-6                                  # straight up or down has no side to step to
        left, a, b, dx, dz, size = left[far], a[far], b[far], dx[far], dz[far], size[far]
        aside = np.column_stack((-dz / size * off, np.zeros(len(size)), dx / size * off))
        many = len(left)
        blocked = faces.crossed(np.concatenate((a, a + aside, b + aside)),
                                np.concatenate((a + aside, b + aside, b)))[1].reshape(3, many).any(0)
        hit[left[~blocked]] = False
        left = left[blocked]
    return {way for k in np.nonzero(hit)[0] for way in (pairs[k], pairs[k][::-1])}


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


def window_links(positions, links, panes):
    """The links that cross a window, or the wall under it, as a set of (from, to) both ways round.  wall_links lets
    be a face crossed close to its corner, which by a window is a step through the wall.  panes: Piece.panes."""
    def side(p, q, r):
        return (q[0] - p[0]) * (r[2] - p[2]) - (q[2] - p[2]) * (r[0] - p[0])
    cells = collections.defaultdict(list)
    for pane in panes:
        a, b = pane[0], pane[1]
        ex, ez = b[0] - a[0], b[2] - a[2]                   # 8 cm onto each jamb: a link can run along the edge
        over = 0.08 / (math.hypot(ex, ez) or 1.0)
        a, b = (a[0] - ex * over, a[1], a[2] - ez * over), (b[0] + ex * over, b[1], b[2] + ez * over)
        cells[int((a[0] + b[0]) // 8), int((a[2] + b[2]) // 8)].append((a, b, *pane[2:]))
    out = set()
    for k, others in enumerate(links):
        p = positions[k]
        for n in others:
            q = positions[n]
            steps = int(math.hypot(q[0] - p[0], q[2] - p[2]) // 4) + 1
            near = {(int((p[0] + (q[0] - p[0]) * s / steps) // 4) + i, int((p[2] + (q[2] - p[2]) * s / steps) // 4) + j)
                    for s in range(steps + 1) for i in (-1, 0, 1) for j in (-1, 0, 1)}
            for cell in near:
                for a, b, sill, head, level in cells.get(cell, ()):
                    if side(p, q, a) * side(p, q, b) < 0 and side(a, b, p) * side(a, b, q) < 0:
                        t = side(a, b, p) / (side(a, b, p) - side(a, b, q))
                        if a[1] - 0.4 < p[1] + (q[1] - p[1]) * t < head:
                            out |= {(k, n), (n, k)}
    return out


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
