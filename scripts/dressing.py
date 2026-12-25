"""The stuff that makes the shanty town lived in: furniture, clutter against walls, vehicles, containers,
stalls, fences, washing lines and litter.  Everything is lined up with a wall or an axis; nothing stands alone
for no reason.  shanty.py passes itself in as `s`."""
import math, random

CLOTH = ['wall_cloth@sh_red', 'wall_cloth@sh_white', 'wall_cloth@sh_blue', 'wall_cloth@sh_ochre']


# ---------------------------------------------------------------- primitives
def chunk(s, x, z):
    return (int((x + s.HALF) // 24), int((z + s.HALF) // 24))


def cylinder(s, town, x, z, r, y0, y1, texture, sides=8, solid=True):
    """A drum, tyre, post or tank."""
    key = chunk(s, x, z)
    ring = [(x + r * math.cos((k + .5) * math.tau / sides), z + r * math.sin((k + .5) * math.tau / sides))
            for k in range(sides)]
    for k, (ax, az) in enumerate(ring):
        bx, bz = ring[(k + 1) % sides]
        out = ((ax + bx) / 2 - x, 0, (az + bz) / 2 - z)
        shade = texture + '_b' if abs(out[0]) > abs(out[2]) else texture
        town.mesh(shade, 0, key).poly([(ax, y0, az), (bx, y0, bz), (bx, y1, bz), (ax, y1, az)],
                                      [(k / sides, 1), ((k + 1) / sides, 1), ((k + 1) / sides, 0), (k / sides, 0)], out)
    town.mesh(texture, 0, key).poly([(px, y1, pz) for px, pz in ring],
                                    [(.5 + (px - x) / r / 2, .5 + (pz - z) / r / 2) for px, pz in ring], (0, 1, 0))
    if solid:
        town.solids.append((x - r, z - r, x + r, z + r, y0, y1))


class Frame:
    """Places things in coordinates of a wall: `a` along it, `d` out from it, `y` above the ground."""

    def __init__(self, s, town, x, z, out, base=None):
        self.s, self.town, self.x, self.z, self.out = s, town, x, z, out
        self.along = (abs(out[1]), abs(out[0]))
        self.base = s.height(x, z) if base is None else base

    def at(self, a, d):
        return (self.x + self.along[0] * a + self.out[0] * d, self.z + self.along[1] * a + self.out[1] * d)

    def box(self, a0, a1, d0, d1, y0, y1, texture, scale=None, building=0, top=None, solid=True):
        (x0, z0), (x1, z1) = self.at(a0, d0), self.at(a1, d1)
        x0, x1, z0, z1 = min(x0, x1), max(x0, x1), min(z0, z1), max(z0, z1)
        self.town.box(x0, z0, x1, z1, self.base + y0, self.base + y1, texture, building, top=top,
                      scale=scale or (max(a1 - a0, 0.3), max(y1 - y0, 0.3)))
        if not solid:
            self.town.solids.pop()

    def drum(self, a, d, r, y0, y1, texture, solid=True):
        x, z = self.at(a, d)
        cylinder(self.s, self.town, x, z, r, self.base + y0, self.base + y1, texture, solid=solid)


# ---------------------------------------------------------------- things that stand against a wall
# each takes (frame, rng) with `a` centred on 0 and d = 0 at the wall face; returns nothing
def crates(f, rng):
    f.box(-1.0, -0.1, 0.02, 0.92, 0, 0.9, 'wall_wood@sh_crate')
    f.box(-0.05, 0.8, 0.02, 0.87, 0, 0.85, 'wall_wood@sh_crate')
    if rng.random() < 0.6:
        f.box(-0.65, 0.1, 0.05, 0.8, 0.9, 1.6, 'wall_wood@sh_crate')


def drums(f, rng):
    for k in range(rng.randint(2, 4)):
        f.drum(-1.0 + k * 0.64, 0.34, 0.3, 0, 0.95, rng.choice(['wall_metal@sh_barrel', 'wall_metal@sh_barrel', 'wall_metal@sh_red']))


def pallets(f, rng):
    for k in range(rng.randint(3, 6)):
        y = k * 0.16
        for a in (-0.55, -0.05, 0.45):
            f.box(a, a + 0.1, 0.05, 0.95, y, y + 0.1, 'wall_wood@sh_plank', solid=False)
        for d in (0.05, 0.3, 0.55, 0.82):
            f.box(-0.6, 0.6, d, d + 0.13, y + 0.1, y + 0.15, 'wall_wood@sh_plank', solid=False)
    f.town.solids.append(_rect(f, -0.6, 0.6, 0.05, 0.95, k * 0.16 + 0.15))


def _rect(f, a0, a1, d0, d1, top):
    (x0, z0), (x1, z1) = f.at(a0, d0), f.at(a1, d1)
    return (min(x0, x1), min(z0, z1), max(x0, x1), max(z0, z1), f.base, f.base + top)


def tyres(f, rng):
    for a, n in ((-0.4, rng.randint(2, 5)), (0.35, rng.randint(1, 4))):
        for k in range(n):
            f.drum(a, 0.4, 0.36, k * 0.22, k * 0.22 + 0.2, 'wall_stone@sh_rubber', solid=False)
            f.drum(a, 0.4, 0.17, k * 0.22 + 0.2, k * 0.22 + 0.21, 'wall_stone@sh_retain', solid=False)
        f.town.solids.append(_rect(f, a - 0.36, a + 0.36, 0.04, 0.76, n * 0.22))


def bench(f, rng):
    f.box(-0.8, 0.8, 0.05, 0.45, 0.4, 0.48, 'wall_wood@sh_plank')
    for a in (-0.72, 0.62):
        f.box(a, a + 0.1, 0.08, 0.42, 0, 0.4, 'wall_wood@sh_plank', solid=False)
    f.box(-0.8, 0.8, 0.02, 0.08, 0.6, 0.95, 'wall_wood@sh_plank', solid=False)
    for _ in range(rng.randint(0, 2)):
        a = rng.uniform(-0.6, 0.5)
        f.box(a, a + 0.12, 0.2, 0.32, 0.48, 0.72, 'wall_metal@sh_green', solid=False)


def planks(f, rng):
    for k in range(rng.randint(5, 9)):
        d, y = 0.05 + (k % 3) * 0.17, (k // 3) * 0.09
        a = rng.uniform(-0.15, 0.15)
        f.box(a - 1.1, a + 1.1, d, d + 0.15, y, y + 0.08, 'wall_wood@sh_plank', solid=False)
    f.town.solids.append(_rect(f, -1.2, 1.2, 0.05, 0.56, 0.5))


def blocks(f, rng):
    for row in range(rng.randint(2, 4)):
        for k in range(4 - row // 2):
            a = -0.8 + k * 0.42 + (row % 2) * 0.2
            f.box(a, a + 0.4, 0.04, 0.44, row * 0.2, row * 0.2 + 0.19, 'wall_stone@sh_block', (0.8, 0.6))


def sandbags(f, rng):
    for row in range(4):
        for k in range(4 - row % 2):
            a = -1.1 + k * 0.56 + (row % 2) * 0.28
            f.box(a, a + 0.53, 0.05, 0.45, row * 0.22, row * 0.22 + 0.21, 'wall_cloth@sh_ochre', (0.5, 0.3))


def tank(f, rng):
    for a in (-0.45, 0.4):
        for d in (0.1, 0.8):
            f.box(a, a + 0.08, d, d + 0.08, 0, 1.3, 'wall_wood@sh_plank')
    f.box(-0.55, 0.55, 0.05, 0.95, 1.3, 1.36, 'wall_wood@sh_plank')
    f.drum(0, 0.5, 0.45, 1.36, 2.3, rng.choice(['wall_metal@sh_barrel', 'wall_metal@sh_blue']), solid=False)


def table(f, rng):
    f.box(-0.7, 0.7, 0.05, 0.75, 0.72, 0.8, 'wall_wood@sh_plank')
    for a in (-0.65, 0.57):
        for d in (0.1, 0.62):
            f.box(a, a + 0.08, d, d + 0.08, 0, 0.72, 'wall_wood@sh_plank', solid=False)
    for _ in range(rng.randint(2, 5)):
        a, d, h = rng.uniform(-0.6, 0.45), rng.uniform(0.15, 0.55), rng.uniform(0.06, 0.28)
        f.box(a, a + 0.14, d, d + 0.14, 0.8, 0.8 + h, rng.choice(CLOTH + ['wall_metal@sh_green', 'wall_stone@sh_brick']), solid=False)


def jerrycans(f, rng):
    for k in range(rng.randint(2, 5)):
        f.box(-0.8 + k * 0.33, -0.55 + k * 0.33, 0.05, 0.45, 0, 0.48,
              rng.choice(['wall_metal@sh_green', 'wall_metal@sh_red', 'wall_metal@sh_blue']), (0.3, 0.5))


def woodpile(f, rng):
    for row in range(4):
        for k in range(8 - row):
            f.box(-0.9 + k * 0.22 + row * 0.11, -0.72 + k * 0.22 + row * 0.11, 0.05, 0.6, row * 0.17, row * 0.17 + 0.16,
                  'wall_wood@sh_plank', (0.3, 0.3))


PROPS = [(crates, 2.0, 0.95), (drums, 2.2, 0.66), (pallets, 1.3, 1.0), (tyres, 1.5, 0.8), (bench, 1.7, 0.5),
         (planks, 2.4, 0.6), (blocks, 1.8, 0.5), (tank, 1.2, 1.0), (table, 1.5, 0.8), (jerrycans, 1.7, 0.5),
         (woodpile, 2.0, 0.65), (sandbags, 2.3, 0.5)]


# ---------------------------------------------------------------- bigger things
def container(s, town, rng, x, z, along_x):
    f = Frame(s, town, x, z, (0, 1) if along_x else (1, 0))
    skin = rng.choice(['wall_metal@sh_blue', 'wall_metal@sh_red', 'wall_metal@sh_green', 'wall_metal@sh_rust'])
    f.box(-3.0, 3.0, -1.2, 1.2, 0, 2.5, skin, (2.6, 2.6))
    for a in (-3.04, 2.92):
        for d in (-1.24, 1.12):
            f.box(a, a + 0.12, d, d + 0.12, 0, 2.55, 'wall_metal@sh_barrel', solid=False)
    for d in (-0.6, 0.55):                                  # door bars at one end
        f.box(3.0, 3.04, d, d + 0.05, 0.15, 2.35, 'wall_stone@sh_rubber', solid=False)


def truck(s, town, rng, x, z, along_x):
    """A dead delivery truck: cab, cargo body, wheels."""
    f = Frame(s, town, x, z, (0, 1) if along_x else (1, 0))
    paint = rng.choice(['wall_metal@sh_blue', 'wall_metal@sh_green', 'wall_metal@sh_rust', 'wall_metal@sh_red'])
    f.box(-2.5, 0.9, -1.05, 1.05, 0.55, 2.35, rng.choice(['wall_metal@sh_rust', 'wall_wood@sh_plank']), (1.7, 1.8))
    f.box(1.0, 2.3, -1.0, 1.0, 0.55, 1.35, paint, (1.3, 0.8))
    f.box(1.0, 1.9, -0.95, 0.95, 1.35, 2.05, paint, (0.9, 0.7))
    f.box(1.9, 1.92, -0.85, 0.85, 1.42, 1.95, 'wall_stone@sh_rubber', solid=False)        # windscreen
    f.box(-2.5, 2.35, -0.8, 0.8, 0.35, 0.55, 'wall_stone@sh_rubber', solid=False)         # chassis
    for a in (-1.8, 1.55):
        for d in (-1.12, 0.82):
            f.box(a - 0.42, a + 0.42, d, d + 0.3, 0, 0.7, 'wall_stone@sh_rubber', (0.8, 0.7))


def stall(s, town, rng, x, z, along_x):
    f = Frame(s, town, x, z, (0, 1) if along_x else (1, 0))
    for a in (-1.3, 1.22):
        for d in (-0.75, 0.67):
            f.box(a, a + 0.08, d, d + 0.08, 0, 2.15, 'wall_wood@sh_plank')
    awning = rng.choice(CLOTH)
    f.box(-1.45, 1.45, -0.9, 0.9, 2.15, 2.22, awning, (1.2, 0.3), solid=False)
    f.box(-1.45, 1.45, 0.86, 0.9, 1.92, 2.15, awning, (1.2, 0.3), solid=False)
    f.box(-1.2, 1.2, 0.25, 0.7, 0, 0.95, 'wall_wood@sh_plank', (0.8, 0.95))
    for k in range(rng.randint(3, 6)):
        a = -1.1 + k * 0.38
        f.box(a, a + 0.3, 0.3, 0.62, 0.95, 0.95 + rng.uniform(0.1, 0.25), rng.choice(CLOTH + ['wall_wood@sh_crate']), solid=False)
    f.box(-1.1, -0.3, -0.7, -0.1, 0, 0.7, 'wall_wood@sh_crate')


def junk_heap(s, town, rng, x, z, along_x):
    """A tall, deliberate stack: enough to break a line of sight."""
    f = Frame(s, town, x, z, (0, 1) if along_x else (1, 0))
    f.box(-1.2, -0.1, -0.55, 0.55, 0, 1.05, 'wall_wood@sh_crate')
    f.box(-0.05, 1.05, -0.55, 0.55, 0, 1.05, 'wall_wood@sh_crate')
    f.box(-0.75, 0.35, -0.5, 0.5, 1.05, 2.05, 'wall_wood@sh_crate')
    for d in (-0.25, 0.35):
        f.drum(1.4, d, 0.3, 0, 0.95, 'wall_metal@sh_barrel')
    f.box(-1.3, 1.2, 0.57, 0.65, 0, 0.5, 'wall_metal@sh_rust')


BIG = {'container': (container, 6.1, 2.5), 'truck': (truck, 5.0, 2.3), 'stall': (stall, 2.9, 1.8),
       'junk': (junk_heap, 3.0, 1.3)}


# ---------------------------------------------------------------- placing
def clear_of_doors(town, x0, z0, x1, z1, gap):
    for axis, at, c, out, *_ in town.doors:
        px, pz = (c, at) if axis == 0 else (at, c)
        px, pz = px + out[0] * 0.7, pz + out[1] * 0.7
        if x0 - gap < px < x1 + gap and z0 - gap < pz < z1 + gap:
            return False
    return True


def area_free(s, town, x0, z0, x1, z1, gap, door_gap=1.2):
    """Level ground, away from walls, ramps and doorways."""
    if min(x0, z0) < -s.HALF + 0.6 or max(x1, z1) > s.HALF - 0.6:
        return False
    hs = {round(s.height(x0 - .4 + (x1 - x0 + .8) * i / 6, z0 - .4 + (z1 - z0 + .8) * j / 6), 2)
          for i in range(7) for j in range(7)}
    if len(hs) != 1:
        return False
    if any(x0 < c[2] and c[0] < x1 and z0 < c[3] and c[1] < z1 for c in s.keep_clear()[1:]):
        return False
    base = hs.pop()
    cells = town.cells
    for i in range(int((x0 - gap) // 2), int((x1 + gap) // 2) + 1):
        for j in range(int((z0 - gap) // 2), int((z1 + gap) // 2) + 1):
            for q in cells.get((i, j), ()):
                if q[0] < x1 + gap and x0 - gap < q[2] and q[1] < z1 + gap and z0 - gap < q[3] \
                        and q[5] > base + 0.45 and q[4] < base + 1.7:
                    return False
    return clear_of_doors(town, x0, z0, x1, z1, door_gap)


def put_big(s, town, rng, kind, x, z, along_x, gap=1.25):
    make, long, wide = BIG[kind]
    w, d = (long, wide) if along_x else (wide, long)
    if not area_free(s, town, x - w / 2, z - d / 2, x + w / 2, z + d / 2, gap):
        return False
    make(s, town, rng, x, z, along_x)
    s.index_solids(town)
    return True


def yard_fence(s, town, rng, x, z, out, reach=7.0):
    """A fence from a wall toward whatever is across the way, leaving a gateway at the far end."""
    far = None
    for k in range(4, int(reach * 10)):
        px, pz = x + out[0] * k / 10, z + out[1] * k / 10
        if any(q[0] - .05 <= px <= q[2] + .05 and q[1] - .05 <= pz <= q[3] + .05 and q[5] > s.height(px, pz) + 1.0
               for q in town.cells.get((int(px // 2), int(pz // 2)), ())):
            far = k / 10
            break
    if far is None or far < 2.8:
        return False
    length = far - 1.4
    f = Frame(s, town, x, z, out)
    x1, z1 = x + out[0] * length, z + out[1] * length
    side = (abs(out[1]) * 0.25, abs(out[0]) * 0.25)
    for k in range(int(length * 2) + 1):
        px, pz = x + out[0] * (0.3 + k / 2), z + out[1] * (0.3 + k / 2)
        if 0.3 + k / 2 > length:
            break
        for sign in (-1, 1):
            if abs(s.height(px + sign * side[0], pz + sign * side[1]) - f.base) > 0.05:
                return False
        if not clear_of_doors(town, px - .1, pz - .1, px + .1, pz + .1, 0.8) \
                or any(c[0] < px < c[2] and c[1] < pz < c[3] for c in s.keep_clear()):
            return False
    skin = rng.choice(['wall_wood@sh_plank', 'wall_metal@sh_rust', 'wall_metal@sh_blue', 'wall_metal@sh_green',
                       'wall_wood@sh_plank'])
    d = 0.0
    while d < length - 0.05:                                # panels between posts, a little uneven at the top
        e = min(d + 1.2, length)
        f.box(-0.04, 0.04, d, e, 0.08, rng.uniform(1.85, 2.05), skin, (1.2, 2.0))
        f.box(-0.09, 0.09, e - 0.12, e, 0, 2.15, 'wall_wood@sh_plank', (0.2, 2.0))
        d = e
    for side_ in (-1, 1):                                   # turn points at the open end
        n = (side_ * f.along[0], side_ * f.along[1])
        town.extra.append((x1 - out[0] * 0.03 + n[0] * 0.23, z1 - out[1] * 0.03 + n[1] * 0.23, n, out))
    s.index_solids(town)
    return True


def building_sides(town):
    for number, (x0, z0, x1, z1) in zip(town.buildings, town.footprints):
        yield number, (x0, z0, x1, z0, (0, -1))
        yield number, (x0, z1, x1, z1, (0, 1))
        yield number, (x0, z0, x0, z1, (-1, 0))
        yield number, (x1, z0, x1, z1, (1, 0))


def fences(s, town, rng, chance=0.3):
    s.index_solids(town)
    count = 0
    for _, (x0, z0, x1, z1, out) in building_sides(town):
        if rng.random() > chance:
            continue
        end = rng.choice((0.1, 0.9))                        # near a corner, as a yard is closed off
        x, z = x0 + (x1 - x0) * end, z0 + (z1 - z0) * end
        count += yard_fence(s, town, rng, x, z, out)
    print('yard fences: %d' % count)


def square_and_vehicles(s, town, rng):
    s.index_solids(town)
    stalls = sum(put_big(s, town, rng, 'stall', x, z, a, 0.9)
                 for x, z, a in ((-5.5, 4.5, True), (-1.5, 4.5, True), (4.5, 1.0, False), (4.5, -3.0, False), (-5.0, -5.5, True)))
    counts = {'container': 0, 'truck': 0, 'junk': 0}
    want = {'container': 16, 'truck': 9, 'junk': 30}
    for kind in counts:
        for _ in range(6000):
            if counts[kind] >= want[kind]:
                break
            x, z = (rng.randint(int(-s.HALF * 2) + 8, int(s.HALF * 2) - 8) / 2 for _ in range(2))
            if s.height(x, z) < -0.1 or (abs(x) < 8 and abs(z) < 8):
                continue
            counts[kind] += put_big(s, town, rng, kind, x, z, rng.random() < 0.5)
    print('market stalls: %d, containers: %d, trucks: %d, junk stacks: %d' % (stalls, counts['container'], counts['truck'], counts['junk']))


def close_lanes(s, town, rng, limit=26.0):
    """Whatever lane is still longer than `limit` gets a fence, a container, a truck or a stack across it."""
    s.index_solids(town)
    placed = 0
    spots = [(i + 0.5, j + 0.5) for i in range(-s.HALF + 1, s.HALF - 1, 2) for j in range(-s.HALF + 1, s.HALF - 1, 2)]
    rng.shuffle(spots)
    for x, z in spots:
        if s.height(x, z) < -0.1 or s.height(x, z) > 0.1 or not s.free(town, x, z, 0.3):
            continue
        for k in range(8):
            angle = k * math.pi / 4
            d = s.sightline(town, x, z, angle)
            if d <= limit:
                continue
            for part in (0.5, 0.4, 0.6, 0.3, 0.7):
                px, pz = x + math.cos(angle) * d * part, z + math.sin(angle) * d * part
                px, pz = round(px * 2) / 2, round(pz * 2) / 2
                along_x = abs(math.sin(angle)) > abs(math.cos(angle))          # lie across the lane
                if any(put_big(s, town, rng, kind, px, pz, along_x, 0.95)
                       for kind in rng.sample(['container', 'truck', 'junk'], 3) + ['stall']):
                    placed += 1
                    break
    print('big objects added to close long lanes: %d' % placed)


def along_walls(s, town, rng):
    s.index_solids(town)
    count = 0
    for _, (x0, z0, x1, z1, out) in building_sides(town):
        length = math.dist((x0, z0), (x1, z1))
        along = (abs(out[1]), abs(out[0]))
        a = 0.3
        while a < length - 1.2:
            make, wide, deep = rng.choice(PROPS)
            if a + wide > length - 0.15 or rng.random() < 0.25:
                a += 0.6
                continue
            cx, cz = x0 + along[0] * (a + wide / 2), z0 + along[1] * (a + wide / 2)
            corners = [(cx + along[0] * u + out[0] * v, cz + along[1] * u + out[1] * v)
                       for u in (-wide / 2, wide / 2) for v in (0.09, deep + 0.04)]
            xs, zs = [p[0] for p in corners], [p[1] for p in corners]
            # keep a way past: nothing solid for 1.1 m beyond the thing
            beyond = [(cx + along[0] * u + out[0] * (deep + v), cz + along[1] * u + out[1] * (deep + v))
                      for u in (-wide / 2, 0, wide / 2) for v in (0.5, 1.1)]
            base = s.height(cx + out[0] * 0.3, cz + out[1] * 0.3)
            if base >= -0.1 and all(abs(s.height(*p) - base) < 0.05 and s.free(town, p[0], p[1], 0.05, base)
                                    for p in corners + beyond) \
                    and clear_of_doors(town, min(xs), min(zs), max(xs), max(zs), 0.85) \
                    and not any(min(xs) < c[2] and c[0] < max(xs) and min(zs) < c[3] and c[1] < max(zs) for c in s.keep_clear()[1:]):
                make(Frame(s, town, cx + out[0] * 0.03, cz + out[1] * 0.03, out, base), rng)
                s.index_solids(town)
                count += 1
                a += wide + rng.uniform(0.3, 2.2)
            else:
                a += 0.6
    print('clusters of things against walls: %d' % count)


def furnish(s, town, rng):
    """Beds, tables and shelves inside, flat against a wall and clear of the doors."""
    s.index_solids(town)
    count = 0
    for number, (x0, z0, x1, z1) in zip(town.buildings, town.footprints):
        doors = [(c, at) if axis == 0 else (at, c) for axis, at, c, _, _, n in town.doors if n == number]
        walls = [((x0 + x1) / 2, z0 + s.WALL, (0, 1), x1 - x0), ((x0 + x1) / 2, z1 - s.WALL, (0, -1), x1 - x0),
                 (x0 + s.WALL, (z0 + z1) / 2, (1, 0), z1 - z0), (x1 - s.WALL, (z0 + z1) / 2, (-1, 0), z1 - z0)]
        base = s.height((x0 + x1) / 2, (z0 + z1) / 2)
        made = 0
        for _ in range(24):
            if made >= rng.randint(2, 3):
                break
            wx, wz, out, length = rng.choice(walls)
            kind = rng.choice(['bed', 'table', 'shelf', 'crate'])
            wide, deep = {'bed': (1.9, 0.85), 'table': (1.4, 0.75), 'shelf': (1.3, 0.4), 'crate': (0.8, 0.75)}[kind]
            if length < wide + 0.8:
                continue
            a = rng.uniform(-length / 2 + wide / 2 + s.WALL, length / 2 - wide / 2 - s.WALL)
            along = (abs(out[1]), abs(out[0]))
            cx, cz = wx + along[0] * a, wz + along[1] * a
            pts = [(cx + along[0] * u + out[0] * v, cz + along[1] * u + out[1] * v)
                   for u in (-wide / 2, 0, wide / 2) for v in (0.05, deep)]
            if any(math.dist(p, d) < 1.35 for p in pts for d in doors) or not all(s.free(town, p[0], p[1], 0.3 if p in pts[1::2] else 0.0, base) for p in pts):
                continue
            f = Frame(s, town, cx, cz, out, base)
            if kind == 'bed':
                f.box(-0.95, 0.95, 0.03, 0.85, 0.2, 0.45, 'wall_wood@sh_plank', building=number)
                f.box(-0.92, 0.92, 0.06, 0.82, 0.45, 0.6, rng.choice(CLOTH), (1.0, 0.4), building=number, solid=False)
                f.box(-0.9, -0.5, 0.15, 0.7, 0.6, 0.72, 'wall_cloth@sh_white', building=number, solid=False)
            elif kind == 'table':
                table(f, rng)
            elif kind == 'shelf':
                for a_ in (-0.65, 0.59):
                    f.box(a_, a_ + 0.06, 0.02, 0.4, 0, 1.8, 'wall_wood@sh_plank', building=number)
                for y in (0.5, 1.05, 1.6):
                    f.box(-0.65, 0.65, 0.02, 0.4, y, y + 0.05, 'wall_wood@sh_plank', building=number)
                    for j in range(rng.randint(1, 4)):
                        b = -0.55 + j * 0.3
                        f.box(b, b + 0.18, 0.08, 0.3, y + 0.05, y + 0.05 + rng.uniform(0.1, 0.3),
                              rng.choice(CLOTH + ['wall_metal@sh_green', 'wall_wood@sh_crate']), building=number, solid=False)
            else:
                f.box(-0.4, 0.4, 0.03, 0.75, 0, rng.uniform(0.7, 1.0), 'wall_wood@sh_crate', building=number)
            made += 1
            count += 1
            s.index_solids(town)
    print('pieces of furniture: %d' % count)


def washing(s, town, rng, want=45):
    """Lines of washing from wall to wall across the alleys."""
    s.index_solids(town)
    sides = list(building_sides(town))
    rng.shuffle(sides)
    count = 0
    for _, (x0, z0, x1, z1, out) in sides:
        if count >= want:
            break
        t = rng.uniform(0.15, 0.85)
        x, z = x0 + (x1 - x0) * t, z0 + (z1 - z0) * t
        base = s.height(x + out[0] * 0.3, z + out[1] * 0.3)
        for k in range(15, 60):
            px, pz = x + out[0] * k / 10, z + out[1] * k / 10
            hit = [q for q in town.cells.get((int(px // 2), int(pz // 2)), ())
                   if q[0] <= px <= q[2] and q[1] <= pz <= q[3] and q[5] > base + 2.4 and q[4] < base + 2.3]
            if hit:
                f = Frame(s, town, x, z, out, base)
                length = k / 10
                f.box(-0.01, 0.01, 0, length, 2.3, 2.32, 'wall_stone@sh_rubber', (1.0, 0.3), solid=False)
                d = 0.3
                while d < length - 0.6:
                    w = rng.uniform(0.35, 0.8)
                    f.box(-0.012, 0.012, d, min(d + w, length - 0.3), 2.3 - rng.uniform(0.45, 0.9), 2.3,
                          rng.choice(CLOTH), (0.8, 0.8), solid=False)
                    d += w + rng.uniform(0.1, 0.4)
                count += 1
                break
    print('washing lines: %d' % count)


def litter(s, town, rng, want=2600):
    """Bits underfoot; too low to block anyone.  More of it close to walls."""
    s.index_solids(town)
    sides = [side for _, side in building_sides(town)]
    kinds = [('wall_stone@sh_brick', 0.24, 0.12, 0.08), ('wall_wood@sh_plank', 0.9, 0.11, 0.04),
             ('wall_cloth@sh_white', 0.28, 0.2, 0.012), ('wall_metal@sh_rust', 0.6, 0.45, 0.025),
             ('wall_stone@sh_block', 0.18, 0.16, 0.11), ('wall_metal@sh_green', 0.12, 0.09, 0.09),
             ('wall_stone@sh_rubber', 0.35, 0.3, 0.05), ('wall_cloth@sh_ochre', 0.45, 0.35, 0.05)]
    count = 0
    while count < want:
        if rng.random() < 0.65:
            x0, z0, x1, z1, out = rng.choice(sides)
            t, d = rng.random(), rng.uniform(0.1, 1.1)
            x, z = x0 + (x1 - x0) * t + out[0] * d, z0 + (z1 - z0) * t + out[1] * d
        else:
            x, z = rng.uniform(-s.HALF + 1, s.HALF - 1), rng.uniform(-s.HALF + 1, s.HALF - 1)
        for _ in range(rng.randint(1, 5)):                  # it gathers in little drifts
            px, pz = x + rng.uniform(-0.6, 0.6), z + rng.uniform(-0.6, 0.6)
            texture, long, wide, high = rng.choice(kinds)
            if rng.random() < 0.5:
                long, wide = wide, long
            h = s.height(px, pz)
            if any(abs(s.height(px + a, pz + b) - h) > 0.02 for a in (-long / 2, long / 2) for b in (-wide / 2, wide / 2)):
                continue
            town.box(px - long / 2, pz - wide / 2, px + long / 2, pz + wide / 2, h, h + high, texture,
                     scale=(max(long, wide), 0.5))
            town.solids.pop()
            count += 1
    print('bits of litter: %d' % count)


def dress(s, town, rng):
    square_and_vehicles(s, town, rng)
    fences(s, town, rng)
    close_lanes(s, town, rng)
    furnish(s, town, rng)
    along_walls(s, town, rng)
    washing(s, town, rng)
    litter(s, town, rng)
