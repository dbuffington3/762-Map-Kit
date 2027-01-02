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
its mk_pop_rein_* places twenty seconds later, turn on the player and march to where the post stood; but only if a
living guard saw the man fall or heard the player's squad.  Once a game for each map.  They bring the map's combatants up to "reinforce" (per map; default one and a half times the garrison, never
under 12 or over 30; 0: none).

Fixed garrisons: a layout with a "garrison" key says where every guard of the map stands, and which of them a small
squad meets.  The map's "guards", "patrols" and "reinforce" of the data file are then not used:

    "garrison": {"posts": [{"at": [x, z], "set": "small" | "large" | "rein", "men": n,   (layout metres)
                            "role": "marksman" | "machinegunner" | "rifle" (default: any faction weapon),
                            "lane": metres he must see and shoot (raises his EyeSight), "look": [x, z],
                            "up": metres above the ground, for a man on an upper floor,
                            "squad": name of his squad (default: posts of one set within SQUAD_GAP of each other),
                            "stay": "ambush" for a man outdoors who waits instead of hunting,
                            "strongpoint": name of the one house he defends from inside}],
                 "hunt": {any of the numbers of HUNT}, "strongpoints_most": n (default 2; 3 with "style": "close")}

Each squad has an alert of its own.  When one of its men hears a loud shot, or sees a guard fall, two of its riflemen go
to look.  A silent kill that nobody sees alerts nobody.  From the first alarm on the squads leave their posts one after
another and hunt the player over the whole map, along places named mk_pop_hunt_*; gunners, marksmen, ambushers and the
men of a strongpoint stay until few are left or nothing has happened for long, and then come out too (alert_steps).

Every post must have a way to it and back on foot, and be outdoors unless it belongs to a strongpoint: the build stops
at a layout's post that fails this, and the automatic garrisons only use walking points that pass (check_posts).

"small" posts stand from New Game on.  The first time the squad walks in, its size is counted once: with 4 or more
(the player and 3 in the team) the "large" posts come on too, and the "rein" posts arrive as reinforcements once a man is lost and the alarm raised.
With 1 to 3 neither ever comes.  A faction's "roles" give what each role carries:
{"marksman": {"weapon": .., "magazine": .., "scope": ..}, "machinegunner": {..}, "rifle": {..}}.  A map with
"hostile": true in the data file has its guards as enemies before the map is shown, though unaware of the squad.

Guards are neutral.  They turn hostile the way the game's own guards do: when the player attacks one, or when their
side is already hostile to the player.  The data file:

    {"factions": {<key>: {"side": "government" | "rebels" | "palinero" | "own", "name": <guard's name>,
                          "models": [..], "weapons": [[weapon, magazine or null], ..],
                          "loadout": <a table of loadouts.py; then "weapons" is not used.  A map may have its own>,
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
import heapq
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
import loadouts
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
# the same for a layout with a fixed garrison: each of its two sets, reinforcements included
FEWEST_IN_SET, MOST_IN_SET, MOST_IN_GARRISON = 8, 40, 40
LARGE_TEAM = 3                      # team members beside the player from which the large set comes (4 or more in all)
ROLE_SKILLS = {'marksman': {'SNP': 60, 'SHT': 60}, 'machinegunner': {'HWP': 60, 'SHT': 60}, 'rifle': {}}
MOST_SQUADS = 800                   # all maps together: New Game loaded with 802 and failed with 1060
TOWN_GROUP = 30                     # townspeople in one group, the game's own largest (Sagrada)
REIN_SQUAD = 3                      # men in one squad of reinforcements
REIN_DELAY = 20                     # seconds of play from the first post lost to the newcomers
# fixed garrisons: who belongs together, and what makes a squad act
SQUAD_GAP = 15.0                    # metres from a man to the nearest mate of his squad, at most
LISTEN = 2                          # seconds between two looks at who heard what; the game forgets a sound after 3
LOUD_BEYOND = 40                    # a sound of the player's squad heard from further off than this was an unsilenced
                                    # shot: running carries 35 m, reloading 15, a silenced shot 10, a loud one 200
SEEN_FALLING = 60                   # metres within which a man looking that way notices a comrade fall
TOLD = 25                           # metres a man's shout carries to his mates; further off they must see him
SENT = 2                            # men a squad sends; the others, machine gunners and marksmen stay
ALERT_LASTS = 45                    # seconds before the same squad is sent anywhere again
# the hunt after an alarm; a layout's "garrison": {"hunt": {..}} changes any of these.  Seconds of play, and metres
HUNT = {'first': 6,                 # from the alarm to the first squad leaving its post
        'stage': 18,                # between one squad and the next
        'again': 6,                 # between two rounds of orders
        'leg': 24,                  # before a man is given another place to look at
        'quiet': 60,                # without noticing the player, and they comb the whole map
        'come_out': 180,            # without noticing him, and those who hold a place come out too
        'last': 4,                  # men left alive when all of them come out, and go to the player
        'spot': 35}                 # a man who sees the player from no further off than this raises the alarm
WAYS = 6                            # sides from which a place is approached
HUNT_POINTS = 30                    # hunting points of a map, at most
HUNT_APART = 20.0                   # metres between two of them, at least
BATTLE = ('GuardPlace', 'SniperPlace', 'MachinegunnerPlace', 'CommanderPlace', 'DefendPlace', 'SkirmishPlace')
# buildings of the layout worth a guard on the door
HOUSES = ('fit_hall', 'longhouse', 'block_house', 'house')     # buildings of a layout that are walked into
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
         'palinero': ('Object[8]', 'Object[25]'), 'own': (None, 'Object[24]'),
         # the game's bandit side and its bandit squad class.  That side has no enemies of its own, so a bandit garrison
         # also needs "hostile" on its map, and its squads are made friends or they are only neutral to each other
         'bandits': ('Object[10]', 'Object[507]')}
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
    buildings = buildings_of(game, name)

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

    if layout.get('garrison'):
        where = []
        posts, routes, extra = fixed_garrison(layout, points, doors, seen, used, buildings, where)
        check_posts(layout, points, links, entries, buildings, where)
    else:
        posts, routes, extra = garrison(layout, items, plan, points, links, doors, seen, good, entries, used, middle, buildings)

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
    hunt = None
    if layout.get('garrison'):
        busy = used + [(i['pos'][0], i['pos'][2]) for i in named]
        hunt = hunting(layout, points, links, seen, doors, buildings, busy, where, garrison_squads(layout))
        extra += [(p[0], p[1:], (middle[0], p[2], middle[1]), 3.0) for p in hunt['points']]
    return posts, civilians, routes, {'hunt': hunt, 'points': points, 'seen': seen, 'doors': doors, 'good': good, 'extra': extra,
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


def garrison(layout, items, plan, points, links, doors, seen, good, entries, used, middle, buildings):
    """(posts, routes, extra places).  Every position is a walking point of the piece the squad's entries open onto,
    so it is inside no wall and can be walked to, and back from, and it is outdoors: nobody has to be looked for in a
    house.  `used` is filled with what was taken."""
    wanted = plan['guards']
    clear = plan.get('clear', 8.0)
    half = layout.get('size', 96) / 2 - 6
    ks = [k for k in sorted(seen) if k not in doors and abs(points[k][0] - CENTRE[0]) <= half
          and abs(points[k][2] - CENTRE[1]) <= half and buildings[k] <= 0]
    home = [min(range(len(points)), key=lambda k: math.dist(points[k][:3], e)) for e in entries]
    back = set().union(*(both_ways(links, k) for k in home))
    ks = [k for k in ks if k in back]
    open_air = {(points[k][0], points[k][2], points[k][1]) for k in ks}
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
    good = [p for p in good if p[:3] in open_air]
    if len(good) < 50:                              # the map's thin grid outdoors was no "good" ground: take it anyway
        good += [(points[k][0], points[k][2], points[k][1], 0) for k in ks
                 if not points[k][3] and len(links[k]) >= 4 and height(k) <= 1.0]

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


def fixed_garrison(layout, points, doors, seen, used, buildings, where):
    """The layout's own posts, each on the walking point nearest to where it says.  Posts are (position, look at, men,
    why, the post as written); reinforcement posts are places only, returned with the extra places.
    `where` is filled with (the post as written, its walking point)."""
    posts, extra, taken = [], [], set()
    entries = layout.get('entries') or [layout.get('start', [0, 0])]
    ks = [k for k in sorted(seen) if k not in doors]
    number = 0
    for spec in layout['garrison']['posts']:
        x, z = spec['at'][0] + CENTRE[0], spec['at'][1] + CENTRE[1]
        near = [k for k in ks if k not in taken and math.hypot(points[k][0] - x, points[k][2] - z) <= 2.5]
        if near and spec.get('up'):                 # the floor is the one under the post, not a ditch beside it
            floor = min(points[k][1] for k in near)
            near = [k for k in near if points[k][1] >= floor + spec['up'] - 0.8]
        if not spec.get('strongpoint'):             # not on the other side of a wall
            near = [k for k in near if not buildings[k]] or near
        if not near:
            raise SystemExit('%s: no free walking point within 2.5 m of the garrison post at %s%s'
                             % (layout['name'], spec['at'], ', %g m up' % spec['up'] if spec.get('up') else ''))
        k = min(near, key=lambda k: (round(math.hypot(points[k][0] - x, points[k][2] - z), 1), points[k][1], k))
        taken.add(k)
        where.append((spec, k))
        px, py, pz = points[k][:3]
        used.append((px, pz))
        if spec.get('look'):
            lx, lz = spec['look'][0] + CENTRE[0], spec['look'][1] + CENTRE[1]
        else:
            lx, lz = min(((e[0] + CENTRE[0], e[1] + CENTRE[1]) for e in entries),
                         key=lambda e: math.hypot(e[0] - px, e[1] - pz))
        if spec['set'] == 'rein':
            number += 1
            extra.append(('%s_rein_%02d' % (PREFIX, number), (px, py, pz), (lx, py, lz), 4.0))
        elif spec['set'] in ('small', 'large'):
            posts.append(((px, py, pz), (lx, py, lz), int(spec.get('men', 1)), spec['set'], spec))
        else:
            raise SystemExit('%s: a garrison post\'s "set" is small, large or rein, not %r' % (layout['name'], spec['set']))
    return posts, [], extra


def both_ways(links, start):
    """The walking points one can get to from `start` and also come back from."""
    back = [[] for _ in links]
    for k, near in enumerate(links):
        for n in near:
            back[n].append(k)
    found = []
    for graph in (links, back):
        piece, todo = {start}, [start]
        while todo:
            for k in graph[todo.pop()]:
                if k not in piece:
                    piece.add(k)
                    todo.append(k)
        found.append(piece)
    return found[0] & found[1]


def walked(points, links, start):
    """{point: metres on foot from start}."""
    far, todo = {start: 0.0}, [(0.0, start)]
    while todo:
        d, k = heapq.heappop(todo)
        if d > far[k]:
            continue
        for n in links[k]:
            e = d + math.dist(points[k][:3], points[n][:3])
            if e < far.get(n, 1e9):
                far[n] = e
                heapq.heappush(todo, (e, n))
    return far


def check_posts(layout, points, links, entries, buildings, where):
    """Stops the build for a garrison post nobody can walk to and from, or one in a house that is no strongpoint.
    where: [(the post as written, its walking point)].  Prints how each raised post is reached."""
    name = layout['name']
    settings = layout['garrison']
    strong = {}
    pieces = [both_ways(links, min(range(len(points)), key=lambda k: math.dist(points[k][:3], e))) for e in entries]
    for spec, k in where:
        x, y, z = points[k][:3]
        if not any(k in piece for piece in pieces):
            raise SystemExit('%s: the garrison post at %s cannot be walked to and from the ways in' % (name, spec['at']))
        low = min(p[1] for p in points if math.hypot(p[0] - x, p[2] - z) <= 7.0)
        if y - low > 1.0:
            away = walked(points, links, k)
            ground = [(d, n) for n, d in away.items() if points[n][1] - low < 0.6 and buildings[n] == 0]
            if not ground:
                raise SystemExit('%s: no way down to open ground from the post at %s' % (name, spec['at']))
            print('population: %s: the post at %s is %.1f m up; %.0f m on foot to open ground' % (name, spec['at'], y - low, min(ground)[0]))
        number = buildings[k]
        if not number and y - low > 1.0:            # only ground floors are numbered: upstairs, ask what is below
            for item in layout.get('place', []):
                if item.get('asset') in HOUSES:
                    cx, cz, hw, hd = footprint(item)
                    if abs(x - cx) < hw and abs(z - cz) < hd:
                        number = min((n for n, p in zip(buildings, points) if n and abs(p[0] - cx) < hw and abs(p[2] - cz) < hd),
                                     default=-1)
        house = spec.get('strongpoint')
        if house:
            strong.setdefault(house, set()).add(number)
        elif number:
            raise SystemExit('%s: the garrison post at %s is inside a house (number %d).  Put it outdoors, or name the house as '
                             'a "strongpoint"' % (name, spec['at'], number))
    most = settings.get('strongpoints_most', 3 if layout.get('style') == 'close' else 2)
    if len(strong) > most:
        raise SystemExit('%s: %d strongpoints; %d at most, or the player searches house by house' % (name, len(strong), most))
    for house, numbers in strong.items():
        if len(numbers - {0}) > 1:
            raise SystemExit('%s: the strongpoint %s is spread over several houses' % (name, house))
    holding = [spec for spec, _ in where if spec.get('stay') or spec.get('strongpoint')]
    small = [spec for spec, _ in where if spec['set'] == 'small']
    if 2 * sum(spec in holding for spec in small) > len(small):
        raise SystemExit('%s: more than half of the small set stays put; most should hunt' % name)
    if not any(spec.get('stay') == 'ambush' for spec, _ in where):
        print('population: %s: nobody waits in ambush; give 2 to 4 men "stay": "ambush"' % name)


def hunting(layout, points, links, seen, doors, buildings, used, where, teams):
    """What the hunt needs to know of a map: its settings; "points", hunting points in the open spread over it, as
    (place, x, y, z), in the order of a round walk; "around", for each of them WAYS of them that come at it from
    different sides; "order", for each the squads from near to far on foot; "home", the one nearest to each squad."""
    settings = dict(HUNT, **layout['garrison'].get('hunt', {}))
    unknown = set(settings) - set(HUNT)
    if unknown:
        raise SystemExit('%s: unknown "hunt" settings %s' % (layout['name'], ', '.join(sorted(unknown))))
    # not "good": where the walking grid is thin, as between houses, that is nearly all indoors
    floor = Grid([(points[k][0], points[k][2], points[k][1]) for k in seen])
    half = layout.get('size', 96) / 2 - 10
    clear = []
    for k in sorted(seen):
        x, y, z, cover = points[k]
        if (not buildings[k] and not cover and k not in doors and len(links[k]) >= 4
                and abs(x - CENTRE[0]) <= half and abs(z - CENTRE[1]) <= half
                and all(math.hypot(x - u, z - v) >= 6.0 for u, v in used)
                and y - min(p[2] for p in floor.near(x, z, 7.0)) <= 1.0):
            clear.append(k)
    if not clear:
        raise SystemExit('%s: no open ground to hunt over' % layout['name'])
    # the farthest from all so far, again and again
    chosen = [min(clear, key=lambda k: (math.dist(points[k][:3], points[where[0][1]][:3]), k))]
    gap = {k: math.dist(points[k][:3], points[chosen[0]][:3]) for k in clear}
    while len(chosen) < HUNT_POINTS:
        k = max(clear, key=lambda k: (gap[k], -k))
        if gap[k] < HUNT_APART:
            break
        chosen.append(k)
        for n in clear:
            gap[n] = min(gap[n], math.dist(points[n][:3], points[k][:3]))
    if len(chosen) < WAYS:
        raise SystemExit('%s: too little open ground to hunt over' % layout['name'])
    feet = {k: walked(points, links, k) for k in chosen}
    chosen = [k for k in chosen if all(n in feet[k] for n in chosen)]
    route, rest = [chosen[0]], set(chosen[1:])                   # a round: always the nearest not yet on it
    while rest:
        k = min(rest, key=lambda n: (feet[route[-1]][n], n))
        route.append(k)
        rest.discard(k)
    around = []
    for k in route:
        near = sorted((n for n in route if n != k), key=lambda n: (feet[k][n], n))[:10]
        sides = [near[0]]
        while len(sides) < WAYS - 2 and len(sides) < len(near):
            def turn(n):
                a = math.atan2(points[n][0] - points[k][0], points[n][2] - points[k][2])
                return min(abs(math.remainder(a - math.atan2(points[s][0] - points[k][0], points[s][2] - points[k][2]), 2 * math.pi))
                           for s in sides)
            sides.append(max((n for n in near if n not in sides), key=lambda n: (turn(n) - feet[k][n] / 60.0, -n)))
        ways = sides[:2] + [k] + sides[2:] + [k]                 # the place itself is two of the ways
        around.append([route.index(n) for n in ways[:WAYS]])
    squads = collections.defaultdict(list)
    for (_, k), team in zip(where, teams):
        squads[team].append(k)
    def far(team, k):
        return min(feet[k].get(p, 1e9) for p in squads[team])
    settings['points'] = [('%s_hunt_%02d' % (PREFIX, n + 1),) + tuple(points[k][:3]) for n, k in enumerate(route)]
    settings['around'] = around
    settings['order'] = [sorted(squads, key=lambda team: far(team, k)) for k in route]
    settings['home'] = {team: min(range(len(route)), key=lambda n: far(team, route[n])) for team in squads}
    return settings


def garrison_counts(layout):
    """{set: men} of a fixed garrison, checked."""
    men = collections.Counter()
    for spec in layout['garrison']['posts']:
        men[spec['set']] += int(spec.get('men', 1))
    small, large = men['small'], men['small'] + men['large'] + men['rein']
    for what, total in (('small', small), ('large', large)):
        if not FEWEST_IN_SET <= total <= MOST_IN_SET:
            raise SystemExit('%s: the %s set has %d fighters; %d to %d' % (layout['name'], what, total,
                                                                         FEWEST_IN_SET, MOST_IN_SET))
    if men['small'] + men['large'] > MOST_IN_GARRISON:
        raise SystemExit('%s: over %d guards' % (layout['name'], MOST_IN_GARRISON))
    return men


def garrison_squads(layout):
    """The squad of every post, in their order: its "squad", or else the posts of one set that stand close together."""
    posts = layout['garrison']['posts']
    names = [spec.get('squad') for spec in posts]
    for k, spec in enumerate(posts):
        if names[k]:
            continue
        names[k] = '%s%d' % (spec['set'], k + 1)
        todo = [k]
        while todo:
            a = posts[todo.pop()]
            for j, other in enumerate(posts):
                if not names[j] and other['set'] == spec['set'] and math.dist(a['at'], other['at']) <= SQUAD_GAP:
                    names[j] = names[k]
                    todo.append(j)
    for k, spec in enumerate(posts):
        gap = min((math.dist(spec['at'], other['at']) for j, other in enumerate(posts)
                   if j != k and names[j] == names[k]), default=None)
        if gap is None and int(spec.get('men', 1)) < 2 and spec.get('role') != 'marksman':
            print('population: %s: the man at %s stands alone; nobody notices when he is killed' % (layout['name'], spec['at']))
        elif gap is not None and gap > SQUAD_GAP:
            raise SystemExit('%s: the garrison post at %s is %.0f m from the rest of squad %s; at most %d'
                             % (layout['name'], spec['at'], gap, names[k], SQUAD_GAP))
    return names


def holds(spec):
    """Does the man of this post stay there after an alarm?  (Gunners and marksmen do so by their role.)"""
    if spec.get('stay') not in (None, 'ambush'):
        raise SystemExit('a garrison post\'s "stay" is "ambush", not %r' % spec['stay'])
    return bool(spec.get('stay') or spec.get('strongpoint'))


def kit(faction, role, rng=None, number=0):
    """(weapon, magazine, scope) of a guard: the faction's for his role, else any of its weapons."""
    if role:
        found = faction.get('roles', {}).get(role)
        if not found:
            raise SystemExit('faction %s has no "roles": {"%s": ...}' % (faction['name'], role))
        return found['weapon'], found.get('magazine'), found.get('scope')
    weapon, magazine = faction['weapons'][rng.randrange(len(faction['weapons'])) if rng else
                                          number % len(faction['weapons'])]
    return weapon, magazine, None


def character_extras(spec, scope):
    """(skills to set, scope to fit) for a man of a fixed garrison."""
    skills = dict(ROLE_SKILLS.get(spec.get('role'), {}))
    if spec.get('lane'):                       # his own sight must reach as far as his lane, or he walks up
        skills['EYE'] = max(60, int(math.ceil((spec['lane'] - 55) * 4 / 10.0) * 10))
    return {'skills': skills, 'scope': scope}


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


def plan_for(data, name, fixed=None):
    """{type, faction, civilians, posts, patrol, spread} of a map, or None for nobody."""
    entry = data['maps'].get(name)
    if not entry:
        return None
    plan = {'civilians': 0, 'posts': 0, 'patrol': 0, 'faction': None}
    plan.update(data['types'][entry['type']])
    plan.update(entry)
    plan.setdefault('guards', plan['posts'] + plan['patrol'])
    if fixed is not None:                   # the layout's own posts: what stands from New Game on and what may come
        plan.update(guards=fixed['small'] + fixed['large'], patrol=0, patrols=0, reinforce=0)
    if not plan['faction']:
        plan['guards'] = plan['patrol'] = 0
    elif plan['faction'] not in data['factions']:
        raise SystemExit('%s: no faction called %s' % (name, plan['faction']))
    if plan['guards'] > (MOST_GUARDS if fixed is None else MOST_IN_GARRISON):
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


def players_men(lines):
    """Lines run for the player and everyone of the team who is on the map; local_int[1] is the one in turn.  Uses
    local_int[0], local_int[1] and local_obj[0]."""
    return (['for (local_int[0] = 0; !((local_int[0] > %s.MyTeam.size())); local_int[0]++) {' % quest.PLAYER,
             '    local_obj[0] = %s;' % quest.PLAYER,
             '    if ((local_int[0] > 0)) {', '        local_obj[0] = %s.MyTeam.get(local_int[0]);' % quest.PLAYER, '    };',
             '    if ((local_obj[0].Loaded == 1)) {', '        local_int[1] = local_obj[0].LocalID;']
            + ['        ' + line for line in lines] + ['    };', '};'])


def noticed_by(squads, fell, noticed):
    """Lines that set `noticed` to 1 when a living man of `squads` sees the one who just fell (`fell`, his number on the
    map), or has heard the player's squad in the last three seconds: the game's own hearing, so a silenced shot counts
    only within 10 m.  Needs four local numbers and one local object."""
    out = []
    for obj in squads:
        out += ['if ((((%s == 0) && (%s.Live == 1)) && (%s.Loaded == 1))) {' % (noticed, obj, obj),
                '    for (local_int[3] = 1; !((local_int[3] > %s.LocalIDList.size())); local_int[3]++) {' % obj,
                '        local_int[2] = %s.LocalIDList.get(local_int[3]);' % obj,
                '        if (!((local_int[2] == %s))) {' % fell,
                '            if ((CanSee(local_int[2], %s) == 1)) {' % fell,
                '                if (!((GetDistanceFromMonster(local_int[2], %s) > %d))) {' % (fell, SEEN_FALLING),
                '                    %s = 1;' % noticed, '                };', '            };']
        out += ['            ' + line for line in players_men([
            'if ((CanHear(local_int[2], local_int[1]) == 1)) {', '    %s = 1;' % noticed, '};'])]
        out += ['        };', '    };', '};']
    return out


def garrison_steps(module, data, short, sector, faction, key, talking, hostile, small, big, coming, hunt):
    """A fixed garrison: the large set's squads and the reinforcements wait off the map; the first time the squad
    walks in, its size decides whether they ever come.  small, big, coming: (object or its name, men, place, squad,
    role, whether he stays where he is) of every man; hunt: see hunting().

    Every man is a script group of his own, because the members of one group load at one place and share one character
    file.  That costs nothing: the program puts all men with the same enemies on one side, and sightings are shared
    inside a side, never inside a script group (docs/AI.md)."""
    side, base = SIDES[faction['side']]
    if side is None:
        side = side_object(module, data, key)
    extra = [(squad(module, man[0], base, talking, side, man[1], sector, man[2], False),) + man[1:] for man in big]
    newcomers = [(squad(module, man[0], base, talking, side, man[1], sector, man[2], False),) + man[1:] for man in coming]
    chosen = '%s.MkPopSet' % sector
    # one chain of friendships from one squad joins them all: BecomeFriend links a squad's friends with one another
    lead = small[0][0] if faction['side'] == 'bandits' and small else None
    module.initial.append('%s.add_attr(0, "MkPopSet", 0);' % sector)
    body = ['if (!((%s.Loaded == 1))) {' % sector, '    exit;', '};',
            'if (!((%s == 0))) {' % chosen, '    exit;', '};', '%s = 1;' % chosen] + [
            '%s.BecomeFriend(%s);' % (lead, man[0]) for man in small[1:] if lead] + [
            'if (!((%s.MyTeam.size() < %d))) {' % (quest.PLAYER, LARGE_TEAM), '    %s = 2;' % chosen]
    for obj, men, place, *_ in extra:
        body += ['    ' + line for line in bring_on(obj, men, place, sector, lead)]
        if hostile:
            body += ['    ' + line for line in quest.make_enemy(obj)]
    body.append('};')
    if hostile:
        for man in small:
            body += quest.make_enemy(man[0])
        body += turn_hostile(module, sector)
    step = module.phrase('MkPopSet_%s::Choose' % short, body).split(':')[0] + ']'
    # bit 0 of the number: asked again on every visit; the step itself answers only once
    module.initial.append('on_event^(-%d, event_expr((("\\"" + ("Sector loading finished " + %s.Name)) + "\\"")), '
                          'call %s(), 0);' % (module.event_id() + 1, sector, step))
    if hostile:
        alert_steps(module, short, sector, small + extra, newcomers, '%s == 2' % chosen, lead, hunt)
    elif newcomers:
        reinforce_steps(module, short, sector, [(man[0], man[2]) for man in small + extra],
                        [man[:3] for man in newcomers], only='%s == 2' % chosen, friend=lead)


def bring_on(obj, men, place, sector, friend=None):
    """Lines that put a group waiting off the map on it."""
    return ['%s.BecomeNeutral(%s);' % (obj, quest.PLAYER), '%s.Resurrect();' % obj, '%s.Count = %d;' % (obj, men),
            '%s.LocationInSector = %s;' % (obj, q(place)), '%s.MySector = %s;' % (obj, sector), '%s.LoadMe();' % obj,
            'List[1].add_unique(ref(%s));' % obj] + (['%s.BecomeFriend(%s);' % (friend, obj)] if friend else [])


def turn_hostile(module, sector):
    """Lines that make the enemies of make_enemy() real, all at once.  Now, which also works while the game is paused;
    again after a second of the clock on the wall (T0), and after five of play (T1), for men who were still loading.
    Not more often: each time the program forms its fighting groups anew and they forget what they were doing."""
    return ['%s.RebuildAttitudes();' % sector,
            'on_event^(-%d, (event_id("T0") + 1), %s.RebuildAttitudes(), 0);' % (module.event_id(), sector),
            'on_event^(-%d, (event_id("T1") + 5), %s.RebuildAttitudes(), 0);' % (module.event_id(), sector)]


def alert_steps(module, short, sector, men, newcomers, only, friend, hunt):
    """What the squads of a hostile garrison do for one another, and how they come for the player.  men, newcomers:
    (object, men, place, squad, role, stays) of every man; hunt: what hunting() made of the map and the settings.

    Nothing starts from an attack or a death as such, because those events do not tell a silenced shot from a loud one.
    It starts from the program's own senses, asked every LISTEN seconds:

      Listen   a man heard one of the player's squad from over LOUD_BEYOND metres, so it was a loud shot, or had one in
               plain view within "spot" metres twice running.
      Hit      a man was hit and is still alive a second later.
      Fell     somebody fell in view of another.
      Send     the first answer: the squad that heard or saw sends SENT riflemen to look.
      Call     the reinforcements, once a man is lost and the alarm is up.
      Hunt     from the alarm on, every "again" seconds: squads leave their posts one after another, nearest first, two
               men to a place, each squad from another side of where the player was last noticed (Spot).  After "quiet"
               seconds without a contact they comb the map along the hunting points, and never stop.  Gunners, marksmen,
               ambushers and the men of a strongpoint are ordered back to their places, until only "last" men are left
               or nothing was noticed for "come_out" seconds: then they come out too, and the last few go to the player.

    An order to walk waits whenever the program has something for the man to do, so it never stops him fighting; that is
    why it is given again and again."""
    attrs = ['MkPopRein', 'MkPopAlarm', 'MkPopLost', 'MkPopFell', 'MkPopSource', 'MkPopTeller', 'MkPopNear',
             'MkPopNoticed', 'MkPopSent', 'MkPopZone', 'MkPopQuiet', 'MkPopLeft', 'MkPopNext', 'MkPopLeg', 'MkPopSwept',
             'MkPopAllOut', 'MkPopHunting', 'MkPopSlot', 'MkPopAt', 'MkPopPush', 'MkPopSeen', 'MkPopContact', 'MkPopHit',
             'MkPopPicked', 'MkPopTell']
    everyone = men + newcomers
    teams = list(dict.fromkeys(man[3] for man in everyone))
    each = {word: ['MkPop%s%d' % (word, k + 1) for k in range(len(teams))] for word in ('Busy', 'Out', 'Men', 'Zone', 'Base')}
    busy = each['Busy']
    module.initial += ['%s.add_attr(0, "%s", 0);' % (sector, name) for name in attrs + sum(each.values(), [])]
    module.initial += ['%s.add_attr(1, "%s", %s);' % (sector, name, q(men[0][2]))
                       for name in ('MkPopSpotA', 'MkPopSpotB', 'MkPopLostAt', 'MkPopGoal')]

    def at(name):
        return '%s.%s' % (sector, name)
    members = {team: [man for man in everyone if man[3] == team] for team in teams}

    def alive(obj):
        return '((%s.Live == 1) && (%s.Loaded == 1))' % (obj, obj)

    def stays(man):
        return bool(man[5]) or man[4] in ('marksman', 'machinegunner')

    def timed(name, number, seconds):
        """(number of the step called name, the line that calls it again in so many seconds while the map is loaded)"""
        step = numbered(name)
        return step, ('on_event^(-%d, (event_id("T1") + %d), call Phrase^[%d](), 0, %d, event_expr((("\\"" + ("Sector " + '
                      '(%s.Name + " unloaded"))) + "\\"")));' % (number, seconds, step, number // 4, sector))

    def numbered(name):
        title = 'MkPopAlert_%s::%s' % (short, name)
        module.used[title] = module.fixed.get(title) or module.take('phrase')
        return module.used[title]

    def quiet_step(name, step, body, ints, objs=0):          # no line in the log: it runs all the time
        module.top.append('phrase %d "MkPopAlert_%s::%s" %s {\n%s\n}\n' % (
            step, short, name, quest.locals_header(ints, objs), '\n'.join('    ' + line for line in body)))

    def step(name, body, **kw):
        return module.phrase('MkPopAlert_%s::%s' % (short, name), body, **kw)

    hunt_id, listen_id = module.event_id(), module.event_id()     # the bits from 2 up are the id clear_event() takes
    hunt_step, hunt_timer = timed('Hunt', hunt_id, hunt['again'])
    listen_step, listen_timer = timed('Listen', listen_id, LISTEN)
    spots = hunt['points']                                       # [(place, x, y, z)], numbered from 1 in the script

    # --- the reinforcements
    call_step = None
    if newcomers:
        body = ['if (!((%s.Loaded == 1))) {' % sector, '    %s = 0;' % at('MkPopRein'), '    exit;', '};']
        for man in newcomers:
            body += bring_on(man[0], man[1], man[2], sector, friend) + quest.make_enemy(man[0])
        body += turn_hostile(module, sector)
        body.append('DisplayPhrase("Alarm", "More armed men are coming in from the edge of the area.");')
        body += ['%s.GotoPlace(%s);' % (man[0], at('MkPopLostAt')) for man in newcomers]
        for n, team in enumerate(teams):
            if any(man in newcomers for man in members[team]):
                body += ['%s = 1;' % at(each['Out'][n]), '%s = %s;' % (at(each['Zone'][n]), at('MkPopZone'))]
        arrive = step('Arrive', body).split(':')[0] + ']'
        call_step = step('Call', [
            'if (!((((%s == 0) && (%s.Loaded == 1)) && (((%s == 1) && (%s == 1)) && (%s))))) {'
            % (at('MkPopRein'), sector, at('MkPopAlarm'), at('MkPopLost'), only), '    exit;', '};',
            '%s = 1;' % at('MkPopRein'),
            'on_event^(-%d, (event_id("T1") + %d), call %s(), 0);' % (module.event_id(), REIN_DELAY, arrive)])

    # --- the squad nearest the shooter: where the first two go
    body = ['%s = 0;' % at('MkPopNear'), 'local_int[1] = 9999;']
    for n, team in enumerate(teams):
        for man in members[team]:
            body += ['if (%s) {' % alive(man[0]),
                     '    local_int[0] = GetDistanceFromMonster(%s.LocalIDList.get(1), %s);' % (man[0], at('MkPopSource')),
                     '    if ((local_int[0] < local_int[1])) {', '        local_int[1] = local_int[0];',
                     '        %s = %d;' % (at('MkPopNear'), n + 1), '    };', '};']
    body.append('switch (%s) {' % at('MkPopNear'))
    for n, team in enumerate(teams):
        places = [man[2] for man in members[team]]
        body += ['    when (%d) {' % (n + 1), '        %s = %s;' % (at('MkPopSpotA'), q(places[0])),
                 '        %s = %s;' % (at('MkPopSpotB'), q(places[-1])), '    }']
    nearest = step('Nearest', body + ['};'], ints=2)

    # --- the hunting point nearest to MkPopSource: Lua knows where a man stands, a script does not
    lua = (') if not m then return 0 end local x,y,z=m:GetPos() local b,n=1000000,0 for i,p in ipairs({%s}) do '
           'local d=(p[1]-x)*(p[1]-x)+(p[3]-z)*(p[3]-z)+4*(p[2]-y)*(p[2]-y) if d<b then b=d n=i end end return n'
           % ','.join('{%d,%d,%d}' % tuple(round(v) for v in p[1:]) for p in spots))
    if len(lua) > 3500:                                          # the game joins strings in a buffer of 4096
        raise SystemExit('%s: %d hunting points are too many' % (short, len(spots)))
    body = ['local_int[0] = 0;', 'local_int[0] = DoLua((%s + (%s + %s)));' % (q('local m=GetMonsterByID('), at('MkPopSource'), q(lua)),
            'if (((local_int[0] > 0) && (local_int[0] < %d))) {' % (len(spots) + 1), '    %s = local_int[0];' % at('MkPopZone'),
            '} else {', '    ' + quest.call(nearest), '    %s = 1;' % at('MkPopZone'), '    switch (%s) {' % at('MkPopNear')]
    for n, team in enumerate(teams):
        body += ['        when (%d) {' % (n + 1), '            %s = %d;' % (at('MkPopZone'), hunt['home'][team] + 1), '        }']
    body += ['    };', '};', '%s = 0;' % at('MkPopQuiet'), '%s = 0;' % at('MkPopSwept')]
    for n in range(len(teams)):
        body += ['if ((%s == 1)) {' % at(each['Out'][n]), '    %s = %s;' % (at(each['Zone'][n]), at('MkPopZone')), '};']
    spot = step('Spot', body, ints=1)

    def raise_alarm():
        return ['%s = 1;' % at('MkPopAlarm'), 'if ((%s == 0)) {' % at('MkPopHunting'), '    %s = 1;' % at('MkPopHunting'),
                '    %s = %d;' % (at('MkPopNext'), hunt['first']), '    %s = %d;' % (at('MkPopLeg'), hunt['leg']),
                '    ' + quest.call(spot), '    ' + hunt_timer, '};'] + ([quest.call(call_step)] if call_step else [])

    # --- a squad sends its men.  The first rifleman and everyone with a place to hold stay where they are
    send = {}
    for n, team in enumerate(teams):
        body = ['%s = 0;' % at('MkPopSent')]
        for man in [man for man in members[team] if not stays(man)][1:]:
            body += ['if ((%s && (%s < %d))) {' % (alive(man[0]), at('MkPopSent'), SENT),
                     '    local_int[0] = %s.LocalIDList.get(1);' % man[0],
                     '    if ((!((local_int[0] == %s)) && ((local_int[0] == %s) || (!((GetDistanceFromMonster(local_int[0], %s) > %d)) || '
                     '(CanSee(local_int[0], %s) == 1))))) {'
                     % (at('MkPopFell'), at('MkPopTeller'), at('MkPopTeller'), TOLD, at('MkPopTeller')),
                     '        %s++;' % at('MkPopSent'),
                     '        if ((%s == 1)) {' % at('MkPopSent'), '            GoToPlace(local_int[0], %s);' % at('MkPopSpotA'),
                     '        } else {', '            GoToPlace(local_int[0], %s);' % at('MkPopSpotB'), '        };',
                     '    };', '};']
        send[team] = step('Send%d' % (n + 1), body, ints=1)

    # --- hunting: how many are left, who goes next, which place, and the orders
    body = ['%s = 0;' % at('MkPopLeft')]
    for n, team in enumerate(teams):
        body.append('%s = 0;' % at(each['Men'][n]))
        for man in members[team]:
            body += ['if (%s) {' % alive(man[0]), '    %s++;' % at(each['Men'][n]), '    %s++;' % at('MkPopLeft'), '};']
    count = numbered('Count')
    quiet_step('Count', count, body, 0)

    def again(n):                                                # a squad's own hunting point is the one last noticed
        return ['%s = 1;' % at(each['Out'][n]), '%s = %s;' % (at(each['Zone'][n]), at('MkPopZone'))]
    body = ['%s = 0;' % at('MkPopPicked'), 'switch (%s) {' % at('MkPopZone')]
    for z in range(len(spots)):
        body.append('    when (%d) {' % (z + 1))
        for team in hunt['order'][z]:
            n = teams.index(team)
            if all(stays(man) for man in members[team]):         # a squad of holders only comes out at the very end
                continue
            body += ['        if (((%s == 0) && ((%s == 0) && (%s > 0)))) {' % (at('MkPopPicked'), at(each['Out'][n]), at(each['Men'][n])),
                     '            %s = %d;' % (at('MkPopPicked'), n + 1), '        };']
        body.append('    }')
    body += ['};', 'switch (%s) {' % at('MkPopPicked')]
    for n in range(len(teams)):
        body += ['    when (%d) {' % (n + 1)] + ['        ' + line for line in again(n)] + [
            '        %s = 1;' % at('MkPopTell'), '        ' + quest.LOG % ('hunt %s, squad %s leaves its post' % (short, teams[n])), '    }']
    release = numbered('Release')
    quiet_step('Release', release, body + ['};'], 0)

    goal = numbered('Goal')                                       # MkPopAt and MkPopSlot to the name of a place
    body = ['if ((%s > %d)) {' % (at('MkPopSlot'), WAYS - 1), '    %s = (%s - %d);' % (at('MkPopSlot'), at('MkPopSlot'), WAYS), '};',
            'switch (%s) {' % at('MkPopAt')]
    for z in range(len(spots)):
        body += ['    when (%d) {' % (z + 1), '        switch (%s) {' % at('MkPopSlot')]
        for slot, other in enumerate(hunt['around'][z]):
            body += ['            when (%d) {' % slot, '                %s = %s;' % (at('MkPopGoal'), q(spots[other][0])), '            }']
        body += ['        };', '    }']
    quiet_step('Goal', goal, body + ['};'], 0)

    def order(man, place):
        """Walk there.  Once in every leg, and only while nobody notices the player, what he had queued is dropped first:
        the program's looking about would otherwise keep the order waiting."""
        return ['local_int[0] = %s.LocalIDList.get(1);' % man[0], 'if ((%s == 1)) {' % at('MkPopPush'),
                '    ClearActions(local_int[0]);', '};', 'GoToPlace(local_int[0], %s);' % place]
    go, hold = {}, {}
    for n, team in enumerate(teams):
        hunters = [man for man in members[team] if not stays(man)]
        keepers = [man for man in members[team] if stays(man)]
        body = ['%s = %s;' % (at('MkPopAt'), at(each['Zone'][n]))]
        for pair, some in enumerate([hunters[k:k + 2] for k in range(0, len(hunters), 2)] + [keepers[k:k + 2] for k in range(0, len(keepers), 2)]):
            kept = some[0] in keepers
            lines = ['%s = (%s + %d);' % (at('MkPopSlot'), at(each['Base'][n]), pair % WAYS), 'call Phrase^[%d]();' % goal,
                     'if ((%s == 1)) {' % at('MkPopTell'), '    %s.WriteToLog((%s + %s));' % (quest.LOG.split('.WriteToLog')[0], q('mapkit : hunt %s, squad %s to ' % (short, team)), at('MkPopGoal')), '};']
            for man in some:
                lines += ['if (%s) {' % alive(man[0])] + ['    ' + line for line in order(man, at('MkPopGoal'))] + ['};']
            anyone = alive(some[0][0]) if len(some) == 1 else '(%s || %s)' % (alive(some[0][0]), alive(some[1][0]))
            if kept:
                anyone = '((%s == 1) && %s)' % (at('MkPopAllOut'), anyone)
            body += ['if (%s) {' % anyone] + ['    ' + line for line in lines] + ['};']
        go[team] = numbered('Go%d' % (n + 1))
        quiet_step('Go%d' % (n + 1), go[team], body, 1)
        if keepers:
            body = []
            for man in keepers:
                body += ['if (%s) {' % alive(man[0]), '    GoToPlace(%s.LocalIDList.get(1), %s);' % (man[0], q(man[2])), '};']
            hold[team] = numbered('Hold%d' % (n + 1))
            quiet_step('Hold%d' % (n + 1), hold[team], body, 0)

    def wrap(name, most):
        return ['if ((%s > %d)) {' % (name, most), '    %s = (%s - %d);' % (name, name, most), '};',
                'if ((%s < 1)) {' % name, '    %s = (%s + %d);' % (name, name, most), '};']
    last = step('ComeOut', ['%s = 1;' % at('MkPopAllOut'), '%s = 0;' % at('MkPopSwept'), '%s = 1;' % at('MkPopTell')] + sum((again(n) for n in range(len(teams))), []))
    N = len(spots)
    body = ['if (!((%s.Loaded == 1))) {' % sector, '    exit;', '};', hunt_timer, 'call Phrase^[%d]();' % count,
            'if ((%s == 0)) {' % at('MkPopLeft'), '    exit;', '};',
            '%s = (%s + %d);' % (at('MkPopQuiet'), at('MkPopQuiet'), hunt['again']),
            '%s = (%s - %d);' % (at('MkPopNext'), at('MkPopNext'), hunt['again']),
            '%s = (%s - %d);' % (at('MkPopLeg'), at('MkPopLeg'), hunt['again']), '%s = 0;' % at('MkPopPush'), '%s = 0;' % at('MkPopTell'),
            # few left, or nothing noticed for long: those who hold a place come out as well
            'if ((%s == 0)) {' % at('MkPopAllOut'),
            '    if ((!((%s > %d)) || (%s > %d))) {' % (at('MkPopLeft'), hunt['last'], at('MkPopQuiet'), hunt['come_out']),
            '        ' + quest.call(last), '    };', '};',
            # and the very last go to where the player is
            'if ((!((%s > %d)) && (%s.Loaded == 1))) {' % (at('MkPopLeft'), hunt['last'], quest.PLAYER),
            '    %s = %s.LocalID;' % (at('MkPopSource'), quest.PLAYER), '    ' + quest.call(spot),
            '    %s = %d;' % (at('MkPopQuiet'), hunt['again']), '};',
            'if ((!((%s > 0)) && (%s == 0))) {' % (at('MkPopNext'), at('MkPopAllOut')),
            '    %s = %d;' % (at('MkPopNext'), hunt['stage']), '    call Phrase^[%d]();' % release, '};',
            'if ((!((%s < %d)) && (%s == 0))) {' % (at('MkPopQuiet'), hunt['quiet'], at('MkPopSwept')), '    %s = 1;' % at('MkPopSwept')]
    for n in range(len(teams)):                                  # the squads part, each its own way along the points
        name = at(each['Zone'][n])
        body += ['    ' + line for line in ['%s = (%s %s %d);' % (name, name, '-' if n % 2 else '+', n + 1)] + wrap(name, N)]
    body += ['};', 'if (!((%s > 0))) {' % at('MkPopLeg'), '    %s = %d;' % (at('MkPopLeg'), hunt['leg']), '    %s = 1;' % at('MkPopTell'),
             '    if ((%s > %d)) {' % (at('MkPopQuiet'), hunt['again']), '        %s = 1;' % at('MkPopPush'), '    };']
    for n in range(len(teams)):
        base, name = at(each['Base'][n]), at(each['Zone'][n])
        body += ['    %s++;' % base, '    if ((%s > %d)) {' % (base, WAYS - 1), '        %s = 0;' % base, '    };',
                 '    if ((%s == 1)) {' % at('MkPopSwept'), '        %s = (%s %s 1);' % (name, name, '-' if n % 2 else '+')]
        body += ['        ' + line for line in wrap(name, N)] + ['    };']
    body.append('};')
    for n, team in enumerate(teams):
        body += ['if (((%s == 1) && (%s > 0))) {' % (at(each['Out'][n]), at(each['Men'][n])), '    ' + 'call Phrase^[%d]();' % go[team], '};']
        if team in hold:
            body += ['if (((%s == 0) && (%s > 0))) {' % (at('MkPopAllOut'), at(each['Men'][n])), '    ' + 'call Phrase^[%d]();' % hold[team], '};']
    quiet_step('Hunt', hunt_step, body, 0)

    # --- hearing and seeing
    heard = {}
    for n, team in enumerate(teams):
        heard[team] = step('Heard%d' % (n + 1), [
            '%s = %d;' % (at(busy[n]), ALERT_LASTS // LISTEN)] + raise_alarm() + [
            quest.call(nearest), 'if (!((%s == %d))) {' % (at('MkPopNear'), n + 1), '    ' + quest.call(send[team]), '};'])
    look = []
    for n, team in enumerate(teams):
        for man in members[team]:
            look += ['if (%s) {' % alive(man[0]), '    local_int[2] = %s.LocalIDList.get(1);' % man[0],
                     '    local_int[4] = GetDistanceFromMonster(local_int[2], local_int[1]);',
                     '    if ((CanHear(local_int[2], local_int[1]) == 1)) {',
                     # before the alarm only a loud shot counts; after it a footstep or a reload gives him away too
                     '        if (((%s == 1) || (local_int[4] > %d))) {' % (at('MkPopAlarm'), LOUD_BEYOND),
                     '            %s = local_int[1];' % at('MkPopSource'), '            %s = local_int[2];' % at('MkPopTeller'),
                     '            %s = 1;' % at('MkPopContact'),
                     '            if (((%s == 0) && (local_int[4] > %d))) {' % (at(busy[n]), LOUD_BEYOND),
                     '                ' + quest.call(heard[team]), '            };', '        };', '    };',
                     '    if (((local_int[3] == 0) && !((local_int[4] > %d)))) {' % hunt['spot'],
                     '        if ((CanSee(local_int[2], local_int[1]) == 1)) {', '            local_int[3] = local_int[1];',
                     '        };', '    };', '};']
    body = ['if (!((%s.Loaded == 1))) {' % sector, '    exit;', '};', listen_timer, 'local_int[3] = 0;', '%s = 0;' % at('MkPopContact')]
    for name in busy:
        body += ['if ((%s > 0)) {' % at(name), '    %s--;' % at(name), '};']
    body += players_men(look)
    body += ['if ((local_int[3] > 0)) {', '    %s++;' % at('MkPopSeen'), '} else {', '    %s = 0;' % at('MkPopSeen'), '};',
             'if ((%s > 1)) {' % at('MkPopSeen'), '    %s = local_int[3];' % at('MkPopSource'), '    %s = 1;' % at('MkPopContact'), '};',
             'if ((%s == 1)) {' % at('MkPopContact'), '    if ((%s == 0)) {' % at('MkPopHunting')]
    noticed = step('Noticed', raise_alarm())
    body += ['        ' + quest.call(noticed), '    } else {',
             # once between two rounds of orders is enough
             '        if ((%s > 0)) {' % at('MkPopQuiet'), '            ' + quest.call(spot), '        };', '    };', '};']
    quiet_step('Listen', listen_step, body, 5, 1)
    start = step('Start', ['clear_event(%d);' % (listen_id // 4), 'clear_event(%d);' % (hunt_id // 4)]
                 + ['%s = 0;' % at(name) for name in busy + ['MkPopHunting', 'MkPopAllOut', 'MkPopSeen', 'MkPopSwept']]
                 + ['%s = %d;' % (at(name), 2 * k % WAYS) for k, name in enumerate(each['Base'])] + [listen_timer]
                 # men who were alarmed on an earlier visit, or in the saved game, are still looking
                 + ['if (((%s == 1) && (%s > 0))) {' % (at('MkPopAlarm'), at('MkPopZone')), '    %s = 1;' % at('MkPopHunting'),
                    '    ' + hunt_timer, '};'])
    module.initial.append('on_event^(-%d, event_expr((("\\"" + ("Sector loading finished " + %s.Name)) + "\\"")), '
                          'call %s(), 0);' % (module.event_id() + 1, sector, start.split(':')[0] + ']'))

    # --- hit and still alive: he knows.  A silenced shot that kills leaves nobody to tell
    body = []
    for man in everyone:
        body += ['if (%s) {' % alive(man[0]), '    if ((%s.LocalIDList.get(1) == %s)) {' % (man[0], at('MkPopHit')),
                 '        %s = 1;' % at('MkPopNoticed'), '    };', '};']
    lived = step('Lived', ['%s = 0;' % at('MkPopNoticed')] + body + [
        'if (((%s == 1) && (%s.Loaded == 1))) {' % (at('MkPopNoticed'), quest.PLAYER),
        '    %s = %s.LocalID;' % (at('MkPopSource'), quest.PLAYER)] + ['    ' + line for line in raise_alarm()] + [
        '    if ((%s > 0)) {' % at('MkPopQuiet'), '        ' + quest.call(spot), '    };', '};'])
    hit = numbered('Hit')
    body = ['if (!((%s.Loaded == 1))) {' % sector, '    exit;', '};', 'local_int[0] = Flag[0:EventIntParm1];', '%s = 0;' % at('MkPopHit')]
    for man in everyone:
        body += ['if (%s) {' % alive(man[0]), '    if ((%s.LocalIDList.get(1) == local_int[0])) {' % man[0],
                 '        %s = local_int[0];' % at('MkPopHit'), '        local_int[0] = 0;', '    };', '};']
    body += ['if ((%s > 0)) {' % at('MkPopHit'), '    on_event^(-%d, (event_id("T1") + 1), call %s(), 0);'
             % (module.event_id(), lived.split(':')[0] + ']'), '};']
    quiet_step('Hit', hit, body, 1)
    module.initial.append('on_event^(-%d, event_id("\\"AI Wounded\\""), call Phrase^[%d](), 0);' % (module.event_id() + 1, hit))

    # --- a man falls: who was looking?
    body = ['if (!((%s.Loaded == 1))) {' % sector, '    exit;', '};', '%s = 1;' % at('MkPopLost'),
            '%s = %s;' % (at('MkPopLostAt'), at('MkPopSpotA'))]
    for n, team in enumerate(teams):
        saw = step('Saw%d' % (n + 1), [
            '%s = %d;' % (at(busy[n]), ALERT_LASTS // LISTEN), '%s = %s;' % (at('MkPopSource'), at('MkPopFell'))]
            + raise_alarm() + ['if ((%s > 0)) {' % at('MkPopQuiet'), '    ' + quest.call(spot), '};'] + [
            '%s = %s;' % (at(name), at('MkPopLostAt')) for name in ('MkPopSpotA', 'MkPopSpotB')] + [quest.call(send[team])])
        for man in members[team]:
            body += ['if (((%s == 0) && %s)) {' % (at(busy[n]), alive(man[0])),
                     '    local_int[2] = %s.LocalIDList.get(1);' % man[0],
                     '    if ((!((local_int[2] == %s)) && (CanSee(local_int[2], %s) == 1))) {' % (at('MkPopFell'), at('MkPopFell')),
                     '        if (!((GetDistanceFromMonster(local_int[2], %s) > %d))) {' % (at('MkPopFell'), SEEN_FALLING),
                     '            %s = local_int[2];' % at('MkPopTeller'), '            ' + quest.call(saw), '        };', '    };', '};']
    if call_step:
        body.append(quest.call(call_step))
    fell = step('Fell', body, ints=3)
    for k, man in enumerate(everyone):
        one = step('Fell%d' % (k + 1), [
            '%s = Flag[0:EventIntParm1];' % at('MkPopFell'), '%s = %s;' % (at('MkPopSpotA'), q(man[2])), quest.call(fell)])
        # bit 0 of the number: a newcomer may be killed on a later visit than the first
        module.initial.append('on_event^(-%d, event_expr((("\\"" + ("Killed " + %s.ININame)) + "\\"")), call %s(), 0);'
                              % (module.event_id() + 1, man[0], one.split(':')[0] + ']'))


def reinforce_steps(module, short, sector, posts, newcomers, only=None, friend=None):
    """One map's reinforcements.  posts: [(guard squad, its place)]; newcomers: [(squad, men, place they come on)].
    A step for each post notes where the fight is, and one step, twenty seconds later, brings the others on.  A post
    lost without any other guard hearing the squad or seeing the last man fall calls nobody."""
    module.initial += ['%s.add_attr(0, "%s", 0);' % (sector, n) for n in ('MkPopRein', 'MkPopAt')]
    called, at = '%s.MkPopRein' % sector, '%s.MkPopAt' % sector
    body = ['if (!((%s.Loaded == 1))) {' % sector, '    %s = 0;' % called, '    exit;', '};']
    for obj, men, place in newcomers:
        body += ['%s.BecomeNeutral(%s);' % (obj, quest.PLAYER), '%s.Resurrect();' % obj, '%s.Count = %d;' % (obj, men),
                 '%s.LocationInSector = %s;' % (obj, q(place)), '%s.MySector = %s;' % (obj, sector),
                 '%s.LoadMe();' % obj] + (['%s.BecomeFriend(%s);' % (friend, obj)] if friend else [])
        body += quest.attack(module, obj)
    body.append('DisplayPhrase("Alarm", "More armed men are coming in from the edge of the area.");')
    for k, (_, place) in enumerate(posts):
        body += ['if ((%s == %d)) {' % (at, k)]
        body += ['    %s.GotoPlace(%s);' % (obj, q(place)) for obj, _, _ in newcomers] + ['};']
    arrive = module.phrase('MkPopRein_%s::Arrive' % short, body).split(':')[0] + ']'
    module.initial += ['%s.add_attr(0, "%s", 0);' % (sector, n) for n in ('MkPopFell', 'MkPopNoticed')]
    fell, noticed = '%s.MkPopFell' % sector, '%s.MkPopNoticed' % sector
    witness = module.phrase('MkPopRein_%s::Witness' % short,
                            ['%s = 0;' % noticed] + noticed_by([obj for obj, _ in posts], fell, noticed), ints=4, objs=1)
    for k, (obj, _) in enumerate(posts):
        alarm = module.phrase('MkPopRein_%s::Alarm%d' % (short, k + 1), [
            'if (!(((%s == 0) && (%s.Loaded == 1)%s))) {' % (called, sector, ' && (%s)' % only if only else ''),
            '    exit;', '};', '%s = Flag[0:EventIntParm1];' % fell, quest.call(witness),
            'if ((%s == 0)) {' % noticed, '    exit;', '};', '%s = 1;' % called,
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
    # the number the step had in the last install, if it was there: taking the next free one instead made the timer call
    # somebody else's step, and nobody ever roamed
    step = 'Phrase^[%d]' % module.fixed.get('MkPopRoam_%s::Move' % short, module.next['phrase'])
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
    sets = []                                                    # fixed garrisons: after the reinforcements
    for layout in layouts:
        name = layout['name']
        fixed = garrison_counts(layout) if layout.get('garrison') else None
        plan, where = plan_for(data, name, fixed), sector_of(game, layout)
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
        carry = []                                               # (key, men, squad, role, gun) for loadouts.py
        small, big = [], []                                      # a fixed garrison's men
        teams = garrison_squads(layout) if fixed is not None else []
        teams = {id(spec): team for spec, team in zip(layout['garrison']['posts'], teams)} if teams else {}
        rng = random.Random(name + ' looks')
        if posts or routes:
            faction = data['factions'][plan['faction']]
            side, base = SIDES[faction['side']]
            if side is None:
                side = side_object(module, data, plan['faction'])
            talking = methods('MkPop_' + plan['faction'], faction['lines'])

            def guard(number, count, at, spec=None):
                key = 'MkPop_%s_g%02d' % (short, number)
                later = bool(spec) and spec['set'] == 'large'
                obj = None
                if not later:
                    obj = squad(module, key, base, talking, side, count, sector, at)
                role = spec and spec.get('role')
                weapon, magazine, scope = kit(faction, role, rng)
                carry.append((key, count, teams[id(spec)] if spec else 'post %d' % ((number - 1) // 3), role,
                              (weapon, magazine, scope)))
                npcs.append((key, faction['name'], 'Bandits/Regular', rng.choice(faction['models']), weapon, magazine)
                            + ((character_extras(spec, scope),) if spec else ()))
                if spec and later:
                    big.append((key, count, at, teams[id(spec)], role, holds(spec)))
                elif spec:
                    small.append((obj, count, at, teams[id(spec)], role, holds(spec)))

            for k, post in enumerate(posts):
                pos, look, men, why = post[:4]
                at = '%s_g%02d' % (PREFIX, k + 1)
                spots.append((at, pos, look))
                guard(k + 1, men, at, post[4] if fixed is not None else None)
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
        if fixed is not None and (posts or routes):
            more = fixed['rein']
            coming = []                                          # the reinforcements: name, men, place, squad, role
            rein_specs = [p for p in layout['garrison']['posts'] if p['set'] == 'rein']
            for k, (spec, place) in enumerate(zip(rein_specs, entry_points)):
                key = 'MkPop_%s_r%02d' % (short, k + 1)
                weapon, magazine, scope = kit(faction, spec.get('role'), rng)
                carry.append((key, int(spec.get('men', 1)), teams[id(spec)], spec.get('role'), (weapon, magazine, scope)))
                npcs.append((key, faction['name'], 'Bandits/Regular', faction['models'][k % len(faction['models'])],
                             weapon, magazine, character_extras(spec, scope)))
                coming.append((key, int(spec.get('men', 1)), place, teams[id(spec)], spec.get('role'), holds(spec)))
            sets.append((short, sector, faction, plan['faction'], bool(plan.get('hostile')), small, big, coming, ground['hunt']))
        elif more:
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
                carry.append(('MkPop_%s_r%02d' % (short, k + 1), min(REIN_SQUAD, more - k * REIN_SQUAD), None, None,
                              (weapon, magazine, None)))
                npcs.append(('MkPop_%s_r%02d' % (short, k + 1), faction['name'], 'Bandits/Regular',
                             faction['models'][k % len(faction['models'])], weapon, magazine))
        if moves:
            squads = [t for t in module.top if t.startswith('Object^[') and ':MkPop_%s_c' % short in t]
            squads = [t.strip().rstrip(';') for t in squads]
            roams.append((bool(plan.get('late')), short, sector,
                          [(squads[who // TOWN_GROUP], who % TOWN_GROUP + 1, place) for who, place in moves]))
        table = plan.get('loadout') or (data['factions'][plan['faction']].get('loadout') if carry else None)
        STATE['maps'][name] = {'kits': loadouts.assign(carry, table) if table else {},
                               'stem': stem, 'record': record, 'spots': spots, 'npcs': npcs, 'reasons': reasons,
                               'routes': [nodes for nodes, _ in routes], 'places': places + ground['extra'], 'roamers': len({who for who, _ in moves}),
                               'shops': sum(1 for p in places if p[0].startswith(PREFIX + '_in_')),
                               'guards': sum(reasons.values()), 'civilians': len(people), 'reinforcements': more,
                               'type': plan['type'], 'faction': plan['faction'],
                               'sets': None if fixed is None else (fixed['small'], plan['guards'] + fixed['rein'])}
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
        for short, sector, faction, key, hostile, small, big, coming, hunt in sets:
            garrison_steps(module, data, short, sector, faction, key, methods('MkPop_' + key, faction['lines']),
                           hostile, small, big, coming, hunt)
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
        if m.get('sets'):
            print('population:     fixed garrison: %d for a squad of 1 to 3, %d for 4 or more' % m['sets'])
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


def armed(stock, weapon, magazine, scope=None):
    """The loaded weapon, with its scope: a copy of the game's that has one already, else one fitted to a bare copy."""
    if not scope:
        return stock.item(weapon, magazine)
    fitted = [b for b in stock.blocks.get(weapon, []) if '"%s"' % scope in b
              and (not magazine or '"%s"' % magazine in b)]
    if fitted:
        best = max(fitted, key=lambda b: (sum(int(b[k + 1]) for k, t in enumerate(b) if t == 'RoundsLeft'), -len(b)))
        return inv.Item(list(best)).at(0, 0)
    return stock.item(weapon, magazine, addons=[scope])


def with_skills(text, skills):
    import re
    for skill, value in (skills or {}).items():
        text, done = re.subn((r'(?m)^(%s\s+)\d+' % skill).encode(), lambda m: m[1] + str(value).encode(), text)
        if done != 1:
            raise SystemExit('the character template has no %s skill' % skill)
    return text


def character_files(game, name):
    m = STATE['maps'].get(name)
    if not m:
        return {}
    stock = STATE.setdefault('stock', inv.Stock(game))
    out = {'Data/InventoryINI/%s' % UNARMED: stock.build({})}
    with zipfile.ZipFile(os.path.join(game, 'Data', 'HardLife.zip')) as z:
        names = {n.upper(): n for n in z.namelist()}
        for key, who, template, model, weapon, magazine, *more in m['npcs']:
            more = more[0] if more else {}
            carried = UNARMED
            if key in m['kits']:
                carried, made = loadouts.file(stock, m['kits'][key])
                out['Data/InventoryINI/%s' % carried] = made
            elif weapon:
                carried = key + '.inv'
                worn = {inv.HANDS: armed(stock, weapon, magazine, more.get('scope'))}
                if magazine:
                    worn[inv.LEG_LEFT] = stock.item(magazine)
                out['Data/InventoryINI/%s' % carried] = stock.build(worn)
            text = actor(template, who, model, carried, z, names)
            out['Data/ActorsINI/%s.ini' % key] = with_skills(text, more.get('skills'))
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
