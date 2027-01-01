"""Civilians and faction guards on the maps the squad can walk into, from one data file.

python population.py --population <data.json> <everything quest.py takes>

This is quest.py with the people added: same layouts, same options.  Without --population (or MAPKIT_POPULATION) it
is plain quest.py.  A town gets its people on the town itself; a battle map with "visit" gets them on its walk-in
square (the fight sector a patrol starts stays empty); a battle map without a square gets none.

Some of the civilians roam (see "roaming" below): longer strolls along the pavements, and visits to shops and cafes
that they go into, stay a while and come out of.  Everyone else, and every guard post, stays put.

A map's guards are its garrison: pairs inside the ways in, at the doors of the important buildings, at crossroads,
checkpoints and lookouts, then on the map's own defence positions, with the rest walking the map's patrol routes.
Besides the guards, the sector file gets named places that no script uses yet: mk_pop_def_* (spare defence positions)
and mk_pop_rein_* (where more men come on).

Reinforcements: the first time a whole guard post or patrol of a map is killed, more men of the same faction come on at
its mk_pop_rein_* places twenty seconds later, turn on the player and march to where the post stood.  Once a game for
each map.  They bring the map's combatants up to "reinforce" (per map; default one and a half times the garrison, never
under 12 or over 30; 0: none).

Guards are neutral.  They turn hostile the way the game's own guards do: when the player attacks one, or when their
side is already hostile to the player.  The data file:

    {"factions": {<key>: {"side": "government" | "rebels" | "palinero" | "own", "name": <guard's name>,
                          "models": [..], "weapons": [[weapon, magazine or null], ..],
                          "lines": [<what they say>, ..]}},
     "types":    {<key>: {"civilians": n, "posts": n, "patrol": n, "spread": <share of the map size, default 0.45>}},
     "civilians": {"people": [[name, model], ..], "lines": [..]},
     "maps":     {<layout name>: {"type": <key>, "faction": <key or null>, "civilians": n, "posts": n, "patrol": n,
                                  "guards": <the whole garrison; default posts + patrol>,
                                  "patrols": <routes walked, 0 to 2; default 1>,
                                  "area": [x0, z0, x1, z1] in the layout's metres, for a walled headquarters:
                                          the posts stay inside it and its openings are the gates,
                                  "late": <true for a map added later, so that older script steps keep their numbers>,
                                  "reinforce": <combatants with reinforcements, see above>,
                                  "clear": <metres kept from the map's own named places, default 8>}},
     "talk_order": [<"civilian" and faction keys, in the order their talk steps are written>]}

"posts" and "patrol" add up to the garrison unless "guards" gives it; "patrol" is the size of one walking party.
A side "own" is a faction the game does not have: it gets a side of its own, so that attacking one
of its guards turns all of them.  Places are picked from the installed map's walking points and added to its sector
file as mk_pop_*, clear of doors, entries and every other named place.

People are script objects made at New Game.  Run this again after rebuilding a map (the rebuild writes the sector
file afresh), and start a New Game after changing the data.
"""
import collections
import json
import math
import os
import random
import struct
import sys
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts'))
import azp
import inventory as inv
import places as sectorfile
import quest
from make_map import Installed
from quest import declare, q

PREFIX = 'mk_pop'
ROUTE = PREFIX + '_route'
CENTRE = (-82.0, -98.0)             # where build.py puts the middle of a map
MOST_PER_MAP = 60
MOST_GUARDS = 30
MOST_CIVILIANS = 36
FEWEST_FIGHTERS, MOST_FIGHTERS = 12, 30     # a map's garrison and reinforcements together
MOST_SQUADS = 800                   # all maps together: New Game loaded with 802 and failed with 1060
TOWN_GROUP = 30                     # townspeople in one group, the game's own largest (Sagrada)
REIN_SQUAD = 3                      # men in one squad of reinforcements
REIN_DELAY = 20                     # seconds of play from the first post lost to the newcomers
BATTLE = ('GuardPlace', 'SniperPlace', 'MachinegunnerPlace', 'CommanderPlace', 'DefendPlace', 'SkirmishPlace')
# buildings of the layout worth a guard on the door
PUBLIC = ('civic_hall', 'fit_church', 'market_hall', 'shed_hall', 'hangar')
OFFICIAL = ('PALACIO', 'MUNICIPIO', 'BANCO', 'HOTEL', 'COMISARIA', 'CUARTEL', 'HOSPITAL')
CHECKPOINTS = ('boom_barrier', 'sandbags', 'barricade', 'watch_tower', 'watchtower', 'block_house')
# towns are busy and outposts are not: the data file's civilians times this, by the map's type
CROWD = {'residential': 4.0, 'commercial': 3.0, 'market': 3.0, 'official': 3.0, 'shanty': 3.0, 'village': 3.0}
QUIET = 1.5
PAVED = 2.0                         # how near a pavement's edge counts as being on it
UNARMED = 'MkPopNone.inv'
ROAM_SHARE = 1 / 3.0                # of a map's civilians, how many go anywhere
ROAMERS_MOST = 10
ROAM_ROUND = 90                     # seconds of game time before the same person is sent on again
STROLL = (25.0, 70.0)               # metres from one end of a stroll to the other

# side: (script object of the game's side, guard class)
SIDES = {'government': ('Object[5]', 'Object[22]'), 'rebels': ('Object[6]', 'Object[23]'),
         'palinero': ('Object[8]', 'Object[25]'), 'own': (None, 'Object[24]')}
CIVILIAN = 'Object[546]'            # the game's own townspeople
NEUTRAL_SIDE = 'Object[4]'          # the class of every side
FIRST_OWNER = 11                    # numbers for sides of our own (the game uses 0 to 6)

STATE = {'data': None, 'maps': {}, 'sides': {}}


# --- the walking points of an installed map ----------------------------------------------------------------------

def walking(game, name):
    """(points, links, at a door): points are (x, y, z, cover point?) from the installed level."""
    archive = azp.Azp(os.path.join(game, 'Data', 'Media.pack', name + '.azp'))
    data = archive.read(next(e[0] for e in archive.entries if e[0].lower().endswith('marks.cp')))
    count = struct.unpack_from('<I', data, 11)[0]
    at, points = 15, []
    for _ in range(count):
        x, y, z = struct.unpack_from('<3f', data, at)
        named = struct.unpack_from('<i', data, at + 40)[0]
        at += 44
        if named != -1:
            at += 4 + struct.unpack_from('<I', data, at)[0]
        points.append((x, y, z, data[at + 1] == 1))
        at += 4
    at += 4
    links, doors = [], set()
    for k in range(count):
        point, number = struct.unpack_from('<HH', data, at)
        at += 4
        if point != k:
            raise SystemExit('%s: unexpected walking point file' % name)
        near = []
        for _ in range(number):
            other, _, blockers = struct.unpack_from('<HBB', data, at)
            at += 4 + 4 * blockers + 3
            near.append(other)
            if blockers:
                doors.update((k, other))
        links.append(near)
    if at != len(data):
        raise SystemExit('%s: unexpected walking point file' % name)
    return points, links, doors


class Grid:
    def __init__(self, spots, cell=6.0):
        self.cell, self.cells = cell, collections.defaultdict(list)
        for p in spots:
            self.cells[int(p[0] // cell), int(p[1] // cell)].append(p)

    def near(self, x, z, far):
        reach = int(far // self.cell) + 1
        i, j = int(x // self.cell), int(z // self.cell)
        for a in range(i - reach, i + reach + 1):
            for b in range(j - reach, j + reach + 1):
                for p in self.cells.get((a, b), ()):
                    if math.hypot(p[0] - x, p[1] - z) <= far:
                        yield p


def pavements(layout):
    """A test for (x, z, ..) in the game's world: is it on or near one of the layout's pavements?"""
    paved = [r for r in layout.get('roads', []) if 'sidewalk' in (r.get('surface') or '')]

    def on_pavement(p):
        at = (p[0] - CENTRE[0], p[1] - CENTRE[1])
        for road in paved:
            for (ax, az), (bx, bz) in zip(road['points'], road['points'][1:]):
                dx, dz = bx - ax, bz - az
                t = max(0.0, min(1.0, ((at[0] - ax) * dx + (at[1] - az) * dz) / max(dx * dx + dz * dz, 1e-9)))
                if math.hypot(at[0] - ax - dx * t, at[1] - az - dz * t) <= road['width'] / 2 + PAVED:
                    return True
        return False
    return on_pavement


def pick_spots(game, layout, sector_text, plan):
    """(guard posts, civilians, patrol routes, open ground): posts are (position, look at, men, why), civilians
    (position, look at), a route (its nodes, men), the open ground what roaming() picks from."""
    name = layout['name']
    items = sectorfile.parse(sector_text)
    named = [i for i in items if i.get('pos') and not i.get('name', '').startswith(PREFIX)]
    entries = [i['pos'] for i in named if i.get('name') == 'entry']
    if not entries:
        raise SystemExit('%s: its sector file has no entry place' % name)
    points, links, doors = walking(game, name)

    seen = set()                                    # the biggest piece of the map a squad entry opens onto
    for e in entries:
        start = min(range(len(points)), key=lambda k: math.dist(points[k][:3], e))
        if start in seen:
            continue
        piece, todo = {start}, [start]
        while todo:
            for k in links[todo.pop()]:
                if k not in piece:
                    piece.add(k)
                    todo.append(k)
        if len(piece) > len(seen):
            seen = piece
    ground = Grid([(points[k][0], points[k][2], points[k][1]) for k in seen])
    covers = Grid([(p[0], p[2]) for p in points if p[3]])
    doorways = Grid([(points[k][0], points[k][2]) for k in doors])
    taken = Grid([(i['pos'][0], i['pos'][2]) for i in named if i.get('name') and i['name'] != 'entry'])
    ways = Grid([(i['pos'][0], i['pos'][2]) for i in named if not i.get('name') or i['name'] == 'entry'])
    half = layout.get('size', 96) / 2 - 10

    # open ground first; narrow lanes and thinned walking grids need looser measures
    for link, wanted, wall, door in ((3.0, 5, 1.1, 3.5), (8.5, 4, 0.8, 2.5), (9.0, 2, 0.5, 1.8)):
        good = []                                   # (x, z, y, how built up)
        for k in sorted(seen):
            x, y, z, cover = points[k]
            if cover or abs(x - CENTRE[0]) > half or abs(z - CENTRE[1]) > half:
                continue
            if sum(math.hypot(points[n][0] - x, points[n][2] - z) < link for n in links[k]) < wanted:
                continue
            if any(True for _ in covers.near(x, z, wall)) or any(True for _ in doorways.near(x, z, door)):
                continue
            if any(True for _ in taken.near(x, z, plan.get('clear', 8.0))) or any(True for _ in ways.near(x, z, 9.0)):
                continue
            if y - min(p[2] for p in ground.near(x, z, 7.0)) > 1.0:    # not on a roof, deck or wall top
                continue
            good.append((x, z, y, min(len(list(covers.near(x, z, 9.0))), 20)))
        if len(good) >= 250:
            break
    if len(good) < 20:
        raise SystemExit('%s: too little open walking ground (%d points)' % (name, len(good)))
    rng = random.Random(name + ' people')
    middle = (sum(p[0] for p in good) / len(good), sum(p[1] for p in good) / len(good))
    reach = layout.get('size', 96) * plan.get('spread', 0.45)
    used = []                                        # (x, z)

    def apart(p, far):
        return all(math.hypot(p[0] - u, p[1] - v) >= far for u, v in used)

    def place(p, look):
        used.append((p[0], p[1]))
        return (p[0], p[2], p[1]), (look[0], p[2], look[1])

    posts, routes, extra = garrison(layout, items, plan, points, links, doors, seen, good, entries, used, middle)

    civilians = []
    near = [p for p in good if math.hypot(p[0] - middle[0], p[1] - middle[1]) <= reach] or good
    on_pavement = pavements(layout)
    walks = [p for p in near if on_pavement(p)]
    weights = [(1 + p[3]) ** 1.5 for p in near]

    def stand(p):
        turn = rng.uniform(0, 2 * math.pi)
        civilians.append(place(p, (p[0] + 5 * math.cos(turn), p[1] + 5 * math.sin(turn))))

    for _ in range(plan['civilians'] * 60):
        if len(civilians) >= plan['civilians']:
            break
        # two in three are out on the pavements; they stand in twos and threes, close enough to stop and talk
        p = rng.choice(walks) if walks and rng.random() < 0.67 else rng.choices(near, weights)[0]
        if not apart(p, 9):
            continue
        stand(p)
        company = [c for c in near if 2.5 <= math.hypot(c[0] - p[0], c[1] - p[1]) <= 7.0]
        rng.shuffle(company)
        wanted = rng.choice((0, 1, 1, 2))
        for c in company:
            if wanted and len(civilians) < plan['civilians'] and apart(c, 2.5):
                stand(c)
                wanted -= 1
    return posts, civilians, routes, {'points': points, 'seen': seen, 'doors': doors, 'good': good, 'extra': extra,
                                     'named': [(i['pos'][0], i['pos'][2]) for i in named if i.get('name') != 'entry']}


# --- the garrison ------------------------------------------------------------------------------------------------

def footprint(item):
    """(middle x, middle z, half width, half depth) of a building of the layout, in the game's world."""
    o = item.get('options') or {}
    hw, hd = o.get('w', 14.0) / 2, o.get('d', 12.0) / 2
    if abs(math.sin(math.radians(item.get('yaw') or 0.0))) > 0.7:
        hw, hd = hd, hw
    return item['at'][0] + CENTRE[0], item['at'][1] + CENTRE[1], hw, hd


def important(layout):
    """The buildings worth guarding, the most important first."""
    ranked = []
    for item in layout.get('place', []):
        asset, o = item.get('asset'), item.get('options') or {}
        if asset in PUBLIC:
            rank = 0
        elif asset == 'fit_hall' and any(w in (o.get('sign') or '') for w in OFFICIAL):
            rank = 1
        elif asset == 'fit_hall' and o.get('use') == 'offices':
            rank = 2
        elif asset in ('fit_hall', 'longhouse', 'block_house', 'house'):
            rank = 3
        else:
            continue
        _, _, hw, hd = footprint(item)
        ranked.append((rank, -hw * hd, len(ranked), item))
    return [r[3] for r in sorted(ranked, key=lambda r: r[:3])]


def crossroads(layout):
    """Where two of the layout's streets meet, in the game's world, the middle ones first."""
    runs = []
    for road in layout.get('roads', []):
        if (road.get('width') or 0) >= 4.0 and 'sidewalk' not in (road.get('surface') or ''):
            runs += [(a, b) for a, b in zip(road['points'], road['points'][1:])]
    for item in layout.get('place', []):
        o = item.get('options') or {}
        if item.get('asset') == 'paving' and o.get('surface') in ('asphalt_plain', 'cobbles') \
                and min(o.get('w', 0), o.get('d', 0)) <= 16 and max(o.get('w', 0), o.get('d', 0)) >= 30:
            x, z, hw, hd = footprint(item)
            a, b = ((-hw, 0), (hw, 0)) if hw > hd else ((0, -hd), (0, hd))
            runs.append(((x - CENTRE[0] + a[0], z - CENTRE[1] + a[1]), (x - CENTRE[0] + b[0], z - CENTRE[1] + b[1])))
    out = []
    for k, (a, b) in enumerate(runs):
        for c, d in runs[k + 1:]:
            r, q_ = (b[0] - a[0], b[1] - a[1]), (d[0] - c[0], d[1] - c[1])
            cross = r[0] * q_[1] - r[1] * q_[0]
            if abs(cross) < 0.3 * math.hypot(*r) * math.hypot(*q_) or not cross:
                continue
            t = ((c[0] - a[0]) * q_[1] - (c[1] - a[1]) * q_[0]) / cross
            u = ((c[0] - a[0]) * r[1] - (c[1] - a[1]) * r[0]) / cross
            if -0.02 <= t <= 1.02 and -0.02 <= u <= 1.02:
                x, z = a[0] + t * r[0] + CENTRE[0], a[1] + t * r[1] + CENTRE[1]
                if all(math.hypot(x - m, z - n) > 15 for m, n in out):
                    out.append((x, z))
    return out


def garrison(layout, items, plan, points, links, doors, seen, good, entries, used, middle):
    """(posts, routes, extra places).  Every position is a walking point of the piece the squad's entries open onto,
    so it is inside no wall and can be walked to.  `used` is filled with what was taken."""
    wanted = plan['guards']
    clear = plan.get('clear', 8.0)
    half = layout.get('size', 96) / 2 - 6
    ks = [k for k in sorted(seen) if k not in doors and abs(points[k][0] - CENTRE[0]) <= half
          and abs(points[k][2] - CENTRE[1]) <= half]
    index = Grid([(points[k][0], points[k][2], k) for k in ks])
    everywhere = Grid([(points[k][0], points[k][2], points[k][1]) for k in seen])
    doorways = Grid([(points[k][0], points[k][2]) for k in doors])
    # quest places and people, the ways in and out, the cars; the map's own fight positions are free to use
    taken = Grid([(i['pos'][0], i['pos'][2]) for i in items if i.get('pos') and i.get('name') not in ('', 'entry')
                  and i.get('name') and not i['name'].startswith((PREFIX, 'AttackPlace'))])
    ways = Grid([(i['pos'][0], i['pos'][2]) for i in items if i.get('pos') and i['kind'] not in BATTLE
                 and (i.get('name') == 'entry' or i['kind'] in ('ExitPlace', 'CarPlace')
                      or i.get('name', '').startswith('AttackPlace'))])

    # a walled headquarters: "area" holds the posts inside it, and its openings are the gates
    area = plan.get('area')
    if area:
        area = (area[0] + CENTRE[0], area[1] + CENTRE[1], area[2] + CENTRE[0], area[3] + CENTRE[1])

    def inside(x, z):
        return not area or (area[0] <= x <= area[2] and area[1] <= z <= area[3])

    def height(k):
        x, y, z = points[k][:3]
        return y - min(p[2] for p in everywhere.near(x, z, 7.0))

    def free(k, apart, door=1.5, raised=False):
        x, z = points[k][0], points[k][2]
        return (inside(x, z)
                and all(math.hypot(x - u, z - v) >= apart for u, v in used)
                and not any(True for _ in doorways.near(x, z, door))
                and not any(True for _ in taken.near(x, z, clear))
                and not any(True for _ in ways.near(x, z, 9.0))
                and all(math.hypot(x - e[0], z - e[2]) >= 14.0 for e in entries)
                and (raised or height(k) <= 1.0))

    def best(x, z, low, high, apart, score=None, **kw):
        fits = [p[2] for p in index.near(x, z, high) if math.hypot(p[0] - x, p[1] - z) >= low
                and free(p[2], apart, **kw)]
        if not fits:
            return None
        return min(fits, key=score or (lambda k: (math.hypot(points[k][0] - x, points[k][2] - z), k)))

    def open_ground(x, z):
        return lambda k: (math.hypot(points[k][0] - x, points[k][2] - z) - len(links[k]) * 0.8 - 3 * points[k][3], k)

    def facing(x, z):
        return min(entries, key=lambda e: math.hypot(e[0] - x, e[2] - z))

    def post(k, look, men, why):
        x, y, z = points[k][:3]
        used.append((x, z))
        return (x, y, z), (look[0], y, look[1]), men, why

    # candidates of each kind: functions that give a post or None, tried one kind after another in turn
    gates, doors_, crosses, checks, lookouts, defence = [], [], [], [], [], []
    ins = []
    for e in entries:
        if all(math.hypot(e[0] - a, e[2] - b) > 30 for a, b in ins):
            ins.append((e[0], e[2]))
    if area:
        # walking points just inside the line with a step that crosses it, gathered into openings
        openings = []
        for k in ks:
            x, z = points[k][0], points[k][2]
            if inside(x, z) and any(not inside(points[n][0], points[n][2]) for n in links[k]):
                for group in openings:
                    if math.hypot(group[0][0] - x, group[0][1] - z) <= 14:
                        group.append((x, z))
                        break
                else:
                    openings.append([(x, z)])
        openings.sort(key=lambda g: (-len(g), g[0]))
        for group in openings[:4]:
            x, z = (sum(p[n] for p in group) / len(group) for n in (0, 1))

            def gate(x=x, z=z):
                away = math.hypot(middle[0] - x, middle[1] - z) or 1.0
                ax, az = x + (middle[0] - x) / away * 6, z + (middle[1] - z) / away * 6
                k = best(ax, az, 0, 12, 8)
                look = (2 * x - ax, 2 * z - az)
                return None if k is None else post(k, look, 2, 'gate')
            gates.append(gate)
        ins = []
    for ex, ez in ins:
        def gate(ex=ex, ez=ez):
            away = math.hypot(middle[0] - ex, middle[1] - ez) or 1.0
            ax, az = ex + (middle[0] - ex) / away * 24, ez + (middle[1] - ez) / away * 24
            k = best(ax, az, 0, 18, 8, open_ground(ax, az))
            return None if k is None else post(k, (ex, ez), 2, 'gate')
        gates.append(gate)
    for item in important(layout):
        def door(item=item):
            cx, cz, hw, hd = footprint(item)
            mine = [k for k in doors if k in seen and abs(points[k][0] - cx) <= hw + 2.5
                    and abs(points[k][2] - cz) <= hd + 2.5]
            mine.sort(key=lambda k: (math.hypot(points[k][0] - middle[0], points[k][2] - middle[1]), k))
            for d in mine:
                x, z = points[d][0], points[d][2]
                fits = [p[2] for p in index.near(x, z, 5.0) if free(p[2], 7, door=1.5)
                        and max(abs(p[0] - cx) - hw, abs(p[1] - cz) - hd) >= 0.6]
                if fits:
                    k = min(fits, key=lambda k: (abs(math.hypot(points[k][0] - x, points[k][2] - z) - 2.5), k))
                    look = (2 * points[k][0] - x, 2 * points[k][2] - z)
                    return post(k, look, 2, 'door')
            return None
        doors_.append(door)
    for x, z in sorted(crossroads(layout), key=lambda c: math.hypot(c[0] - middle[0], c[1] - middle[1])):
        def cross(x=x, z=z):
            k = best(x, z, 2, 11, 12, open_ground(x, z))
            f = facing(x, z)
            return None if k is None else post(k, (f[0], f[2]), 2, 'crossroads')
        crosses.append(cross)
    for item in layout.get('place', []):
        if item.get('asset') in CHECKPOINTS:
            def check(item=item):
                x, z = item['at'][0] + CENTRE[0], item['at'][1] + CENTRE[1]
                k = best(x, z, 1.0, 7, 16)
                f = facing(x, z)
                return None if k is None else post(k, (f[0], f[2]), 2, 'checkpoint')
            checks.append(check)
    # lookouts: whatever can be walked to that stands well above the ground, then the map's sniper places
    high = [k for k in ks if 2.5 <= height(k)]
    high.sort(key=lambda k: (-height(k), k))
    spots = [(points[k][0], points[k][2]) for k in high]
    spots += [(i['pos'][0], i['pos'][2]) for kind in ('SniperPlace', 'MachinegunnerPlace')
              for i in items if i['kind'] == kind]
    for n, (x, z) in enumerate(spots):
        def lookout(x=x, z=z, raised=n < len(high)):
            k = best(x, z, 0, 3, 18, raised=raised)
            if k is None:
                return None
            f = facing(x, z)
            return post(k, (f[0], f[2]), 1, 'roof or deck' if raised else 'lookout')
        lookouts.append(lookout)
    for kind in ('CommanderPlace', 'DefendPlace', 'GuardPlace'):
        for i in items:
            if i['kind'] == kind:
                def hold(x=i['pos'][0], z=i['pos'][2]):
                    k = best(x, z, 0, 4, 9)
                    f = facing(x, z)
                    return None if k is None else post(k, (f[0], f[2]), 1, 'defence')
                defence.append(hold)

    # patrols: the map's own routes, snapped to walking points
    routes = []
    count = plan.get('patrols', 1) if plan['patrol'] else 0
    for i in items:
        if len(routes) >= count or i['kind'] != 'PatrolPath' or i.get('name', '').startswith(PREFIX):
            continue
        nodes = []
        for x, _, z in i['nodes']:
            fits = [p[2] for p in index.near(x, z, 6.0) if height(p[2]) <= 1.0]
            if fits:
                k = min(fits, key=lambda k: (math.hypot(points[k][0] - x, points[k][2] - z), k))
                if all(math.hypot(points[k][0] - n[0], points[k][2] - n[2]) >= 8 for n in nodes):
                    nodes.append(points[k][:3])
        if len(nodes) >= 3:
            routes.append(nodes)
    if count and not routes:                        # a map without routes of its own: a round about the middle
        radius = layout.get('size', 96) * 0.22
        nodes = []
        for dx, dz in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
            aim = (middle[0] + dx * radius * 0.75, middle[1] + dz * radius * 0.75)
            p = min(good, key=lambda p: math.hypot(p[0] - aim[0], p[1] - aim[1]))
            if all(math.hypot(p[0] - n[0], p[1] - n[2]) >= 12 for n in nodes):
                nodes.append((p[0], p[2], p[1]))
        if len(nodes) >= 3:
            routes.append(nodes)
    walkers = min(plan['patrol'], max(0, wanted - 2) // max(len(routes), 1)) if routes else 0
    routes = [(nodes, walkers) for nodes in routes] if walkers else []
    for nodes, _ in routes:
        used.append((nodes[0][0], nodes[0][2]))

    posts, left = [], wanted - walkers * len(routes)
    queues = [gates, doors_, crosses, lookouts, checks, defence]
    while left > 0 and any(queues):
        for queue in queues:
            while queue and left > 0:
                found = queue.pop(0)()
                if found:
                    men = min(found[2], left)
                    posts.append(found[:2] + (men,) + found[3:])
                    left -= men
                    break
    while left > 0:                                 # a bare map: the rest stand about its open ground
        fits = [p for p in good if inside(p[0], p[1]) and all(math.hypot(p[0] - u, p[1] - v) >= 10 for u, v in used)
                and not any(True for _ in ways.near(p[0], p[1], 9.0))
                and all(math.hypot(p[0] - e[0], p[1] - e[2]) >= 14.0 for e in entries)]
        if not fits:
            break
        p = min(fits, key=lambda p: (math.hypot(p[0] - middle[0], p[1] - middle[1]), p[0], p[1]))
        f = facing(p[0], p[1])
        used.append((p[0], p[1]))
        posts.append(((p[0], p[2], p[1]), (f[0], p[2], f[2]), 1, 'open ground'))
        left -= 1

    extra = []
    if wanted:
        spare = list(used)
        number = 0
        for queue in (lookouts, defence, doors_):
            while queue and number < 10:
                found = queue.pop(0)()
                if found:
                    number += 1
                    extra.append(('%s_def_%02d' % (PREFIX, number), found[0], found[1], 2.0))
        del used[len(spare):]
        # more men would come on at the edge, well away from where the squad does
        edge = [p for p in good if all(math.hypot(p[0] - e[0], p[1] - e[2]) >= 60 for e in entries)]
        edge.sort(key=lambda p: (-math.hypot(p[0] - CENTRE[0], p[1] - CENTRE[1]), p[0], p[1]))
        chosen = []
        for p in edge:
            if len(chosen) < 3 and all(math.hypot(p[0] - c[0], p[1] - c[1]) >= 50 for c in chosen):
                chosen.append(p)
        extra += [('%s_rein_%02d' % (PREFIX, n + 1), (p[0], p[2], p[1]), (middle[0], p[2], middle[1]), 4.0)
                  for n, p in enumerate(chosen)]
    return posts, routes, extra


# --- who goes where ----------------------------------------------------------------------------------------------

def buildings_of(game, name):
    """The building number of every walking point, in the order walking() gives them: 0 outdoors."""
    archive = azp.Azp(os.path.join(game, 'Data', 'Media.pack', name + '.azp'))
    data = archive.read(next(e[0] for e in archive.entries if e[0].lower().endswith('marks.cp')))
    at, out = 15, []
    for _ in range(struct.unpack_from('<I', data, 11)[0]):
        building, named = struct.unpack_from('<ii', data, at + 36)
        at += 44
        if named != -1:
            at += 4 + struct.unpack_from('<I', data, at)[0]
        at += 4
        out.append(building)
    return out


def shops_of(layout, ground, buildings):
    """[(inside, on the street)] of the shops and cafes that can be walked into, the signed ones first; each a
    (x, y, z) walking point of the game's world."""
    points, seen, doors = ground['points'], ground['seen'], ground['doors']
    on_pavement = pavements(layout)
    doorways = [(points[k][0], points[k][2]) for k in doors]

    def clear_of_doors(k):
        return min((math.hypot(points[k][0] - a, points[k][2] - b) for a, b in doorways), default=99.0)
    open_points = [k for k in sorted(seen) if not points[k][3] and k not in doors]
    wanted = [i for i in layout.get('place', []) if i.get('asset') == 'fit_hall'
              and i.get('options', {}).get('use') in ('shop', 'cafe')]
    wanted.sort(key=lambda i: not i['options'].get('sign'))
    out = []
    for item in wanted:
        cx, cz = item['at'][0] + CENTRE[0], item['at'][1] + CENTRE[1]
        hw, hd = item['options'].get('w', 14.0) / 2, item['options'].get('d', 12.0) / 2
        if abs(math.sin(math.radians(item.get('yaw', 0.0)))) > 0.7:
            hw, hd = hd, hw

        def outside_by(k):
            return max(abs(points[k][0] - cx) - hw, abs(points[k][2] - cz) - hd)
        within = [k for k in open_points if buildings[k] > 0 and outside_by(k) < -0.3
                  # not where a shopkeeper or a quest's person already stands
                  and all(math.hypot(points[k][0] - a, points[k][2] - b) >= 2.5 for a, b in ground['named'])]
        if not within:
            continue
        floor = min(points[k][1] for k in within)
        within = [k for k in within if points[k][1] - floor < 0.6]
        inside = max(within, key=lambda k: min(clear_of_doors(k), 3.0) - 0.05 * math.dist(points[k][:3:2], (cx, cz)))
        street = [k for k in open_points if buildings[k] <= 0 and 1.0 <= outside_by(k) <= 9.0
                  and abs(points[k][1] - floor) < 1.0 and clear_of_doors(k) >= 1.5]
        if not street:
            continue
        paved = [k for k in street if on_pavement((points[k][0], points[k][2]))]
        out_at = min(paved or street, key=lambda k: math.dist(points[k][:3], points[inside][:3]))
        out.append((points[inside][:3], points[out_at][:3]))
    return out


def roaming(layout, people, ground, buildings):
    """(places, moves): the places to add as (name, position, look at, radius), and who sets off for which, in turn:
    (number in `people`, place name).  Each roamer has three legs and ends where they started: a shopper goes into a
    shop, comes out to the pavement and goes home; a stroller walks to two places a fair way off and goes home."""
    if not people:
        return [], []
    name = layout['name']
    rng = random.Random(name + ' roaming')
    number = min(len(people), ROAMERS_MOST, max(2, int(round(len(people) * ROAM_SHARE))))
    roamers = rng.sample(range(len(people)), number)
    good = ground['good']
    on_pavement = pavements(layout)
    walks = [p for p in good if on_pavement(p)]
    if len(walks) < 12:
        walks = good
    shops = shops_of(layout, ground, buildings)
    places, trips = [], {}
    visits = 0
    for n, who in enumerate(roamers):
        home = people[who][0]                       # (x, y, z)
        back = '%s_c%02d' % (PREFIX, who + 1)
        near = [s for s in shops if math.dist(s[0], home) >= 15.0 and math.dist(s[1], home) <= 90.0]
        if n % 2 == 0 and near:
            shop = min(near, key=lambda s: math.dist(s[1], home))
            shops.remove(shop)
            visits += 1
            inside, street = '%s_in_%02d' % (PREFIX, visits), '%s_out_%02d' % (PREFIX, visits)
            places.append((inside, shop[0], shop[1], 1.0))
            places.append((street, shop[1], shop[0], 2.0))
            trips[who] = [inside, street, back]
            continue
        here, legs = home, []
        for leg in range(2):
            def fits(p, low, high):
                at = (p[0], p[2], p[1])
                return low <= math.hypot(at[0] - here[0], at[2] - here[2]) <= high and (
                    leg == 0 or math.hypot(at[0] - home[0], at[2] - home[2]) >= 20.0)
            choice = [p for p in walks if fits(p, *STROLL)] or [p for p in walks if fits(p, 15.0, 120.0)]
            if not choice:
                break
            p = rng.choice(choice)
            spot = '%s_w%02d' % (PREFIX, len([q for q in places if '_w' in q[0]]) + 1)
            places.append((spot, (p[0], p[2], p[1]), here, 2.0))
            legs.append(spot)
            here = (p[0], p[2], p[1])
        if legs:
            trips[who] = legs + [back] * (3 - len(legs))
    moves = [(who, trips[who][leg]) for leg in range(3) for who in roamers if who in trips]
    return places, moves


# --- what goes on which map --------------------------------------------------------------------------------------

def load(path):
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    for key, faction in data['factions'].items():
        if faction['side'] not in SIDES:
            raise SystemExit('faction %s: side must be one of %s' % (key, ', '.join(SIDES)))
    return data


def plan_for(data, name):
    """{type, faction, civilians, posts, patrol, spread} of a map, or None for nobody."""
    entry = data['maps'].get(name)
    if not entry:
        return None
    plan = {'civilians': 0, 'posts': 0, 'patrol': 0, 'faction': None}
    plan.update(data['types'][entry['type']])
    plan.update(entry)
    plan.setdefault('guards', plan['posts'] + plan['patrol'])
    if not plan['faction']:
        plan['guards'] = plan['patrol'] = 0
    elif plan['faction'] not in data['factions']:
        raise SystemExit('%s: no faction called %s' % (name, plan['faction']))
    if plan['guards'] > MOST_GUARDS:
        raise SystemExit('%s: %d guards; at most %d on a map' % (name, plan['guards'], MOST_GUARDS))
    plan['civilians'] = min(int(round(plan['civilians'] * CROWD.get(plan.get('type'), QUIET))), MOST_CIVILIANS,
                            MOST_PER_MAP - plan['guards'])
    # "crowd_scale" thins the townspeople everywhere, to stay under MOST_SQUADS
    plan['civilians'] = int(plan['civilians'] * data.get('crowd_scale', 1.0))
    total = plan['civilians'] + plan['guards']
    if total > MOST_PER_MAP:
        raise SystemExit('%s: %d people; at most %d on a map' % (name, total, MOST_PER_MAP))
    return plan if total else None


def sector_of(game, layout):
    """(sector script name, sector file stem, install record) of the place the squad can walk into, or None."""
    name, g = layout['name'], layout['game']
    if not g.get('battle'):
        return g['id'], name, name
    if not g.get('visit') or g.get('visit_foes'):          # enemies wait on it: not a place for townspeople
        return None
    return g['id'] + 'Visit', 'Visit_' + name, name + '_game'


def read_sector(game, layout):
    """The sector file as it will be: a walk-in square is a copy of the fight sector's."""
    stem = 'Random_' + layout['name'] if layout['game'].get('battle') else layout['name']
    path = os.path.join(game, 'Data', 'WorldINI', 'Sectors', stem + '.ini.places')
    with open(path, 'rb') as f:
        return f.read().decode('cp1251')


# --- script ------------------------------------------------------------------------------------------------------

def side_object(module, data, key):
    """The side of a faction the game does not have: hostile as a whole once one of its people is attacked."""
    if key in STATE['sides']:
        return STATE['sides'][key]
    owner = FIRST_OWNER + sorted(k for k, f in data['factions'].items() if f['side'] == 'own').index(key)
    name = 'MkSide' + key.capitalize()
    obj = 'Object^[%d:%s]' % (module.take('objects'), name)
    module.top.append('%s;\n' % obj)
    lists = [(2, field, 'ref(List^[%d:%s.%s])' % (module.take('lists'), name, field))
             for field in ('GlobalEnemies', 'TravellingPatrols')]
    declare(module, obj, NEUTRAL_SIDE, lists + [(0, 'Owner', str(owner)), (2, 'ThisSidePatrol', 'ref(Object[0:NULL])')],
            [], [])
    # an odd number: the game's own watch on an attacked side stays set for good
    module.initial.append('on_event^(-%d, event_expr((("\\"" + ("Attacked side " + %d)) + "\\"")), %s.BecomeHostile(), 0);'
                          % (module.event_id() + 1, owner, obj))
    STATE['sides'][key] = obj
    return obj


def talk(module, key, lines):
    """(method, step) pairs for someone with a line or two and an end."""
    if len(lines) == 1:
        body = ['say(%s);' % q(lines[0])]
    else:
        body = ['switch (RND(1, %d)) {' % len(lines)]
        for k, line in enumerate(lines):
            body += ['    when (%d) {' % (k + 1), '        say(%s);' % q(line), '    }']
        body.append('};')
    empty = module.phrase('%s::Nothing' % key, [])
    return [('PrintGreetings', module.phrase('%s::PrintGreetings' % key, body)),
            ('PrintExitUserChoice', module.phrase('%s::PrintExitUserChoice' % key,
                                                  ['answer (%s, -11) {' % q('Goodbye. (end conversation)'), '', '};'])),
            ('PrintJustTalkUC', empty), ('JustTalk', empty)]


def squad(module, key, base, methods, side, count, sector, where, placed=True):
    """A group of the game's kind that stands on a sector from New Game on, or (placed=False) waits off every map."""
    obj = 'Object^[%d:%s]' % (module.take('objects'), key)
    module.top.append('%s;\n' % obj)
    attrs = [(2, field, 'ref(List^[%d:%s.%s])' % (module.take('lists'), key, field))
             for field in ('MyFriends', 'MyEnemies', 'LocalIDList', 'LocalEnemyRelations', 'DialogChoice')]
    attrs += [(0, 'MaxCount', str(count)), (1, 'UsualPlace', q(where))]
    if side:
        attrs.append((2, 'Side', 'ref(%s)' % side))
    declare(module, obj, base, attrs, methods, ['RegisterMe(%s);' % q(key + '.ini')])
    module.initial += ['%s.Live = 1;' % obj, '%s.Loaded = 0;' % obj, '%s.Count = %d;' % (obj, count),
                       '%s.LocationInSector = %s;' % (obj, q(where))]
    if placed:
        module.initial += ['%s.MySector = %s;' % (obj, sector), 'List[1].add_unique(ref(%s));' % obj]
    else:
        module.initial.append('%s.MySector = Object[0:NULL];' % obj)
    return obj


def reinforcements_for(plan):
    """How many more men a map's garrison can call."""
    wanted = plan.get('reinforce')
    if wanted is None:
        wanted = min(MOST_FIGHTERS, max(FEWEST_FIGHTERS, (plan['guards'] * 3 + 1) // 2))
    return max(0, wanted - plan['guards']) if plan['guards'] else 0


def reinforce_steps(module, short, sector, posts, newcomers):
    """One map's reinforcements.  posts: [(guard squad, its place)]; newcomers: [(squad, men, place they come on)].
    A step for each post notes where the fight is, and one step, twenty seconds later, brings the others on."""
    module.initial += ['%s.add_attr(0, "%s", 0);' % (sector, n) for n in ('MkPopRein', 'MkPopAt')]
    called, at = '%s.MkPopRein' % sector, '%s.MkPopAt' % sector
    body = ['if (!((%s.Loaded == 1))) {' % sector, '    %s = 0;' % called, '    exit;', '};']
    for obj, men, place in newcomers:
        body += ['%s.BecomeNeutral(%s);' % (obj, quest.PLAYER), '%s.Resurrect();' % obj, '%s.Count = %d;' % (obj, men),
                 '%s.LocationInSector = %s;' % (obj, q(place)), '%s.MySector = %s;' % (obj, sector),
                 '%s.LoadMe();' % obj] + quest.attack(module, obj)
    body.append('DisplayPhrase("Alarm", "More armed men are coming in from the edge of the area.");')
    for k, (_, place) in enumerate(posts):
        body += ['if ((%s == %d)) {' % (at, k)]
        body += ['    %s.GotoPlace(%s);' % (obj, q(place)) for obj, _, _ in newcomers] + ['};']
    arrive = module.phrase('MkPopRein_%s::Arrive' % short, body).split(':')[0] + ']'
    for k, (obj, _) in enumerate(posts):
        alarm = module.phrase('MkPopRein_%s::Alarm%d' % (short, k + 1), [
            'if (!(((%s == 0) && (%s.Loaded == 1)))) {' % (called, sector), '    exit;', '};', '%s = 1;' % called,
            '%s = %d;' % (at, k), 'on_event^(-%d, (event_id("T1") + %d), call %s(), 0);'
            % (module.event_id(), REIN_DELAY, arrive)]).split(':')[0] + ']'
        module.initial.append('on_event^(-%d, event_expr((("\\"" + ("Killed finally " + %s.ININame)) + "\\"")), '
                              'call %s(), 0);' % (module.event_id(), obj, alarm))


def stroll_steps(module, short, sector, moves):
    """The roaming of one map: a step that sends the next person off and sets its own timer again, started each time
    the squad walks in and dropped when the map unloads."""
    counter = 'MkPopMove'
    module.initial.append('%s.add_attr(0, "%s", 0);' % (sector, counter))
    here = '%s.%s' % (sector, counter)
    number = module.event_id()                      # its bits from 2 up are the id clear_event() takes

    def timer(step, seconds):
        return ('on_event^(-%d, (event_id("T1") + %d), call %s(), 0, %d, event_expr((("\\"" + ("Sector " + (%s.Name + '
                '" unloaded"))) + "\\"")));' % (number, seconds, step, number // 4, sector))
    every = int(round(ROAM_ROUND / float(len({(s, n) for s, n, _ in moves}))))     # one person at a time, spread over the round
    step = 'Phrase^[%d]' % module.next['phrase']
    body = ['if (!((%s.Loaded == 1))) {' % sector, '    exit;', '};', timer(step, every), 'switch (%s) {' % here]
    for k, (squad_obj, member, place) in enumerate(moves):
        body += ['    when (%d) {' % k,
                 '        if ((((%s.Live == 1) && (%s.Loaded == 1)) && !((%s.LocalIDList.size() < %d)))) {'
                 % (squad_obj, squad_obj, squad_obj, member),
                 '            GoToPlace(%s.LocalIDList.get(%d), %s);' % (squad_obj, member, q(place)),
                 '        };', '    }']
    body += ['};', '%s++;' % here, 'if (!((%s < %d))) {' % (here, len(moves)), '    %s = 0;' % here, '};']
    module.phrase('MkPopRoam_%s::Move' % short, body)
    start = module.phrase('MkPopRoam_%s::Start' % short,
                          ['clear_event(%d);' % (number // 4), '%s = 0;' % here, timer(step, every)])
    # bit 0 of the number: this one stays for every later visit
    module.initial.append('on_event^(-%d, event_expr((("\\"" + ("Sector loading finished " + %s.Name)) + "\\"")), '
                          'call %s(), 0);' % (module.event_id() + 1, sector, start.split(':')[0] + ']'))


def add(module, layouts, game):
    """Called after everything else has written its script, so that no existing step or object changes number."""
    data = STATE['data']
    civilians = data['civilians']
    shared = {}                                                  # one set of talk steps for everyone alike

    def methods(key, lines):
        if key not in shared:
            shared[key] = talk(module, key, lines)
        return shared[key]

    for key in data.get('talk_order', []):                       # so that a new map does not move the older steps
        methods('MkPop_' + key, (civilians if key == 'civilian' else data['factions'][key])['lines'])

    roams = []                                                   # written last: their steps come after all others
    reserves = []                                                # reinforcements: after even those
    for layout in layouts:
        name = layout['name']
        plan, where = plan_for(data, name), sector_of(game, layout)
        if not plan or not where:
            continue
        game_id, stem, record = where
        try:
            posts, people, routes, ground = pick_spots(game, layout, read_sector(game, layout), plan)
            places, moves = roaming(layout, people, ground, buildings_of(game, name))
        except (OSError, KeyError, StopIteration) as e:
            print('population: %s skipped, not installed? (%s)' % (name, e))
            continue
        found = [t for t in module.top if t.startswith('Object^[') and t.strip().endswith(':%s];' % game_id)]
        if len(found) != 1:
            raise SystemExit('%s: cannot find its sector object %s' % (name, game_id))
        sector = found[0].strip().rstrip(';')
        short = name[3:] if name.startswith('mk_') else name
        spots, npcs, reasons = [], [], collections.Counter()
        rng = random.Random(name + ' looks')
        if posts or routes:
            faction = data['factions'][plan['faction']]
            side, base = SIDES[faction['side']]
            if side is None:
                side = side_object(module, data, plan['faction'])
            talking = methods('MkPop_' + plan['faction'], faction['lines'])

            def guard(number, count, at):
                key = 'MkPop_%s_g%02d' % (short, number)
                squad(module, key, base, talking, side, count, sector, at)
                weapon, magazine = faction['weapons'][rng.randrange(len(faction['weapons']))]
                npcs.append((key, faction['name'], 'Bandits/Regular', rng.choice(faction['models']), weapon, magazine))

            for k, (pos, look, men, why) in enumerate(posts):
                at = '%s_g%02d' % (PREFIX, k + 1)
                spots.append((at, pos, look))
                guard(k + 1, men, at)
                reasons[why] += men
            for k, (_, men) in enumerate(routes):
                guard(len(posts) + k + 1, men, ROUTE + ('' if not k else str(k + 1)))
                reasons['patrol'] += men
        if people:
            talking = methods('MkPop_civilian', civilians['lines'])
            for k, (pos, look) in enumerate(people):        # where a roamer goes home to
                spots.append(('%s_c%02d' % (PREFIX, k + 1), pos, look))
            # the game's own way: one group for a town, scattered over it at random, each with one of the models
            models = sorted({model for _, model in civilians['people']})
            for g in range(0, len(people), TOWN_GROUP):
                key = 'MkPop_%s_c%02d' % (short, g // TOWN_GROUP + 1)
                squad(module, key, CIVILIAN, talking, None, min(TOWN_GROUP, len(people) - g), sector, 'random')
                npcs.append((key, civilians.get('name', 'Townsperson'), 'Std/Civilian', models, None, None))
        entry_points = [p[0] for p in ground['extra'] if p[0].startswith(PREFIX + '_rein_')]
        more = reinforcements_for(plan) if (posts or routes) and entry_points else 0
        if more:
            stood = [('MkPop_%s_g%02d' % (short, k + 1), '%s_g%02d' % (PREFIX, k + 1)) for k in range(len(posts))]
            stood += [('MkPop_%s_g%02d' % (short, len(posts) + k + 1), stood[0][1] if stood else entry_points[0])
                      for k in range(len(routes))]
            objects = {t.strip().rstrip(';').split(':')[1][:-1]: t.strip().rstrip(';') for t in module.top
                       if t.startswith('Object^[') and ':MkPop_%s_g' % short in t}
            reserves.append((short, sector, [(objects[key], place) for key, place in stood], more, entry_points,
                             faction, plan['faction']))
            # their character files are written with the others'
            for k in range((more + REIN_SQUAD - 1) // REIN_SQUAD):
                weapon, magazine = faction['weapons'][k % len(faction['weapons'])]
                npcs.append(('MkPop_%s_r%02d' % (short, k + 1), faction['name'], 'Bandits/Regular',
                             faction['models'][k % len(faction['models'])], weapon, magazine))
        if moves:
            squads = [t for t in module.top if t.startswith('Object^[') and ':MkPop_%s_c' % short in t]
            squads = [t.strip().rstrip(';') for t in squads]
            roams.append((bool(plan.get('late')), short, sector,
                          [(squads[who // TOWN_GROUP], who % TOWN_GROUP + 1, place) for who, place in moves]))
        STATE['maps'][name] = {'stem': stem, 'record': record, 'spots': spots, 'npcs': npcs, 'reasons': reasons,
                               'routes': [nodes for nodes, _ in routes], 'places': places + ground['extra'], 'roamers': len({who for who, _ in moves}),
                               'shops': sum(1 for p in places if p[0].startswith(PREFIX + '_in_')),
                               'guards': sum(reasons.values()), 'civilians': len(people), 'reinforcements': more,
                               'type': plan['type'], 'faction': plan['faction']}
    def add_reserves():
        for short, sector, posts, more, entry_points, faction, key in reserves:
            side, base = SIDES[faction['side']]
            if side is None:
                side = side_object(module, data, key)
            talking = methods('MkPop_' + key, faction['lines'])
            newcomers = []
            for k in range((more + REIN_SQUAD - 1) // REIN_SQUAD):
                men, at = min(REIN_SQUAD, more - k * REIN_SQUAD), entry_points[k % len(entry_points)]
                obj = squad(module, 'MkPop_%s_r%02d' % (short, k + 1), base, talking, side, men, sector, at, False)
                newcomers.append((obj, men, at))
            reinforce_steps(module, short, sector, posts, newcomers)
    module.late.append(add_reserves)                             # quest.py runs these after every other writer
    late = []
    for added_later, short, sector, moves in roams:
        if added_later:
            late.append((short, sector, moves))
        else:
            stroll_steps(module, short, sector, moves)
    if late:
        # after every other writer's steps too, so that the numbers an existing campaign holds stay put
        finish = module.result

        def result():
            for short, sector, moves in late:
                stroll_steps(module, short, sector, moves)
            return finish()
        module.result = result
    print_counts()


def print_counts():
    by_type = collections.defaultdict(lambda: [0, 0, 0])
    for name, m in sorted(STATE['maps'].items()):
        print('population: %-18s %-11s guards %2d (%s)  civilians %2d  roaming %2d  shop visitors %d'
              % (name, m['type'], m['guards'], m['faction'] or '-', m['civilians'], m['roamers'], m['shops']))
        if m.get('reinforcements'):
            print('population:     reinforcements %d (%d combatants in all)'
                  % (m['reinforcements'], m['guards'] + m['reinforcements']))
        if m['reasons']:
            print('population:     %s' % ', '.join('%s %d' % kv for kv in sorted(m['reasons'].items())))
        row = by_type[m['type']]
        row[0] += 1
        row[1] += m['guards']
        row[2] += m['civilians']
    for kind, (maps, guards, civilians) in sorted(by_type.items()):
        print('population type %-11s %2d maps, %3d guards, %3d civilians' % (kind, maps, guards, civilians))
    print('population: reinforcements on %d maps, %d men'
          % (sum(1 for m in STATE['maps'].values() if m.get('reinforcements')),
             sum(m.get('reinforcements', 0) for m in STATE['maps'].values())))
    print('population: %d maps, %d guards, %d civilians, %d squads'
          % (len(STATE['maps']), sum(m['guards'] for m in STATE['maps'].values()),
             sum(m['civilians'] for m in STATE['maps'].values()),
             sum(len(m['npcs']) for m in STATE['maps'].values())))
    groups = sum(len(m['npcs']) for m in STATE['maps'].values())
    if groups > MOST_SQUADS:
        raise SystemExit('population: %d groups; over %d New Game may not load.  Lower "crowd_scale" or the guards.'
                         % (groups, MOST_SQUADS))


# --- files -------------------------------------------------------------------------------------------------------

def actor(template, name, model, inventory_file, archive, names):
    """A character file of the game's with our name, model and inventory.  Its Room line stays as it is (empty),
    so that the game's own talk with guards and townspeople opens."""
    import re
    text = archive.read(names['ACTORSINI/%s.INI' % template.upper()]).decode('cp1251')
    for pattern, value in ((r'(?m)^(Name\s+)"[^"]*"', q(name)), (r'(?m)^(Default_Hint_Name\s+)"[^"]*"', q(name)),
                           (r'(?m)^(FromFile\s+)"[^"]*"', q(inventory_file))):
        text = re.sub(pattern, lambda m: m[1] + value, text, count=1)
    models = [model] if isinstance(model, str) else model          # several: the game picks one for each man
    actor_lines = '\r\nOR  '.join('"%s"' % m for m in models)
    text, done = re.subn(r'(?m)^Actor\s+"[^"]*"(\s+OR\s+"[^"]*")*', lambda m: 'Actor  ' + actor_lines, text, count=1)
    if not done:
        raise SystemExit('%s has no Actor line' % template)
    return text.encode('cp1251')


def character_files(game, name):
    m = STATE['maps'].get(name)
    if not m:
        return {}
    stock = STATE.setdefault('stock', inv.Stock(game))
    out = {'Data/InventoryINI/%s' % UNARMED: stock.build({})}
    with zipfile.ZipFile(os.path.join(game, 'Data', 'HardLife.zip')) as z:
        names = {n.upper(): n for n in z.namelist()}
        for key, who, template, model, weapon, magazine in m['npcs']:
            carried = UNARMED
            if weapon:
                carried = key + '.inv'
                worn = {inv.HANDS: stock.item(weapon, magazine)}
                if magazine:
                    worn[inv.LEG_LEFT] = stock.item(magazine)
                out['Data/InventoryINI/%s' % carried] = stock.build(worn)
            out['Data/ActorsINI/%s.ini' % key] = actor(template, who, model, carried, z, names)
    return out


def sector_with_people(text, m):
    items = [i for i in sectorfile.parse(text) if not i.get('name', '').startswith(PREFIX)]
    for spot, pos, look in m['spots']:
        items.append({'kind': 'Place', 'name': spot, 'pos': list(pos), 'radius': 2.0, 'look': list(look)})
    for spot, pos, look, radius in m['places']:
        items.append({'kind': 'Place', 'name': spot, 'pos': list(pos), 'radius': radius, 'look': list(look)})
    for k, nodes in enumerate(m['routes']):
        items.append({'kind': 'PatrolPath', 'name': ROUTE + ('' if not k else str(k + 1)),
                      'nodes': [list(n) for n in nodes]})
    return sectorfile.dump(items).encode('cp1251')


def write_places(game):
    """The new places, into each map's installed sector file.  Last, when the script and the squares are in."""
    for name, m in STATE['maps'].items():
        rel = 'Data/WorldINI/Sectors/%s.ini.places' % m['stem']
        with open(os.path.join(game, rel), 'rb') as f:
            text = f.read().decode('cp1251')
        Installed(game, m['record']).add({rel: sector_with_people(text, m)})


def main():
    argv = sys.argv[1:]
    path = os.environ.get('MAPKIT_POPULATION')
    if '--population' in argv:
        k = argv.index('--population')
        path = argv[k + 1]
        del argv[k:k + 2]
    sys.argv[1:] = argv
    if not path or '--remove' in argv:
        quest.main()
        return
    STATE['data'] = load(path)
    import settings
    game = settings.need(argv[argv.index('--game') + 1] if '--game' in argv else None, 'game')

    # quest.py is used as it is: our script goes in after its last writer, our files go with each map's own
    import testjumps
    jumps, files = testjumps.add, quest.character_files

    def with_people(module, layouts):
        jumps(module, layouts)
        add(module, layouts, game)

    def with_files(game_dir, layout):
        out = dict(files(game_dir, layout))
        out.update(character_files(game_dir, layout['name']))
        return out

    testjumps.add, quest.character_files = with_people, with_files
    quest.main()
    if '--install' in argv:
        write_places(game)
        print('population: places added to %d maps.  New Game needed.' % len(STATE['maps']))


if __name__ == '__main__':
    main()
