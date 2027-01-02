"""Can a squad work its way up to every enemy from cover to cover?  Never looks at how long a view is.

python kit/cover_check.py <layout.json> ... <scratch folder> [--picture out.png] [--jobs 3] [--brief]
python kit/cover_check.py --test <scratch folder>             the made-up squares the rule was tried on

Exit 1 when a map fails.  The rule is section 3 of docs/MAP-BUILD-INSTRUCTIONS.md, the method section 9.  The level
source is built in memory as build.py does and stopped after the walking grid; nothing is compiled or installed.

  ways      from each entry to each enemy area (the middle of the defend places, the commander, each group of guards):
            a direct advance, and a flank that reaches the area from another side
  bare      an enemy within 150 m can hit the walker there, and no spot within 3 m lets him crouch behind something
  over      a bare stretch longer than the place type allows, and no smoke crossing either

Layout keys it reads, all optional:
  "place_type"   a key of plan.PLACE_TYPES        "bare_limit"  metres, instead of the type's
  "ways"         [{"name", "points": [[x, z], ...]}]  instead of the ways it would find for that entry and area
  "open_shots"   [{"from": [x, z], "to": [x, z], "why", "max"}]   bare on purpose; not for a direct advance or a flank
  "open_ground"  [{"name", "why", "area": [x0, z0, x1, z1] or "polygon": [[x, z], ...], "keep": [assets]}]
                 a feature that is open by design and shapes where one attacks or defends (a runway, a parade ground).
                 Crossing it is reported and never fails, whatever its length; anything solid standing on it does.
"""
import argparse
import collections
import concurrent.futures
import contextlib
import heapq
import io
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(HERE, '..', 'scripts'), HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)
from plan import PLACE_TYPES

SMOKE = 20.0                    # metres one smoke grenade hides: a guess until the game's cloud is measured
SMOKES = 2                      # smoke crossings to a way
RANGE = 150.0                   # an enemy further off than this is left out
GUN, CHEST, CROUCH, STAND = 1.5, 1.3, 0.6, 1.6
TO_COVER, WALK, FACE = 3.0, 5.0, 1.5    # cover is this near, this far to walk, and its face this near the crouching man
LOW, FULL, LONG = 0.9, 2.1, 0.95        # kit pieces sold as low cover are 0.94 to 1.1 m high; shorter than LONG: a post
DEAR = 4.0                      # what a bare metre, or one beside the first way, costs in the search
APART = 15.0
KINDS = ('guard', 'sniper', 'machinegunner', 'commander', 'defend')
# stop a walker but not a bullet: asset -> the height up to which they are really solid.  terrain_water: the unseen
# boxes that keep walkers out of a river
OPEN_WORK = {'railing': 0.6, 'wire_coil': 0.0, 'goal_posts': 0.0, 'laundry_line': 0.0, 'washing': 0.0,
             'terrain_water': 0.0, 'swings': 0.0, 'slide': 0.0, 'roundabout': 0.0, 'seesaw': 0.0, 'chair_rows': 0.0}
# scenery that carries ground or water and may lie in open ground
FLAT = ('terrain_', 'city_', 'paving', 'runway', 'taxi_line', 'parking_bays', 'helipad', 'rail_track')
# the type of a map that does not say it itself
KNOWN = {t: names.split() for t, names in {
    'town': 'arches barricade blocks boulevard canal downtown garages plaza riverside safehouse blank_plaza '
            'blank_safehouse buildingsite',
    'market': 'market', 'slum': 'slums steps', 'government': 'ministry monument tower', 'villas': 'villas',
    'hotels': 'hotels', 'school': 'school', 'hospital': 'hospital', 'university': 'university', 'church': 'cathedral',
    'cemetery': 'cemetery', 'bus_station': 'busdepot', 'ruins': 'ruins quaketown', 'barracks': 'barracks fortress',
    'prison': 'prison', 'border': 'borderpost', 'industry': 'brewery factory oiltanks sugarmill depot',
    'docks': 'fishdocks harbor northpier', 'rail': 'oldstation', 'stadium': 'arena stadium',
    'rural': 'antennahill brokenbridge deaddrop deadlite ford gorge mangroves mile14 mines mission quarry ravine '
             'sawmill terraces village',
    'coast': 'lighthouse', 'dam': 'dam', 'airfield': 'airfield'}.items()}


def place_type(layout):
    """(type, was it guessed from the map's name?)"""
    if layout.get('place_type'):
        if layout['place_type'] not in PLACE_TYPES:
            raise ValueError('place_type %r: not one of %s' % (layout['place_type'], ', '.join(PLACE_TYPES)))
        return layout['place_type'], False
    name = layout.get('name', '').removeprefix('mk_')
    return next((t for t, names in KNOWN.items() if name in names), 'town'), True


# ------------------------------------------------------------------------------------------------ the world
class _Enough(Exception):
    pass


def capture(path, work):
    """Build as far as the walking grid: (layout as built, pieces, their names, world, half, points, links).  points:
    (x, y, z), decks and stairs too; links: a set of neighbours for each."""
    import build
    import urban_props_scene                                # noqa: F401  (registers the border block)
    import walk
    import walk_decks
    kept = {}
    real = build.place_all, walk.grid, build.meshfile.save, build.own_textures.MAKERS

    def place_all(layout, ground, rng):
        kept['layout'], kept['pieces'] = layout, real[0](layout, ground, rng)    # lamps and clutter are added to this list
        return kept['pieces']

    def grid(world, half, footprints, doors, tris, *rest):
        kept.update(world=world, half=half, tris=tris)
        kept['points'], kept['links'] = real[1](world, half, footprints, doors, tris, *rest)
        raise _Enough

    build.place_all, walk.grid, build.meshfile.save = place_all, grid, lambda *a, **k: None
    build.own_textures.MAKERS = dict.fromkeys(real[3], bytes)          # nobody looks at the textures: paint none
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            build.build(path, work)
    except _Enough:
        pass
    finally:
        build.place_all, walk.grid, build.meshfile.save, build.own_textures.MAKERS = real
    world, pieces = kept['world'], kept['pieces']
    decks = [d for p in pieces for d in p.decks]
    if decks:
        graph = walk_decks.add_decks(kept['points'], kept['links'], decks, world, kept['tris'])
        at, links = graph.pos, [set(n) for n in graph.links]
    else:
        at = [(p[0], world.height(p[0], p[1]), p[1]) for p in kept['points']]
        links = [set(n) for n in kept['links']]
    for k, n in walk.window_links(at, links, [w for p in pieces for w in p.panes]):
        links[k].discard(n)
    names = [i['asset'] for i in kept['layout'].get('place', [])]
    names += ['(row, lamp or clutter)'] * (len(pieces) - len(names))
    return kept['layout'], pieces, names, world, kept['half'], at, links


class Scene:
    """The solids as arrays, the ground as a 1 m lattice, and the walking points that can be got to."""

    def __init__(self, path, work):
        self.layout, self.pieces, self.names, self.world, self.half, at, links = capture(path, work)
        import walk
        start = self.layout.get('start', [0, 0])
        order = sorted(range(len(at)), key=lambda k: math.dist((at[k][0], at[k][2]), start[:2]))
        seen = max((walk.reachable(links, k) for k in order[:3]), key=len)
        keep = sorted(seen)
        new = {old: k for k, old in enumerate(keep)}
        self.at = np.array([at[k] for k in keep], float)
        self.pos = [tuple(p) for p in self.at.tolist()]
        self.links = [[(new[n], math.dist(at[k], at[n])) for n in links[k] if n in new] for k in keep]

        rows, owner = [], []
        for n, piece in enumerate(self.pieces):
            cap = OPEN_WORK.get(self.names[n])
            for s in piece.solids:
                y1 = s.y1 if cap is None else min(s.y1, self.world.height(s.cx, s.cz) + cap)
                if y1 - s.y0 > 0.02:
                    rows.append((s.cx, s.cz, s.hx, s.hz, math.cos(s.yaw), math.sin(s.yaw), s.y0, y1))
                    owner.append(n)
        self.box = np.array(rows, float).reshape(-1, 8)
        self.owner = np.array(owner, int)
        self.foot = np.array([self.world.height(r[0], r[1]) for r in rows], float)
        # a post is no cover, but a piece whose posts or boxes together are long enough is, if they stand close
        size = 2 * np.maximum(self.box[:, 2], self.box[:, 3])
        joined = collections.defaultdict(list)
        for k, n in enumerate(owner):
            if size[k] < LONG:
                joined[n].append(k)
        for ks in joined.values():
            for k in ks:
                a = self.box[k]
                for j in ks:
                    b = self.box[j]
                    gap = math.hypot(a[0] - b[0], a[1] - b[1])
                    if j != k and gap - (size[j] + size[k]) / 2 < 0.15:
                        size[k] = max(size[k], gap + min(size[j], 0.9) / 2 + min(size[k], 0.9) / 2)
        self.long = size >= LONG
        self.top = self.box[:, 7] - self.foot
        self.sits = self.box[:, 6] - self.foot < 0.5        # not a canopy or an upper wall
        self.cover = self.long & self.sits & (self.top >= LOW)

        n = int(self.half) + 3
        self.n0 = n
        self.ground = np.array([[self.world.height(float(x), float(z)) for z in range(-n, n + 1)]
                                for x in range(-n, n + 1)], float)
        self.flat = float(np.ptp(self.ground)) < 0.6

    def height(self, x, z):
        """The ground at many places at once."""
        u = np.clip(np.asarray(x) + self.n0, 0, 2 * self.n0 - 1e-6)
        v = np.clip(np.asarray(z) + self.n0, 0, 2 * self.n0 - 1e-6)
        i, j = u.astype(int), v.astype(int)
        f, g, h = u - i, v - j, self.ground
        return (h[i, j] * (1 - f) + h[i + 1, j] * f) * (1 - g) + (h[i, j + 1] * (1 - f) + h[i + 1, j + 1] * f) * g

    def crossed(self, k, a, d):
        """Where segments a + t * d go into and out of boxes k: (t in, t out), in > out for a miss."""
        b = self.box[k]
        rx, rz = a[..., 0] - b[:, 0], a[..., 2] - b[:, 1]
        c, s = b[:, 4], b[:, 5]
        low = np.zeros(len(b))
        high = np.ones(len(b))
        with np.errstate(all='ignore'):
            for o, w, h in ((c * rx - s * rz, c * d[:, 0] - s * d[:, 2], b[:, 2]),
                            (s * rx + c * rz, s * d[:, 0] + c * d[:, 2], b[:, 3]),
                            (a[..., 1] - (b[:, 6] + b[:, 7]) / 2, d[:, 1], (b[:, 7] - b[:, 6]) / 2)):
                still = np.abs(w) < 1e-9
                t1, t2 = (-h - o) / w, (h - o) / w
                low = np.maximum(low, np.where(still, np.where(np.abs(o) < h, 0.0, 2.0), np.minimum(t1, t2)))
                high = np.minimum(high, np.where(still, np.where(np.abs(o) < h, 1.0, -1.0), np.maximum(t1, t2)))
        return low, high

    def sees(self, gun, to, far=RANGE):
        """Which of the points `to` have a clear line to gun?  Both with their heights."""
        gun = np.asarray(gun, float)
        d = to - gun
        dist = np.hypot(d[:, 0], d[:, 2])
        clear = dist <= far
        idx = np.flatnonzero(clear)
        if not len(idx):
            return clear
        b = self.box
        rx, rz = b[:, 0] - gun[0], b[:, 1] - gun[2]
        away = np.hypot(rx, rz)
        inside = (np.abs(b[:, 4] * rx - b[:, 5] * rz) < b[:, 2] + 0.02) & (np.abs(b[:, 5] * rx + b[:, 4] * rz) < b[:, 3] + 0.02)
        boxes = np.flatnonzero((away - np.hypot(b[:, 2], b[:, 3]) < far) & ~inside)
        boxes = boxes[np.argsort(away[boxes])]
        # the boxes' corners as seen from the gun give the slice of directions each can shadow
        mid = np.arctan2(rz[boxes], rx[boxes])
        spread_lo, spread_hi = np.zeros(len(boxes)), np.zeros(len(boxes))
        for i, j in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
            hx, hz, c, s = i * b[boxes, 2], j * b[boxes, 3], b[boxes, 4], b[boxes, 5]
            turn = np.arctan2(rz[boxes] - s * hx + c * hz, rx[boxes] + c * hx + s * hz) - mid
            turn = (turn + math.pi) % (2 * math.pi) - math.pi
            spread_lo, spread_hi = np.minimum(spread_lo, turn), np.maximum(spread_hi, turn)
        angle = np.arctan2(d[idx, 2], d[idx, 0])
        order = np.argsort(angle)
        idx, angle = idx[order], angle[order]
        ring = np.concatenate([angle - 2 * math.pi, angle, angle + 2 * math.pi])
        first = np.searchsorted(ring, mid + spread_lo - 1e-6)
        many = np.searchsorted(ring, mid + spread_hi + 1e-6) - first
        ends, k = np.cumsum(many), 0
        while k < len(boxes):
            stop = max(k + 1, int(np.searchsorted(ends, (ends[k - 1] if k else 0) + 400000)))
            m = many[k:stop]
            which = np.repeat(np.arange(k, stop), m)
            step = np.arange(len(which)) - np.repeat(np.cumsum(m) - m, m)
            target = idx[(first[which] + step) % len(idx)]
            still = clear[target]
            which, target = which[still], target[still]
            low, high = self.crossed(boxes[which], gun, d[target])
            clear[target[(high - low) * np.linalg.norm(d[target], axis=1) > 0.01]] = False
            k = stop
        if not self.flat:
            left = np.flatnonzero(clear)
            for step in range(1, int(far) + 1):
                left = left[clear[left] & (dist[left] > step + 0.4)]
                if not len(left):
                    break
                p = gun + d[left] * (step / dist[left])[:, None]
                clear[left[self.height(p[:, 0], p[:, 2]) > p[:, 1]]] = False
        return clear

    def beside(self):
        """(walking point, box) for every box that counts as cover with a face near enough to crouch behind."""
        cells = collections.defaultdict(list)
        for k, (x, _, z) in enumerate(self.pos):
            cells[int(x // 2), int(z // 2)].append(k)
        a, b = [], []
        for k in np.flatnonzero(self.long):             # heights are judged from where he stands: a bridge has parapets too
            x, z, hx, hz, c, s = self.box[k, :6]
            rx, rz = abs(c) * hx + abs(s) * hz + FACE, abs(s) * hx + abs(c) * hz + FACE
            near = [n for i in range(int((x - rx) // 2), int((x + rx) // 2) + 1)
                    for j in range(int((z - rz) // 2), int((z + rz) // 2) + 1) for n in cells.get((i, j), ())]
            if near:
                p = self.at[near]
                u, v = p[:, 0] - x, p[:, 2] - z
                off = np.hypot(np.maximum(np.abs(c * u - s * v) - hx, 0), np.maximum(np.abs(s * u + c * v) - hz, 0))
                ok = np.flatnonzero((off <= FACE) & (self.box[k, 7] >= p[:, 1] + LOW) & (self.box[k, 6] < p[:, 1] + CROUCH))
                a += [near[i] for i in ok]
                b += [k] * len(ok)
        return np.array(a, int), np.array(b, int)

    def crouch(self, guns):
        """[walking point, gun]: does crouching there put something solid, its face within FACE, in the gun's line?"""
        out = np.zeros((len(self.at), len(guns)), bool)
        node, box = self.beside()
        for g, gun in enumerate(guns):
            a = self.at[node] + [0, CROUCH, 0]
            d = np.asarray(gun) - a
            dist = np.hypot(d[:, 0], d[:, 2])
            low, high = self.crossed(box, a, d)
            out[node[(high > low) & (low * dist <= FACE)], g] = True
            if not self.flat:                               # a bank of earth or the edge of a terrace
                d = np.asarray(gun) - self.at
                dist = np.maximum(np.hypot(d[:, 0], d[:, 2]), 1e-6)
                for far in (0.5, 1.0, 1.5):
                    h = self.height(self.at[:, 0] + d[:, 0] / dist * far, self.at[:, 2] + d[:, 2] / dist * far)
                    out[(h > self.at[:, 1] + LOW) & (dist > far), g] = True
        return out

    def around(self, starts, x, z):
        """Walking points within TO_COVER of (x, z) and WALK on foot; starts: [(point, metres to it)]."""
        best, todo, out = {}, [(d, k) for k, d in starts], []
        heapq.heapify(todo)
        while todo:
            d, k = heapq.heappop(todo)
            if k in best:
                continue
            best[k] = d
            p = self.pos[k]
            if (p[0] - x) ** 2 + (p[2] - z) ** 2 <= TO_COVER ** 2:
                out.append(k)
            for n, far in self.links[k]:
                if n not in best and d + far <= WALK:
                    heapq.heappush(todo, (d + far, n))
        return out

    def nearest(self, at):
        return int(np.argmin(np.hypot(self.at[:, 0] - at[0], self.at[:, 2] - at[1])))

    def off(self, x, z, which=None):
        """Metres from (x, z) to the nearest face of every box (of `which`)."""
        b = self.box if which is None else self.box[which]
        u, v = x - b[:, 0], z - b[:, 1]
        return np.hypot(np.maximum(np.abs(b[:, 4] * u - b[:, 5] * v) - b[:, 2], 0),
                        np.maximum(np.abs(b[:, 5] * u + b[:, 4] * v) - b[:, 3], 0))

    def walk(self, a, b, dear):
        """The cheapest walk, as points.  dear: what a metre at each point costs, 1 or more."""
        links, pos = self.links, self.pos
        gx, _, gz = pos[b]
        cost, back, done = {a: 0.0}, {}, set()
        todo = [(0.0, a)]
        while todo:
            _, k = heapq.heappop(todo)
            if k == b:
                break
            if k in done:
                continue
            done.add(k)
            base, mine = cost[k], dear[k]
            for n, far in links[k]:
                c = base + far * (mine + dear[n]) / 2
                if c < cost.get(n, 1e18):
                    cost[n], back[n] = c, k
                    p = pos[n]
                    heapq.heappush(todo, (c + math.hypot(p[0] - gx, p[2] - gz), n))
        if b != a and b not in back:
            return None
        out = [b]
        while out[-1] != a:
            out.append(back[out[-1]])
        return out[::-1]


# ------------------------------------------------------------------------------------------------ open ground
def inside(x, z, poly):
    res = False
    for (x1, z1), (x2, z2) in zip(poly, poly[1:] + poly[:1]):
        if (z1 > z) != (z2 > z) and x < (x2 - x1) * (z - z1) / (z2 - z1) + x1:
            res = not res
    return res


def open_zones(layout):
    out = []
    for z in layout.get('open_ground', []):
        if not z.get('why') or not z.get('name'):
            raise ValueError('open_ground needs a "name" and a "why": %s' % z)
        if 'polygon' in z:
            poly = [tuple(p) for p in z['polygon']]
        else:
            x0, z0, x1, z1 = z['area']
            poly = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
        out.append((z['name'], poly, tuple(z.get('keep', ()))))
    return out


# ------------------------------------------------------------------------------------------------ ways
class Way:
    def __init__(self, name, role, entry, area, samples, nodes):
        self.name, self.role, self.entry, self.area = name, role, entry, area
        self.p, self.nodes = samples, nodes                 # [(x, y, z, node before, node after)], one a metre


def sampled(scene, path):
    """A point every metre along a walk."""
    out, left = [], 0.0
    for a, b in zip(path, path[1:]):
        p, q = scene.pos[a], scene.pos[b]
        flat = math.hypot(q[0] - p[0], q[2] - p[2])
        while left <= flat:
            t = left / flat if flat else 0.0
            out.append((*(p[i] + (q[i] - p[i]) * t for i in range(3)), a, b))
            left += 1.0
        left -= flat
    out.append((*scene.pos[path[-1]], path[-1], path[-1]))
    return out


def groups(places, far=25.0):
    """Places within `far` of their group's middle, nearest joined first."""
    sets = [[tuple(p[:2])] for p in places]

    def middle(g):
        return sum(p[0] for p in g) / len(g), sum(p[1] for p in g) / len(g)
    while len(sets) > 1:
        best = None
        for i in range(len(sets)):
            for j in range(i + 1, len(sets)):
                both = sets[i] + sets[j]
                m = middle(both)
                if max(math.dist(p, m) for p in both) <= far:
                    d = math.dist(middle(sets[i]), middle(sets[j]))
                    if best is None or d < best[0]:
                        best = d, i, j
        if best is None:
            break
        _, i, j = best
        sets[i] += sets.pop(j)
    return [middle(g) for g in sets]


def flank_of(scene, direct, other, centre):
    """(is it a flank?, share of it that is apart, degrees between the two arrivals)"""
    d = np.array([p[:3] for p in direct.p])
    apart = 0
    for x, y, z, *_ in other.p:
        off = np.hypot(d[:, 0] - x, d[:, 2] - z)
        k = int(np.argmin(off))
        if off[k] >= APART:
            apart += 1
            continue
        high = max(y, d[k, 1]) + STAND
        near = np.flatnonzero((np.hypot(scene.box[:, 0] - x, scene.box[:, 1] - z) < APART + np.hypot(
            scene.box[:, 2], scene.box[:, 3])) & (scene.box[:, 7] > high))
        way = np.repeat([[d[k, 0] - x, 0.0, d[k, 2] - z]], len(near), 0)
        enter, leave = scene.crossed(near, np.array([x, high, z]), way)
        apart += bool((leave - enter > 0.001).any())

    def comes(way):
        k = len(way.p) - 1
        while k > 0 and math.dist((way.p[k][0], way.p[k][2]), centre) < 30.0:
            k -= 1
        return math.atan2(way.p[k][2] - centre[1], way.p[k][0] - centre[0])
    turn = abs((comes(direct) - comes(other) + math.pi) % (2 * math.pi) - math.pi)
    share = apart / len(other.p)
    return share >= 0.5 and math.degrees(turn) >= 45.0, share, math.degrees(turn)


class Stretch:
    def __init__(self, way, i, j, kind, gun=None):
        self.way, self.i, self.j, self.kind, self.gun = way, i, j, kind, gun
        self.a, self.b = way.p[i], way.p[j]
        self.long = j - i + 1.0 if j < len(way.p) - 1 else float(max(1, j - i))

    def ends(self):
        return '(%.0f, %.0f) to (%.0f, %.0f)' % (self.a[0], self.a[2], self.b[0], self.b[2])


def stretches(way, bare, zone):
    """Runs of bare samples; a covered gap under 2 m does not end one, open ground does."""
    out, run = [], None
    for i, is_bare in enumerate(bare):
        if zone[i] is not None:
            run = None
        elif is_bare:
            if run and i - run[1] <= 2:
                run[1] = i
            else:
                run = [i, i]
                out.append(run)
    return out


def check(path, work, picture=None):
    """(map name, number of faults, text)"""
    with open(path, encoding='utf-8') as f:
        layout = json.load(f)
    name = layout.get('name', os.path.splitext(os.path.basename(path))[0])
    kind, guessed = place_type(layout)
    limit, shots, shot_long, suits = PLACE_TYPES[kind]
    limit = layout.get('bare_limit', limit)
    zones = open_zones(layout)
    sc = Scene(path, os.path.join(work, name))
    say, faults = [], []
    say.append('%s: %s%s, longest bare stretch allowed %g m' % (
        name, kind, ' (from its name: the layout has no "place_type")' if guessed and 'bare_limit' not in layout else '', limit))

    # ---- enemies, entries, areas
    battle = layout.get('battle_places') or {}
    guns = []                                               # (what, (x, z) in the layout, gun)
    for what in KINDS:
        for at in battle.get(what, []):
            x, z = at[:2]
            k = sc.nearest(at)
            if sc.world.blocked((x, z), (x, z), 0.2) or math.dist((x, z), (sc.pos[k][0], sc.pos[k][2])) > 1.5:
                x, z = sc.pos[k][0], sc.pos[k][2]           # as build.py moves it
            guns.append((what, tuple(at[:2]), (x, float(sc.world.height(x, z)) + GUN, z)))
    entries = [tuple(e[:2]) for e in layout.get('entries', [])] or [tuple(layout.get('start', (0, 0))[:2])]
    areas = []
    if battle.get('defend'):
        d = battle['defend']
        areas.append(('defend', (sum(p[0] for p in d) / len(d), sum(p[1] for p in d) / len(d))))
    areas += [('commander', tuple(c[:2])) for c in battle.get('commander', [])]
    areas += [('guards %d' % (k + 1), m) for k, m in enumerate(groups(battle.get('guard', [])))]

    # ---- how bare is every walking point?  Only the search needs this
    lines = np.array([g[2] for g in guns], float).reshape(-1, 3)
    crouch = sc.crouch(lines)
    dear = np.ones(len(sc.at))
    if guns:
        open_to = np.stack([sc.sees(g, sc.at + [0, CHEST, 0]) for g in lines], 1)
        need = open_to.any(1)
        safe = np.zeros_like(crouch)
        for k in np.flatnonzero(crouch.any(1)):
            x, _, z = sc.pos[k]
            for n in sc.around([(int(k), 0.0)], x, z):
                safe[n] |= crouch[k]
        dear[need & (open_to & ~safe).any(1)] = DEAR
    else:
        solid = np.flatnonzero(sc.cover)
        for k, (x, _, z) in enumerate(sc.pos):
            if not len(solid) or sc.off(x, z, solid).min() > TO_COVER:
                dear[k] = DEAR

    # ---- the ways
    ways, no_flank, pairs = [], [], []
    start = [sc.nearest(e) for e in entries]
    named = collections.defaultdict(list)
    goals = areas
    if not areas:                                           # nobody to fight: to every other way out, patrol point or start
        rest = [tuple(p[:2]) for p in layout.get('exits', []) + [layout.get('start', [0, 0])]]
        rest += [tuple(p[:2]) for r in layout.get('patrols', []) for p in r['nodes']]
        goals = []
        for p in rest:
            if all(math.dist(p, q) > 20 for _, q in goals) and all(math.dist(p, e) > 20 for e in entries):
                goals.append(('(%.0f, %.0f)' % p, p))
        goals = goals or [('middle', (0.0, 0.0))]
    for w in layout.get('ways', []):
        pts = [sc.nearest(p) for p in w['points']]
        e = min(range(len(entries)), key=lambda i: math.dist(entries[i], w['points'][0][:2]))
        a = min(range(len(goals)), key=lambda i: math.dist(goals[i][1], w['points'][-1][:2]))
        path = [pts[0]]
        for p, q in zip(pts, pts[1:]):
            leg = sc.walk(p, q, np.ones(len(sc.at)))
            if leg is None:
                faults.append('WAY %s cannot be walked' % w['name'])
                break
            path += leg[1:]
        else:
            named[e, a].append((w['name'], path))
    for e in range(len(entries)):
        for a, (label, centre) in enumerate(goals):
            title = 'entry %d to %s' % (e + 1, label)
            goal = sc.nearest(centre)
            mine = [Way(n, 'named', e, a, sampled(sc, p), p) for n, p in named.get((e, a), ())]
            if not mine:
                path = sc.walk(start[e], goal, dear)
                if path is None:
                    faults.append('NO WAY %s' % title)
                    continue
                mine = [Way(title, 'direct', e, a, sampled(sc, path), path)]
                if areas:
                    first = np.array([p[:3] for p in mine[0].p])
                    beside = np.zeros(len(sc.at), bool)
                    for k in range(0, len(first), 2):
                        beside |= (sc.at[:, 0] - first[k, 0]) ** 2 + (sc.at[:, 2] - first[k, 2]) ** 2 < APART ** 2
                    beside &= np.hypot(sc.at[:, 0] - centre[0], sc.at[:, 2] - centre[1]) > APART
                    path = sc.walk(start[e], goal, np.where(beside, dear * DEAR, dear))
                    mine.append(Way(title, 'flank', e, a, sampled(sc, path), path))
            mine[0].role = 'direct'
            for w in mine[1:]:
                good, w.share, w.turn = flank_of(sc, mine[0], w, centre)
                w.role = 'flank' if good else 'second'
            ways += mine
            if areas:
                pairs.append((title, mine))

    # ---- every sample of every way
    where, samples = {}, []
    for w in ways:
        w.k = []
        for p in w.p:
            key = tuple(round(v, 2) for v in p[:3])
            if key not in where:
                where[key] = len(samples)
                samples.append(p)
            w.k.append(where[key])
    at = np.array([p[:3] for p in samples], float).reshape(-1, 3)
    zone = [next((n for n, poly, _ in zones if inside(p[0], p[2], poly)), None) for p in samples]
    near = []
    for x, y, z, a, b in samples:
        near.append(sc.around([(a, math.hypot(sc.pos[a][0] - x, sc.pos[a][2] - z)),
                               (b, math.hypot(sc.pos[b][0] - x, sc.pos[b][2] - z))], x, z))
    solid = np.flatnonzero(sc.long)

    def by_cover(p):
        """Is there any cover within 3 m?"""
        ok = solid[(sc.box[solid, 7] >= p[1] + LOW) & (sc.box[solid, 6] < p[1] + CROUCH)]
        return bool(len(ok)) and sc.off(p[0], p[2], ok).min() <= TO_COVER
    if guns:
        hit = np.stack([sc.sees(g, at + [0, CHEST, 0]) for g in lines], 1)
        safe = np.array([crouch[n].any(0) if n else np.zeros(len(guns), bool) for n in near])
        open_bare = hit & ~safe
        bare = open_bare.any(1)
        # cover one can also see over
        used = sorted({n for i, ns in enumerate(near) if (hit[i] & safe[i]).any() for n in ns if crouch[n].any()})
        slot = {n: i for i, n in enumerate(used)}
        over = np.stack([sc.sees(g, sc.at[used] + [0, STAND, 0]) for g in lines], 1) if used else None
        low = np.zeros_like(hit)
        for i, ns in enumerate(near):
            if (hit[i] & safe[i]).any():
                for n in ns:
                    if n in slot:
                        low[i] |= crouch[n] & over[slot[n]]
        low &= hit & safe
    else:
        bare = np.array([not by_cover(p) for p in samples])
        hit = safe = low = None

    # ---- judge the stretches
    planned = layout.get('open_shots', [])
    if len(planned) > shots:
        faults.append('OPEN SHOTS %d planned, %d allowed' % (len(planned), shots))
    from plan_draw import seg_dist
    for s in planned:
        size = math.dist(s['from'], s['to'])
        if size > s.get('max', shot_long):
            faults.append('OPEN SHOT %s to %s is %.0f m, %g allowed' % (s['from'], s['to'], size, s.get('max', shot_long)))
        for end in (s['from'], s['to']):
            if not by_cover((end[0], float(sc.world.height(*end)), end[1])):
                faults.append('OPEN SHOT %s to %s: no cover within 3 m of %s' % (s['from'], s['to'], end))
    smokes = 0
    for w in ways:
        b = bare[w.k]
        w.zone = [zone[k] for k in w.k]
        w.over, w.smoke, w.shot, w.within = [], [], [], []
        for i, j in stretches(w, b, w.zone):
            gun = int(np.argmax(open_bare[np.array(w.k[i:j + 1])].sum(0))) if guns else None
            s = Stretch(w, i, j, None, gun)
            closed = all(0 <= k < len(w.p) and w.zone[k] is None or by_cover(p)      # the next step is behind something
                         for k, p in ((i - 1, s.a), (j + 1, s.b)))
            if s.long <= limit:
                s.kind = 'within'
            elif s.long <= SMOKE and closed and len(w.smoke) < SMOKES:
                s.kind = 'smoke'
            elif any(all(seg_dist((w.p[k][0], w.p[k][2]), o['from'], o['to']) <= TO_COVER for k in range(i, j + 1))
                     for o in planned):
                s.kind = 'shot'
            else:
                s.kind = 'over'
            getattr(w, s.kind).append(s)
        smokes += len(w.smoke)
        w.crossing = []                                     # open ground gone over: [name, first, last]
        for i, n in enumerate(w.zone):
            if n is not None:
                if w.crossing and w.crossing[-1][0] == n and w.crossing[-1][2] == i - 1:
                    w.crossing[-1][2] = i
                else:
                    w.crossing.append([n, i, i])
        w.covered = not w.over and not w.shot
        say.append(line(w, hit, safe, low, guns))

    seen_over = {}
    for title, mine in pairs:
        flanks = [w for w in mine[1:] if w.role == 'flank']
        if not mine[0].covered:
            faults.append('DIRECT %s: %s' % (title, why(mine[0], guns)))
        if not flanks:
            w = mine[1] if len(mine) > 1 else None
            text = 'NO FLANK %s: %s' % (title, 'the second way is %.0f%% apart and comes in %.0f degrees from the first' % (
                100 * w.share, w.turn) if w else 'only one way named')
            if any(m.crossing for m in mine):               # open ground limits where one can attack from: that is its job
                say.append('  note: ' + text + '; the way crosses open ground, so this is let be')
            else:
                faults.append(text)
        elif not any(w.covered for w in flanks):
            faults.append('FLANK %s: %s' % (title, why(flanks[0], guns)))
    if not areas:
        faults += ['BARE %s: %s' % (w.name, why(w, guns)) for w in ways if not w.covered]
    for w in ways:
        for s in w.over:
            seen_over.setdefault((round(s.a[0] / 3), round(s.a[2] / 3), round(s.b[0] / 3), round(s.b[2] / 3)), s)

    # ---- single places
    full = np.flatnonzero(sc.long & sc.sits & (sc.top >= FULL))
    lows = np.flatnonzero(sc.cover & (sc.top < STAND))
    for k, e in enumerate(entries):
        n = len(set(sc.owner[full[sc.off(*e, full) <= 12.0]]))
        if n < 2:
            faults.append('ENTRY %d (%g, %g): %d piece(s) of full cover within 12 m, 2 wanted' % (k + 1, *e, n))
    for what, spot, gun in guns:
        x, _, z = gun
        lack = [t for t, ks in (('low', lows), ('full', full)) if not (len(ks) and (sc.off(x, z, ks) <= 6.0).any())]
        stands = next((n for n, poly, _ in zones if inside(x, z, poly)), None)
        if lack and stands:                                 # nothing may be put there, so none is asked for
            say.append('  note: %s (%g, %g) stands on open ground: %s' % (what, *spot, stands))
        elif lack:
            faults.append('POST %s (%g, %g): no %s cover within 6 m' % (what, *spot, ' or '.join(lack)))
        if what in ('sniper', 'machinegunner'):
            best = 1e9
            for w in ways:
                stop = min([s.i for s in w.over + w.shot] or [len(w.p)])
                best = min([best] + [math.dist((p[0], p[2]), (x, z)) for p in w.p[:stop]])
            if best > 30.0:
                faults.append('%s (%g, %g): no way gets nearer than %s from cover to cover, 30 wanted' % (
                    what.upper(), *spot, '%.0f m' % best if best < 1e9 else 'the entry'))
    for zone_name, poly, keep in zones:
        for n, piece in enumerate(sc.pieces):
            if sc.names[n].startswith(FLAT) or sc.names[n] in keep:
                continue
            for s in piece.solids:
                if s.y1 - sc.world.height(s.cx, s.cz) > 0.3 and inside(s.cx, s.cz, poly):
                    faults.append('ON OPEN GROUND %s: %s (%.0f, %.0f)' % (zone_name, sc.names[n], s.cx, s.cz))
                    break

    for w in ways:
        for n, i, j in w.crossing:
            say.append('  open ground: %s %s crosses %s, %d m, (%.0f, %.0f) to (%.0f, %.0f): meant to be open' % (
                w.role, w.name, n, j - i + 1, w.p[i][0], w.p[i][2], w.p[j][0], w.p[j][2]))
    if not guns:
        say.append('  note: no enemy places in the layout: bare means no cover within 3 m')
    if not smokes and not any(w.crossing for w in ways):
        say.append('  note: no smoke crossing anywhere')
    say += ['  FAIL ' + f for f in faults]
    if seen_over:
        say.append('  ideas: low cover that belongs here: %s' % suits)
        say += ['  idea ' + t for t in ideas(sc, layout, list(seen_over.values()), guns, zones)]
    good = sum(mine[0].covered for _, mine in pairs)
    flanked = sum(any(w.role == 'flank' and w.covered for w in mine[1:]) for _, mine in pairs)
    say.append('%-18s %-11s limit %-3g ways %-3d direct %d/%d flank %d/%d  different bare stretches over %-3d longest %-3.0f  %s' % (
        name, kind, limit, len(ways), good, len(pairs), flanked, len(pairs), len(seen_over),
        max([s.long for s in seen_over.values()] or [0]), '%d fault(s) FAIL' % len(faults) if faults else 'ok'))
    if picture:
        draw(picture, sc, ways, bare, guns, entries, zones)
    return name, len(faults), '\n'.join(say), (ways, hit, safe, low)


def why(w, guns):
    return ('; '.join('%.0f m bare %s%s' % (s.long, s.ends(), ', under %s (%g, %g)' % (guns[s.gun][0], *guns[s.gun][1])
                                            if s.gun is not None else '') for s in w.over)
            or 'it uses a planned open shot')


def line(w, hit, safe, low, guns):
    bits = ['  %-7s %-26s %4d m' % (w.role, w.name, len(w.p) - 1)]
    every = w.within + w.smoke + w.shot + w.over
    if every:
        s = max(every, key=lambda s: s.long)
        bits.append('longest bare %.0f m %s%s' % (
            s.long, s.ends(), ' under %s (%g, %g)' % (guns[s.gun][0], *guns[s.gun][1]) if s.gun is not None else ''))
    else:
        bits.append('never bare')
    if w.smoke:
        bits.append('smoke ' + ', '.join('%.0f m %s' % (s.long, s.ends()) for s in w.smoke))
    if hit is not None:
        k = np.array(w.k)
        covered = (hit[k] & safe[k]).sum()
        if covered:
            bits.append('low cover %.0f%%' % (100 * low[k].sum() / covered))
    bits.append('OVER THE LIMIT x%d' % len(w.over) if w.over else 'open shot' if w.shot else 'covered')
    return '; '.join(bits)


def ideas(sc, layout, over, guns, zones):
    """Spots for low cover on the stretches that are too long, the most useful first."""
    roads = [(a, b, r.get('width', 3.0) / 2) for r in layout.get('roads', []) for a, b in zip(r['points'], r['points'][1:])
             if 4.0 <= r.get('width', 3.0) <= 16.0]           # wider: a yard laid as a road
    spots = []                                              # [x, z, stretches served, gun]
    for s in sorted(over, key=lambda s: -s.long):
        n = max(1, math.ceil(s.long / 9.0) - 1)
        for q in range(1, n + 1):
            p = s.way.p[s.i + round((s.j - s.i) * q / (n + 1))]
            hit = next((t for t in spots if math.dist(t[:2], (p[0], p[2])) < 5.0), None)
            if hit:
                hit[2] += 1
            else:
                spots.append([p[0], p[2], 1, s.gun])
    out = []
    solid = np.flatnonzero(sc.cover)
    for x, z, many, gun in sorted(spots, key=lambda s: -s[2])[:24]:
        text = 'near (%.0f, %.0f), serves %d stretch(es)' % (x, z, many)
        for a, b, half in roads:
            size = math.dist(a, b) or 1.0
            u = ((b[0] - a[0]) / size, (b[1] - a[1]) / size)
            along, side = (x - a[0]) * u[0] + (z - a[1]) * u[1], -(x - a[0]) * u[1] + (z - a[1]) * u[0]
            if 0 <= along <= size and abs(side) < half:
                side = math.copysign(half + 0.6, side)
                text += '; that is in a road: put it at the kerb, (%.0f, %.0f)' % (
                    a[0] + u[0] * along - u[1] * side, a[1] + u[1] * along + u[0] * side)
                break
        if gun is not None:
            what, at, _ = guns[gun]
            text += '; against %s (%g, %g)' % (what, *at)
        if len(solid):
            d = sc.off(x, z, solid)
            k = int(np.argmin(d))
            if d[k] < 12:
                text += '; in line with the %s %.0f m away' % (sc.names[sc.owner[solid[k]]], d[k])
        if any(inside(x, z, poly) for _, poly, _ in zones):
            continue
        out.append(text)
    return out


# ------------------------------------------------------------------------------------------------ picture
def draw(out, sc, ways, bare, guns, entries, zones):
    from PIL import Image, ImageDraw
    half = sc.half + 2
    k = min(8.0, 1800 / (2 * half))
    img = Image.new('RGB', (int(2 * half * k),) * 2, (226, 220, 204))
    d = ImageDraw.Draw(img)

    def at(x, z):
        return (x + half) * k, (half - z) * k
    for _, poly, _ in zones:
        d.polygon([at(*p) for p in poly], fill=(206, 206, 214))
    for n in np.argsort(sc.top):
        x, z, hx, hz, c, s = sc.box[n, :6]
        if not sc.sits[n]:
            continue
        poly = [at(x + c * i * hx + s * j * hz, z - s * i * hx + c * j * hz) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        d.polygon(poly, fill=(92, 88, 82) if sc.top[n] >= FULL else (150, 128, 92) if sc.top[n] >= LOW else (196, 188, 170))
    for turn in range(4):                                   # worst on top
        for w in ways:
            state = [0 if not b else 1 for b in bare[w.k]]
            for kind, v in (('smoke', 2), ('shot', 2), ('over', 3)):
                for s in getattr(w, kind):
                    state[s.i:s.j + 1] = [v] * (s.j - s.i + 1)
            for i in range(len(w.p) - 1):
                v = state[i]
                colour = ((40, 150, 60), (232, 190, 30), (40, 100, 220), (215, 35, 30))[v]
                if w.zone[i] is not None:
                    v, colour = 2, (150, 80, 190)
                if v == turn:
                    d.line([at(w.p[i][0], w.p[i][2]), at(w.p[i + 1][0], w.p[i + 1][2])], fill=colour, width=3)
    for what, _, (x, _, z) in guns:
        px, pz = at(x, z)
        d.ellipse((px - 5, pz - 5, px + 5, pz + 5), fill=(160, 0, 0), outline=(255, 255, 255))
        d.text((px + 6, pz - 6), what[0].upper(), fill=(120, 0, 0))
    for n, e in enumerate(entries):
        px, pz = at(*e)
        d.rectangle((px - 7, pz - 7, px + 7, pz + 7), fill=(30, 80, 190))
        d.text((px - 3, pz - 6), str(n + 1), fill=(255, 255, 255))
    d.text((8, 8), 'green covered  yellow bare within the limit  blue smoke crossing or planned shot  red over the limit  '
                   'purple open ground', fill=(0, 0, 0))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    img.save(out)


# ------------------------------------------------------------------------------------------------ tests
def test(work):
    """The made-up squares: 60 m, one guard.  Raises AssertionError when one does not come out as it should."""
    guard = (0.0, 18.0)

    def wall(x, z, asset='low_wall', length=2.0):           # square to the guard's line
        return {'asset': asset, 'at': [x, z], 'yaw': math.degrees(math.atan2(guard[0] - x, guard[1] - z)),
                'options': {'length': length}}
    posts = [wall(-5, -26, 'compound_wall', 3.0), wall(5, -27, 'compound_wall', 3.0),     # two full pieces at the entry
             {'asset': 'compound_wall', 'at': [0, 22.0], 'options': {'length': 3.0}}]     # one behind the guard
    ahead = [wall(1.2, z) for z in (-22, -13, -4, 5, 14)]
    side = [wall(x, z) for x, z in ((9, -25), (18, -22), (24, -15), (26, -6), (26, 3), (25, 12), (17, 17), (8, 18))]
    runway = {'name': 'strip', 'why': 'a runway is open', 'area': [-29, -14, 29, 8]}

    def run(name, place, **more):
        layout = dict({'name': name, 'size': 60, 'seed': 1, 'rough': 0.0, 'peak': 0.0, 'start': [0, -27],
                       'entries': [[0, -27]], 'place_type': 'town', 'blend': False, 'place': place,
                       'battle_places': {'guard': [list(guard)]}}, **more)
        path = os.path.join(work, name + '.json')
        os.makedirs(work, exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(layout, f)
        _, n, text, rest = check(path, work, os.path.join(work, name + '.png'))
        return n, text, rest

    def expect(ok, what, text):
        print('%-4s %s' % ('ok' if ok else 'BAD', what))
        if not ok:
            print(text)
            raise AssertionError(what)
    n, text, (ways, *_) = run('empty', [])
    expect(n and not ways[0].covered, 'an empty square fails', text)
    n, text, (ways, hit, safe, low) = run('advance', posts + ahead)
    k = np.array(ways[0].k)
    expect(ways[0].covered, 'low walls every 9 m: the direct advance passes', text)
    expect(hit[k].mean() > 0.9, 'and the guard still sees %.0f%% of it' % (100 * hit[k].mean()), text)
    share = low[k].sum() / max(1, (hit[k] & safe[k]).sum())
    expect(share > 0.9, 'and %.0f%% of its cover is low (the rest: the two full pieces at the entry)' % (100 * share), text)
    expect(n and all('FLANK' in t for t in text.split('\n') if 'FAIL ' in t and 'fault(s)' not in t),
           'but the map fails, only for want of a flank', text)
    n, text, _ = run('flank', posts + ahead + side)
    expect(n == 0, 'with a second walled way from the side the map passes', text)
    n, text, _ = run('railings', posts + [dict(w, asset='railing') for w in ahead + side])
    expect(n, 'railings instead of walls: fails, they stop no bullet', text)
    kept = [w for w in posts + ahead + side if not -14 < w['at'][1] < 8]
    n, text, _ = run('strip_undeclared', kept)
    expect(n, 'a bare strip 22 m wide across both ways fails', text)
    n, text, _ = run('strip', kept, open_ground=[runway])
    expect(n == 0 and 'meant to be open' in text, 'the same strip declared as open ground passes', text)
    n, text, _ = run('strip_filled', posts + ahead + side, open_ground=[runway])
    expect('ON OPEN GROUND' in text, 'a wall standing on open ground fails', text)
    print('all tests pass')


def _safe(job):
    path, work, picture = job
    try:
        return check(path, work, picture)[:3]
    except Exception as e:
        import traceback
        at = traceback.extract_tb(e.__traceback__)[-1]
        name = os.path.splitext(os.path.basename(path))[0]
        return name, -1, '%-18s ERROR %r (%s:%d)' % (name, e, os.path.basename(at.filename), at.lineno)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('paths', nargs='+', help='layouts, then an empty scratch folder')
    ap.add_argument('--picture', help='a .png for one layout, a folder for several')
    ap.add_argument('--jobs', type=int, default=3)
    ap.add_argument('--brief', action='store_true', help='one line a map')
    ap.add_argument('--test', action='store_true')
    args = ap.parse_args()
    *paths, work = args.paths
    if args.test:
        test(work)
        return 0
    if work.endswith('.json') or not paths:
        ap.error('give the layouts, then a scratch folder')
    jobs = []
    for p in paths:
        with open(p, encoding='utf-8') as f:
            layout = json.load(f)
        if 'place' not in layout:
            print('%s: not a kit layout, left out' % p)
            continue
        picture = args.picture
        if picture and not picture.endswith('.png'):
            picture = os.path.join(picture, layout['name'] + '.png')
        elif picture and len(paths) > 1:
            ap.error('--picture must be a folder when there are several layouts')
        jobs.append((p, work, picture))
    failed = 0
    with concurrent.futures.ProcessPoolExecutor(max(1, min(args.jobs, len(jobs)))) as pool:
        for name, n, text in pool.map(_safe, jobs):
            failed += n != 0
            print(text.split('\n')[-1] if args.brief else text, flush=True)
    print('%d map(s) fail' % failed)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
