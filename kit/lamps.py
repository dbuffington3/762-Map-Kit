"""Lamps for a map whose layout lists few or none, so it is not black at night, lit to suit the kind of place.

Every lamp has something to be seen: a lantern over a door, or a post.  A layout picks a style with
"lamp_style" (see STYLES), or turns this off with "auto_lamps": false.
"""
import math
import random

import numpy as np

import assets
import geom

LIT = 'obj_misc@mku_lamp_lit'  # the glowing glass of every lamp (urban_textures 'lamp_lit'): where light comes from

WARM = [255, 230, 210]          # bulbs in houses (the game's rooms: 255 230 230)
STREET = [254, 224, 144]        # the game's street posts
COLD = [220, 232, 245]          # yard and security floods
BULB = 'obj_misc@mku_lamp_bulb'   # festoon bulbs: many to a light
HALLS = {'market_roof': (100.0, 90.0), 'market_hall': (16.0, 40.0)}     # roofed, open-sided: (w, d) by default
STRING = (13.0, 12.0, 0.75)     # a festoon's light: metres between lights, range, strength
PASSAGE = 1.2                   # metres kept free between a lamp post and anything solid
AWAY = 3.0                      # and between a post and a place people are put
REACH = 6.0                     # a layout's lamp this near a lamp head moves into it
ENOUGH = 10                     # a layout with at least this many lamps of its own is left alone
MOST = 320                      # the game's own towns have 190 to 354, its camps 6 to 60
# A street post's light as the shipped towns have it: a cone straight down (angles from the axis: full inside THETA,
# nothing past PHI), so a pool under each post and no light up the walls above it.
POST = (30.0, 2.0)              # range, strength
FLOOD = (26.0, 1.8)             # a yard flood is not a street post: it lights all round, to light a wide yard
PHI, THETA = 1.047198, 0.130900
POST_HEIGHT = 5.5               # of the kit's own road posts (the lantern hangs about 0.45 m lower)
UNLIT_POLES = ('rural', 'derelict')     # wild places and ruins: the moon only; their utility poles are dead
ROOM = (2.4, 8.0, 2.0)          # a room lamp: height, range, strength; no fitting, as the game has none
APART = 5.5                     # metres of floor to a room lamp
DARK_HOUSES = 0.3               # share of buildings with no light indoors

# door: (metres between lamps, range, strength, share of doors left dark)
# road: (metres between posts along each road, range, strength) or None
# yard: (metres between tall floods in open ground, range, strength) or None
STYLES = {
    'city':       {'door': (16, 8.0, 0.9, 0.2), 'road': (22, *POST), 'yard': None},
    'barrio':     {'door': (11, 6.0, 0.7, 0.35), 'road': (50, *POST), 'yard': None},
    'industrial': {'door': (32, 8.0, 0.8, 0.3), 'road': None, 'yard': (40, *FLOOD)},
    'military':   {'door': (22, 8.0, 0.8, 0.2), 'road': (28, *POST), 'yard': (46, *FLOOD)},
    'road':       {'door': (18, 7.0, 0.8, 0.25), 'road': (24, *POST), 'yard': None},
    'rural':      {'door': (22, 6.5, 0.7, 0.35), 'road': None, 'yard': None},
    'derelict':   {'door': (34, 6.0, 0.6, 0.85), 'road': None, 'yard': None},
}

NAMES = {
    'city': 'arches arena blank_plaza boulevard cathedral downtown hospital hotels market ministry monument oldstation '
            'school stadium university riverside canal villas u01 u02 u04 u07 u08 u09 u11 u16 u17 u20 u21 u28 u33 '
            'u36 u38 u44 u45',
    'barrio': 'blocks steps slums ravine u03 u10 u13 u14 u22 u25 u37 u39',
    'industrial': 'airfield brewery busdepot factory fishdocks harbor northpier oiltanks sugarmill garages mines '
                  'u05 u06 u12 u19 u23 u24 u31 u32 u34 u42',
    'military': 'barracks prison fortress tower borderpost dam u18 u26 u30 u43 u46 u47',
    'road': 'mile14 u41',
    'rural': 'antennahill brokenbridge cemetery deaddrop deadlite ford gorge lighthouse mangroves terraces quarry '
             'sawmill village mission u27 u29 u48 u49',
    'derelict': 'ruins quaketown buildingsite u15 u35 u40',
}


def style_of(layout):
    name = layout['name'][3:] if layout['name'].startswith('mk_') else layout['name']
    found = [style for style, names in NAMES.items() if name in names.split()]
    return layout.get('lamp_style') or (found[0] if found else 'barrio')


def moon_of(layout):
    """Strength of the moon in the light maps: a full moon everywhere.  How bright and what colour that looks is
    the game's own night setting (see kit/moonlight.py)."""
    return 354          # flat ground comes out at 255, all a light map holds (a shadow is 0)


def darken(layout):
    """Before the layout is built: dead poles where the night belongs to the moon.  "pole_lamps": true keeps them."""
    if style_of(layout) not in UNLIT_POLES or layout.get('pole_lamps'):
        return
    for item in layout.get('place', []) + layout.get('rows', []):
        if item.get('asset') == 'utility_pole':
            item['options'] = dict(item.get('options', {}), lit=False)
    for group in layout.get('scatter', []):
        if group.get('assets') == ['utility_pole']:
            group['options'] = dict(group.get('options', {}), lit=False)


def post_heads(placed):
    """The lit lamp heads that are on street posts."""
    return _heads_of(p for p in placed if p.post)


def heads(meshes):
    """The lamp heads in these meshes of lit glass: (x, y, z) of the middle of each.  Lanterns one above or
    beside another on a single post (within 0.9 m) count once, as the highest of them."""
    boxes = []
    for mesh in meshes:
        for face in mesh.faces:
            pts = [mesh.verts[i] for i in face]
            box = [[min(c) for c in zip(*pts)], [max(c) for c in zip(*pts)]]
            for other in [o for o in boxes if math.hypot(*(max(0.0, a - d, c - b) for a, b, c, d
                                                            in zip(box[0], box[1], o[0], o[1]))) < 0.1]:
                boxes.remove(other)
                box = [list(map(min, box[0], other[0])), list(map(max, box[1], other[1]))]
            boxes.append(box)
    found = []
    for lo, hi in sorted(boxes, key=lambda b: -b[1][1]):
        x, y, z = ((a + b) / 2 for a, b in zip(lo, hi))
        if not any(math.dist((x, z), (a, c)) < 0.9 and abs(y - b) < 1.0 for a, b, c in found):
            found.append((x, y, z))
    return found


def _heads_of(pieces):
    return heads(mesh for p in pieces for (texture, _, _), mesh in p.meshes.items() if texture == LIT)


def lights(entries, records, ground, posts=()):
    """Where the light of a built map comes from: [(x, y, z, range, colour, intensity, spot)] in map coordinates.
    spot: a cone straight down, for every light in one of the street post heads given in posts.

    An entry of a layout's "lamps" with a lamp head near it moves into that head; one with none (a fire, a
    hall's ceiling light) stays where it says.  Every other lit head then gives a light of its own."""
    free = heads(r['shape'] for r in records if r['texture'] == LIT)
    at = [(item['at'][0], ground.height(*item['at']) + item.get('height', 2.4), item['at'][1]) for item in entries]
    pairs = sorted((math.dist((a[0], a[2]), (h[0], h[2])), n, k)          # nearest first, each head once
                   for n, (item, a) in enumerate(zip(entries, at))
                   if item.get('height', 2.4) >= 1.5 and not item.get('fixed')    # lower: a fire; fixed: indoors
                   for k, h in enumerate(free) if abs(h[1] - a[1]) <= 2.5)
    moved, used = {}, set()
    for gone, n, k in pairs:
        if gone <= REACH and n not in moved and k not in used:
            moved[n] = free[k]
            used.add(k)
    out = [moved.get(n, a) + (item.get('range', 8.0), item.get('colour', WARM), item.get('intensity', 1.5))
           for n, (item, a) in enumerate(zip(entries, at))]
    free = [h for k, h in enumerate(free) if k not in used]
    spacing, reach, strength = STRING                      # festoons: a few soft lights along the strings
    bulbs = sorted((tuple(sum(mesh.verts[i][k] for i in face) / 3 for k in range(3))
                    for mesh in (r['shape'] for r in records if r['texture'] == BULB) for face in mesh.faces),
                   key=lambda b: (round(b[2]), b[0]))
    strung = []
    for x, y, z in bulbs:
        if len(out) < MOST and all(math.dist((x, z), s) >= spacing for s in strung):
            strung.append((x, z))
            out.append((x, y, z, reach, WARM, strength))
    for x, y, z in free:
        if len(out) >= MOST:
            print('lamps: %d lamp heads glow but give no light (a map is held to %d lamps)'
                  % (len(free) - (len(out) - len(entries) - len(strung)), MOST))
            break
        tall = y - ground.height(x, z) >= 3.0
        out.append((x, y, z, 11.0 if tall else 7.0, STREET if tall else WARM, 0.9 if tall else 0.7))

    def on_post(x, y, z):
        return y - ground.height(x, z) >= 3.0 and any(
            math.hypot(x - a, z - c) < 0.1 and abs(y - b) < 0.1 for a, b, c in posts)

    for n, (x, y, z, reach, colour, power) in enumerate(out):
        item = entries[n] if n < len(entries) else {}
        spot = not item.get('flood') and on_post(x, y, z)
        if spot:                        # as the shipped towns light their streets, whatever the layout asked for
            (reach, power), colour = POST, item.get('colour', STREET)
        out[n] = (x, y, z, reach, colour, power, spot)
    return out


def _busy(layout, half):
    """The places a layout puts people: its start, ways in and out, quest and battle places, patrol points."""
    found = [layout.get('start', (0, 0))]
    found += layout.get('entries', [[0, -half + 4], [half - 4, 0], [0, half - 4], [-half + 4, 0]])

    def look(item):
        if isinstance(item, (list, tuple)) and len(item) >= 2 and all(isinstance(v, (int, float)) for v in item[:2]):
            found.append(item[:2])
        elif isinstance(item, (list, tuple, dict)):
            for inner in item.values() if isinstance(item, dict) else item:
                look(inner)
    for part in (layout.get('exits'), layout.get('game', {}).get('places'), layout.get('map_places'),
                 layout.get('battle_places'), layout.get('patrols')):
        look(part)
    return found


def festoons(layout, ground):
    """Strings of bulbs under the roofed, open-sided halls of a layout, where no door or road puts a lamp."""
    out = []
    for item in layout.get('place', []):
        if item['asset'] not in HALLS or not layout.get('festoons', True):
            continue
        options = item.get('options', {})
        w, d = (options.get(k, v) for k, v in zip('wd', HALLS[item['asset']]))
        roof = item['asset'] == 'market_roof'
        step = options.get('bay', 10.0) if roof else 5.0
        nx = max(1, round((w - 0.6) / step)) if roof else 1       # a market hall's string crosses its whole width
        nz = max(1, round((d - 0.6) / step))
        hall = geom.Piece()
        for j in range(nz + 1) if roof else range(1, nz, 2):
            z = -d / 2 + 0.3 + j * (d - 0.6) / nz
            for i in range(nx):
                span = (w - 0.6) / nx
                string = assets.ASSETS['festoon'](None, length=span, high=4.3 if roof else 3.9)
                for key, mesh in string.place(-w / 2 + 0.3 + (i + 0.5) * span, 0.0, z, 0.0).meshes.items():
                    m = hall.mesh(*key)
                    base = len(m.verts)
                    m.verts += mesh.verts
                    m.uvs += mesh.uvs
                    m.faces += [tuple(k + base for k in face) for face in mesh.faces]
        x, z = item['at']
        out.append(hall.place(x, ground.height(x, z), z, math.radians(item.get('yaw', 0))))
    return out


def _within(x, z, boxes):
    return any(a < x < c and b < z < d for a, b, c, d in boxes)


def rooms(layout, ground, placed):
    """Lamps inside the enterable buildings: most are lit, some dark; a house gets a switch by its street door."""
    if not layout.get('room_lamps', style_of(layout) != 'derelict'):
        return []
    rng = random.Random(layout.get('seed', 1) + 11)
    out, number = [], 0
    for piece in placed:
        if not piece.building:
            continue
        number += 1                                     # the number build.records() gives this building
        if piece.hollow or not piece.footprint or rng.random() < DARK_HOUSES:
            continue
        x0, z0, x1, z1 = piece.footprint
        nx, nz = max(1, round((x1 - x0) / APART)), max(1, round((z1 - z0) / APART))
        switch = None
        if getattr(piece, 'home', False):                # shops and public buildings stay on: no switch
            street = [d for d in piece.doors if min(d[0] - x0, x1 - d[0], d[1] - z0, z1 - d[1]) < 0.4]
            if street:
                x, z, out_x, out_z = street[0]
                sx, sz = x - out_x * 0.17 + out_z * 0.95, z - out_z * 0.17 - out_x * 0.95     # beside the frame
                switch = (number, sx, ground.height(sx, sz) + 1.34, sz, out_x, out_z)
        for i in range(nx):
            for j in range(nz):
                out.append({'at': [x0 + (i + 0.5) * (x1 - x0) / nx, z0 + (j + 0.5) * (z1 - z0) / nz],
                            'height': ROOM[0], 'range': ROOM[1], 'intensity': ROOM[2], 'colour': WARM,
                            'fixed': True, 'switch': switch})
    return out[:MOST // 2]


def _wall_spot(piece, x, z, out_x, out_z, y=2.7):
    """(x, z) on the front of this doorway's wall where a lantern at height y has wall behind it: the door's own
    middle when there is wall over the door, else the nearest stretch beside the opening (a hangar's or a shed's
    big doorway stands open higher than a lantern hangs), else None."""
    ax, az = out_z, -out_x                                      # along the wall
    tris = []
    for (_, _, kind), mesh in piece.meshes.items():
        if kind not in ('solid', 'trim') or not mesh.faces:
            continue
        v = np.asarray(mesh.verts, float)
        t = v[np.asarray(mesh.faces, int)]                      # faces x 3 corners x (x, y, z)
        off = (t[:, :, 0] - x) * out_x + (t[:, :, 2] - z) * out_z
        flat = np.all(np.abs(off) < 0.45, axis=1)               # lying in the wall
        u = (t[flat][:, :, 0] - x) * ax + (t[flat][:, :, 2] - z) * az
        tris.append(np.stack([u, t[flat][:, :, 1] - piece_floor(piece)], axis=2))
    if not tris:
        return None
    tris = np.concatenate(tris)

    def backed(u):
        a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
        q = np.array((u, y))
        side = lambda i, j: (j[:, 0] - i[:, 0]) * (q[1] - i[:, 1]) - (j[:, 1] - i[:, 1]) * (q[0] - i[:, 0])
        s1, s2, s3 = side(a, b), side(b, c), side(c, a)
        area = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
        inside = ((s1 >= -1e-9) & (s2 >= -1e-9) & (s3 >= -1e-9)) | ((s1 <= 1e-9) & (s2 <= 1e-9) & (s3 <= 1e-9))
        return bool(np.any(inside & (np.abs(area) > 1e-6)))

    if backed(0.0):
        return x, z
    for k in range(2, 49):
        for u in (k * 0.25, -k * 0.25):
            if backed(u - 0.3) and backed(u) and backed(u + 0.3):
                return x + ax * u, z + az * u
    return None


def piece_floor(piece):
    """The height a placed piece stands at: the lowest of its walls' corners."""
    return min((min(v[1] for v in m.verts) for (_, _, k), m in piece.meshes.items() if k == 'solid' and m.verts),
               default=0.0)


def add(layout, ground, placed):
    """(pieces to place, entries for the layout's "lamps")."""
    own = layout.get('lamps', [])
    if layout.get('e5'):
        return [], []
    half = ground.half
    style = STYLES[style_of(layout)]
    rng = random.Random(layout.get('seed', 1) + 5)
    pieces, lamps = [], []
    lit = [(item['at'][0], item['at'][1]) for item in own]
    lit += [(x, z) for x, _, z in _heads_of(placed)]        # lamp props the layout stands there itself

    def near(x, z, reach):
        return any((x - a) ** 2 + (z - b) ** 2 < reach * reach for a, b in lit)

    taken = [p.footprint for p in placed if p.building]
    taken += [(s.cx - s.reach(), s.cz - s.reach(), s.cx + s.reach(), s.cz + s.reach())
              for p in placed if not p.building for s in p.solids]

    busy = _busy(layout, half)

    def clear(x, z, keep):
        if any(x0 - 1 < x < x1 + 1 and z0 - 1 < z < z1 + 1 for x0, z0, x1, z1 in layout.get('no_posts', [])):
            return False                # runways, taxiways, aprons: nothing stands on them
        keep = max(keep, PASSAGE)       # a post must not close a narrow way, nor stand where people are put
        return max(abs(x), abs(z)) < half - 2 and all(math.dist((x, z), at) > AWAY for at in busy) and not any(
            a - keep < x < c + keep and b - keep < z < d + keep for a, b, c, d in taken)

    pieces += festoons(layout, ground)
    stood = [(x, z) for x, _, z in _heads_of(placed)]
    for item in own:                # a street lamp's height with no lamp anywhere near: stand the post it shines from
        x, z = item['at']
        tall = item.get('height', 2.4)
        if not 3.0 <= tall <= 6.0 or any(math.dist((x, z), s) <= REACH for s in stood):
            continue
        for r, a in [(0.0, 0.0)] + [(r, k * math.tau / 8) for r in (1.5, 3.0) for k in range(8)]:     # a free spot
            px, pz = x + r * math.cos(a), z + r * math.sin(a)
            if clear(px, pz, 0.5):
                lamp = assets.ASSETS['street_lamp'](rng, height=tall * 4.76 / 4.08)
                pieces.append(lamp.place(px, ground.height(px, pz), pz, 0.0))
                stood.append((px, pz))
                break
    indoors = rooms(layout, ground, placed)
    if len(own) >= ENOUGH or not layout.get('auto_lamps', True):
        return pieces, indoors

    def post(x, z, tall, reach, strength, colour, flood=False):
        pieces.append(assets.ASSETS['street_lamp'](rng, height=tall).place(x, ground.height(x, z), z,
                                                                           rng.uniform(0, math.tau)))
        lit.append((x, z))
        lamps.append({'at': [x, z], 'height': tall - 0.45, 'range': reach,           # lights() puts it in the head
                      'intensity': strength, 'colour': colour, 'flood': flood})

    if style['road']:                                       # posts beside the roads, one side then the other
        spacing, reach, strength = style['road']
        side, gone = 1, spacing / 2
        for road in layout.get('roads', []):
            for (ax, az), (bx, bz) in zip(road['points'], road['points'][1:]):
                length = math.dist((ax, az), (bx, bz))
                while gone <= length and length:
                    out = road.get('width', 3.0) / 2 + 0.7
                    nx, nz = (bz - az) / length, -(bx - ax) / length
                    for s in (side, -side):
                        x = ax + (bx - ax) * gone / length + nx * out * s
                        z = az + (bz - az) * gone / length + nz * out * s
                        if len(lit) < MOST and clear(x, z, 0.5) and not near(x, z, spacing * 0.7):
                            post(x, z, POST_HEIGHT, reach, strength, STREET)
                            break
                    side, gone = -side, gone + spacing
                gone -= length

    if style['yard']:                                       # a few tall floods over open ground
        spacing, reach, strength = style['yard']
        count = int((half * 2 - 8) // 6)
        spots = [(-half + 4 + i * 6, -half + 4 + j * 6) for i in range(count + 1) for j in range(count + 1)]
        rng.shuffle(spots)
        for x, z in spots:
            if len(lit) < MOST and clear(x, z, 2.0) and not near(x, z, spacing):
                post(x, z, 7.0, reach, strength, COLD, True)

    spacing, reach, strength, dark = style['door']
    built = [p.footprint for p in placed if p.building and p.footprint]
    doors = [(d, p) for p in placed for d in p.doors                # no street lantern on a door between rooms
             if not _within(d[0] + d[2] * 0.8, d[1] + d[3] * 0.8, built)]
    rng.shuffle(doors)
    for (x, z, out_x, out_z), piece in doors:
        spot = _wall_spot(piece, x, z, out_x, out_z)                # never a lantern in an open doorway
        if spot is None:
            continue
        x, z = spot
        fx, fz = x + out_x * 0.16, z + out_z * 0.16                 # the face of the wall
        if len(lit) >= MOST or max(abs(fx), abs(fz)) > half - 1 or near(fx, fz, spacing):
            continue
        if rng.random() < dark:                                     # nobody home, or the bulb has gone
            lit.append((fx, fz))
            pieces.append(assets.ASSETS['wall_lamp'](rng, y=2.95, lit=False).place(fx, ground.height(fx, fz), fz,
                                                                                   math.atan2(out_x, out_z)))
            continue
        pieces.append(assets.ASSETS['wall_lamp'](rng, y=2.95).place(fx, ground.height(fx, fz), fz,
                                                                    math.atan2(out_x, out_z)))
        lit.append((fx, fz))
        lamps.append({'at': [fx + out_x * 0.54, fz + out_z * 0.54], 'height': 2.55, 'range': reach,
                      'intensity': strength, 'colour': WARM})
    return pieces, indoors + lamps[:MOST - len(indoors)]
