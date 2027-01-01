"""Relief, water, bridges and rails for maps converted from mock-ups (kit/urban_mockup.py).

Field(mock, footprints) turns a mock-up's "elevation", "water" and "bridges" into one height grid, a point every
metre.  The grid travels in the layout as an entry of "plateaus" ({"field": {...}}); importing this module teaches
kit/terrain.py to read it, so that build.py draws it and walks on it like any other ground.  It is imported at
build time by kit/urban_props_terrain.py, which urban_prefabs picks up with the other urban_props* modules.

How a mock-up is read:
  retaining   cliffs.  A gap of up to 24 m between two loose ends counts as part of the same edge (that is where
              stairs and roads go up), and a loose end within 30 m of the map's edge runs on to it.  Which side is
              higher comes from the stairs.
  stairs      a straight ramp of ground inside the rectangle, with treads laid on it.  No ladders.
  roads       wherever one crosses a change of level it is given a ramp of 1 in 4.
  contours    a line with no retaining wall near it is a gentle bank up to its height.
  water       ground 2.2 m down with a water surface; nobody can walk in it.  Bridges are walking decks; a road
              that crosses water with no bridge gets one.
"""
import base64
import collections
import math
import struct
import zlib

import assets
import terrain as land
from geom import Piece
import urban_textures_props                  # noqa: F401  (the water texture)
from urban_textures import T

DEPTH = 2.2             # water bed below the lowest bank
SURFACE = 1.5           # water surface above the bed
GAP = 24.0              # widest opening in a retaining edge
TO_EDGE = 30.0          # a loose end this near the map's edge runs on to it
NUDGE = 0.23            # walls are read this far off the grid's points, so no point lies on one


# ------------------------------------------------------------------------------------------- the ground hook
def _decode(spec):
    if '_grid' not in spec:
        n, m = spec['n']
        raw = zlib.decompress(base64.b64decode(spec['data']))
        values = struct.unpack('<%dh' % (n * m), raw)
        spec['_grid'] = [[v / 100.0 for v in values[i * m:(i + 1) * m]] for i in range(n)]
    return spec['_grid']


def sample(grid, half, x, z):
    """Height of a 1 m grid at (x, z), the edge values carried on beyond it."""
    n, m = len(grid), len(grid[0])
    u, v = min(max(x + half, 0.0), n - 1.0), min(max(z + half, 0.0), m - 1.0)
    i, j = min(int(u), n - 2), min(int(v), m - 2)
    u, v = u - i, v - j
    a, b = grid[i], grid[i + 1]
    return (a[j] * (1 - u) + b[j] * u) * (1 - v) + (a[j + 1] * (1 - u) + b[j + 1] * u) * v


def _patch():
    if getattr(land.Terrain, '_field_ready', False):
        return
    plain, pad = land.Terrain._plateau, land.Terrain.add_pad

    def plateau(p, x, z):
        if 'field' in p:
            return sample(_decode(p['field']), p['field']['half'], x, z)
        return plain(p, x, z)

    def add_pad(self, x0, z0, x1, z1):
        if any('field' in p for p in self.plateaus):           # the field is already level under buildings
            return self.natural((x0 + x1) / 2, (z0 + z1) / 2)
        return pad(self, x0, z0, x1, z1)

    land.Terrain._plateau = staticmethod(plateau)
    land.Terrain.add_pad = add_pad
    land.Terrain._field_ready = True


# ------------------------------------------------------------------------------------------------- geometry
def _smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def _nearest(p, a, b):
    """(distance to the segment a-b, how far along it 0..1)."""
    dx, dz = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / max(dx * dx + dz * dz, 1e-9)))
    return math.dist(p, (a[0] + dx * t, a[1] + dz * t)), t


def _crosses(a, b, c, d):
    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return side(a, b, c) * side(a, b, d) <= 0 and side(c, d, a) * side(c, d, b) <= 0


def _inside(p, polygon):
    x, z, hit = p[0], p[1], False
    for (ax, az), (bx, bz) in zip(polygon, polygon[1:] + polygon[:1]):
        if (az > z) != (bz > z) and x < ax + (bx - ax) * (z - az) / (bz - az):
            hit = not hit
    return hit


class Path:
    """A polyline by distance along it."""

    def __init__(self, points):
        self.points = [tuple(p) for k, p in enumerate(points) if not k or math.dist(p, points[k - 1]) > 0.01]
        self.at_point = [0.0]
        for a, b in zip(self.points, self.points[1:]):
            self.at_point.append(self.at_point[-1] + math.dist(a, b))
        self.length = self.at_point[-1]

    def at(self, s):
        s = max(0.0, min(self.length, s))
        for k in range(len(self.points) - 1):
            if s <= self.at_point[k + 1] + 1e-9:
                t = (s - self.at_point[k]) / (self.at_point[k + 1] - self.at_point[k])
                a, b = self.points[k], self.points[k + 1]
                return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        return self.points[-1]

    def nearest(self, p):
        """(distance, distance along)."""
        best = None
        for k, (a, b) in enumerate(zip(self.points, self.points[1:])):
            d, t = _nearest(p, a, b)
            if best is None or d < best[0]:
                best = d, self.at_point[k] + t * (self.at_point[k + 1] - self.at_point[k])
        return best


# ---------------------------------------------------------------------------------------------------- field
class Field:
    """heights[i][j] is the ground at (-half + i, -half + j)."""

    def __init__(self, mock, footprints=(), warn=lambda text: None):
        """footprints: [(centre x, z, width, depth)] of the buildings, levelled where they stand."""
        self.warn = warn
        self.half = int(max(mock['size'])) / 2.0
        self.n = int(2 * self.half) + 1
        e = mock.get('elevation') or {}
        # the walking square is as long as the longer side of the mock-up: what reaches the drawing's edge goes on
        self.drawn = (mock['size'][0] / 2.0, mock['size'][1] / 2.0)
        self.water_polys = [[self._stretch(p) for p in (w['polygon'] if isinstance(w, dict) else w)]
                            for w in mock.get('water', [])]
        self.stairs = [self._stair(s) for s in e.get('stairs', [])]
        n = self.n
        self.water = [[False] * n for _ in range(n)]
        for poly in self.water_polys:
            for i, j in self._in_box(poly):
                x, z = self.xz(i, j)
                if all(_inside((x + u, z + v), poly) for u in (-0.11, 0.13) for v in (-0.12, 0.14)):
                    self.water[i][j] = True
        walls = self._edges(e.get('retaining', []))
        self._regions(walls)
        self.h = self._levels(walls)
        self._banks(e, walls)
        self._flatten(footprints)
        self.bridges = [b for b in (self._bridge(p['polygon']) for p in mock.get('bridges', [])) if b]
        self._add_missing_bridges(mock['roads'])
        self._stair_ramps()
        self.ramps = self._road_ramps(mock['roads'])
        self._water_bed()
        self.walls = [(a, b) for a, b, _ in walls]
        self._stranded(mock)

    # ------------------------------------------------------------------------------------------- the basics
    def _stretch(self, p):
        return tuple(math.copysign(self.half + 1, c) if abs(c) >= d - 0.5 and d < self.half else c
                     for c, d in zip(p, self.drawn))

    def xz(self, i, j):
        return i - self.half, j - self.half

    def index(self, x, z):
        return (min(self.n - 1, max(0, int(round(x + self.half)))), min(self.n - 1, max(0, int(round(z + self.half)))))

    def height(self, x, z):
        return sample(self.h, self.half, x, z)

    def wet(self, x, z):
        i, j = self.index(x, z)
        return self.water[i][j]

    def _in_box(self, points, grow=0.0):
        xs, zs = [p[0] for p in points], [p[1] for p in points]
        i0, j0 = self.index(min(xs) - grow, min(zs) - grow)
        i1, j1 = self.index(max(xs) + grow, max(zs) + grow)
        for i in range(i0, i1 + 1):
            for j in range(j0, j1 + 1):
                yield i, j

    def spread(self, x, z, w, d):
        """(lowest, highest) ground under a w x d rectangle."""
        got = [self.height(x + u * w / 2, z + v * d / 2) for u in (-1, -0.5, 0, 0.5, 1) for v in (-1, -0.5, 0, 0.5, 1)]
        return min(got), max(got)

    @staticmethod
    def _stair(s):
        (x, z), (w, d), up = s['at'], s['size'], s['up']
        cx, cz = x + w / 2, z + d / 2
        length = d if up in 'NS' else w
        ux, uz = {'N': (0, 1), 'S': (0, -1), 'E': (1, 0), 'W': (-1, 0)}[up]
        return {'rect': (x, z, x + w, z + d), 'foot': (cx - ux * length / 2, cz - uz * length / 2),
                'up': (ux, uz), 'length': length, 'width': w if up in 'NS' else d}

    def on_stair(self, x, z, grow=0.0):
        return any(s['rect'][0] - grow <= x <= s['rect'][2] + grow and s['rect'][1] - grow <= z <= s['rect'][3] + grow
                   for s in self.stairs)

    # ---------------------------------------------------------------------------------- terraces from walls
    def _edges(self, retaining):
        """[(a, b, drop)]: the retaining walls, their openings closed."""
        segs, ends = [], collections.Counter()
        for wall in retaining:
            pts = [tuple(p) for p in wall['points']]
            drop = wall.get('drop', 3)
            for a, b in zip(pts, pts[1:]):
                mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                length = math.dist(a, b)
                nx, nz = -(b[1] - a[1]) / length, (b[0] - a[0]) / length
                if any(self.wet(mid[0] + nx * s, mid[1] + nz * s) for s in (-2.0, 2.0)):
                    continue                                    # the bank of a river: the water makes it
                segs.append((a, b, drop))
                ends[a] += 1
                ends[b] += 1
        loose = [p for p, k in ends.items() if k == 1]
        other = {}
        for a, b, drop in segs:
            other.setdefault(a, (b, drop))
            other.setdefault(b, (a, drop))
        closed = set()
        for d, p, q in sorted((math.dist(p, q), p, q) for p in loose for q in loose if p < q):
            if d <= GAP and p not in closed and q not in closed and other[p][0] != q:
                segs.append((p, q, other[p][1]))
                closed |= {p, q}
        for p in loose:
            if p in closed:
                continue
            (qx, qz), drop = other[p]
            ux, uz = p[0] - qx, p[1] - qz
            length = math.hypot(ux, uz)
            ux, uz = ux / length, uz / length
            short, far = [min((edge[k] - c * math.copysign(1.0, u)) / abs(u) if abs(u) > 1e-6 else 1e9
                              for k, (c, u) in enumerate(((p[0], ux), (p[1], uz))))
                          for edge in (self.drawn, (self.half, self.half))]
            if -0.5 < short <= TO_EDGE:
                segs.append((p, (p[0] + ux * (far + 1.5), p[1] + uz * (far + 1.5)), drop))
        return segs

    def _regions(self, walls):
        n = self.n
        cut = set()
        for a, b, _ in walls:
            a, b = (a[0] + NUDGE, a[1] + NUDGE), (b[0] + NUDGE, b[1] + NUDGE)
            for i, j in self._in_box((a, b), 1.5):
                p = self.xz(i, j)
                for k, l in ((i + 1, j), (i, j + 1)):
                    if k < n and l < n and _crosses(p, self.xz(k, l), a, b):
                        cut.add((i, j, k, l))
        self.cut = cut
        region = [[-1] * n for _ in range(n)]
        count = 0
        for i0 in range(n):
            for j0 in range(n):
                if region[i0][j0] >= 0:
                    continue
                region[i0][j0] = count
                todo = [(i0, j0)]
                while todo:
                    i, j = todo.pop()
                    for k, l, key in ((i + 1, j, (i, j, i + 1, j)), (i - 1, j, (i - 1, j, i, j)),
                                      (i, j + 1, (i, j, i, j + 1)), (i, j - 1, (i, j - 1, i, j))):
                        if 0 <= k < n and 0 <= l < n and region[k][l] < 0 and key not in cut:
                            region[k][l] = count
                            todo.append((k, l))
                count += 1
        self.region, self.regions = region, count

    def _region(self, x, z):
        i, j = self.index(x, z)
        return self.region[i][j]

    def _levels(self, walls):
        rise = collections.defaultdict(list)                    # region -> [(other region, height difference)]

        def link(low, high, drop):
            if low != high:
                rise[low].append((high, drop))
                rise[high].append((low, -drop))

        joined = set()
        for s in self.stairs:
            (fx, fz), (ux, uz), length = s['foot'], s['up'], s['length']
            low = self._region(fx - ux * 1.2, fz - uz * 1.2)
            high = self._region(fx + ux * (length + 1.2), fz + uz * (length + 1.2))
            middle = (fx + ux * length / 2, fz + uz * length / 2)
            drop = min(walls, key=lambda w: _nearest(middle, w[0], w[1])[0])[2] if walls else 3
            if low == high:
                self.warn('a stair near (%.0f, %.0f) starts and ends on the same level' % middle)
            link(low, high, drop)
            joined.add(frozenset((low, high)))
        for a, b, drop in walls:                                # edges no stair climbs: the north or east is higher
            length = math.dist(a, b)
            nx, nz = -(b[1] - a[1]) / length, (b[0] - a[0]) / length
            if nz < -0.3 or (abs(nz) <= 0.3 and nx < 0):
                nx, nz = -nx, -nz
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            low = self._region(mid[0] - nx * 1.5, mid[1] - nz * 1.5)
            high = self._region(mid[0] + nx * 1.5, mid[1] + nz * 1.5)
            if frozenset((low, high)) not in joined:
                joined.add(frozenset((low, high)))
                rise[low].append((high, drop, 'guess'))
                rise[high].append((low, -drop, 'guess'))
        level = {}
        for root in range(self.regions):
            if root in level:
                continue
            level[root] = 0.0
            group, sure, guess = [root], collections.deque([root]), collections.deque()
            while sure or guess:
                if sure:
                    r = sure.popleft()
                    for link_ in rise[r]:
                        if len(link_) == 3:
                            guess.append((r,) + link_[:2])
                        elif link_[0] not in level:
                            level[link_[0]] = level[r] + link_[1]
                            group.append(link_[0])
                            sure.append(link_[0])
                else:
                    r, other, drop = guess.popleft()
                    if other not in level:
                        level[other] = level[r] + drop
                        group.append(other)
                        sure.append(other)
            low = min(level[r] for r in group)
            for r in group:
                level[r] -= low
        return [[level[self.region[i][j]] for j in range(self.n)] for i in range(self.n)]

    # ------------------------------------------------------------------------------- banks from contour lines
    def _banks(self, e, walls):
        contours = e.get('contours', [])
        free = []
        for c in contours:
            pts = [tuple(p) for p in c['points']]
            path = Path(pts)
            probes = [path.at(path.length * t) for t in (0.05, 0.25, 0.5, 0.75, 0.95)]
            near = sum(any(_nearest(p, a, b)[0] < 10.0 for a, b, _ in walls) for p in probes)
            if near < 2:
                free.append((c['height'], path))
        if not free:
            return
        slopes = e.get('slopes', [])
        below = 0.0
        for height, path in sorted(free, key=lambda f: f[0]):
            step, below = height - below, height
            higher = [p for h, p in free if h > height]
            lower = [p for h, p in free if h < height]
            if slopes:
                ux, uz = {'N': (0, 1), 'S': (0, -1), 'E': (1, 0), 'W': (-1, 0)}[slopes[0].get('uphill', 'N')[0]]
            else:
                mine = path.at(path.length / 2)
                other = (higher or lower or [None])[0]
                if other is None:
                    ux, uz = 0.0, 1.0
                else:
                    o = other.at(other.length / 2)
                    ux, uz = o[0] - mine[0], o[1] - mine[1]
                    if not higher:
                        ux, uz = -ux, -uz
            run = max(8.0, abs(step) / 0.2)
            a, b = path.points[0], path.points[-1]
            side = 1 if -(b[1] - a[1]) * ux + (b[0] - a[0]) * uz >= 0 else -1      # which side of the line is uphill
            for i in range(self.n):
                for j in range(self.n):
                    p = self.xz(i, j)
                    best = None
                    for q, r in zip(path.points, path.points[1:]):
                        d, t = _nearest(p, q, r)
                        if best is None or d < best[0]:
                            cross = (r[0] - q[0]) * (p[1] - q[1]) - (r[1] - q[1]) * (p[0] - q[0])
                            best = d, 1 if cross * side >= 0 else -1
                    self.h[i][j] += step * max(0.0, min(1.0, best[0] * best[1] / run + 0.5))

    # ---------------------------------------------------------------------------------------- under buildings
    def _flatten(self, footprints):
        for cx, cz, w, d in footprints:
            x0, z0, x1, z1 = cx - w / 2, cz - d / 2, cx + w / 2, cz + d / 2
            low, high = self.spread(cx, cz, w, d)
            if high - low > 1.2:
                self.warn('a building at (%.0f, %.0f) stands across a change of level (%.1f m)' % (cx, cz, high - low))
            level, mine = self.height(cx, cz), self._region(cx, cz)
            for i, j in self._in_box(((x0, z0), (x1, z1)), 3.5):
                if self.region[i][j] != mine:
                    continue
                x, z = self.xz(i, j)
                off = math.hypot(max(x0 - x, 0, x - x1), max(z0 - z, 0, z - z1))
                weight = _smooth(1 - (off - 1.0) / 2.5)
                if weight:
                    self.h[i][j] += (level - self.h[i][j]) * weight

    # ------------------------------------------------------------------------------------------------ bridges
    def _clear_end(self, p, ux, uz):
        """Walk outwards from a bridge end until it stands on level, dry ground."""
        x, z = p
        for _ in range(20):
            if not self.wet(x, z) and not self.wet(x + ux, z + uz) and \
                    abs(self.height(x, z) - self.height(x + ux * 1.5, z + uz * 1.5)) < 0.3:
                break
            x, z = x + ux * 0.5, z + uz * 0.5
        return x, z

    def _bridge(self, polygon):
        xs, zs = [p[0] for p in polygon], [p[1] for p in polygon]
        cx, cz = (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2
        w, d = max(xs) - min(xs), max(zs) - min(zs)
        best = None
        for ux, uz, length, width in ((1.0, 0.0, w, d), (0.0, 1.0, d, w)):
            a = self._clear_end((cx - ux * length / 2, cz - uz * length / 2), -ux, -uz)
            b = self._clear_end((cx + ux * length / 2, cz + uz * length / 2), ux, uz)
            ha, hb = (self.height(a[0] - ux, a[1] - uz), self.height(b[0] + ux, b[1] + uz))
            middle = [(a[0] + (b[0] - a[0]) * t / 10, a[1] + (b[1] - a[1]) * t / 10) for t in range(1, 10)]
            spans = sum(self.wet(*p) or self.height(*p) < min(ha, hb) - 1.0 for p in middle)
            score = (spans > 0, not self.wet(*a) and not self.wet(*b), -round(abs(ha - hb)), spans, length)
            if best is None or score > best[0]:
                best = score, {'a': a, 'b': b, 'width': width, 'high': (ha, hb)}
        bridge = best[1]
        if not best[0][0]:
            self.warn('a bridge at (%.0f, %.0f) spans nothing: left out' % (cx, cz))
            return None
        if abs(bridge['high'][0] - bridge['high'][1]) > 0.4:
            self.warn('the ends of the bridge at (%.0f, %.0f) are %.1f m apart in height'
                      % (cx, cz, abs(bridge['high'][0] - bridge['high'][1])))
        return bridge

    def on_bridge(self, x, z, grow=0.0):
        return any(_nearest((x, z), b['a'], b['b'])[0] <= b['width'] / 2 + grow for b in self.bridges)

    def _add_missing_bridges(self, roads):
        for road in roads:
            path = Path(road['points'])
            run = []
            for k in range(int(path.length * 2) + 2):
                p = path.at(k / 2)
                if k / 2 <= path.length and self.wet(*p) and max(abs(p[0]), abs(p[1])) < self.half - 1 and \
                        not self.on_bridge(*p, grow=1.0):
                    run.append(p)
                    continue
                if len(run) > 3:
                    a, b = run[0], run[-1]
                    length = math.dist(a, b)
                    ux, uz = (b[0] - a[0]) / length, (b[1] - a[1]) / length
                    a, b = self._clear_end(a, -ux, -uz), self._clear_end(b, ux, uz)
                    self.bridges.append({'a': a, 'b': b, 'width': road['width'],
                                         'high': (self.height(a[0] - ux, a[1] - uz), self.height(b[0] + ux, b[1] + uz))})
                    self.warn('a road crosses water at (%.0f, %.0f) with no bridge: one is added' % run[len(run) // 2])
                run = []

    # -------------------------------------------------------------------------------------------------- ramps
    def _stair_ramps(self):
        for s in self.stairs:
            (fx, fz), (ux, uz), length = s['foot'], s['up'], s['length']
            low = self.height(fx - ux * 1.2, fz - uz * 1.2)
            high = self.height(fx + ux * (length + 1.2), fz + uz * (length + 1.2))
            s['low'], s['high'] = low, high
            if (high - low) / length > 0.65:
                self.warn('the stair near (%.0f, %.0f) is too steep to walk' % (fx, fz))
            x0, z0, x1, z1 = s['rect']
            for i, j in self._in_box(((x0, z0), (x1, z1))):
                x, z = self.xz(i, j)
                if x0 - 0.01 <= x <= x1 + 0.01 and z0 - 0.01 <= z <= z1 + 0.01:
                    t = max(0.0, min(1.0, ((x - fx) * ux + (z - fz) * uz) / length))
                    self.h[i][j] = low + (high - low) * t

    def _road_ramps(self, roads):
        ramps, before = [], [row[:] for row in self.h]
        for road in roads:
            path = Path(road['points'])
            steps = int(path.length * 2)
            values = []
            for k in range(steps + 1):
                p = path.at(k / 2)
                skip = self.on_stair(*p, grow=1.0) or self.wet(*p) or self.on_bridge(*p, grow=1.0) or \
                    max(abs(p[0]), abs(p[1])) > self.half
                values.append(None if skip else sample(before, self.half, *p))
            k = 1
            while k <= steps:
                if values[k] is None or values[k - 1] is None or abs(values[k] - values[k - 1]) <= 0.45:
                    k += 1
                    continue
                first = k - 1
                while k <= steps and values[k] is not None and abs(values[k] - values[k - 1]) > 0.2:
                    k += 1
                a, b = values[first], values[min(k, steps)] if values[min(k, steps)] is not None else values[k - 1]
                if abs(b - a) < 0.6:
                    continue
                run = max(8.0, abs(b - a) / 0.25)
                middle = (first + k - 1) / 4
                start = max(0.0, min(middle - run / 2, path.length - run))
                ramps.append({'path': path, 'from': start, 'to': start + run, 'ends': (a, b),
                              'width': road['width']})
                half = road['width'] / 2 + 0.6
                for i, j in self._in_box([path.at(start + run * t / 8) for t in range(9)], half + 1):
                    p = self.xz(i, j)
                    d, s = path.nearest(p)
                    if d <= half and start <= s <= start + run and not self.water[i][j]:
                        self.h[i][j] = a + (b - a) * (s - start) / run
        return ramps

    def on_ramp(self, x, z, grow=0.0):
        for r in self.ramps:
            d, s = r['path'].nearest((x, z))
            if d <= r['width'] / 2 + grow and r['from'] - grow <= s <= r['to'] + grow:
                return True
        return False

    # -------------------------------------------------------------------------------------------------- water
    def _water_bed(self):
        self.bodies, seen = [], set()
        for i0 in range(self.n):
            for j0 in range(self.n):
                if not self.water[i0][j0] or (i0, j0) in seen:
                    continue
                body, shore, todo = [], [], [(i0, j0)]
                seen.add((i0, j0))
                while todo:
                    i, j = todo.pop()
                    body.append((i, j))
                    for k, l in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                        if not (0 <= k < self.n and 0 <= l < self.n):
                            continue
                        if not self.water[k][l]:
                            shore.append(self.h[k][l])
                        elif (k, l) not in seen:
                            seen.add((k, l))
                            todo.append((k, l))
                bed = (min(shore) if shore else 0.0) - DEPTH
                for i, j in body:
                    self.h[i][j] = bed
                self.bodies.append((set(body), bed))

    # ------------------------------------------------------------------------------------------------- checks
    def _stranded(self, mock):
        """Warn about ground nobody can walk to (by slope alone; the walking grid has the last word)."""
        def open_(i, j):
            return not self.water[i][j]

        start = self.index(*mock['entries'][0]['at']) if mock.get('entries') else (self.n // 2, self.n // 2)
        over = collections.defaultdict(list)
        for b in self.bridges:
            length = math.dist(b['a'], b['b'])
            ux, uz = (b['b'][0] - b['a'][0]) / length, (b['b'][1] - b['a'][1]) / length
            p = self.index(b['a'][0] - ux, b['a'][1] - uz)
            q = self.index(b['b'][0] + ux, b['b'][1] + uz)
            over[p].append(q)
            over[q].append(p)
        seen = set()

        def flood(first):
            group, todo = [first], [first]
            seen.add(first)
            while todo:
                i, j = todo.pop()
                near = [(k, l) for k, l in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1))
                        if 0 <= k < self.n and 0 <= l < self.n and abs(self.h[k][l] - self.h[i][j]) <= 0.75]
                for k, l in near + over.get((i, j), []):
                    if (k, l) not in seen and open_(k, l):
                        seen.add((k, l))
                        group.append((k, l))
                        todo.append((k, l))
            return group

        flood(start)
        for i in range(self.n):
            for j in range(self.n):
                if open_(i, j) and (i, j) not in seen:
                    group = flood((i, j))
                    if len(group) > 60:
                        xs, zs = zip(*(self.xz(*p) for p in group))
                        self.warn('no walkable way to %d m2 of ground at x %.0f..%.0f, z %.0f..%.0f'
                                  % (len(group), min(xs), max(xs), min(zs), max(zs)))

    # ----------------------------------------------------------------------------------------- what to write
    def plateau(self):
        values = [int(round(v * 100)) for row in self.h for v in row]
        data = zlib.compress(struct.pack('<%dh' % len(values), *values), 9)
        return {'field': {'half': self.half, 'n': [self.n, self.n], 'data': base64.b64encode(data).decode('ascii')}}

    def _rects(self, cells):
        """Unit cells (i, j) as few rectangles (x0, z0, x1, z1) as a simple sweep finds."""
        left, out = set(cells), []
        for i, j in sorted(cells):
            if (i, j) not in left:
                continue
            high = j
            while (i, high + 1) in left and high + 1 - j < 24:
                high += 1
            wide = i
            while wide + 1 - i < 24 and all((wide + 1, k) in left for k in range(j, high + 1)):
                wide += 1
            for a in range(i, wide + 1):
                for b in range(j, high + 1):
                    left.discard((a, b))
            out.append(self.xz(i, j) + self.xz(wide + 1, high + 1))
        return out

    def water_items(self):
        out = []
        for body, bed in self.bodies:
            drawn = {(i + u, j + v) for i, j in body for u in (-1, 0) for v in (-1, 0)
                     if 0 <= i + u < self.n - 1 and 0 <= j + v < self.n - 1}
            for k, l in list(drawn):                                  # carry it on beyond the map's edge
                for di, dj in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    if (di and k == (0 if di < 0 else self.n - 2)) or (dj and l == (0 if dj < 0 else self.n - 2)):
                        drawn |= {(k + di * s, l + dj * s) for s in range(1, 13)}
            i, j = min(body)
            x, z = self.xz(i, j)
            out.append({'asset': 'terrain_water', 'at': [x, z], 'options': {
                'faces': [[r[0] - x, r[1] - z, r[2] - x, r[3] - z] for r in self._rects(drawn)],
                'solid': [[r[0] - x, r[1] - z, r[2] - x, r[3] - z] for r in self._rects(drawn)],
                'level': SURFACE, 'depth': DEPTH}})
        return out

    def bridge_items(self):
        out = []
        for b in self.bridges:
            a, c = b['a'], b['b']
            x, z = (a[0] + c[0]) / 2, (a[1] + c[1]) / 2
            anchor = self.height(x, z)
            yaw = math.degrees(-math.atan2(c[1] - a[1], c[0] - a[0]))
            out.append({'asset': 'terrain_bridge', 'at': [round(x, 2), round(z, 2)], 'yaw': round(yaw % 360, 2),
                        'options': {'length': round(math.dist(a, c), 2), 'width': round(b['width'], 2),
                                    'high': round(max(b['high']) - anchor, 2),
                                    'drop': round(max(b['high']) - anchor, 2)}})
        return out

    def stair_items(self):
        out = []
        for s in self.stairs:
            (fx, fz), (ux, uz), length = s['foot'], s['up'], s['length']
            low, high = s['low'], s['high']
            if abs(high - low) < 0.3:
                continue
            treads = max(2, int(round(length / 0.6)))
            sides = []
            for side in (-1, 1):                                # ground beside the flight, at each tread
                off = s['width'] / 2 + 1.3
                px, pz = uz * side, -ux * side                  # local +x of the piece, in the map
                sides.append([round(self.height(fx + ux * length * (k + 0.5) / treads + px * off,
                                                fz + uz * length * (k + 0.5) / treads + pz * off) - low, 2)
                              for k in range(treads)])
            out.append({'asset': 'terrain_stair', 'at': [round(fx, 2), round(fz, 2)],
                        'yaw': round(math.degrees(math.atan2(ux, uz)) % 360, 2),
                        'options': {'width': s['width'], 'length': length, 'rise': round(high - low, 2),
                                    'left': sides[0], 'right': sides[1]}})
        return out

    def face_items(self):
        """Masonry over every cliff along a retaining edge or a water's side."""
        edges = list(self.walls)
        for poly in self.water_polys:
            edges += list(zip(poly, poly[1:] + poly[:1]))
        out, done = [], []
        for a, b in edges:
            length = math.dist(a, b)
            if length < 0.5:
                continue
            tx, tz = (b[0] - a[0]) / length, (b[1] - a[1]) / length
            nx, nz = -tz, tx
            found = []
            for k in range(int(length)):
                x, z = a[0] + tx * (k + 0.5), a[1] + tz * (k + 0.5)
                got = None
                if max(abs(x), abs(z)) < self.half - 0.5:
                    hs = [self.height(x + nx * o / 4, z + nz * o / 4) for o in range(-10, 11)]
                    steps = [hs[i + 2] - hs[i] for i in range(len(hs) - 2)]
                    top = max(range(len(steps)), key=lambda i: abs(steps[i]))
                    drop = hs[-1] - hs[0]
                    if abs(drop) > 1.0 and abs(steps[top]) > 0.4:
                        steep = [i for i, v in enumerate(steps) if abs(v) > abs(steps[top]) * 0.8]
                        off = ((steep[0] + steep[-1]) / 2 - 9) / 4
                        cx, cz, up = x + nx * off, z + nz * off, 1 if drop > 0 else -1
                        if not (self.on_stair(cx, cz, 0.3) or self.on_ramp(cx, cz, 0.3) or self.on_bridge(cx, cz, -0.5)
                                or any(math.dist((cx, cz), q) < 0.7 for q in done)):
                            got = (cx, cz, up, min(hs[0], hs[-1]), max(hs[0], hs[-1]), off)
                found.append(got)
            offs = sorted(r[5] for r in found if r)
            common = offs[len(offs) // 2] if offs else 0.0
            for k, r in enumerate(found):                # the same plane along the whole edge: no false corners
                if r and abs(r[5] - common) <= 0.75:
                    shift = common - r[5]
                    found[k] = (r[0] + nx * shift, r[1] + nz * shift) + r[2:5] + (common,)
            k = 0
            while k < len(found):
                if not found[k]:
                    k += 1
                    continue
                end = k
                while end + 1 < len(found) and found[end + 1] and end + 1 - k < 60 and \
                        found[end + 1][2] == found[k][2] and abs(found[end + 1][3] - found[k][3]) < 0.25 and \
                        abs(found[end + 1][4] - found[k][4]) < 0.25 and \
                        math.dist(found[end + 1][:2], found[end][:2]) < 1.4:
                    end += 1
                run = found[k:end + 1]
                done += [(r[0], r[1]) for r in run]
                up = run[0][2]
                cx = sum(r[0] for r in run) / len(run)
                cz = sum(r[1] for r in run) / len(run)
                px, pz = nx * up, nz * up                            # towards the high side
                at = (cx - px * 1.5, cz - pz * 1.5)
                low, high = run[0][3], run[0][4]
                anchor = self.height(*at)
                out.append({'asset': 'terrain_retaining', 'at': [round(at[0], 2), round(at[1], 2)],
                            'yaw': round(math.degrees(math.atan2(px, pz)) % 360, 2),
                            'options': {'length': float(end - k + 1), 'low': round(low - anchor, 2),
                                        'high': round(high - anchor, 2)}})
                k = end + 1
        return out

    def items(self):
        return self.water_items() + self.bridge_items() + self.stair_items() + self.face_items()

    def surfaced(self, path_points, width, surface):
        """[road entries] for a paved strip draped on the ground, broken at water and bridges."""
        path = Path(path_points)
        out, run = [], []
        for k in range(int(path.length) + 2):
            s = min(float(k), path.length)
            p = path.at(s)
            if k <= int(path.length) + 1 and not self.wet(*p) and not self.on_bridge(*p, grow=0.2):
                if not run or math.dist(run[-1], p) > 0.01:
                    run.append(p)
                if s < path.length:
                    continue
            if len(run) > 2:
                pts = [run[0]] + [p for p in path.points[1:-1]
                                  if run[0] != p and _nearest(p, run[0], run[-1])[0] < width * 4
                                  and path.nearest(run[0])[1] < path.nearest(p)[1] < path.nearest(run[-1])[1]] + [run[-1]]
                if Path(pts).length >= 1.5:
                    out.append({'points': [[round(v, 2) for v in p] for p in pts], 'width': round(width, 2),
                                'surface': surface})
            run = []
            if s >= path.length:
                break
        return out


# ------------------------------------------------------------------------------------------------- prefabs
def _box(*args, **options):                  # (imported when used: urban_prefabs loads this module itself)
    from urban_prefabs import _box as box
    box(*args, **options)


def _flat(*args, **options):
    from urban_prefabs import _flat as flat
    flat(*args, **options)


def terrain_water(rng, faces=(), solid=(), level=SURFACE, depth=DEPTH):
    """A sheet of water over the bed the piece stands on.  solid: rectangles nobody can walk in."""
    p = Piece()
    for x0, z0, x1, z1 in faces:
        _flat(p, x0, z0, x1, z1, level, T('water'), kind='road', scale=4.0)
    for x0, z0, x1, z1 in solid:
        p.block(x0, z0, x1, z1, 0.0, depth - 0.4)         # stops the bed and the foot of the bank, not the bank's top
    return p


def terrain_bridge(rng, length=16.0, width=6.0, high=2.2, drop=2.2, rails=True):
    """A bridge along x.  Stands at its middle on the bed `drop` below the deck; `high` is the deck."""
    p = Piece()
    h, w = length / 2, width / 2
    _box(p, -h, -w, h, w, high - 0.5, high + 0.02, T('concrete_stained'), solid=False, bottom=True)
    _flat(p, -h, -w + 0.3, h, w - 0.3, high + 0.04, T('cobbles'), kind='road')
    if rails:
        for z0, z1 in ((-w, -w + 0.3), (w - 0.3, w)):
            _box(p, -h + 0.6, z0, h - 0.6, z1, high, high + 1.0, T('block_painted'), solid=True, base=high)
    for k in range(1, max(1, int(length // 8)) + 1):
        x = -h + length * k / (max(1, int(length // 8)) + 1)
        _box(p, x - 0.6, -w * 0.8, x + 0.6, w * 0.8, high - drop - 0.2, high - 0.5, T('concrete_stained'),
             kind='trim', solid=False)
    usable = width - 0.5
    strips = max(1, int(math.ceil((usable - 0.2) / 2.2)))
    pitch = (usable - 0.2) / strips
    for k in range(strips):                       # strips side by side, so that wide decks are walked all over
        z = -usable / 2 + 0.1 + pitch * (k + 0.5)
        p.decks.append(((-h, high + 0.01, z), (0.15, high + 0.01, z), pitch + 0.2))
        p.decks.append(((h, high + 0.01, z), (-0.15, high + 0.01, z), pitch + 0.2))
    return p


def terrain_stair(rng, width=6.0, length=8.0, rise=3.0, left=(), right=()):
    """Stone treads on a ramp of ground climbing towards +z, with walls up or down to the ground beside it
    (left, right: that ground at each tread, from the foot)."""
    p = Piece()
    treads = max(2, int(round(length / 0.6)))
    going, half = length / treads, width / 2
    for i in range(treads):
        y = rise * (i + 0.5) / treads + 0.05
        _box(p, -half, i * going + 0.03, half, (i + 1) * going - 0.03, y - 0.3, y,
             T('concrete_stained'), kind='road', solid=False)
        for x, beside in ((-half - 0.55, left), (half + 0.15, right)):
            if i < len(beside) and abs(beside[i] - y) > 0.4:
                low, high = sorted((beside[i], y))
                _box(p, x, i * going, x + 0.4, (i + 1) * going, low - 0.1, high + 0.05, T('block'),
                     kind='trim', solid=True, base=0.0)
    return p


def terrain_retaining(rng, length=6.0, low=0.0, high=3.0):
    """A stretch of retaining wall along x, 1.5 m in front (+z) of where the piece stands; the ground behind it
    is at `high`.  Its ends are corners to fire round, so it counts as wall; it is solid, as the cliff behind it stands further
    in than the face of the wall."""
    p = Piece()
    h = length / 2
    _box(p, -h, 0.85, h, 2.15, low - 0.15, high + 0.03, T('block'), solid=True, base=low)
    _box(p, -h, 0.8, h, 2.2, high - 0.12, high + 0.06, T('concrete_stained'), kind='trim', solid=False)
    return p


def terrain_rail(rng, length=12.0, rise=0.0):
    """A stretch of railway along x: ballast, sleepers and two rails, all low enough to step over.  rise: how much
    higher the far (+x) end is."""
    p = Piece()
    h = length / 2

    def up(x):
        return rise * (x + h) / length

    q = [(-h, up(-h) + 0.03, -1.5), (h, up(h) + 0.03, -1.5), (h, up(h) + 0.03, 1.5), (-h, up(-h) + 0.03, 1.5)]
    p.mesh(T('rubble'), 1, 'road').poly(q, [(v[0] / 2.0, v[2] / 2.0) for v in q], (0, 1, 0))
    many = max(1, int(length / 0.65))
    for i in range(many):
        x = -h + (i + 0.5) * length / many
        _box(p, x - 0.12, -1.2, x + 0.12, 1.2, up(x), up(x) + 0.08, T('wood_dark'), kind='road', solid=False)
    cuts = max(1, int(length / 2))
    for i in range(cuts):
        a, b = -h + i * length / cuts, -h + (i + 1) * length / cuts
        for z in (-0.72, 0.72):
            y = up((a + b) / 2) + 0.08
            _box(p, a, z - 0.04, b, z + 0.04, y, y + 0.13, T('iron'), kind='road', solid=False)
    return p


def terrain_floating(rng, of='boat', options=None, lift=SURFACE - 0.55):
    """Another piece lifted off the water bed it stands on, so that it floats."""
    return assets.ASSETS[of](rng, **(options or {})).place(0.0, lift, 0.0, 0.0)


def rails(lines, height, blocked=lambda x, z: False, half=1e9):
    """Items laying track along the mock-up's rail lines.  height(x, z): the ground; blocked: not here."""
    out = []
    for line in lines:
        for (ax, az), (bx, bz) in zip(line, line[1:]):
            length = math.dist((ax, az), (bx, bz))
            ux, uz = (bx - ax) / length, (bz - az) / length
            many = max(1, int(math.ceil(length / 12.0)))
            for i in range(many):
                s = length * (i + 0.5) / many
                x, z = ax + ux * s, az + uz * s
                each = length / many
                if max(abs(x), abs(z)) > half or blocked(x, z):
                    continue
                here = height(x, z)
                rise = height(x + ux * each / 2, z + uz * each / 2) - height(x - ux * each / 2, z - uz * each / 2)
                flat = abs(rise) < 0.05 and 'rail_track' in assets.ASSETS          # the landmarks' own track
                out.append({'asset': 'rail_track' if flat else 'terrain_rail', 'at': [round(x, 2), round(z, 2)],
                            'yaw': round(math.degrees(-math.atan2(uz, ux)) % 360, 2),
                            'options': {'length': round(each, 3)} if flat else
                                       {'length': round(each, 3), 'rise': round(rise, 2)}})
                if abs(height(x - ux * each / 2, z - uz * each / 2) - (here - rise / 2)) > 0.4:
                    out.pop()                                     # across a cliff: no track
    return out


PIECES = {f.__name__: f for f in (terrain_water, terrain_bridge, terrain_stair, terrain_retaining, terrain_rail,
                                  terrain_floating)}
assets.ASSETS.update(PIECES)
assets.CATALOGUE['urban, terrain'] = list(PIECES.values())
_patch()
