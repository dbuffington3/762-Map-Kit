"""An original shanty town for close-quarters fighting: terraces, ramps, a drainage ditch and tight alleys.

Everything here is generated: geometry, textures, walking grid and turn points.  Nothing is copied from the game
except the level format.

usage: shanty.py <level source dir> <textures dir> <preview.png>
"""
import collections, math, os, random, struct, sys, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import autocorners, dressing, gamemodels, outpost

CX, CZ, GROUND = -82.0, -98.0, -8.2     # world position of the town's centre: where the squad arrives
HALF = 56                               # the town is 112 x 112
EDGE = 64                               # and the ground it stands on only a little more
SEED = 7

# ---------------------------------------------------------------- terrain, in town coordinates (x east, z north)
T1, T2, DITCH = 2.4, 4.8, -1.6
FLATS = [(-56, 14, -10, 56, T1), (-10, 30, 14, 56, T1), (14, 22, 56, 56, T2), (34, -6, 56, 22, T1),
         (-56, -56, -34, -40, T1),
         (-56, -26, -30, -21, DITCH), (-27, -26, -2, -21, DITCH), (1, -26, 24, -21, DITCH), (27, -26, 56, -21, DITCH)]
BRIDGES = ((-30, -27), (-2, 1), (24, 27))
# (x0, z0, x1, z1, axis it climbs along, height at the low coordinate, height at the high one)
RAMPS = [(-46, 7, -41, 14, 1, 0, T1), (-21, 7, -18, 14, 1, 0, T1), (1, 23, 8, 30, 1, 0, T1),
         (-10, 16, -3, 22, 0, T1, 0), (7, 40, 14, 42, 0, T1, T2), (23, 12, 29, 22, 1, 0, T2),
         (27, -1, 34, 4, 0, 0, T1), (45, -13, 48, -6, 1, 0, T1), (48, 15, 52, 22, 1, T1, T2),
         (-34, -51, -27, -47, 0, T1, 0), (-48, -40, -45, -33, 1, T1, 0),
         (-56, -26, -51, -21, 0, 0, DITCH), (-27, -26, -22, -21, 0, 0, DITCH), (1, -26, 6, -21, 0, 0, DITCH),
         (51, -26, 56, -21, 0, DITCH, 0)]
# how each is built: stone or timber steps, a rough earth slope, or a slope with a landing and steps above it
STYLES = ['stone', 'rough', 'mixed', 'rough', 'timber', 'mixed', 'rough', 'timber', 'rough', 'stone', 'rough',
          'rough', 'timber', 'rough', 'stone']


def landing(length):
    """Where the landing of a mixed ramp begins and ends, in metres from its low-coordinate end."""
    return int(length * 0.4), length - int(length * 0.4)


def height(x, z):
    """The height one walks at."""
    for (x0, z0, x1, z1, axis, low, high), style in zip(RAMPS, STYLES):
        if x0 <= x <= x1 and z0 <= z <= z1:
            along, length = (x - x0, x1 - x0) if axis == 0 else (z - z0, z1 - z0)
            t = along / length
            if style == 'mixed':
                a, b = landing(length)
                t = 0.5 * along / a if along < a else 0.5 if along < b else 0.5 + 0.5 * (along - b) / (length - b)
            h = low + (high - low) * t
            if style in ('rough', 'mixed'):             # bumps that die away at both ends
                fade = min(1.0, along, length - along)
                if style == 'mixed':
                    a, b = landing(length)
                    fade = max(0.0, min(1.0, along, a - along))
                h += fade * 0.05 * (math.sin(x * 2.9 + z * 1.3) + math.sin(z * 2.3 - x * 1.7)) * 0.7
            return h
    for x0, z0, x1, z1, h in reversed(FLATS):
        if x0 <= x < x1 and z0 <= z < z1:
            return h
    return 0.0


# ---------------------------------------------------------------- textures
def textures():
    size, out = 256, {}
    noise = lambda v, c, f, g, a, b, d: v + (c - 0.5) * a + (f - 0.5) * b + (g - 0.5) * d

    def iron(tint, rusty):
        def pixel(x, y, c, f, g):
            rust = max(0.0, min(1.0, (c * 0.8 + f * 0.6 - 1.0 + rusty) * 2.5))
            base = outpost._mix(tint, (128, 66, 34), rust)
            ridge = math.cos(x * math.tau * 14 / size) * 22 + (-34 if y % (size // 2) < 3 else 0)
            return tuple(noise(v, c, f, g, 18, 18, 20) + ridge for v in base)
        return pixel

    def bricks(tone, mortar, w, h):
        def pixel(x, y, c, f, g):
            row = y * h // size
            u = (x + (size // w // 2) * (row % 2)) % size
            if y % (size // h) < 3 or u % (size // w) < 3:
                return tuple(noise(v, c, f, g, 20, 20, 30) for v in mortar)
            shade = ((u * w // size * 53 + row * 29) % 13 - 6) * 4
            return tuple(noise(v, c, f, g, 24, 24, 24) + shade for v in tone)
        return pixel

    def boards(tone, count, gaps=(40, 28, 18)):
        def pixel(x, y, c, f, g):
            board = x * count // size
            if x % (size // count) < 2 or (y + board * 97) % size < 2:
                return gaps
            grain = ((board * 37) % 11 - 5) * 5 + math.sin(y * 0.11 + f * 9 + board) * 9
            return tuple(noise(v, c, f, g, 20, 10, 16) + grain for v in tone)
        return pixel

    def dirt(x, y, c, f, g):
        pebble = 40 if g > 0.86 and f > 0.55 else 0
        return tuple(noise(v, c, f, g, 46, 30, 34) + pebble for v in (112, 90, 66))

    def rock(x, y, c, f, g):
        lump = 30 if g > 0.62 and f > 0.5 else -18 if c < 0.4 else 0
        return tuple(noise(v, c, f, g, 58, 34, 40) + lump for v in (104, 92, 76))

    def concrete(x, y, c, f, g):
        rib = -26 if y % (size // 8) < 4 else 0
        return tuple(noise(v, c, f, g, 40, 24, 26) + rib for v in (138, 134, 124))

    def crate(x, y, c, f, g):
        w = size // 9
        frame = x < w or x >= size - w or y < w or y >= size - w or abs(x - y) < w // 2
        return tuple(noise(v, c, f, g, 22, 12, 16) - (0 if frame else 18) for v in (150, 112, 70))

    def barrel(x, y, c, f, g):
        hoop = -45 if y % (size // 3) < 8 else 0
        rust = max(0.0, min(1.0, (c + f - 1.15) * 3))
        return tuple(noise(v, c, f, g, 20, 16, 18) + hoop for v in outpost._mix((44, 82, 66), (120, 62, 30), rust))

    def rubber(x, y, c, f, g):
        tread = -14 if (x + y) % (size // 8) < 6 else 0
        return tuple(noise(v, c, f, g, 16, 10, 14) + tread for v in (44, 42, 40))

    def cloth(tone):
        def pixel(x, y, c, f, g):
            weave = 8 if (x // 3 + y // 3) % 2 else -8
            fold = math.sin(x * math.tau * 3 / size + f * 4) * 14
            return tuple(noise(v, c, f, g, 24, 10, 12) + weave + fold for v in tone)
        return pixel

    wall = {'wall_metal@sh_rust': iron((142, 140, 134), 0.45), 'wall_metal@sh_blue': iron((72, 118, 140), 0.15),
            'wall_metal@sh_green': iron((104, 134, 100), 0.2), 'wall_metal@sh_red': iron((150, 70, 52), 0.1),
            'wall_wood@sh_plank': boards((128, 100, 70), 8), 'wall_stone@sh_brick': bricks((150, 84, 62), (150, 140, 124), 4, 8),
            'wall_stone@sh_block': bricks((158, 154, 142), (104, 100, 92), 3, 6),
            'wall_stone@sh_retain': bricks((112, 102, 86), (66, 58, 46), 3, 5), 'wall_wood@sh_crate': crate,
            'wall_metal@sh_barrel': barrel, 'wall_stone@sh_rubber': rubber,
            'wall_cloth@sh_red': cloth((158, 54, 44)), 'wall_cloth@sh_white': cloth((190, 186, 172)),
            'wall_cloth@sh_blue': cloth((58, 86, 136)), 'wall_cloth@sh_ochre': cloth((170, 140, 84))}
    flat = {'ground_sand@sh_dirt': dirt, 'ground_stone@sh_ramp': concrete, 'floor_wood@sh_floor': boards((112, 82, 54), 8), 'ground_sand@sh_rock': rock,
            'roof_metal@sh_roof': iron((126, 130, 132), 0.5), 'roof_metal@sh_tar': iron((86, 80, 74), 0.3),
            'roof_metal@sh_tarp': iron((60, 92, 148), 0.0)}
    for k, (name, pixel) in enumerate(sorted(flat.items())):
        out[name] = outpost._paint(size, 100 + k, pixel)
    for k, (name, pixel) in enumerate(sorted(wall.items())):
        image = outpost._paint(size, 200 + k, pixel)
        # no lightmaps: walls facing east and west get a darker copy, which reads as sunlight
        out[name] = [[tuple(int(v * (1.0 - 0.10 * (y > size * 0.8) * (y / size - 0.8) * 5)) for v in p) for p in row]
                     for y, row in enumerate(image)]
        out[name + '_b'] = [[tuple(int(v * 0.68) for v in p) for p in row] for row in out[name]]
    return out


# ---------------------------------------------------------------- geometry
class Town:
    def __init__(self):
        self.meshes = collections.OrderedDict()         # (building, level, texture) -> outpost.Mesh
        self.solids = []                                # (x0, z0, x1, z1, y0, y1) that block walking and shots
        self.tris_extra = []
        self.buildings, self.doors, self.footprints, self.extra = [], [], [], []

    def mesh(self, texture, building=0, level=1, inner=False):
        return self.meshes.setdefault((building, level, inner, texture), outpost.Mesh())

    def box(self, x0, z0, x1, z1, y0, y1, texture, building=0, level=1, top=None, bottom=False, scale=(2.6, 2.8)):
        def pick(axis, sign):
            nonlocal level
            if not building:                    # loose things are grouped by where they are
                level = (int((x0 + HALF) // 24), int((z0 + HALF) // 24))
            if axis == 1:
                if sign < 0 and not bottom:
                    return None
                return self.mesh(top or texture, building, level)
            shaded = texture + '_b' if axis == 0 else texture
            return self.mesh(shaded, building, level)
        outpost.box((x0, y0, z0), (x1, y1, z1), pick, scale, y0)
        self.solids.append((x0, z0, x1, z1, y0, y1))


def stair_span(n):
    """The stretch of ramp n that is steps, in metres along it, or None."""
    x0, z0, x1, z1, axis = RAMPS[n][:5]
    length = x1 - x0 if axis == 0 else z1 - z0
    if STYLES[n] in ('stone', 'timber'):
        return 0, length
    if STYLES[n] == 'mixed':
        return landing(length)[1], length
    return None


def on_stairs(i, j):
    for n, (x0, z0, x1, z1, axis, _, _) in enumerate(RAMPS):
        span = stair_span(n)
        if span and x0 <= i + .5 <= x1 and z0 <= j + .5 <= z1:
            along = i + .5 - x0 if axis == 0 else j + .5 - z0
            return span[0] <= along <= span[1]
    return False


def terrain(town):
    """Cells with a top each, and a stone face wherever the neighbour is lower; then the stairs."""
    for i in range(-HALF, HALF):
        for j in range(-HALF, HALF):
            if on_stairs(i, j):
                continue
            n = next((k for k, r in enumerate(RAMPS) if r[0] <= i + .5 <= r[2] and r[1] <= j + .5 <= r[3]), None)
            name = 'ground_sand@sh_dirt' if n is None else 'ground_sand@sh_rock'
            size = 1.0 if n is None else 0.5
            chunk = ((i + HALF) // 24, (j + HALF) // 24)
            for u in range(int(1 / size)):
                for v in range(int(1 / size)):
                    ground_cell(town, i + u * size, j + v * size, size, name, chunk)
    stairs(town)


def ground_cell(town, i, j, size, name, chunk):
    corner = lambda x, z: height(min(max(x, i + 1e-6), i + size - 1e-6), min(max(z, j + 1e-6), j + size - 1e-6))
    quad = [(x, corner(x, z), z) for x, z in ((i, j), (i + size, j), (i + size, j + size), (i, j + size))]
    mesh = town.meshes.setdefault((0, chunk, False, name), outpost.Mesh())
    mesh.poly(quad[:3], [(p[0] / 6, p[2] / 6) for p in quad[:3]], (0, 1, 0))
    last = [quad[0], quad[2], quad[3]]
    mesh.poly(last, [(p[0] / 6, p[2] / 6) for p in last], (0, 1, 0))
    for di, dj, a, b in ((1, 0, (i + size, j), (i + size, j + size)), (-1, 0, (i, j), (i, j + size)),
                         (0, 1, (i, j + size), (i + size, j + size)), (0, -1, (i, j), (i + size, j))):
        def beyond(x, z):
            # just across the edge; at its ends stay abreast of this cell, not the diagonal one
            x = min(max(x, i + 1e-6), i + size - 1e-6) + di * 2e-6
            z = min(max(z, j + 1e-6), j + size - 1e-6) + dj * 2e-6
            return height(x, z) if -HALF <= x <= HALF and -HALF <= z <= HALF else 0.0
        ox, oz = i + size / 2 + di * size, j + size / 2 + dj * size
        under = 0.15 if on_stairs(math.floor(ox), math.floor(oz)) else 0.0      # reach under the steps
        # follow the edge in short lengths, cutting each where the two grounds cross
        samples = []
        for k in range(5):
            x, z = a[0] + (b[0] - a[0]) * k / 4, a[1] + (b[1] - a[1]) * k / 4
            # both grounds run straight between their cell corners, not along the bumps between
            t = k / 4
            mine = corner(*a) + (corner(*b) - corner(*a)) * t
            c = x if dj else z                              # how far along the edge
            lo = math.floor(c * 2) / 2
            ends = [beyond(e, z) if dj else beyond(x, e) for e in (lo, lo + 0.5)]
            samples.append((x, z, mine, ends[0] + (ends[1] - ends[0]) * (c - lo) * 2 - under))
        wall = None
        for p, q in zip(samples, samples[1:]):
            d0, d1 = p[2] - p[3], q[2] - q[3]
            if d0 < 0.005 and d1 < 0.005:
                continue
            if d0 < 0 or d1 < 0:
                t = d0 / (d0 - d1)
                mid = tuple(p[n] + t * (q[n] - p[n]) for n in range(4))
                p, q = (mid, q) if d0 < 0 else (p, mid)
            face = [(p[0], min(p[3], p[2]), p[1]), (q[0], min(q[3], q[2]), q[1]), (q[0], q[2], q[1]), (p[0], p[2], p[1])]
            face = [v for k, v in enumerate(face) if math.dist(v, face[k - 1]) > 0.001]     # a ramp's side ends in a point
            if len(face) < 3:
                continue
            uvs = [((v[2] if di else v[0]) / 3, -v[1] / 3) for v in face]
            wall = wall or town.meshes.setdefault((0, chunk, False, 'wall_stone@sh_retain' + ('_b' if di else '')), outpost.Mesh())
            wall.poly(face, uvs, (di, 0, dj))


def stairs(town):
    for n, (x0, z0, x1, z1, axis, low, high) in enumerate(RAMPS):
        span = stair_span(n)
        if not span:
            continue
        timber = STYLES[n] == 'timber'
        at = lambda along: height(x0 + along, (z0 + z1) / 2) if axis == 0 else height((x0 + x1) / 2, z0 + along)
        a, b = span
        steps = max(3, round(abs(at(b - 1e-6) - at(a + 1e-6)) / 0.2))
        floor = min(low, high) - 0.15
        for k in range(steps):
            p, q = a + (b - a) * k / steps, a + (b - a) * (k + 1) / steps
            top = at((p + q) / 2)
            r = (x0 + p, z0, x0 + q, z1) if axis == 0 else (x0, z0 + p, x1, z0 + q)
            town.box(*r, floor, top, 'wall_wood@sh_plank' if timber else 'wall_stone@sh_block',
                     top='floor_wood@sh_floor' if timber else 'ground_stone@sh_ramp', scale=(1.6, 1.0))
            town.solids.pop()                               # steps are walked on, not walked around
        if timber:                                          # posts and a handrail down each side
            for side in (0.05, (z1 - z0 if axis == 0 else x1 - x0) - 0.05):
                previous = None
                for k in range(int(b - a) + 1):
                    along = min(a + k, b - 0.05)
                    px, pz = (x0 + along, z0 + side) if axis == 0 else (x0 + side, z0 + along)
                    h = at(along + 1e-3)
                    town.box(px - 0.05, pz - 0.05, px + 0.05, pz + 0.05, h - 0.2, h + 0.95, 'wall_wood@sh_plank', scale=(0.3, 1.1))
                    if previous:
                        rail = [previous, (px, h + 0.95, pz), (px, h + 0.85, pz), (previous[0], previous[1] - 0.1, previous[2])]
                        out = (0, 0, 1) if axis == 0 else (1, 0, 0)
                        for face in (out, tuple(-v for v in out)):
                            town.mesh('wall_wood@sh_plank', 0, (n, 'rail')).poly(rail, [(0, 0), (1, 0), (1, .1), (0, .1)], face)
                    previous = (px, h + 0.95, pz)


def edge_stones(town, rng):
    """Loose rocks down the sides of the rough slopes."""
    for n, (x0, z0, x1, z1, axis, _, _) in enumerate(RAMPS):
        if STYLES[n] not in ('rough', 'mixed'):
            continue
        length, width = (x1 - x0, z1 - z0) if axis == 0 else (z1 - z0, x1 - x0)
        for _ in range(int(length * 5)):
            along, side = rng.uniform(0.2, length - 0.2), rng.choice((0, width)) + rng.uniform(-0.25, 0.25)
            px, pz = (x0 + along, z0 + side) if axis == 0 else (x0 + side, z0 + along)
            inx, inz = (px, min(max(pz, z0 + .05), z1 - .05)) if axis == 0 else (min(max(px, x0 + .05), x1 - .05), pz)
            h, w = height(inx, inz), rng.uniform(0.1, 0.38)
            town.box(px - w / 2, pz - w / 2, px + w / 2, pz + w * 0.4, h - 0.25, h + rng.uniform(0.05, 0.22),
                     'wall_stone@sh_retain', scale=(0.8, 0.8))
            town.solids.pop()


# ---------------------------------------------------------------- buildings
WALL, TALL, DOOR, SILL, HEAD, WIDE = 0.2, 2.8, 2.2, 1.0, 2.0, 1.2
SKINS = ['wall_metal@sh_rust', 'wall_metal@sh_blue', 'wall_metal@sh_green', 'wall_metal@sh_red', 'wall_wood@sh_plank',
         'wall_stone@sh_brick', 'wall_stone@sh_block']


def wall(town, axis, at, a, b, openings, base, skin, building, high=TALL):
    """A wall along x (axis 0) or z (axis 2) at `at` on the other axis, from a to b, with openings."""
    def piece(p0, p1, y0, y1, texture=skin):
        if p1 - p0 < 0.02 or y1 - y0 < 0.02:
            return
        x0, x1, z0, z1 = (p0, p1, at - WALL / 2, at + WALL / 2) if axis == 0 else (at - WALL / 2, at + WALL / 2, p0, p1)
        town.box(x0, z0, x1, z1, base + y0, base + y1, texture, building)
    start = a
    for o0, o1, bottom, top in sorted(openings):
        piece(start, o0, 0, high)
        piece(o0, o1, 0, bottom)
        piece(o0, o1, top, high)
        start = o1
    piece(start, b, 0, high)


def building(town, rng, number, x0, z0, x1, z1):
    base = height((x0 + x1) / 2, (z0 + z1) / 2)
    skin = rng.choice(SKINS)
    lining = rng.choice(['wall_wood@sh_plank', 'wall_stone@sh_block', skin])
    sides = {'s': (0, z0 + WALL / 2, x0, x1, (0, -1)), 'n': (0, z1 - WALL / 2, x0, x1, (0, 1)),
             'w': (2, x0 + WALL / 2, z0 + WALL, z1 - WALL, (-1, 0)), 'e': (2, x1 - WALL / 2, z0 + WALL, z1 - WALL, (1, 0))}
    long_x = x1 - x0 >= z1 - z0
    split = None
    if max(x1 - x0, z1 - z0) >= 5.6:                    # two rooms
        split = (x0 if long_x else z0) + max(x1 - x0, z1 - z0) * rng.uniform(0.42, 0.58)

    def open_ground(side, c):
        """Is there level ground to step onto outside a door at c?"""
        axis, at, _, _, out = sides[side]
        for far in (0.5, 1.0, 1.4):
            x, z = (c, at + out[1] * far) if axis == 0 else (at + out[0] * far, c)
            if abs(x) > HALF - 0.5 or abs(z) > HALF - 0.5 or abs(height(x, z) - base) > 0.05:
                return False
            if any(s[0] - .2 < x < s[2] + .2 and s[1] - .2 < z < s[3] + .2 and s[5] > base + .5 and s[4] < base + 1.5
                   for s in town.solids):
                return False
        return True

    openings, doors, order = {k: [] for k in sides}, 0, list(sides)
    rng.shuffle(order)
    for side in order:
        axis, at, a, b, out = sides[side]
        for attempt in range(6):
            width = WIDE if doors < 2 else 1.0
            c = rng.uniform(a + 0.5 + width / 2, b - 0.5 - width / 2) if b - a > width + 1 else None
            if c is None or (split is not None and axis == (0 if long_x else 2) and abs(c - split) < width / 2 + 0.5):
                continue
            if doors < 2 and open_ground(side, c):
                openings[side].append((c - width / 2, c + width / 2, 0, DOOR))
                town.doors.append((axis, at, c, out, base, number))
                doors += 1
                break
            if rng.random() < 0.7:
                openings[side].append((c - 0.5, c + 0.5, SILL, HEAD))
                break
    for side, (axis, at, a, b, _) in sides.items():
        wall(town, axis, at, a, b, openings[side], base, skin, number)
    if split is not None:
        axis, a, b = (2, z0 + WALL, z1 - WALL) if long_x else (0, x0 + WALL, x1 - WALL)
        c = rng.uniform(a + 0.5 + WIDE / 2, b - 0.5 - WIDE / 2) if b - a > WIDE + 1.0 else (a + b) / 2
        wall(town, axis, split, a, b, [(c - WIDE / 2, c + WIDE / 2, 0, DOOR)], base, lining, number)
        town.doors.append((axis, split, c, (1, 0) if axis == 2 else (0, 1), base, number))
    # floor, and the hidden patch that marks this as a building one can go into
    for mesh, y, inset in ((town.mesh('floor_wood@sh_floor', number), 0.04, WALL), (town.mesh('floor_wood@sh_floor', number, 1, True), 0.02, 1.0)):
        q = [(x0 + inset, base + y, z0 + inset), (x1 - inset, base + y, z0 + inset),
             (x1 - inset, base + y, z1 - inset), (x0 + inset, base + y, z1 - inset)]
        mesh.poly(q, [(p[0] / 3, p[2] / 3) for p in q], (0, 1, 0))
    # roof: a low pitched sheet with overhang, and gable ends
    roof = rng.choice(['roof_metal@sh_roof', 'roof_metal@sh_roof', 'roof_metal@sh_tar', 'roof_metal@sh_tarp'])
    over, rise, eave = 0.25, rng.uniform(0.35, 0.9), base + TALL
    a0, b0, a1, b1 = x0 - over, z0 - over, x1 + over, z1 + over
    mid = (z0 + z1) / 2
    for edge, sign in ((b0, -1), (b1, 1)):
        q = [(a0, eave, edge), (a1, eave, edge), (a1, eave + rise, mid), (a0, eave + rise, mid)]
        uv = [(a0 / 2, 2), (a1 / 2, 2), (a1 / 2, 0), (a0 / 2, 0)]
        town.mesh(roof, number, 2).poly(q, uv, (0, 1, sign))
        town.mesh(roof, number, 2).poly([(p[0], p[1] - 0.05, p[2]) for p in q], uv, (0, -1, -sign))
    for gx, sign in ((x0, -1), (x1, 1)):
        tri = [(gx, eave, z0), (gx, eave, z1), (gx, eave + rise - 0.1, mid)]
        for out in (sign, -sign):
            town.mesh(skin + '_b', number, 2).poly(tri, [(0, 1), (1, 1), (.5, .6)], (out, 0, 0))
    # something to hide behind inside
    for _ in range(rng.randint(0, 2)):
        w, d = rng.uniform(0.6, 1.4), 0.6
        x = rng.choice([x0 + WALL, x1 - WALL - w])
        z = rng.choice([z0 + WALL, z1 - WALL - d])
        if all(math.dist((x + w / 2, z + d / 2), (c if ax == 0 else at, at if ax == 0 else c)) > 1.8
               for ax, at, c, _, _, n in town.doors if n == number) and (split is None or abs((x + w / 2 if long_x else z + d / 2) - split) > 1.2):
            town.box(x, z, x + w, z + d, base, base + rng.uniform(0.9, 1.2), 'wall_wood@sh_crate', number, scale=(1.2, 1.2))
    town.buildings.append(number)
    town.footprints.append((x0, z0, x1, z1))


# ---------------------------------------------------------------- layout
PLAZA = (-9, -9, 9, 9)
DISTRICTS = [(-55, -55, 55, 55)]


def keep_clear():
    out = [PLAZA]
    for x0, z0, x1, z1, axis, _, _ in RAMPS:            # ramps and the ground at both their ends
        out.append((x0 - 0.8, z0 - 2.2, x1 + 0.8, z1 + 2.2) if axis == 1 else (x0 - 2.2, z0 - 1.2, x1 + 2.2, z1 + 1.2))
    out += [(a - 0.5, -29, b + 0.5, -18) for a, b in BRIDGES]
    return out


def layout(town, rng):
    clear, number = keep_clear(), 0

    def fits(r):
        x0, z0, x1, z1 = r
        if any(x0 < c[2] and c[0] < x1 and z0 < c[3] and c[1] < z1 for c in clear):
            return False
        if any(x0 < f[2] + 2.6 and f[0] - 2.6 < x1 and z0 < f[3] + 2.6 and f[1] - 2.6 < z1 for f in town.footprints):
            return False
        hs = {round(height(x0 - 0.3 + (x1 - x0 + 0.6) * i / 8, z0 - 0.3 + (z1 - z0 + 0.6) * j / 8), 2)
              for i in range(9) for j in range(9)}
        return len(hs) == 1 and min(hs) >= 0 and abs(x0) < HALF - 1 and abs(x1) < HALF - 1 and abs(z0) < HALF - 1 and abs(z1) < HALF - 1
    # big ones first, then fill the gaps with sheds, so the alleys come out narrow and crooked
    for low, high, tries in ((5.6, 8.0, 2500), (4.4, 6.0, 6000), (3.2, 4.4, 6000)):
        for _ in range(tries):
            d = rng.choice(DISTRICTS)
            w, h = rng.uniform(low, high), rng.uniform(max(3.0, low - 1.2), high - 1.0)
            if rng.random() < 0.5:
                w, h = h, w
            if d[2] - d[0] < w or d[3] - d[1] < h:
                continue
            x0 = round(rng.uniform(d[0], d[2] - w) * 2) / 2
            z0 = round(rng.uniform(d[1], d[3] - h) * 2) / 2
            r = (x0, z0, round((x0 + w) * 2) / 2, round((z0 + h) * 2) / 2)
            if fits(r):
                number += 1
                building(town, rng, number, *r)


def crate_at(town, x, z, size, top):
    town.box(x - size / 2, z - size / 2, x + size / 2, z + size / 2, height(x, z), height(x, z) + top,
             'wall_wood@sh_crate', scale=(size, top))


def free(town, x, z, gap, base=None):
    h = height(x, z) if base is None else base
    return not any(s[0] - gap < x < s[2] + gap and s[1] - gap < z < s[3] + gap and s[5] > h + 0.45 and s[4] < h + 1.7
                   for s in town.solids)


def fixtures(town):
    """Bridges over the ditch, rails and sandbags along the drops, cover in the square and the ditch."""
    for x0, x1 in BRIDGES:
        deck = [(x0, 0.03, -26), (x1, 0.03, -26), (x1, 0.03, -21), (x0, 0.03, -21)]
        town.mesh('floor_wood@sh_floor').poly(deck, [(p[0] / 3, p[2] / 3) for p in deck], (0, 1, 0))
        for x in (x0 + 0.08, x1 - 0.08):
            town.box(x - 0.08, -26, x + 0.08, -21, 0.0, 0.9, 'wall_wood@sh_plank')
    # along stretches of the terrace edges: a row of sandbags (axis, at, from, to, height)
    for axis, at, a, b, h in ((0, 14.4, -55, -47, T1), (0, 14.4, -36, -26, T1), (0, 14.4, -14, -11, T1),
                              (0, 30.4, -8, 0, T1), (0, 22.4, 16, 22, T2), (0, 22.4, 32, 40, T2),
                              (2, 34.4, 8, 18, T1), (2, 14.4, 30, 36, T2), (2, -10.4, 24, 29, T1)):
        t = a
        while t + 0.55 <= b:
            for row in range(3):
                u = t + (row % 2) * 0.15
                x0, x1, z0, z1 = (u, u + 0.53, at - 0.2, at + 0.2) if axis == 0 else (at - 0.2, at + 0.2, u, u + 0.53)
                town.box(x0, z0, x1, z1, h + row * 0.22, h + row * 0.22 + 0.21, 'wall_cloth@sh_ochre', scale=(0.5, 0.3))
            t += 0.56
    # the ditch: rubble and drums from alternate banks, so it is no firing lane
    for k, x in enumerate((-44, -36, -16, -8, 12, 19, 34, 44)):
        z = -24.9 if k % 2 == 0 else -22.1
        town.box(x - 0.6, z - 1.1, x + 0.6, z + 1.1, DITCH, DITCH + 1.0, 'wall_stone@sh_retain')
        town.box(x - 0.4, z - 0.6, x + 0.4, z + 0.6, DITCH + 1.0, DITCH + 1.9, 'wall_wood@sh_crate', scale=(0.8, 0.9))


def sightline(town, x, z, angle, limit=60.0):
    """How far one can see from head height, walking the ray in short steps."""
    eye = height(x, z) + 1.6
    d = 0.4
    while d < limit:
        px, pz = x + math.cos(angle) * d, z + math.sin(angle) * d
        if abs(px) > HALF or abs(pz) > HALF or height(px, pz) > eye - 0.2:
            return d
        for s in town.cells.get((int(px // 2), int(pz // 2)), ()):
            if s[0] <= px <= s[2] and s[1] <= pz <= s[3] and s[4] <= eye <= s[5]:
                return d
        d += 0.25
    return limit


def index_solids(town):
    town.cells = collections.defaultdict(list)
    for s in town.solids:
        for i in range(int(s[0] // 2), int(s[2] // 2) + 1):
            for j in range(int(s[1] // 2), int(s[3] // 2) + 1):
                town.cells[i, j].append(s)


# ---------------------------------------------------------------- walking grid and turn points
def blocked(town, a, b, gap, lift_a, lift_b):
    """Does the walk a-b (a point when a == b) pass within gap of something solid at body height?"""
    steps = max(1, int(math.dist(a, b) / 0.1))
    for k in range(steps + 1):
        t = k / steps
        x, z = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        h = lift_a + (lift_b - lift_a) * t
        for i in range(int((x - gap) // 2), int((x + gap) // 2) + 1):
            for j in range(int((z - gap) // 2), int((z + gap) // 2) + 1):
                for s in town.cells.get((i, j), ()):
                    if s[0] - gap < x < s[2] + gap and s[1] - gap < z < s[3] + gap and s[5] > h + 0.45 and s[4] < h + 1.7:
                        return True
    return False


def steep(a, b):
    """No walking off a ledge: the ground may only change gently along the way."""
    steps = max(1, int(math.dist(a, b) / 0.1))
    last = height(*a)
    for k in range(1, steps + 1):
        h = height(a[0] + (b[0] - a[0]) * k / steps, a[1] + (b[1] - a[1]) * k / steps)
        if abs(h - last) > 0.09:
            return True
        last = h
    return False


def walking(town, tris):
    index_solids(town)
    points, links = [], []                              # point: (x, z, normals, building, flags)
    zero = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    where = collections.defaultdict(list)

    def inside(x, z):
        return next((n for n, f in zip(town.buildings, town.footprints) if f[0] < x < f[2] and f[1] < z < f[3]), 0)

    def add(x, z, normals=zero, flags=(1, 0, 1, 0), reach=1.5, gap=0.18):
        k = len(points)
        points.append((x, z, normals, inside(x, z), bytes(flags)))
        links.append([])
        h = height(x, z)
        for i in range(int((x - reach) // 2), int((x + reach) // 2) + 1):
            for j in range(int((z - reach) // 2), int((z + reach) // 2) + 1):
                for q in where.get((i, j), ()):
                    px, pz = points[q][0], points[q][1]
                    other_cover = points[q][4] == bytes((1, 1, 1, 1))
                    if math.dist((x, z), (px, pz)) <= reach and not steep((x, z), (px, pz)) and \
                            not blocked(town, (x, z), (px, pz), 0.02 if other_cover else gap, h, height(px, pz)):
                        links[k].append(q)
                        links[q].append(k)
        where[int(x // 2), int(z // 2)].append(k)
        return k

    edge = lambda x, z: any(abs(height(x + a, z + b) - height(x, z)) > 0.3 for a in (-0.3, 0, 0.3) for b in (-0.3, 0, 0.3))
    span = HALF + 8
    for i in range(-span, span):
        for j in range(-span, span):
            x, z = i + 0.5, j + 0.5
            if not edge(x, z) and not blocked(town, (x, z), (x, z), 0.28, height(x, z), height(x, z)):
                add(x, z)
    for i in range(-EDGE + 1, EDGE, 2):                 # the strip around the town, coarsely
        for j in range(-EDGE + 1, EDGE, 2):
            if abs(i) > span or abs(j) > span:
                add(i, j, reach=2.9)
    for axis, at, c, out, base, _ in town.doors:        # a narrow door needs its own points
        for far in (-0.6, 0.0, 0.6):
            x, z = (c, at + out[1] * far) if axis == 0 else (at + out[0] * far, c)
            if not blocked(town, (x, z), (x, z), 0.2, base, base):
                add(x, z, reach=1.6, gap=0.12)
    # turn points at every corner, found from the geometry, level by level
    taken, cover, stranded = [], 0, 0
    for level in (0.0, T1, T2, DITCH):
        found = [(p, a, b, 0.1) for p, a, b in autocorners.doorways(tris, level)]
        for cut in (1.3, 0.8):
            found += [(p, a, b, 0.4) for p, a, b in autocorners.corners(tris, level + cut)]
        for (x, z), n1, n2, reach in found:
            if abs(x) > HALF or abs(z) > HALF or abs(height(x, z) - level) > 0.12:
                continue
            if any(abs(u - x) < reach and abs(v - z) < reach and autocorners._same(a, b, n1, n2) for u, v, a, b in taken):
                continue
            if blocked(town, (x, z), (x, z), 0.02, level, level):
                continue
            taken.append((x, z, n1, n2))
            k = add(x, z, (n1[0], 0.0, n1[1], n2[0], 0.0, n2[1]), (1, 1, 1, 1), 1.7, 0.02)
            cover += 1
            stranded += not links[k]
    for x, z, n1, n2 in town.extra:
        h = height(x, z)
        if not blocked(town, (x, z), (x, z), 0.02, h, h):
            k = add(x, z, (n1[0], 0.0, n1[1], n2[0], 0.0, n2[1]), (1, 1, 1, 1), 1.7, 0.02)
            cover += 1
            stranded += not links[k]
    print('turn points: %d, %d of them with no way in' % (cover, stranded))
    return points, links


def reachable(links, start):
    seen, todo = {start}, [start]
    while todo:
        for k in links[todo.pop()]:
            if k not in seen:
                seen.add(k)
                todo.append(k)
    return seen


def marks(points, links):
    world = lambda x, z: (x + CX, height(x, z) + GROUND, z + CZ)
    out = [struct.pack('<fi', -1.0, len(points))]
    for x, z, normals, number, flags in points:
        out.append(struct.pack('<3f6fii', *world(x, z), *normals, number, -1) + flags)
    out.append(struct.pack('<i', len(points)))
    for k, near in enumerate(links):
        out.append(struct.pack('<ii', k, len(near)))
        out += [struct.pack('<iBiiB', j, 0, 0, 0, 0) for j in near]
    return b''.join(out)


# ---------------------------------------------------------------- writing the level
def put(root, name, data):
    path = os.path.join(root, name)
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data if isinstance(data, bytes) else data.replace('\n', '\r\n').encode('cp1251'))


def records(town):
    out, k = [], collections.Counter()
    move = lambda p: (p[0] + CX, p[1] + GROUND, p[2] + CZ)
    for (number, level, inner, texture), mesh in town.meshes.items():
        verts = [move(p) for p in mesh.verts]
        k[number] += 1
        name = 'EO%dShanty%d' % (4000 + number, k[number])
        words = 'SELF_ILLUMINATION'
        if number:
            words = 'comp %d level %d%s SELF_ILLUMINATION' % (number, level, ' Building %d INNER' % number if inner else '')
        out.append({'group': (number, level) if number else None, 'prefix': words, 'name': name,
                    'mesh': gamemodels._mesh_text(name, verts, mesh.faces, mesh.uvs, texture + '.tga')})
    return out


def surround():
    """The strip of flat ground around the town, in tiles."""
    out = []
    for n, (x0, z0, x1, z1) in enumerate(((-EDGE, -EDGE, EDGE, -HALF), (-EDGE, HALF, EDGE, EDGE),
                                         (-EDGE, -HALF, -HALF, HALF), (HALF, -HALF, EDGE, HALF))):
        nx, nz = max(1, int((x1 - x0) // 32)), max(1, int((z1 - z0) // 32))
        for i in range(nx):
            for j in range(nz):
                mesh = outpost.Mesh()
                a, b = x0 + (x1 - x0) * i / nx, z0 + (z1 - z0) * j / nz
                c, d = x0 + (x1 - x0) * (i + 1) / nx, z0 + (z1 - z0) * (j + 1) / nz
                q = [(a, 0, b), (c, 0, b), (c, 0, d), (a, 0, d)]
                mesh.poly(q, [(p[0] / 6, p[2] / 6) for p in q], (0, 1, 0))
                name = 'EO%dLand%d_%d' % (5000 + n, i, j)
                out.append({'group': None, 'prefix': 'SELF_ILLUMINATION', 'name': name, 'mesh': gamemodels._mesh_text(
                    name, [(p[0] + CX, p[1] + GROUND, p[2] + CZ) for p in mesh.verts], mesh.faces, mesh.uvs,
                    'ground_sand@sh_dirt.tga')})
    return out


def camera_box(name):
    """Closed box, faces turned inward, that the camera has to stay inside."""
    lo, hi = (-256 + CX, GROUND - 4, -256 + CZ), (256 + CX, GROUND + 64, 256 + CZ)
    mesh = outpost.Mesh()
    for axis in range(3):
        for sign in (-1, 1):
            u, v = [k for k in range(3) if k != axis]
            quad = []
            for p, q in ((0, 0), (1, 0), (1, 1), (0, 1)):
                point = [0, 0, 0]
                point[axis] = hi[axis] if sign > 0 else lo[axis]
                point[u], point[v] = (hi if p else lo)[u], (hi if q else lo)[v]
                quad.append(tuple(point))
            inward = [0, 0, 0]
            inward[axis] = -sign
            mesh.poly(quad, [(0, 0)] * 4, inward)
    return gamemodels._mesh_text(name, mesh.verts, mesh.faces, mesh.uvs, 'ground_sand@sh_dirt.tga')


def grid_marker(name):
    """A speck beyond the camera box's farthest wall, so the game's rays reach that wall (docs/FORMATS.md)."""
    far = 1.04 * (256 + max(abs(CX), abs(CZ)))
    mesh = outpost.Mesh()
    mesh.poly([(-far, GROUND - 4, -far), (-far + 0.1, GROUND - 4, -far), (-far, GROUND - 4, -far + 0.1)],
              [(0, 0)] * 3, (0, 1, 0))
    return gamemodels._mesh_text(name, mesh.verts, mesh.faces, mesh.uvs, 'ground_sand@sh_dirt.tga')


def index(root, sub, recs, extra=''):
    lines, open_group = [], None
    for k, r in enumerate(recs):
        g = r['group']
        if g != open_group:
            if open_group is not None:
                lines += ['GroupEnd'] + ([] if g and g[0] == open_group[0] else ['GroupEnd'])
            if g is not None:
                lines += ([] if open_group and g[0] == open_group[0] else ['GroupStart']) + ['GroupStart']
            open_group = g
        lines.append('%s m%d.mesh "%s" coord=0.0 0.0 0.0' % (r['prefix'], k, r['name']))
        put(root, os.path.join(sub, 'm%d.mesh' % k), r['mesh'])
    if open_group is not None:
        lines += ['GroupEnd', 'GroupEnd']
    put(root, os.path.join(sub, 'index.s3p'),
        'Version 3\n%d\n' % (len(recs) + extra.count('\n')) + ''.join(x + '\n' for x in lines) + extra)


def preview(town, points, links, path, scale=9, half=HALF):
    """A plan of the town: height as shade, buildings, cover, turn points.
    A path ending in .tga gets the plain picture (no turn points) in the game's minimap format."""
    size = int(round(2 * half * scale))
    img = bytearray(size * size * 3)

    def dot(x, z, c):
        i, j = int((x + half) * scale), int((half - z) * scale)
        if 0 <= i < size and 0 <= j < size:
            img[(j * size + i) * 3:(j * size + i) * 3 + 3] = bytes(c)
    for j in range(size):
        z = half - (j + 0.5) / scale
        for i in range(size):
            x = (i + 0.5) / scale - half
            h = height(x, z)
            c = {0.0: (150, 126, 96), T1: (184, 160, 120), T2: (214, 192, 150), DITCH: (92, 78, 62)}.get(h)
            if any(r[0] <= x <= r[2] and r[1] <= z <= r[3] for r in RAMPS):
                t = max(0, min(1, (h - DITCH) / (T2 - DITCH)))
                c = (int(100 + 90 * t), int(130 + 80 * t), int(170 + 60 * t))
            dot(x, z, c or (150, 126, 96))
    for f in town.footprints:
        for i in range(int((f[2] - f[0]) * scale)):
            for j in range(int((f[3] - f[1]) * scale)):
                dot(f[0] + i / scale, f[1] + j / scale, (96, 70, 50))
    for x0, z0, x1, z1, y0, y1 in town.solids:
        if y0 - height((x0 + x1) / 2, (z0 + z1) / 2) > 1.5:
            continue
        for i in range(int((x1 - x0) * scale) + 1):
            for j in range(int((z1 - z0) * scale) + 1):
                dot(x0 + i / scale, z0 + j / scale, (30, 28, 26))
    if path.endswith('.tga'):        # uncompressed 24 bit, BGR, bottom row first
        rows = [img[j * size * 3:(j + 1) * size * 3] for j in range(size - 1, -1, -1)]
        for row in rows:
            row[0::3], row[2::3] = row[2::3], row[0::3]
        put('.', path, struct.pack('<BBBHHBHHHHBB', 0, 0, 2, 0, 0, 0, 0, 0, size, size, 24, 0) + b''.join(rows))
        return
    for x, z, _, _, flags in points:
        if flags == bytes((1, 1, 1, 1)):
            dot(x, z, (230, 60, 40))
    raw = b''.join(b'\x00' + bytes(img[j * size * 3:(j + 1) * size * 3]) for j in range(size))
    chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    put('.', path, b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0))
        + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def build(root, texture_dir, picture):
    rng = random.Random(SEED)
    town = Town()
    terrain(town)
    fixtures(town)
    edge_stones(town, rng)
    layout(town, rng)
    dressing.dress(sys.modules[__name__], town, rng)
    index_solids(town)
    tris = [tuple(m.verts[i] for i in f) for (n, level, inner, _), m in town.meshes.items() if not inner for f in m.faces]
    points, links = walking(town, tris)

    start = min(range(len(points)), key=lambda k: math.dist(points[k][:2], (0, 0)))
    seen = reachable(links, start)
    lost = [n for n in town.buildings if not any(points[k][3] == n for k in seen)]
    print('buildings: %d, doors: %d, cannot be entered: %s' % (len(town.buildings), len(town.doors), lost or 'none'))
    for name, level in (('street', 0.0), ('middle terrace', T1), ('top terrace', T2), ('ditch', DITCH)):
        here = [k for k, p in enumerate(points) if abs(p[0]) < HALF and abs(p[1]) < HALF and abs(height(p[0], p[1]) - level) < 0.05]
        print('  %-15s %4d walking points, %4d reachable from the plaza' % (name, len(here), sum(k in seen for k in here)))
    spots = [p for p in points if abs(p[0]) < HALF - 2 and abs(p[1]) < HALF - 2 and p[4] == bytes((1, 0, 1, 0))]
    far = sorted(sightline(town, p[0], p[1], k * math.pi / 8) for p in rng.sample(spots, 500) for k in range(16))
    print('lines of sight: half are under %.1f m, 90%% under %.1f m, 99%% under %.1f m' % (
        far[len(far) // 2], far[len(far) * 9 // 10], far[len(far) * 99 // 100]))

    geom = surround() + records(town)
    geom.sort(key=lambda r: (r['group'] is not None, r['group'] or (0, 0)))
    phys = [dict(r) for r in geom]
    index(root, '', geom)
    n = len(phys)
    index(root, 'PhysicsGeom', phys, 'CAMPHYS LEVELCAMPHYS NOCP m%d.mesh "EO9999CamBox" coord=0.0 0.0 0.0\n' % n
          + 'NOCP m%d.mesh "EO9998GridEdge" coord=0.0 0.0 0.0\n' % (n + 1))
    put(root, os.path.join('PhysicsGeom', 'm%d.mesh' % n), camera_box('EO9999CamBox'))
    put(root, os.path.join('PhysicsGeom', 'm%d.mesh' % (n + 1)), grid_marker('EO9998GridEdge'))
    put(root, 'LevelBuild.cfg', 'ProcessSamples ' + '1 ' * 16 + '\n')
    put(root, os.path.join('Spots', 'Spots.dir'), 'END\n')
    put(root, 'Torch.ini', 'ALIF 2\nCount 0\n')
    put(root, 'LMInfo', '\n')
    put(root, 'StairEdges', 'END\n')
    put(root, 'VirtualTris', 'END\n')
    put(root, 'grass', 'Grass\nEndGrass\n')
    put(root, 'marks.cp', marks(points, links))
    put(root, 'LMPInfo', b'')

    os.makedirs(texture_dir, exist_ok=True)
    images = textures()
    used = {key[3] for key in town.meshes} | {'ground_sand@sh_dirt'}
    for name in sorted(used):
        put(texture_dir, name + '.dds', outpost._dds(images[name]))
    for label, ok in (('street level', lambda h: h < 0.01), ('terraces (overlooks)', lambda h: h > 1)):
        inner = sorted(sightline(town, p[0], p[1], k * math.pi / 8) for p in spots
                       if ok(height(p[0], p[1])) and abs(p[0]) < HALF - 3 and abs(p[1]) < HALF - 3 for k in range(16))
        print('%s: median %.1f m, 90%% under %.1f m, 99%% under %.1f m' % ((label,) + tuple(inner[int(len(inner) * f)] for f in (.5, .9, .99))))
    print('textures: %d, meshes: %d, triangles: %d' % (len(used), len(geom), len(tris)))
    preview(town, points, links, picture)
    # the picture on the enter-sector screen, reaching past the town so the exit places fall inside it
    preview(town, points, links, os.path.join(root, 'Minimap.tga'), scale=512 / (2 * EDGE), half=EDGE)
    put(root, 'Minimap.ini', 'Move %g %g\r\nSize %d %d \r\n' % (CX, CZ, 2 * EDGE, 2 * EDGE))


if __name__ == '__main__':
    build(*sys.argv[1:4])
