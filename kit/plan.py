"""Small description language for urban battle-map mock-ups.

Design coordinates: metres, origin at the SOUTH-WEST corner, x east, y north.
The JSON written out uses the map centre as origin (as the kit layouts do).
"""
import math, re

HALF_COVER = {"car", "barrier", "sandbags", "planter", "stall", "crates", "bench", "grave", "pipes", "boat"}
TALL_COVER = {"truck", "bus", "container", "kiosk", "wagon", "tank", "stack", "statue", "shed"}
SIZES = {"car": (4.4, 1.9), "truck": (7.5, 2.6), "bus": (10.5, 2.7), "barrier": (3, .7), "sandbags": (3, 1),
         "planter": (2.4, 1.2), "stall": (3, 2), "crates": (2, 1.4), "bench": (2, .7), "grave": (2.4, 1.1),
         "pipes": (6, 2), "boat": (7, 2.6), "container": (6.1, 2.5), "kiosk": (3, 3), "wagon": (12, 3),
         "statue": (3, 3), "shed": (4, 3), "stack": (6.1, 5)}
ROAD_DEFAULT = {"street": 7, "avenue": 14, "alley": 3, "dirt": 6, "path": 2, "lane": 4.5}

# What section 3 of docs/MAP-BUILD-INSTRUCTIONS.md asks of each type of place: the longest bare stretch on a way (metres),
# how many planned open shots the map may have and how long each may be, and the low cover that belongs there.
PLACE_TYPES = {
    "town": (10, 2, 25, "cars at the kerb, low_wall, cafe planters, skip in an alley"),
    "market": (10, 2, 25, "rows of stalls 1 m high, produce_cart, crates by a stall"),
    "slum": (10, 2, 25, "low_wall, drums or pallets by a house, woodpile"),
    "government": (12, 2, 35, "planter_small, hedge, low_wall, benches with planters, official cars in a row"),
    "villas": (12, 2, 35, "hedge, garden low_wall, planter_small, good cars at the kerb"),
    "hotels": (12, 2, 35, "hedge, planter_small, parked cars in bays, low_wall of a terrace"),
    "school": (12, 2, 35, "low_wall, planters, benches with planters, cars in the car park"),
    "hospital": (12, 2, 35, "low_wall, planters, benches with planters, cars in the car park"),
    "university": (12, 2, 35, "low_wall, planters, benches with planters, hedge"),
    "church": (12, 2, 35, "low_wall, planters, steps with side walls"),
    "cemetery": (12, 2, 35, "rows of tombs, low_wall along the walks, hedge"),
    "bus_station": (12, 2, 30, "low_wall between bays, benches with planters, barrier in a row"),
    "ruins": (12, 2, 30, "rubble_pile 1 m high, low_wall, barricade"),
    "barracks": (15, 3, 50, "sandbags at posts, low_wall, training walls in a row"),
    "prison": (15, 3, 50, "low_wall, sandbags at posts"),
    "border": (15, 3, 50, "low_wall, sandbags, barrier along the lanes, cars in the queue"),
    "industry": (15, 3, 50, "low tank walls, pipe_run, pipe_stack, crates or pallets by doors"),
    "docks": (15, 3, 50, "barrier, crates by a shed door, boats on chocks"),
    "rail": (15, 3, 50, "platform edge, crates, buffer stops, low_wall"),
    "stadium": (15, 3, 60, "low_wall, barrier in rows, parked cars in rows"),
    "rural": (15, 3, 60, "stone_wall, boulder, log, woodpile"),
    "coast": (15, 3, 60, "boulder, stone_wall, low_wall"),
    "dam": (15, 3, 60, "low_wall or parapet along the crest road, sandbags at the posts"),
    "airfield": (15, 3, 80, "civilian side: planter_small, low_wall, cars in bays; military side: sandbags at posts, "
                            "crates by hangar doors, low_wall round tanks"),
}


def rect(x, y, w, h, rot=0):
    cx, cy = x + w / 2, y + h / 2
    a = math.radians(rot)
    c, s = math.cos(a), math.sin(a)
    return [(cx + dx * c - dy * s, cy + dx * s + dy * c)
            for dx, dy in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]


class Map:
    def __init__(self, num, name, w, h, char, desc, tags=(), ground="earth"):
        self.id = "U%02d" % num
        self.name, self.w, self.h, self.char = name, w, h, char
        self.desc, self.tags, self.ground = desc, list(tags), ground
        self.blds, self.roads, self.walls, self.cover, self.areas = [], [], [], [], []
        self.waters, self.contours, self.stairs_, self.retain_, self.slopes = [], [], [], [], []
        self.rails, self.entries, self.chokes, self.labels, self.trees = [], [], [], [], []
        self.bridges = []
        self.objectives, self.open_ground = [], []
        self.place_type = None            # a key of PLACE_TYPES; until it is set, cover_report goes by "town"
        self.bare = None                  # longest bare stretch on a way, metres; None: as the place type has it

    # ---- buildings -------------------------------------------------------
    def b(self, x, y, w, h, floors=1, t="e", label=None, rot=0, doors=None):
        """t: e enterable, s solid, r ruined shell (no roof), x ruined and enterable."""
        self.blds.append(dict(poly=rect(x, y, w, h, rot), floors=floors, t=t, label=label,
                              rot=rot, forced=doors, doors=[]))

    def poly(self, pts, floors=1, t="e", label=None, doors=None):
        self.blds.append(dict(poly=[tuple(p) for p in pts], floors=floors, t=t, label=label,
                              rot=0, forced=doors, doors=[]))

    def row(self, x, y, depth, spec, vertical=False):
        """spec: '12e2 -3 10s1': width, type, floors; negative number = gap (alley, passage)."""
        pos = 0
        for tok in spec.split():
            if tok.startswith("-"):
                pos += float(tok[1:])
                continue
            m = re.fullmatch(r"([\d.]+)([esrx])(\d+)", tok)
            wid, t, fl = float(m[1]), m[2], int(m[3])
            if vertical:
                self.b(x, y + pos, depth, wid, fl, t)
            else:
                self.b(x + pos, y, wid, depth, fl, t)
            pos += wid

    def col(self, x, y, depth, spec):
        self.row(x, y, depth, spec, vertical=True)

    def yard(self, x, y, w, h, d, floors=2, t="e", gates="S", gap=5, label=None):
        """Courtyard building: four wings of depth d, a passage of width gap on each side named in gates."""
        def wing(side, wx, wy, ww, wh):
            if side not in gates:
                self.b(wx, wy, ww, wh, floors, t)
            elif side in "NS":
                half = (ww - gap) / 2
                self.b(wx, wy, half, wh, floors, t)
                self.b(wx + half + gap, wy, half, wh, floors, t)
            else:
                half = (wh - gap) / 2
                self.b(wx, wy, ww, half, floors, t)
                self.b(wx, wy + half + gap, ww, half, floors, t)
        wing("S", x, y, w, d)
        wing("N", x, y + h - d, w, d)
        wing("W", x, y + d, d, h - 2 * d)
        wing("E", x + w - d, y + d, d, h - 2 * d)
        if label:
            self.text(x + w / 2, y + h / 2, label)

    # ---- streets, walls, ground -----------------------------------------
    def road(self, pts, kind="street", width=None, name=None, median=0):
        self.roads.append(dict(pts=[tuple(p) for p in pts], kind=kind,
                               width=width or ROAD_DEFAULT[kind], name=name, median=median))

    def wall(self, pts, high=True, kind="wall"):
        self.walls.append(dict(pts=[tuple(p) for p in pts], high=high, kind=kind))

    def fence(self, pts):
        self.wall(pts, high=False, kind="fence")

    def compound(self, x, y, w, h, gates="S", gap=5, high=True, kind="wall"):
        """A walled rectangle with a gap in each side named in gates."""
        sides = {"S": [(x, y), (x + w, y)], "E": [(x + w, y), (x + w, y + h)],
                 "N": [(x + w, y + h), (x, y + h)], "W": [(x, y + h), (x, y)]}
        for k, (a, c) in sides.items():
            n = gates.count(k)
            if not n:
                self.wall([a, c], high, kind)
                continue
            L = math.dist(a, c)
            u = ((c[0] - a[0]) / L, (c[1] - a[1]) / L)
            at = 0
            for i in range(n):
                mid = L * (i + 1) / (n + 1)
                e = mid - gap / 2
                self.wall([(a[0] + u[0] * at, a[1] + u[1] * at), (a[0] + u[0] * e, a[1] + u[1] * e)], high, kind)
                at = mid + gap / 2
            self.wall([(a[0] + u[0] * at, a[1] + u[1] * at), c], high, kind)

    def area(self, x, y, w, h, kind="plaza", label=None, rot=0):
        self.areas.append(dict(poly=rect(x, y, w, h, rot), kind=kind))
        if label:
            self.text(x + w / 2, y + h / 2, label)

    def apoly(self, pts, kind="plaza", label=None):
        self.areas.append(dict(poly=[tuple(p) for p in pts], kind=kind))
        if label:
            self.text(sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts), label)

    def water(self, pts, label=None):
        self.waters.append([tuple(p) for p in pts])
        if label:
            self.text(sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts), label)

    def bridge(self, x, y, w, h, label=None, rot=0):
        self.bridges.append(dict(poly=rect(x, y, w, h, rot), label=label))

    def rail(self, pts):
        self.rails.append([tuple(p) for p in pts])

    def text(self, x, y, s):
        self.labels.append((x, y, s))

    # ---- height ----------------------------------------------------------
    def contour(self, pts, z):
        self.contours.append(dict(pts=[tuple(p) for p in pts], z=z))

    def retain(self, pts, z=3):
        """Retaining wall / cliff: cannot be climbed; z = height of the drop."""
        self.retain_.append(dict(pts=[tuple(p) for p in pts], z=z))

    def stairs(self, x, y, w, length, up="N"):
        """Stair flight: lower-left corner, width across, run length, direction it climbs."""
        sw, sh = (w, length) if up in "NS" else (length, w)
        self.stairs_.append(dict(x=x, y=y, w=sw, h=sh, up=up))

    def slope(self, x, y, up, z=None, length=18):
        """Arrow pointing uphill."""
        self.slopes.append(dict(at=(x, y), up=up, z=z, length=length))

    # ---- cover -------------------------------------------------------------
    def c(self, kind, x, y, rot=0, size=None):
        w, h = size or SIZES.get(kind, (2, 2))
        self.cover.append(dict(kind=kind, at=(x, y), w=w, h=h, rot=rot))

    def cars(self, *pts):
        for p in pts:
            self.c("car", p[0], p[1], p[2] if len(p) > 2 else 0)

    def many(self, kind, pts, rot=0):
        for p in pts:
            self.c(kind, p[0], p[1], p[2] if len(p) > 2 else rot)

    def rubble(self, x, y, r=3):
        self.cover.append(dict(kind="rubble", at=(x, y), w=2 * r, h=2 * r, rot=0))

    def fountain(self, x, y, r=4):
        self.cover.append(dict(kind="fountain", at=(x, y), w=2 * r, h=2 * r, rot=0))

    def tank(self, x, y, r=8):
        self.cover.append(dict(kind="tank", at=(x, y), w=2 * r, h=2 * r, rot=0))

    def tree(self, *pts):
        self.trees += [tuple(p) for p in pts]

    def trees_line(self, a, c, step=8):
        n = max(1, int(math.dist(a, c) // step))
        for i in range(n + 1):
            self.trees.append((a[0] + (c[0] - a[0]) * i / n, a[1] + (c[1] - a[1]) * i / n))

    def line(self, kind, a, c, step, rot=None, zig=0):
        """Cover pieces every `step` metres from a to c, alternately offset sideways by zig."""
        L = math.dist(a, c)
        u = ((c[0] - a[0]) / L, (c[1] - a[1]) / L)
        ang = math.degrees(math.atan2(u[1], u[0])) if rot is None else rot
        d, i = 0.0, 0
        while d <= L + .01:
            off = zig if i % 2 == 0 else -zig
            self.c(kind, a[0] + u[0] * d - u[1] * off, a[1] + u[1] * d + u[0] * off, ang)
            d += step
            i += 1

    # ---- play --------------------------------------------------------------
    def entry(self, x, y, label="Squad"):
        self.entries.append((x, y, label))

    def choke(self, x, y, note):
        self.chokes.append((x, y, note))

    def objective(self, x, y, note):
        """Where the enemy is, or what the squad comes for: cover_report walks there from every entry."""
        self.objectives.append((x, y, note))

    def open(self, x, y, w, h, name, why):
        """Ground left open on purpose (a runway, a parade ground): nothing stands there and no cover is asked for."""
        self.open_ground.append(dict(at=(x, y), w=w, h=h, name=name, why=why))
