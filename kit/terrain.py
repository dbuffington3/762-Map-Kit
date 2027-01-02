"""The ground of a map and the ring of jungle mountains that closes it off, as the shipped maps have.

Everything comes from one height function, so the playable ground runs into the slopes without a seam.
"""
import math
import random

import numpy as np

import geom

SKIRT = 110.0                  # how far the mountains reach beyond the playable square


def _smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def _along(p, a, b):
    """(distance to the segment a-b, how far along it 0..1, not clipped)."""
    dx, dz = b[0] - a[0], b[1] - a[1]
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / max(dx * dx + dz * dz, 1e-9)
    u = max(0.0, min(1.0, t))
    return math.dist(p, (a[0] + u * dx, a[1] + u * dz)), t


def _box(points, reach):
    """The upright box round a road and everything within reach of it."""
    xs, zs = [p[0] for p in points], [p[1] for p in points]
    return min(xs) - reach, max(xs) + reach, min(zs) - reach, max(zs) + reach


class Noise:
    """Value noise, a few octaves, repeatable from the seed."""

    def __init__(self, seed):
        self.table = np.random.RandomState(seed).rand(256, 256)
        self.rows = self.table.tolist()                  # plain numbers are quicker to pick out one by one

    def at(self, x, z, scale):
        x, z = x / scale, z / scale
        i, j = math.floor(x), math.floor(z)
        fx, fz = _smooth(x - i), _smooth(z - j)
        near, far, j0, j1 = self.rows[i % 256], self.rows[(i + 1) % 256], j % 256, (j + 1) % 256
        a, b, c, d = near[j0], far[j0], near[j1], far[j1]
        return (a + (b - a) * fx) * (1 - fz) + (c + (d - c) * fx) * fz - 0.5


    def many(self, x, z, scale):
        """at() for whole arrays."""
        x, z = x / scale, z / scale
        i, j = np.floor(x).astype(int), np.floor(z).astype(int)
        fx, fz = smooth_many(x - i), smooth_many(z - j)
        i0, i1, j0, j1 = i % 256, (i + 1) % 256, j % 256, (j + 1) % 256
        t = self.table
        a, b, c, d = t[i0, j0], t[i1, j0], t[i0, j1], t[i1, j1]
        return (a + (b - a) * fx) * (1 - fz) + (c + (d - c) * fx) * fz - 0.5


def smooth_many(t):
    t = np.maximum(0.0, np.minimum(1.0, t))
    return t * t * (3 - 2 * t)


def heights(height, x, z):
    """A height function at whole arrays of points, in and out of the square."""
    out, many = np.empty(x.shape), getattr(height, 'many', None)
    half = many.half if many else 0.0
    inside = (np.abs(x) < half) & (np.abs(z) < half)
    if inside.any():
        out[inside] = many(x[inside], z[inside])
    rest = ~inside
    out[rest] = [height(a, b) for a, b in zip(x[rest].tolist(), z[rest].tolist())]
    return out


PAVEMENT = 2.5          # flat ground kept beside a carriageway on a height field
BANK = 2.0              # how far a street's edge takes to meet the ground beside it
STEEPEST = 4.0          # metres of bank to each metre of height


class Terrain:
    step = 2.0                                            # spacing of the drawn ground inside the square
    drawn = False                                         # does height() answer for the drawn ground? (use_drawn)

    def __init__(self, half, seed, hills=(), peak=46.0, channels=(), plateaus=(), relief=(), roads=(), rough=1.0):
        """half: half the side of the playable square.  hills: [(x, z, radius, height)] inside it.
        relief: [(width, height)] layers of rolling ground, each rising and falling about that much over that width."""
        self.half, self.hills, self.peak = float(half), list(hills), peak
        self.channels, self.plateaus = list(channels), list(plateaus)
        self.relief = list(relief)
        self.rough = rough                               # 0 = dead flat open ground, for paving
        self.roads = [r for r in roads if r.get('flat')]   # levelled across, so they read as made roads
        self.streets = [r for r in roads if r.get('width', 0) >= 3.0 and r.get('level', True)]    # levelled across on a height field
        # "level": false marks paving that is not a street (a square, an apron): the ground under it is left alone
        self.near = [_box(r['points'], r['width'] / 2 + 3.001) for r in self.roads]       # beyond these they level nothing
        self.beside = [_box(r['points'], r['width'] / 2 + PAVEMENT + STEEPEST * 2.2 + 0.001) for r in self.streets]
        self.noise = Noise(seed)
        self.pads = []                                   # (x0, z0, x1, z1, height) flattened under buildings
        self.corners = {}                                # drawn-ground heights already worked out (use_drawn)
        if not (self.hills or self.relief or self.plateaus or self.channels or self.roads):
            self._plain()

    def _plain(self):
        """Near-level town ground (noise and building pads only): height() for whole arrays of points as well."""
        slow, half = self.height, self.half

        def height(x, z):
            return slow(x, z)

        def flat(x, z):
            return 0.0 if -half <= x <= half and -half <= z <= half else slow(x, z)

        def many(x, z):
            if not self.rough:                       # a paved town: no noise, and so nothing for the pads to level
                return np.zeros(x.shape)
            h = (self.noise.many(x, z, 19) * 0.9 + self.noise.many(x + 40, z - 13, 6) * 0.25) * self.rough
            for x0, z0, x1, z1, level in self.pads:
                near = np.nonzero((x > x0 - 3.5) & (x < x1 + 3.5) & (z > z0 - 3.5) & (z < z1 + 3.5))    # no further out
                if len(near[0]):
                    u, v, g = x[near], z[near], h[near]
                    dx = np.maximum(np.maximum(x0 - u, 0.0), u - x1)
                    dz = np.maximum(np.maximum(z0 - v, 0.0), v - z1)
                    h[near] = g + (level - g) * smooth_many(1 - (np.hypot(dx, dz) - 0.8) / 2.6)
            return h
        many.half = self.half
        if not self.rough:
            self.exact, height = slow, flat          # exact: the same but for the sign of a nought, for ground_meshes()
        height.many = many
        self.height = height

    def natural(self, x, z):
        h = self._open(x, z)
        if any('field' in p for p in self.plateaus):
            h = self._level_street(x, z, h)
        else:
            for r, (x0, x1, z0, z1) in zip(self.roads, self.near):
                if x0 < x < x1 and z0 < z < z1:
                    h = self._level_road(r, x, z, h)
        for c in self.channels:
            h = self._channel(c, x, z, h)
            for ramp in c.get('ramps', []):
                h = self._ramp(c, ramp, x, z, h)
        return h

    def _open(self, x, z):
        """The ground before roads and ravines are cut into it."""
        h = (self.noise.at(x, z, 19) * 0.9 + self.noise.at(x + 40, z - 13, 6) * 0.25) * self.rough
        for k, (width, high) in enumerate(self.relief):
            h += self.noise.at(x + 71 * k, z - 53 * k, width) * 2 * high
        for hx, hz, radius, high in self.hills:
            h += high * _smooth(1 - math.hypot(x - hx, z - hz) / radius)
        for p in self.plateaus:
            h += self._plateau(p, x, z)
        return h

    def _level_street(self, x, z, h):
        """On a height field a street is flat across, pavements included, and climbs only along its length.
        The narrow painted strips (pavements, kerbs) do not level anything of their own: each pulling the ground
        to its own height tilted the carriageway between them.  Where streets meet, their heights are blended."""
        for p in self.plateaus:                          # a stair keeps the field's slope (stairs_fit.py)
            for sx, sz, ux, uz, length, wide in p.get('stairs', ()):
                s, t = (x - sx) * ux + (z - sz) * uz, (x - sx) * uz - (z - sz) * ux
                if -0.5 <= s <= length + 0.5 and abs(t) <= wide:
                    return h
        total = heaviest = height = 0.0
        for road, (x0, x1, z0, z1) in zip(self.streets, self.beside):
            if not (x0 < x < x1 and z0 < z < z1):
                continue
            best = None
            for (ax, az), (bx, bz) in zip(road['points'], road['points'][1:]):
                d, t = _along((x, z), (ax, az), (bx, bz))
                if best is None or d < best[0]:
                    t = max(0.0, min(1.0, t))
                    best = d, ax + (bx - ax) * t, az + (bz - az) * t
            d, cx, cz = best
            edge = road['width'] / 2 + PAVEMENT
            if d >= edge + STEEPEST * 2.2:
                continue
            level = self._open(cx, cz)
            bank = max(BANK, STEEPEST * abs(level - h))              # gentle enough to walk up
            w = _smooth((edge + bank - d) / bank)
            if w:
                w *= 1.0 - _smooth((abs(level - h) - 1.6) / 0.6)      # a wall, a quay or a stair: left as it is
            if w:
                share = w ** 4                       # the street being stood on outweighs one that is only near
                total += share
                height += share * level
                heaviest = max(heaviest, w)
        return h + (height / total - h) * heaviest if total else h

    def _level_road(self, road, x, z, h):
        best = None
        for (ax, az), (bx, bz) in zip(road['points'], road['points'][1:]):
            d, t = _along((x, z), (ax, az), (bx, bz))
            if best is None or d < best[0]:
                t = max(0.0, min(1.0, t))
                best = d, ax + (bx - ax) * t, az + (bz - az) * t
        d, cx, cz = best
        w = _smooth((road['width'] / 2 + 3.0 - d) / 2.0)
        return h + (self._open(cx, cz) - h) * w if w else h

    def _ramp(self, channel, ramp, x, z, h):
        """{'points': [rim, ..., floor], 'width': m}: a walkable way down a cliff, straight in height along its length."""
        points, half = ramp['points'], ramp.get('width', 4.0) / 2
        legs = [math.dist(a, b) for a, b in zip(points, points[1:])]
        best, done = None, 0.0
        for (a, b), leg in zip(zip(points, points[1:]), legs):
            d, t = _along((x, z), a, b)
            if best is None or d < best[0]:
                best = d, (done + leg * max(0.0, min(1.0, t))) / sum(legs)
            done += leg
        d, t = best
        w = max(0.0, min(1.0, (half + 1.0 - d) / 1.0))
        if not w:
            return h
        top = self._open(*points[0])
        foot = self._channel(channel, *points[-1], self._open(*points[-1]))
        return h + (top + (foot - top) * t - h) * w

    @staticmethod
    def _plateau(p, x, z):
        """{'area': [x0, z0, x1, z1], 'high': h, 'edge': m, 'ramps': [{'from': [x, z], 'to': [x, z], 'width': m}]}.
        A raised (or, with a negative height, sunk) rectangle with sides too steep to climb except on a ramp,
        which runs from 'from' on the low ground to 'to' on top."""
        x0, z0, x1, z1 = p['area']
        edge, high = p.get('edge', 2.0), p['high']
        inside = min(x - x0, x1 - x, z - z0, z1 - z)          # negative outside
        lift = high * max(0.0, min(1.0, inside / edge + 0.5))
        for ramp in p.get('ramps', []):
            d, t = _along((x, z), ramp['from'], ramp['to'])
            half = ramp.get('width', 4.0) / 2
            if d < half + 1.5 and -0.05 < t < 1.15:
                w = max(0.0, min(1.0, (half + 1.5 - d) / 1.5))
                lift += (high * max(0.0, min(1.0, t)) - lift) * w
        return lift

    @staticmethod
    def _channel(c, x, z, h):
        """{'points': [[x, z], ...], 'width': floor, 'bank': m, 'depth': m, 'fords': [[x, z, radius]],
        'bridges': [{'from': [x, z], 'to': [x, z], 'width': m}], 'ramps': [see _ramp]}.
        A dry riverbed or ravine; at a ford the banks are long enough to walk down, and along a bridge (a causeway)
        the ground is left whole."""
        d = min(_along((x, z), a, b)[0] for a, b in zip(c['points'], c['points'][1:]))
        bank = c.get('bank', 2.0)
        for fx, fz, radius in c.get('fords', []):
            near = _smooth(1 - (math.hypot(x - fx, z - fz) - radius) / 3.0)
            bank += (c.get('ford_bank', 9.0) - bank) * near
        inside = (c.get('width', 6.0) / 2 + bank / 2 - d) / bank
        cut = c.get('depth', 2.5) * max(0.0, min(1.0, inside))
        for b in c.get('bridges', []):
            off = _along((x, z), b['from'], b['to'])[0]
            cut *= max(0.0, min(1.0, (off - b.get('width', 10.0) / 2) / b.get('edge', 2.0)))
        return h - cut

    def outside(self, x, z):
        """How far beyond the playable square, with rounded corners and a ragged edge."""
        dx, dz = max(abs(x) - self.half, 0.0), max(abs(z) - self.half, 0.0)
        d = math.hypot(dx, dz)
        return max(0.0, d + self.noise.at(x, z, 11) * 7 * _smooth(d / 8))

    def height(self, x, z):
        h = self.natural(x, z)
        for x0, z0, x1, z1, level in self.pads:
            if not (x0 - 3.5 < x < x1 + 3.5 and z0 - 3.5 < z < z1 + 3.5):        # the pad's edge ends before this
                h += (level - h) * 0.0                       # (nothing, but for the sign of a nought)
                continue
            dx, dz = max(x0 - x, 0.0, x - x1), max(z0 - z, 0.0, z - z1)
            w = _smooth(1 - (math.hypot(dx, dz) - 0.8) / 2.6)
            h += (level - h) * w
        d = self.outside(x, z)
        if d > 0:
            ridge = 0.78 + self.noise.at(x, z, 37) * 0.75 + self.noise.at(x - 9, z + 31, 13) * 0.28
            rise = _smooth((d - 3) / 55.0)
            h += self.peak * ridge * rise + self.noise.at(x, z, 5.5) * 3.0 * _smooth(d / 12)
            h -= self.peak * 0.35 * _smooth((d - 75) / 35.0)          # fall away behind the crest
        return h

    def level(self):
        """Is the whole playing area one flat plane?"""
        return not (self.hills or self.relief or self.plateaus or self.channels or self.roads or self.rough)

    def use_drawn(self, step):
        """Draw the ground every `step` metres and make height() answer for that drawn surface, not the smooth
        function behind it, so that walkers and things stand on what is seen, cliffs and ramps included."""
        self.step, smooth, half = step, self.height, self.half
        self.drawn = True
        known = self.corners = {}            # the walk grid asks millions of times about the same few corners

        def corner(x, z):
            h = known.get((x, z))
            if h is None:
                h = known[x, z] = smooth(x, z)
            return h

        floor = math.floor

        def drawn(x, z):
            if not (-half < x < half and -half < z < half):
                return smooth(x, z)
            x0, z0 = -half + step * floor((x + half) / step), -half + step * floor((z + half) / step)
            u, v = (x - x0) / step, (z - z0) / step
            a, c = corner(x0, z0), corner(x0 + step, z0 + step)
            if u >= v:
                b = corner(x0 + step, z0)
                return a + (b - a) * u + (c - b) * v
            b = corner(x0, z0 + step)
            return a + (c - b) * u + (b - a) * v
        self.height = drawn
        self.grid = None

        def many(x, z):
            """drawn() for whole arrays of points, all inside the square."""
            if self.grid is None:
                lines = [-half + step * k for k in range(int(round(2 * half / step)) + 2)]
                self.grid = np.array([[corner(u, v) for v in lines] for u in lines])
            g = self.grid
            i, j = np.floor((x + half) / step).astype(int), np.floor((z + half) / step).astype(int)
            u, v = (x - (-half + step * i)) / step, (z - (-half + step * j)) / step
            a, c = g[i, j], g[i + 1, j + 1]
            low = u >= v
            b = np.where(low, g[i + 1, j], g[i, j + 1])
            return np.where(low, a + (b - a) * u + (c - b) * v, a + (c - b) * u + (b - a) * v)
        many.half = half
        drawn.many = many

    def add_pad(self, x0, z0, x1, z1):
        level = self.natural((x0 + x1) / 2, (z0 + z1) / 2)
        self.pads.append((x0, z0, x1, z1, level))
        self.corners.clear()                             # a pad moves the ground
        self.grid = None
        return level


def lines(half, fine=2.0):
    """Grid lines across the whole map: `fine` on the playable square, coarser further out."""
    out = list(np.arange(-half, half + 0.01, fine))
    edge, step = half, 2.5
    while edge < half + SKIRT:
        edge = min(edge + step, half + SKIRT)
        out = [-edge] + out + [edge]
        step = min(step * 1.22, 11.0)
    return out


def ground_meshes(terrain, textures, tile=32.0):
    """Ground inside the playable square and mountain slopes outside it.

    textures: {'flat', 'grass', 'rock'}.  Returns [(name, texture, geom.Mesh, is_far)].  Inside the square the
    texture coordinate runs 0..1 across the whole square, which the ground-blend file needs.
    """
    xs = lines(terrain.half, terrain.step)
    half, meshes = terrain.half, {}
    height = getattr(terrain, 'exact', None) or terrain.height
    heights = {(i, j): height(x, z) for i, x in enumerate(xs) for j, z in enumerate(xs)}
    for i in range(len(xs) - 1):
        for j in range(len(xs) - 1):
            x0, x1, z0, z1 = xs[i], xs[i + 1], xs[j], xs[j + 1]
            q = [(x0, heights[i, j], z0), (x1, heights[i + 1, j], z0), (x1, heights[i + 1, j + 1], z1),
                 (x0, heights[i, j + 1], z1)]
            inside = -half <= x0 and x1 <= half + 0.01 and -half <= z0 and z1 <= half + 0.01
            chunk = (int((x0 + 400) // (tile if inside else 2.5 * tile)), int((z0 + 400) // (tile if inside else 2.5 * tile)))
            reach = half + SKIRT
            for tri in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
                if inside:
                    texture, kind = textures['flat'], 'Ground'
                    uv = [((p[0] + half) / (2 * half), (p[2] + half) / (2 * half)) for p in tri]
                else:                       # one surface; rock, grass and undergrowth are blended per pixel
                    texture, kind = textures['grass'], 'FarHill'
                    uv = [((p[0] + reach) / (2 * reach), (p[2] + reach) / (2 * reach)) for p in tri]
                mesh = meshes.setdefault((kind, chunk, texture), geom.Mesh())
                mesh.poly(list(tri), uv, (0, 1, 0))
    return [('%s%d_%d' % (kind, c[0], c[1]), texture, mesh, kind != 'Ground')
            for (kind, c, texture), mesh in sorted(meshes.items())]


def forest(terrain, seed):
    """The jungle on the slopes: crossed cards showing whole tree crowns.  Returns a geom.Piece."""
    rng = random.Random(seed + 5)
    piece = geom.Piece()
    half = terrain.half
    step = 7.0
    n = int((half + SKIRT - 12) * 2 / step)
    for i in range(n):
        for j in range(n):
            x = -(half + SKIRT - 12) + i * step + rng.uniform(-2.8, 2.8)
            z = -(half + SKIRT - 12) + j * step + rng.uniform(-2.8, 2.8)
            d = terrain.outside(x, z)
            if d < 3.0 or d > 85 or (d > 45 and rng.random() < 0.55):
                continue
            wide, high = rng.uniform(4.5, 8.0), rng.uniform(4.0, 7.0)
            y = terrain.height(x, z) - 0.9
            a = rng.uniform(0, math.pi)
            u0 = rng.uniform(0.0, 0.35)
            for turn in (0.0, math.pi / 2):
                ux, uz = math.cos(a + turn) * wide / 2, math.sin(a + turn) * wide / 2
                piece.card([(x - ux, y, z - uz), (x + ux, y, z + uz), (x + ux, y + high, z + uz), (x - ux, y + high, z - uz)],
                           'plant_back@backtree_001', ((u0, 0.47), (u0 + 0.65, 0.47), (u0 + 0.65, 0.0), (u0, 0.0)))
            if d < 55:                            # seen from above, upright cards are thin: roof them over
                for k in range(3):
                    turn = a + k * 2.1
                    ux, uz = math.cos(turn) * wide * 0.45, math.sin(turn) * wide * 0.45
                    vx, vz = -uz, ux
                    cx, cz = x + rng.uniform(-1.6, 1.6), z + rng.uniform(-1.6, 1.6)
                    cy, lean = y + high * (0.45 + 0.14 * k), rng.uniform(-1.0, 1.0)
                    piece.card([(cx - ux - vx, cy - lean, cz - uz - vz), (cx + ux - vx, cy, cz + uz - vz),
                                (cx + ux + vx, cy + lean, cz + uz + vz), (cx - ux + vx, cy, cz - uz + vz)],
                               'plant_leaves@leaves_008')
    return piece
