"""Walking points for raised decks and stairs (and, optionally, ladders), on top of kit/walk.py's ground grid.

A deck needs only walking points at its own height and collision geometry: no building number, level group or
StairEdges entry (read from shipped levels and the compiler; see docs/KIT.md). The ground underneath stays
walkable.

add_decks(points, links, decks, world, tris)  ->  Graph
    points, links : what walk.grid() returned (they are not changed)
    decks         : Piece.decks entries, (start xyz, end xyz, width), in map coordinates
    world         : walk.World (terrain height and the solids, indexed by 2 m cell)
    tris          : wall triangles, for the turn points at corners on the decks
Graph.add_ladder(top, bottom)   joins two existing surfaces by a ladder (link flag 1, as shipped levels do)
Graph.marks(move)               marks.cp bytes, compiler source form
"""
import collections
import math
import struct

import numpy as np

import autocorners                                   # walk.py puts scripts/ on the path
from walk import CORNER, PLAIN, link_record
EDGE = 0.35          # points stay this far inside a deck's sides (the rails stand on the edge)
REACH = 1.6          # longest link, metres on the flat
CLOSE = 0.25         # how far a surface may be from the straight line of a link
HEADROOM = 1.9       # ground under a sloped deck lower than this is closed
STEP_ON = 0.45       # a deck end this close to the terrain can be stepped onto


class Deck:
    def __init__(self, a, b, width):
        if b[1] < a[1]:
            a, b = b, a                               # a is the low end
        self.a, self.b, self.width = a, b, width
        dx, dz = b[0] - a[0], b[2] - a[2]
        self.length = math.hypot(dx, dz)
        self.ux, self.uz = dx / self.length, dz / self.length
        self.sloped = b[1] - a[1] > 0.05

    def local(self, x, z):
        dx, dz = x - self.a[0], z - self.a[2]
        return dx * self.ux + dz * self.uz, dx * self.uz - dz * self.ux       # along, across

    def at(self, u, v):
        return (self.a[0] + self.ux * u + self.uz * v, self.a[2] + self.uz * u - self.ux * v)

    def y(self, u):
        t = max(0.0, min(1.0, u / self.length))
        return self.a[1] + (self.b[1] - self.a[1]) * t

    def surface(self, x, z, end=0.2, side=0.05):
        """Height of this deck at (x, z), or None if (x, z) is off it."""
        u, v = self.local(x, z)
        if -end <= u <= self.length + end and abs(v) <= self.width / 2 - side:
            return self.y(u)
        return None


def _blocked_at(world, x, z, y, gap=0.18):
    return any(s.y1 > y + 0.45 and s.y0 < y + 1.7 and s.near(x, z, gap)
               for s in world.cells.get((int(x // 2), int(z // 2)), ()))


def _samples(a, b, step=0.1):
    n = max(1, int(math.hypot(b[0] - a[0], b[2] - a[2]) / step))
    for k in range(n + 1):
        t = k / n
        yield tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


class Graph:
    def __init__(self, world, decks):
        self.world, self.height = world, world.height
        self.decks = [Deck(*d) for d in decks]
        self.near = collections.defaultdict(list)    # 4 m cell -> decks on or beside it: a big hall has hundreds
        for d in self.decks:
            xs, zs = (d.a[0], d.b[0]), (d.a[2], d.b[2])
            r = d.width / 2 + 0.5
            for i in range(int((min(xs) - r) // 4), int((max(xs) + r) // 4) + 1):
                for j in range(int((min(zs) - r) // 4), int((max(zs) + r) // 4) + 1):
                    self.near[i, j].append(d)
        self.pos, self.normals, self.number, self.flags, self.deck = [], [], [], [], []
        self.links = []                              # {neighbour: link flag}
        self.ladders = []                            # (top index, bottom index)

    def add(self, pos, normals=(0.0,) * 6, number=0, flags=PLAIN, deck=None):
        self.pos.append(pos)
        self.normals.append(normals)
        self.number.append(number)
        self.flags.append(flags)
        self.deck.append(deck)
        self.links.append({})
        return len(self.pos) - 1

    def join(self, i, j, flag=0):
        self.links[i][j] = flag
        self.links[j][i] = flag

    def decks_at(self, x, z):
        return self.near.get((int(x // 4), int(z // 4)), ())

    def closed_below(self, x, z):
        """Is this ground spot inside a flight of stairs, without headroom?"""
        for d in self.decks_at(x, z):
            if not d.sloped:
                continue
            u, v = d.local(x, z)
            if 0.25 < u < d.length and abs(v) < d.width / 2 + 0.2 and d.y(u) - self.height(x, z) < HEADROOM:
                return True
        return False

    def stairs_near(self):
        """A function of two points: may closed_below() be true anywhere between them?  (No is certain.)  The 1 m
        squares that flights of stairs touch are added up, so that a box of any size is one look."""
        boxes = []
        for d in self.decks:
            if d.sloped:
                r = d.width / 2 + 0.25
                (x0, x1), (z0, z1) = sorted((d.a[0], d.b[0])), sorted((d.a[2], d.b[2]))
                boxes.append((x0 - r, x1 + r, z0 - r, z1 + r))
        if not boxes:
            return lambda a, b: False
        x0, z0 = math.floor(min(b[0] for b in boxes)), math.floor(min(b[2] for b in boxes))
        wide, deep = math.floor(max(b[1] for b in boxes)) - x0 + 1, math.floor(max(b[3] for b in boxes)) - z0 + 1
        there = np.zeros((wide + 1, deep + 1), int)
        for bx0, bx1, bz0, bz1 in boxes:
            there[math.floor(bx0) - x0 + 1:math.floor(bx1) - x0 + 2, math.floor(bz0) - z0 + 1:math.floor(bz1) - z0 + 2] = 1
        total = there.cumsum(0).cumsum(1).tolist()

        def near(a, b):
            ax, bx, az, bz = a[0], b[0], a[2], b[2]
            if ax > bx:
                ax, bx = bx, ax
            if az > bz:
                az, bz = bz, az
            i0, i1 = max(0, int(ax - x0)), min(wide, int(bx - x0) + 1)
            j0, j1 = max(0, int(az - z0)), min(deep, int(bz - z0) + 1)
            return i0 < i1 and j0 < j1 and total[i1][j1] - total[i0][j1] - total[i1][j0] + total[i0][j0] > 0
        return near

    def supported(self, a, b):
        """Is there a deck under every step of a-b?  (a, b are (x, y, z).)"""
        for x, y, z in _samples(a, b):
            if _blocked_at(self.world, x, z, y, 0.12):
                return False
            if not any((s := d.surface(x, z)) is not None and abs(s - y) <= CLOSE for d in self.decks_at(x, z)):
                return False
        return True

    def keep(self, kept):
        """Throw away every point not in kept and renumber the rest, in the same order."""
        order = sorted(kept)
        new = {old: k for k, old in enumerate(order)}
        for name in ('pos', 'normals', 'number', 'flags', 'deck'):
            setattr(self, name, [getattr(self, name)[k] for k in order])
        self.links = [{new[j]: flag for j, flag in self.links[k].items() if j in new} for k in order]
        self.ladders = [(new[a], new[b]) for a, b in self.ladders if a in new and b in new]
        self.ground_count = sum(k < self.ground_count for k in order)

    def reachable(self, start):
        seen, todo = {start}, [start]
        while todo:
            for k in self.links[todo.pop()]:
                if k not in seen:
                    seen.add(k)
                    todo.append(k)
        return seen

    def nearest(self, at, among=None):
        among = range(len(self.pos)) if among is None else among
        return min(among, key=lambda k: math.dist(self.pos[k], at))

    def add_ladder(self, top, bottom):
        """A point at each end, linked to whatever surface is beside it, and to each other with flag 1."""
        ends = []
        for at in (top, bottom):
            near = [k for k in range(len(self.pos))
                    if abs(self.pos[k][1] - at[1]) <= CLOSE and math.dist(self.pos[k], at) <= REACH]
            if not near:
                raise ValueError('no walking surface beside the ladder end %s' % (at,))
            k = self.add(tuple(at))
            for j in near:
                self.join(k, j)
            ends.append(k)
        self.join(ends[0], ends[1], flag=1)
        self.ladders.append((ends[0], ends[1]))
        if len(self.ladders) > 32:
            raise ValueError('the game holds 32 ladders per map')
        return ends

    def marks(self, move, blockers={}):
        """move: (dx, dy, dz) from map coordinates to the game's world."""
        out = [struct.pack('<fi', -1.0, len(self.pos))]
        for p, normals, number, flags in zip(self.pos, self.normals, self.number, self.flags):
            w = tuple(p[i] + move[i] for i in range(3))
            if not (-300 < w[0] < 300 and -30 < w[1] < 40 and -300 < w[2] < 300):
                raise ValueError('walking point outside the range the compiler accepts: %s' % (w,))
            out.append(struct.pack('<3f6fii', *w, *normals, number, -1) + flags)
        out.append(struct.pack('<i', len(self.pos)))
        for k, near in enumerate(self.links):
            out.append(struct.pack('<ii', k, len(near)))
            out += [link_record(j, blockers.get((k, j), ()), flag) for j, flag in sorted(near.items())]
        return b''.join(out)


def add_decks(points, links, decks, world, tris, spacing=1.0, stair_spacing=0.6):
    g = Graph(world, decks)
    height = world.height

    # 1. the ground grid, without what lies inside a flight of stairs
    new = {}
    for k, (x, z, normals, number, flags) in enumerate(points):
        if not g.closed_below(x, z):
            new[k] = g.add((x, height(x, z), z), normals, number, flags)
    stairs = g.stairs_near()
    for k, k2 in new.items():
        for j in links[k]:
            if j not in new:
                continue
            a, b = g.pos[k2], g.pos[new[j]]
            if not (stairs(a, b) and any(g.closed_below(x, z) for x, _, z in _samples(a, b))):
                g.links[k2][new[j]] = 0
    ground = len(g.pos)

    # 2. points on the decks: rows along the axis, one to three across
    for n, d in enumerate(g.decks):
        usable = d.width / 2 - EDGE
        across = (0.0,) if usable < 0.2 else (-usable, usable) if usable < 0.5 else (-usable, 0.0, usable)
        step = stair_spacing if d.sloped else spacing
        first, last = (0.1 if d.sloped else EDGE), d.length - (0.1 if d.sloped else EDGE)
        many = max(1, math.ceil((last - first) / step))
        for i in range(many + 1):
            u = first + (last - first) * i / many
            for v in across:
                x, z = d.at(u, v)
                if not _blocked_at(world, x, z, d.y(u)):
                    g.add((x, d.y(u), z), deck=n)

    # 3. deck to deck: the straight line must lie on a deck all the way
    cells = collections.defaultdict(list)
    for i in range(ground, len(g.pos)):
        x, z = g.pos[i][0], g.pos[i][2]
        ci, cj = int(x // REACH), int(z // REACH)
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for j in cells.get((ci + di, cj + dj), ()):
                    if math.hypot(x - g.pos[j][0], z - g.pos[j][2]) <= REACH and g.supported(g.pos[j], g.pos[i]):
                        g.join(j, i)
        cells[ci, cj].append(i)

    # 3b. fast turn points at the corners on the flat decks (the guard panels are what make them)
    taken = []
    for level in sorted({round(d.a[1], 2) for d in g.decks if not d.sloped}):
        for cut in (0.8, 0.4):
            for (x, z), n1, n2 in autocorners.corners(tris, level + cut):
                on = [s for d in g.decks_at(x, z) if (s := d.surface(x, z)) is not None and abs(s - level) <= CLOSE]
                if not on or _blocked_at(world, x, z, level, 0.02):
                    continue
                if any(abs(u - x) < 0.4 and abs(v - z) < 0.4 and abs(h - level) < 1 and
                       autocorners._same(a, b, n1, n2) for u, v, h, a, b in taken):
                    continue
                near = [j for j in range(ground, len(g.pos))
                        if abs(g.pos[j][1] - level) <= CLOSE and math.hypot(x - g.pos[j][0], z - g.pos[j][2]) <= 1.7
                        and g.supported((x, level, z), g.pos[j])]
                if not near:
                    continue
                taken.append((x, z, level, n1, n2))
                k = g.add((x, level, z), (n1[0], 0.0, n1[1], n2[0], 0.0, n2[1]), 0, CORNER)
                for j in near:
                    g.join(k, j)
    g.turns = len(taken)

    # 4. ground to deck: only off the foot of a flight (never through a side rail)
    for n, d in enumerate(g.decks):
        u_end, y_end = 0.0, d.a[1]
        if abs(y_end - height(d.a[0], d.a[2])) > STEP_ON:
            continue
        foot = [k for k in range(ground, len(g.pos)) if g.deck[k] == n and d.local(g.pos[k][0], g.pos[k][2])[0] < 0.4]
        x, z = d.at(-0.6, 0.0)                        # a point of its own before the foot: the grid may be coarse
        if not _blocked_at(world, x, z, height(x, z)):
            step = g.add((x, height(x, z), z))
            for k in foot:
                if abs(g.pos[step][1] - g.pos[k][1]) <= STEP_ON:
                    g.join(step, k)
            for j in range(ground):
                gap = math.hypot(x - g.pos[j][0], z - g.pos[j][2])
                if gap <= 2.9 and not world.blocked((x, z), (g.pos[j][0], g.pos[j][2]), 0.18):
                    g.join(step, j)
        for j in range(ground):
            u, v = d.local(g.pos[j][0], g.pos[j][2])
            if not (-REACH < u <= u_end + 0.25 and abs(v) <= d.width / 2 - 0.1):
                continue
            for k in foot:
                if math.hypot(g.pos[j][0] - g.pos[k][0], g.pos[j][2] - g.pos[k][2]) <= REACH and \
                        abs(g.pos[j][1] - g.pos[k][1]) <= STEP_ON:
                    g.join(j, k)
    g.ground_count = ground
    return g


def read_source(data):
    """Parse the source form back: (positions, {i: {j: flag}})."""
    count, = struct.unpack_from('<i', data, 4)
    o, pos = 8, []
    for _ in range(count):
        pos.append(struct.unpack_from('<3f', data, o))
        o += 44 + 4
    groups, = struct.unpack_from('<i', data, o)
    o += 4
    links = {}
    for _ in range(groups):
        k, n = struct.unpack_from('<ii', data, o)
        o += 8
        links[k] = {}
        for _ in range(n):
            j, _, _, _, flag = struct.unpack_from('<iBiiB', data, o)
            links[k][j] = flag
            o += 14
    assert o == len(data), 'trailing bytes'
    return pos, links


def stair_edges(ladders):
    """StairEdges text.  ladders: [(top xyz, bottom xyz, physics mesh name)] in WORLD coordinates.  Only UpLink
    entries are used by the compiler; shipped files list DownLink too.  The named mesh needs `VerticalStair` on its
    line in PhysicsGeom\\index.s3p, and its name must not be shared with a render record."""
    lines = []
    for top, bottom, name in ladders:
        for kind, a, b in (('UpLink', top, bottom), ('DownLink', bottom, top)):
            lines.append('Vertical %s   %f %f %f to %f %f %f   Node "mat_%s"' % (kind, *a, *b, name))
    return '\n'.join(lines + ['END', ''])
