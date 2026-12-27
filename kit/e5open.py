"""Turn a ported E5 level's solid blocks into buildings that can be entered.

E5 draws most houses as a closed box with door and window frames laid on it.  For each such box this cuts real
openings where the frames are, stands a second wall inside, lays floors, puts partitions and stairs in, and adds
walking points through it all.  The outside keeps E5's picture, roof and frames.  A door is opened only where
E5's own walking grid comes up to it.

open_blocks(objs, points, links) -> (pieces, dropped record numbers, points, links, report)
    objs:   [{'words', 'verts', 'uvs', 'faces', 'texture'}] in E5's record order
    points: [(position, two wall normals as 24 bytes, building number, 4 flag bytes)]
    links:  [[neighbour, ...]]
"""
import collections
import math
import random

import numpy as np

import autocorners
import geom

STOREY, WALL, HEAD = 3.0, 0.25, 2.4         # floor to floor, wall thickness, least headroom under the eave
STEP, STAIR_WIDE, GOING, RISE = 0.7, 1.2, 0.3, 0.2
PLASTER, BOARDS = 'wall_stone@concrete_002j', 'floor_wood@wood_001a'
ZERO, PLAIN = (0.0,) * 6, bytes((1, 0, 1, 0))


def _flat(obj):
    v = np.array(obj['verts'])
    return v.min(0), v.max(0)


class Side:
    """One of the four walls.  u runs along it, `out` is the way it faces."""

    def __init__(self, axis, at, out, u0, u1):
        self.axis, self.at, self.out, self.u0, self.u1 = axis, at, out, u0, u1     # axis: the fixed coordinate
        self.holes, self.faces = [], []

    def point(self, u, y, depth=0.0):
        p = self.at - self.out * depth
        return (p, y, u) if self.axis == 0 else (u, y, p)

    def xz(self, u, depth=0.0):
        p = self.point(u, 0.0, depth)
        return p[0], p[2]

    def facing(self, sign=1):
        return (self.out * sign, 0, 0) if self.axis == 0 else (0, 0, self.out * sign)


def find_shell(obj):
    """(sides, gable faces, other faces, eave) if this record is a plain box with walls worth opening."""
    words = obj['words'].split()
    if 'TREE' in words or 'VIRTUAL' in words or 'Building' in words:
        return None
    v = np.array(obj['verts'])
    walls, rest = [], []
    for face in obj['faces']:
        p = v[list(face)]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        size = np.linalg.norm(n)
        (walls if size > 1e-6 and abs(n[1]) < 0.15 * size else rest).append(face)
    if not 8 <= len(walls) <= 60:
        return None
    w = v[sorted({i for f in walls for i in f})]
    lo, hi = w.min(0), w.max(0)
    if hi[0] - lo[0] < 6 or hi[2] - lo[2] < 6 or max(hi[0] - lo[0], hi[2] - lo[2]) > 32 or hi[1] - lo[1] < 4.5:
        return None
    sides = [Side(0, float(lo[0]), -1, float(lo[2]), float(hi[2])), Side(0, float(hi[0]), 1, float(lo[2]), float(hi[2])),
             Side(2, float(lo[2]), -1, float(lo[0]), float(hi[0])), Side(2, float(hi[2]), 1, float(lo[0]), float(hi[0]))]
    for face in walls:
        p = v[list(face)]
        side = next((s for s in sides if np.all(np.abs(p[:, s.axis] - s.at) < 0.2)), None)
        if side is None:
            return None                                             # not a box: leave it alone
        side.faces.append(face)
    if not all(s.faces for s in sides):
        return None
    tops = collections.Counter(round(float(max(v[i][1] for i in f)), 1) for s in sides for f in s.faces)
    eave = max(t for t, n in tops.items() if n >= 4) if any(n >= 4 for n in tops.values()) else max(tops)
    gables = [f for s in sides for f in s.faces if min(v[i][1] for i in f) >= eave - 0.1]
    return sides, gables, rest, float(eave)


def decorations(objs, sides, skip):
    """[(side, kind, record number, u0, u1, y0, y1)] of the door leaves, window frames and panes on the walls."""
    out = []
    for k, obj in enumerate(objs):
        texture = obj['texture'].lower()
        kind = 'door' if texture.startswith('door_') else 'frame' if texture.startswith('custom_wood') else \
            'pane' if texture.startswith('window') else None
        if kind is None or k == skip:
            continue
        lo, hi = _flat(obj)
        for side in sides:
            u = 2 - side.axis
            if hi[side.axis] - lo[side.axis] < 0.45 and abs((lo[side.axis] + hi[side.axis]) / 2 - side.at) < 0.45 \
                    and lo[u] > side.u0 - 0.1 and hi[u] < side.u1 + 0.1:
                out.append((side, kind, k, float(lo[u]), float(hi[u]), float(lo[1]), float(hi[1])))
                break
    return out


def _uv_of(side, faces, obj):
    """A function (u, y) -> the picture coordinate E5 put there."""
    rows, want = [], []
    for face in faces:
        for i in face:
            p = obj['verts'][i]
            rows.append((p[2 - side.axis], p[1], 1.0))
            want.append(obj['uvs'][i])
    fit = np.linalg.lstsq(np.array(rows), np.array(want), rcond=None)[0]
    return lambda u, y: tuple(float(c) for c in np.array((u, y, 1.0)) @ fit)


def _rects(u0, u1, y0, y1, holes):
    """The rectangle minus the holes (u0, u1, y0, y1), as rectangles."""
    cuts = sorted({u0, u1} | {min(u1, max(u0, c)) for h in holes for c in h[:2]})
    out = []
    for a, b in zip(cuts, cuts[1:]):
        low = y0
        for h0, h1 in sorted((h[2], h[3]) for h in holes if h[0] <= a + 1e-4 and h[1] >= b - 1e-4):
            if h0 - low > 0.02:
                out.append((a, b, low, min(h0, y1)))
            low = max(low, h1)
        if y1 - low > 0.02:
            out.append((a, b, low, y1))
    return out


def _quad(piece, texture, level, corners, uvs, facing):
    piece.mesh(texture, level).poly(corners, uvs, facing)


def _wall_quad(piece, side, level, texture, rect, depth, sign, uv):
    a, b, c, d = rect
    corners = [side.point(a, c, depth), side.point(b, c, depth), side.point(b, d, depth), side.point(a, d, depth)]
    _quad(piece, texture, level, corners, [uv(a, c), uv(b, c), uv(b, d), uv(a, d)], side.facing(sign))


def _plain(u, y):
    return (u / 2.5, -y / 2.5)


def _box(piece, x0, x1, z0, z1, y0, y1, texture, level):
    """A thin slab or post with all six faces."""
    for y, up in ((y1, 1), (y0, -1)):
        q = [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]
        _quad(piece, texture, level, q, [(p[0] / 2.5, p[2] / 2.5) for p in q], (0, up, 0))
    for axis, at, sign in ((0, x0, -1), (0, x1, 1), (2, z0, -1), (2, z1, 1)):
        a, b = (z0, z1) if axis == 0 else (x0, x1)
        q = [(at, y0, a), (at, y0, b), (at, y1, b), (at, y1, a)] if axis == 0 else \
            [(a, y0, at), (b, y0, at), (b, y1, at), (a, y1, at)]
        _quad(piece, texture, level, q, [_plain(t, y) for t, y in ((a, y0), (b, y0), (b, y1), (a, y1))],
              (sign, 0, 0) if axis == 0 else (0, 0, sign))


def _slab(piece, x0, x1, z0, z1, y, hole, level):
    """A floor, with a rectangular hole (x0, x1, z0, z1) for the stairs."""
    if hole is None:
        _box(piece, x0, x1, z0, z1, y - 0.15, y, BOARDS, level)
        return
    a, b, c, d = hole
    for r in ((x0, a, z0, z1), (b, x1, z0, z1), (a, b, z0, c), (a, b, d, z1)):
        if r[1] - r[0] > 0.05 and r[3] - r[2] > 0.05:
            _box(piece, *r, y - 0.15, y, BOARDS, level)


def _crosses(p, q, segments, keep=0.28):
    """Does the walk p-q (x, z) come within `keep` of one of the wall segments?"""
    for a, b in segments:
        for t in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
            x, z = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
            dx, dz = b[0] - a[0], b[1] - a[1]
            s = max(0.0, min(1.0, ((x - a[0]) * dx + (z - a[1]) * dz) / (dx * dx + dz * dz or 1.0)))
            if math.hypot(x - a[0] - dx * s, z - a[1] - dz * s) < keep:
                return True
    return False


class Grid:
    def __init__(self, points, links):
        self.points = list(points)
        self.links = [list(n) for n in links]

    def add(self, pos, building):
        self.points.append((pos, ZERO, PLAIN))
        self.links.append([])
        return len(self.points) - 1

    def join(self, i, j):
        if i != j and j not in self.links[i]:
            self.links[i].append(j)
            self.links[j].append(i)

    def near(self, pos, reach, among, rise=0.6):
        return [k for k in among if abs(self.points[k][0][1] - pos[1]) <= rise
                and math.hypot(self.points[k][0][0] - pos[0], self.points[k][0][2] - pos[2]) <= reach]


def _openings(u0, u1, gaps):
    """The solid stretches of u0..u1 once the gaps are taken out."""
    at, out = u0, []
    for a, b in sorted(gaps):
        if a - at > 0.05:
            out.append((at, a))
        at = max(at, b)
    if u1 - at > 0.05:
        out.append((at, u1))
    return out


def one(objs, shell_at, shell, number, grid, outside, solid, rng, rooms_wanted):
    """Open one shell.  Returns (piece, record numbers to drop, a line for the report) or None."""
    sides, gables, rest, eave = shell
    obj = objs[shell_at]
    decor = decorations(objs, sides, shell_at)
    if not any(d[1] in ('door', 'frame') for d in decor):
        return None
    def ways_out(side, u, y):
        """The points of E5's grid that can be walked to straight from outside a doorway here."""
        x, z = side.xz(u, -0.55)
        near = sorted(grid.near((x, y, z), 5.0, outside, 1.3), key=lambda k: math.dist((x, y, z), grid.points[k][0]))
        return [k for k in near[:12] if not solid.through((x, y, z), grid.points[k][0])][:4]

    # doors E5's walking grid comes up to: these lead somewhere
    doors = []
    for side, kind, k, u0, u1, y0, y1 in decor:
        if kind != 'door' or u1 - u0 < 0.9:
            continue
        if ways_out(side, (u0 + u1) / 2, y0):
            doors.append((side, k, u0, u1, y0))
    if not doors:
        return None
    if len(doors) < 2:                                        # one more, cut where the wall is bare
        ground = min(d[4] for d in doors)
        for side in sorted(sides, key=lambda s: s is doors[0][0]):
            span = side.u1 - side.u0
            for f in (0.5, 0.3, 0.7, 0.18, 0.82, 0.4, 0.6, 0.12, 0.88):
                u = side.u0 + span * f
                if not any(d[0] is side and d[3] > u0 - 1.2 and d[4] < u1 + 1.2
                           for d in decor for u0, u1 in [(u - 0.65, u + 0.65)]) \
                        and ways_out(side, u, ground):
                    doors.append((side, -1, u - 0.65, u + 0.65, ground))
                    break
            if len(doors) > 1:
                break
    base = min(d[4] for d in doors)
    floors = [base]
    while floors[-1] + STOREY + HEAD <= eave + 0.15:
        floors.append(floors[-1] + STOREY)
    x0, x1, z0, z1 = sides[0].at + WALL, sides[1].at - WALL, sides[2].at + WALL, sides[3].at - WALL
    along = 2 if z1 - z0 >= x1 - x0 else 0                     # the long axis
    lo_long, hi_long = (z0, z1) if along == 2 else (x0, x1)
    lo_wide, hi_wide = (x0, x1) if along == 2 else (z0, z1)
    long_sides = sides[:2] if along == 2 else sides[2:]

    def xz(l, w):
        return (w, l) if along == 2 else (l, w)

    opened = [(side, k, u0, u1, floor) for side, k, u0, u1, y0 in doors for floor in floors if abs(y0 - floor) < 0.4]
    # the stairs: a flight along a long wall that no door or partition is in the way of
    steps = round(STOREY / RISE)
    run = steps * GOING
    stair = None
    if len(floors) > 1:
        slide = [lo_long + 1.0 + 0.5 * k for k in range(max(0, int((hi_long - lo_long - run - 2.0) / 0.5) + 1))]
        for side, start in ((s, t) for t in slide + [hi_long - 1.0 - run] for s in long_sides):
            if start < lo_long + 0.9 or start + run > hi_long - 0.9:
                continue
            if not any(s is side and u1 > start - 1.2 and u0 < start + run + 1.2 for s, _, u0, u1, _ in opened):
                stair = (side, start)
                break
        if stair is None:
            floors = floors[:1]
            opened = [o for o in opened if o[4] == base]
    # partitions across the long axis, clear of windows, doors and the stairs
    parts = []
    length = hi_long - lo_long
    many = 2 if length >= 13 else 1 if length >= 8 else 0
    if not rooms_wanted:
        many = 0
    for k in range(many):
        want = lo_long + length * (k + 1) / (many + 1)
        for shift in (0.0, 0.6, -0.6, 1.2, -1.2, 1.8, -1.8):
            at = want + shift
            blocked = any(s in long_sides and h0 - 0.35 < at < h1 + 0.35 for s, _, _, h0, h1, _, _ in decor)
            if stair and stair[1] - 0.9 < at < stair[1] + run + 0.9:
                blocked = True
            if not blocked and lo_long + 2.2 < at < hi_long - 2.2:
                door = lo_wide + 0.5 if (k + number) % 2 else hi_wide - 1.7
                if stair and stair[0] is long_sides[0 if (k + number) % 2 else 1]:
                    door = hi_wide - 1.7 if (k + number) % 2 else lo_wide + 0.5
                parts.append((at, door))
                break

    piece = geom.Piece(building=True)
    piece.lamps = []
    drop = {shell_at}
    drop |= {k for side, k, *_ in opened if k >= 0}
    top_level = len(floors) + 1
    # windows that open onto a floor
    for side, kind, k, u0, u1, y0, y1 in decor:
        if kind == 'frame' and u1 - u0 > 0.8 and y1 - y0 > 1.0:
            mid = (y0 + y1) / 2
            floor = next((f for f in floors if f + 0.6 <= mid < f + STOREY), None)
            if floor is not None:
                b0, b1 = max(y0 + 0.08, floor + 0.35), min(y1 - 0.08, floor + STOREY - 0.2, eave - 0.1)
                if b1 - b0 > 0.6:
                    side.holes.append((u0 + 0.08, u1 - 0.08, b0, b1))
    for side, kind, k, u0, u1, y0, y1 in decor:
        if kind == 'pane' and any(h[0] - 0.3 < (u0 + u1) / 2 < h[1] + 0.3 and h[2] - 0.3 < (y0 + y1) / 2 < h[3] + 0.3
                                  for h in side.holes):
            drop.add(k)
    for side, k, u0, u1, floor in opened:
        side.holes.append((u0 + 0.05, u1 - 0.05, floor - 0.02, floor + 2.6))

    low = float(min(v[1] for v in obj['verts']))
    mats = dict(zip((tuple(f) for f in obj['faces']), (m.rsplit('.', 1)[0] for m in obj['mats'])))
    walls = [tuple(f) for s in sides for f in s.faces]
    skin = collections.Counter(mats[f] for f in walls if min(obj['verts'][i][1] for i in f) < eave - 0.1
                               ).most_common(1)[0][0]
    for side in sides:
        own = [f for f in side.faces if mats[tuple(f)] == skin] or side.faces
        uv = _uv_of(side, own, obj)
        for rect in _rects(side.u0, side.u1, low, eave, side.holes):          # E5's picture outside
            _wall_quad(piece, side, 1, skin, rect, 0.0, 1, uv)
        for k, floor in enumerate(floors):                                    # plaster inside, storey by storey
            ceiling = floors[k + 1] if k + 1 < len(floors) else eave
            for rect in _rects(side.u0 + WALL, side.u1 - WALL, floor, ceiling, side.holes):
                _wall_quad(piece, side, k + 1, PLASTER, rect, WALL, -1, _plain)
        for h0, h1, b0, b1 in side.holes:                                     # the thickness around each opening
            level = next((k + 1 for k, f in enumerate(floors) if b0 < f + STOREY - 0.1), 1)
            for u, sign in ((h0, 1), (h1, -1)):
                q = [side.point(u, b0), side.point(u, b0, WALL), side.point(u, b1, WALL), side.point(u, b1)]
                _quad(piece, PLASTER, level, q, [(0, 0), (.1, 0), (.1, 1), (0, 1)],
                      (0, 0, sign) if side.axis == 0 else (sign, 0, 0))
            for y, up in ((b0, 1), (b1, -1)):
                q = [side.point(h0, y), side.point(h1, y), side.point(h1, y, WALL), side.point(h0, y, WALL)]
                _quad(piece, PLASTER, level, q, [(0, 0), (1, 0), (1, .1), (0, .1)], (0, up, 0))
    for faces, level in ((gables, top_level), (rest, top_level)):             # roof and gables as E5 had them
        for face in faces:
            p = [obj['verts'][i] for i in face]
            if max(q[1] for q in p) <= low + 0.05:
                continue                                                      # the underside of the box
            m = piece.mesh(mats[tuple(face)], level)
            n = len(m.verts)
            m.verts += [tuple(q) for q in p]
            m.uvs += [tuple(obj['uvs'][i]) for i in face]
            m.faces.append((n, n + 1, n + 2))

    # floors, partitions, stairs
    holes = [None] * len(floors)
    if stair and len(floors) > 1:
        side, start = stair
        near = side.at - side.out * WALL
        far = near - side.out * STAIR_WIDE
        a, b = sorted((near, far))
        hole = (a, b, start, start + run) if along == 2 else (start, start + run, a, b)
        holes[1:] = [hole] * (len(floors) - 1)
    for k, floor in enumerate(floors):
        _slab(piece, x0, x1, z0, z1, floor + 0.02, holes[k], k + 1)
    inner = [(x0, floors[0] + 0.03, z0), (x1, floors[0] + 0.03, z0), (x1, floors[0] + 0.03, z1),
             (x0, floors[0] + 0.03, z1)]
    piece.mesh(BOARDS, 1, 'inner').poly(inner, [(q[0] / 2.5, q[2] / 2.5) for q in inner], (0, 1, 0))
    for k, floor in enumerate(floors):
        ceiling = (floors[k + 1] if k + 1 < len(floors) else eave) - 0.15
        for at, door in parts:
            for a, b in _openings(lo_wide, hi_wide, [(door, door + 1.2)]):
                box = (a, b, at - 0.08, at + 0.08) if along == 2 else (at - 0.08, at + 0.08, a, b)
                _box(piece, *box, floor, ceiling, PLASTER, k + 1)
            box = (door, door + 1.2, at - 0.08, at + 0.08) if along == 2 else (at - 0.08, at + 0.08, door, door + 1.2)
            _box(piece, *box, floor + 2.2, ceiling, PLASTER, k + 1)

    # walking points, floor by floor
    inside = []                                                               # per floor
    for k, floor in enumerate(floors):
        walls = [(xz(at, a), xz(at, b)) for at, door in parts for a, b in _openings(lo_wide, hi_wide,
                                                                                    [(door, door + 1.2)])]
        here = []
        for i in range(int((x1 - x0 - 0.7) / STEP) + 1):
            for j in range(int((z1 - z0 - 0.7) / STEP) + 1):
                p = (x0 + 0.35 + i * STEP, z0 + 0.35 + j * STEP)
                if _crosses(p, p, walls):
                    continue
                if stair and (k == 0 or holes[k]):
                    a, b, c, d = holes[1]
                    if a - 0.25 < p[0] < b + 0.25 and c - 0.25 < p[1] < d + 0.25:
                        continue
                here.append(grid.add((p[0], floor + 0.02, p[1]), number))
        for i in here:
            a = grid.points[i][0]
            for j in here:
                b = grid.points[j][0]
                if j > i and math.hypot(a[0] - b[0], a[2] - b[2]) <= 1.15 \
                        and not _crosses((a[0], a[2]), (b[0], b[2]), walls, 0.2):
                    grid.join(i, j)
        inside.append(here)
    if stair and len(floors) > 1:
        side, start = stair
        mid = side.at - side.out * (WALL + STAIR_WIDE / 2)
        for k in range(len(floors) - 1):
            y0 = floors[k] + 0.02
            for s in range(steps):                                            # solid steps
                a, b = sorted((side.at - side.out * WALL, side.at - side.out * (WALL + STAIR_WIDE)))
                u = start + s * GOING
                box = (a, b, u, u + GOING) if along == 2 else (u, u + GOING, a, b)
                _box(piece, *box, y0 + s * RISE - 0.05, y0 + (s + 1) * RISE, BOARDS, k + 1)
            chain = []
            for t in range(int(run / 0.6) + 2):
                u = min(run, t * 0.6)
                p = xz(start + u, mid)
                chain.append(grid.add((p[0], y0 + STOREY * u / run, p[1]), number))
            for a, b in zip(chain, chain[1:]):
                grid.join(a, b)
            for end, u, level in ((chain[0], start - 0.5, k), (chain[-1], start + run + 0.5, k + 1)):
                p = xz(u, mid)
                foot = grid.add((p[0], floors[level] + 0.02, p[1]), number)
                grid.join(end, foot)
                for j in grid.near(grid.points[foot][0], 1.1, inside[level], 0.1):
                    grid.join(foot, j)
    for side, k, u0, u1, floor in opened:
        u = (u0 + u1) / 2
        chain = []
        for depth in (WALL + 0.55, WALL / 2, -0.55):
            x, z = side.xz(u, depth)
            chain.append(grid.add((x, floor + 0.02, z), number if depth > 0 else 0))
        grid.join(chain[0], chain[1])
        grid.join(chain[1], chain[2])
        level = floors.index(floor)
        for j in grid.near(grid.points[chain[0]][0], 1.2, inside[level], 0.1):
            grid.join(chain[0], j)
        for j in ways_out(side, u, floor):
            grid.join(chain[2], j)
    piece.footprint = (sides[0].at, sides[2].at, sides[1].at, sides[3].at)
    for side, k, u0, u1, floor in opened:
        if floor == floors[0]:
            x, z = side.xz((u0 + u1) / 2, -0.45)
            piece.lamps.append((x, floor + 2.85, z, 7.0, 1.2))
    for floor in floors:
        piece.lamps.append(((x0 + x1) / 2, floor + 2.5, (z0 + z1) / 2 + 0.6, 6.0, 0.9))
    line = '%.0f x %.0f m, %d floor(s), %d rooms each, %d doors, %d windows' % (
        x1 - x0, z1 - z0, len(floors), len(parts) + 1, len(opened),
        sum(1 for s in sides for h in s.holes if h[3] - h[2] < 2.0))
    return piece, drop, line, floors


def corner_points(piece, floors, building, grid):
    """A fast-turn point at every corner and doorway edge of the new walls (and the outside corners), as walk.grid
    places them.  Returns how many corners had no walking point to hang one on."""
    tris = [tuple(m.verts[i] for i in f) for (t, level, kind), m in piece.meshes.items() if kind == 'solid'
            for f in m.faces]
    x0, z0, x1, z1 = piece.footprint
    nowhere = 0
    for floor in floors:
        here = [k for k, p in enumerate(grid.points) if abs(p[0][1] - floor) < 0.45 and grid.links[k]
                and x0 - 2.5 < p[0][0] < x1 + 2.5 and z0 - 2.5 < p[0][2] < z1 + 2.5]
        walls = autocorners.faces(tris, floor + 0.7)
        found = [(p, a, b, 0.1) for p, a, b in autocorners.doorways(tris, floor)]
        for cut in (1.3, 0.8):
            found += [(p, a, b, 0.4) for p, a, b in autocorners.corners(tris, floor + cut)]
        taken = []
        for (x, z), n1, n2, reach in found:
            if any(abs(u - x) < reach and abs(v - z) < reach and autocorners._same(a, b, n1, n2) for u, v, a, b in taken):
                continue
            near = sorted((math.dist((x, z), (grid.points[k][0][0], grid.points[k][0][2])), k) for k in here)
            near = [k for d, k in near if d <= 1.7 and not autocorners._crosses(
                (x, z), (grid.points[k][0][0], grid.points[k][0][2]), walls)]
            if not near:
                nowhere += x0 < x < x1 and z0 < z < z1          # outside corners are E5's affair
                continue
            taken.append((x, z, n1, n2))
            y = grid.points[near[0]][0][1]
            k = len(grid.points)
            grid.points.append(((x, y, z), (n1[0], 0.0, n1[1], n2[0], 0.0, n2[1]), bytes((1, 1, 1, 1))))
            grid.links.append([])
            for j in near[:6]:
                grid.join(k, j)
    return nowhere


class Walls:
    """Upright triangles, to ask whether a walk from a to b goes through one."""

    def __init__(self, tris):
        tris = np.array(tris, float).reshape(-1, 3, 3)
        n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
        size = np.linalg.norm(n, axis=1)
        tris = tris[(size > 1e-6) & (np.abs(n[:, 1]) < 0.3 * size)]
        self.a, self.e1, self.e2 = tris[:, 0], tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]

    def through(self, a, b, heights=(0.6, 1.0, 1.3)):
        a, b = np.array(a, float), np.array(b, float)
        d = b - a
        h = np.cross(d, self.e2)
        det = (self.e1 * h).sum(1)
        ok = np.abs(det) > 1e-9
        f = np.where(ok, 1 / np.where(ok, det, 1), 0)
        for up in heights:
            s = a + (0, up, 0) - self.a
            u, q = f * (s * h).sum(1), np.cross(s, self.e1)
            v, t = f * (q @ d), f * (self.e2 * q).sum(1)
            if (ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (t > 0.01) & (t < 0.99)).any():
                return True
        return False


def prune(pieces, grid):
    """Take out every walking link that passes through one of the new walls."""
    walls = Walls([[m.verts[i] for i in f] for p in pieces for (t, level, kind), m in p.meshes.items()
                   if kind == 'solid' for f in m.faces])
    cut = 0
    for i, near in enumerate(grid.links):
        for j in [j for j in near if j > i]:
            if walls.through(grid.points[i][0], grid.points[j][0]):
                grid.links[i].remove(j)
                grid.links[j].remove(i)
                cut += 1
    return cut


def open_blocks(objs, points, links, first_number=3, seed=1):
    rng = random.Random(seed)
    grid = Grid(points, links)
    seen, best = set(), set()
    for start in range(len(points)):                          # doors lead to the grid's main body only
        if start not in seen:
            area, todo = {start}, [start]
            while todo:
                for j in links[todo.pop()]:
                    if j not in area:
                        area.add(j)
                        todo.append(j)
            seen |= area
            best = max(best, area, key=len)
    outside = sorted(best)
    solid = Walls([[o['verts'][i] for i in f] for o in objs if 'PASSABLE' not in o['words'].split()
                   and not o['texture'].lower().startswith(('door_', 'custom_wood', 'window')) for f in o['faces']])
    pieces, drop, report, done_floors = [], set(), [], []
    number = first_number
    for k, obj in enumerate(objs):
        shell = find_shell(obj)
        if shell is None:
            continue
        done = one(objs, k, shell, number, grid, outside, solid, rng, rooms_wanted=number % 3 != 0)
        if done is None:
            continue
        pieces.append(done[0])
        done_floors.append((done[0], done[3], number))
        drop |= done[1]
        report.append('building %d (%s): %s' % (number, obj['texture'], done[2]))
        number += 1
    stranded = 0
    for piece, floors, building in done_floors:
        stranded += corner_points(piece, floors, building, grid)
    report.append('turn points that found nowhere to stand: %d' % stranded)
    cut = prune(pieces, grid)
    report.append('walking links removed where they went through a new wall: %d' % cut)
    return pieces, drop, grid.points, grid.links, report
