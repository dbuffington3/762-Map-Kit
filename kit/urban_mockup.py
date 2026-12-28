"""Turn an urban map mock-up (a JSON street plan) into a kit layout.

python kit/urban_mockup.py <mockup.json> [<layout.json>] [--name mk_u02] [--no-backdrop]

Mock-up axes are x east, y north, origin in the middle; a layout calls y "z".  The street plan and footprints are
kept; every building becomes a prefab fitted to its footprint (kit/urban_fit.py), doors only on sides with open
ground outside, and the map is ringed with scenery blocks beyond the walking square so that the player sees town.
Retaining walls, stairs and contour lines become relief, water becomes basins with bridges over them and rail
lines become track (kit/urban_terrain.py); a building polygon that is not a rectangle becomes its bounding box.
A script of your own can add a map's pieces on top through `convert`'s overrides, keepouts and extra.
"""
import argparse
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import urban_prefabs                      # noqa: F401  (registers the prefabs)
import assets
import urban_terrain
from geom import turn
from urban_textures import SIGNS, T
try:
    from urban_names import RESERVED          # signs no building should be given at random
except ImportError:
    RESERVED = ()
try:
    import urban_props_landmarks as landmarks     # its cover and landmark buildings come before the built-ins
except ImportError:
    landmarks = None

COLOURS = ('white', 'cream', 'ochre', 'terracotta', 'rose', 'blue', 'green', 'yellow', 'turquoise', 'grey')
COMPASS = {'N': 'front', 'S': 'back', 'W': 'left', 'E': 'right'}
FACING = {'front': 0, 'right': 90, 'back': 180, 'left': 270}


def r2(v):
    return round(float(v), 2)


def rect_of(polygon, rotation):
    """(centre x, z, east-west size, north-south size, is it really a rectangle) of a footprint turned by
    `rotation` degrees anticlockwise."""
    cx = sum(p[0] for p in polygon) / len(polygon)
    cz = sum(p[1] for p in polygon) / len(polygon)
    if len(polygon) != 4:
        cx = (min(p[0] for p in polygon) + max(p[0] for p in polygon)) / 2
        cz = (min(p[1] for p in polygon) + max(p[1] for p in polygon)) / 2
    a = math.radians(-rotation)
    c, s = math.cos(a), math.sin(a)
    local = [((x - cx) * c - (z - cz) * s, (x - cx) * s + (z - cz) * c) for x, z in polygon]
    xs, zs = [p[0] for p in local], [p[1] for p in local]
    return cx, cz, max(xs) - min(xs), max(zs) - min(zs), len(polygon) == 4


class Plan:
    """What is where, so that nothing is put on top of anything else."""

    def __init__(self, half, field=None):
        self.half, self.field = half, field
        self.rects, self.walls, self.doors = [], [], []      # (cx, cz, hx, hz, yaw), (a, b), (x, z)

    def add_rect(self, cx, cz, w, d, rotation=0.0):
        self.rects.append((cx, cz, w / 2, d / 2, math.radians(-rotation)))

    def inside(self, x, z, grow=0.0, skip=None):
        for k, (cx, cz, hx, hz, yaw) in enumerate(self.rects):
            if k == skip:
                continue
            u, v = turn(x - cx, z - cz, -yaw)
            if abs(u) < hx + grow and abs(v) < hz + grow:
                return True
        return False

    def near_wall(self, x, z, gap):
        for (ax, az), (bx, bz) in self.walls:
            dx, dz = bx - ax, bz - az
            t = max(0.0, min(1.0, ((x - ax) * dx + (z - az) * dz) / max(dx * dx + dz * dz, 1e-9)))
            if math.dist((x, z), (ax + dx * t, az + dz * t)) < gap:
                return True
        return False

    def free_sides(self, index, cx, cz, w, d, yaw):
        """{side: [[from, to]]}: where each outer wall of rect `index` has open ground outside."""
        out = {}
        for side, length, at, along_, normal in (('front', w, d / 2, 0, 1), ('back', w, -d / 2, 0, -1),
                                                 ('left', d, -w / 2, 1, -1), ('right', d, w / 2, 1, 1)):
            spans, start, t = [], None, -length / 2
            while True:
                open_ = t <= length / 2 + 1e-6
                if open_:
                    for far in (0.6, 1.5):
                        local = (t, at + normal * far) if along_ == 0 else (at + normal * far, t)
                        dx, dz = turn(local[0], local[1], yaw)
                        x, z = cx + dx, cz + dz
                        if max(abs(x), abs(z)) > self.half - 1.0 or self.inside(x, z, 0.1, index) or \
                                self.near_wall(x, z, 0.5):
                            open_ = False
                        elif self.field and (self.field.wet(x, z) or
                                             abs(self.field.height(x, z) - self.field.height(cx, cz)) > 0.35):
                            open_ = False                   # water, or a step up or down, outside this wall
                if open_ and start is None:
                    start = t
                if not open_ and start is not None:
                    spans.append([r2(start), r2(t - 0.25)])
                    start = None
                if t > length / 2:
                    break
                t += 0.25
            out[side] = spans
        return out


def item(asset, x, z, yaw=0.0, **options):
    out = {'asset': asset, 'at': [r2(x), r2(z)]}
    if yaw % 360:
        out['yaw'] = r2(yaw % 360)
    if options:
        out['options'] = options
    return out


def piece_of(entry):
    """The piece a layout item will become, where it will stand (flat ground)."""
    local = assets.ASSETS[entry['asset']](random.Random(1), **entry.get('options', {}))
    return local.place(entry['at'][0], 0.0, entry['at'][1], math.radians(entry.get('yaw', 0)))


def outer_doors(piece):
    """Doors in the outer walls of a placed, unturned building."""
    x0, z0, x1, z1 = piece.footprint
    return [d for d in piece.doors if 0 <= min(d[0] - x0, x1 - d[0], d[1] - z0, z1 - d[1]) < 0.15]


# --------------------------------------------------------------------------------------------- buildings
def landmark(rng, plan, index, b):
    """The landmark that a building's label asks for, or None."""
    label = (b.get('label') or '').lower()
    if not landmarks or not label:
        return None
    cx, cz, w, d, _ = rect_of(b['polygon'], b.get('rotation', 0))
    yaw = -b.get('rotation', 0)
    free = None
    for keyword, make in landmarks.BUILDINGS:
        if keyword in label:
            free = free or plan.free_sides(index, cx, cz, w, d, math.radians(yaw))
            found = make(rng, b, cx, cz, w, d, yaw, free)
            if found:
                return item(found[0], cx, cz, found[1], **found[2])
    return None


def building(rng, plan, index, b, over, warn):
    if not over.get('plain'):                       # overrides {index: {'plain': True}}: no landmark here
        found = landmark(rng, plan, index, b)
        if found:
            return found
    cx, cz, w, d, rectangle = rect_of(b['polygon'], b.get('rotation', 0))
    if not rectangle:
        warn('building %d is not a rectangle: its bounding box is used' % index)
    yaw = -b.get('rotation', 0)
    label = (b.get('label') or '').lower()
    floors = over.get('floors', b.get('floors', 1))
    colour = over.get('colour') or rng.choice(COLOURS)
    facings = [x['facing'] for x in b.get('doors', [])] or ['S']
    front = next(f for f in 'SENW' if f in facings)
    if not b.get('enterable'):
        if b.get('ruined'):
            return item('ruined_block', cx, cz, yaw, w=r2(w), d=r2(d), storeys=max(2, floors))
        return item('city_block', cx, cz, yaw, w=r2(w), d=r2(d), storeys=max(1, floors), colour=colour,
                    ground=rng.choice(('shopfront', 'windows', 'boarded', 'windows')), signs=1 if w >= 8 else 0,
                    roof='tile' if floors <= 2 and min(w, d) <= 16 and rng.random() < 0.6 else 'flat')
    if b.get('ruined'):
        return item('ruined_block', cx, cz, yaw, w=r2(w), d=r2(d), storeys=max(2, floors))
    free = plan.free_sides(index, cx, cz, w, d, math.radians(yaw))
    want = [COMPASS[x['facing']] for x in b.get('doors', [])] + over.get('want', [])
    want = [s for s in ('front', 'back', 'left', 'right') if s in want]
    if 'tower' in label:
        return item('fit_tower', cx, cz, yaw, w=r2(w), d=r2(d), floors=floors, colour='cream', wear='worn',
                    want=want, free=free)
    if 'church' in label or 'cathedral' in label:
        f = COMPASS[over.get('front', front)]
        local = (w, d) if f in ('front', 'back') else (d, w)
        return item('fit_church', cx, cz, yaw + FACING[f], w=r2(local[0]), d=r2(local[1]), colour='cream', wear='worn')
    options = dict(w=r2(w), d=r2(d), storeys=floors, colour=colour, free=free, want=want,
                   wear=rng.choice(('worn', 'worn', 'worn', 'wrecked')),
                   roof='tile' if floors == 1 and min(w, d) <= 16 and rng.random() < 0.6 else 'flat',
                   use=rng.choice(('rooms', 'rooms', 'shop')),
                   sign=rng.choice([s for s in SIGNS if s not in RESERVED]) if rng.random() < 0.45 else None,
                   awning=rng.choice(('red', 'blue', 'green', 'yellow', None, None, None)))
    if 'hall' in label or 'palace' in label or 'municip' in label:
        options.update(colour='ochre', wear='worn', use='offices', sign=SIGNS[14], awning=None,
                       upper='office', roof='flat')
    options.update({k: v for k, v in over.items()
                    if k in ('use', 'sign', 'awning', 'roof', 'gaps', 'wear', 'upper', 'doors_at', 'leaf')})
    return item('fit_hall', cx, cz, yaw, **options)


# --------------------------------------------------------------------------------------------- the rest
def along(a, b):
    """(length, yaw that lays a prefab's x axis from a to b)."""
    return math.dist(a, b), math.degrees(-math.atan2(b[1] - a[1], b[0] - a[0]))


def paving(out, a, b, width, surface, lift):
    length, _ = along(a, b)
    yaw = math.degrees(math.atan2(b[0] - a[0], b[1] - a[1]))            # its z axis along the way
    out.append(item('paving', (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, yaw, w=r2(width), d=r2(length),
                    surface=surface, lift=round(lift, 3)))


def streets(mock, out, field=None):
    """Paving as items; on a map with relief, as strips draped on the ground (returned: more "roads" entries)."""
    draped = []

    def lay(a, b, width, surface, lift):
        if field:
            draped.extend(field.surfaced([a, b], width, T(surface)))
        else:
            paving(out, a, b, width, surface, lift)

    surfaces = {'street': 'cobbles', 'avenue': 'asphalt_plain', 'alley': 'cobbles', 'lane': 'cobbles',
                'dirt': None, 'path': None}
    for k, road in enumerate(mock['roads']):
        surface = surfaces.get(road['kind'], 'cobbles')
        for a, b in zip(road['points'], road['points'][1:]):
            if not surface:
                continue
            lay(a, b, road['width'], surface, 0.05 + 0.006 * (k % 5))
            if road['kind'] in ('street', 'avenue'):
                length, _ = along(a, b)
                nx, nz = -(b[1] - a[1]) / length, (b[0] - a[0]) / length
                for s in (1, -1):
                    off = s * (road['width'] / 2 + 1.0)
                    lay((a[0] + nx * off, a[1] + nz * off), (b[0] + nx * off, b[1] + nz * off), 2.0,
                        'sidewalk', 0.03 + 0.002 * (k % 5))
    for k, area in enumerate(mock.get('areas', [])):
        xs, zs = [p[0] for p in area['polygon']], [p[1] for p in area['polygon']]
        surface = {'plaza': 'pavers', 'paved': 'pavers', 'platform': 'sidewalk', 'parking': 'asphalt_plain',
                   'court': 'cobbles', 'sunken': 'pavers'}.get(area['kind'])
        if surface:
            lay(((min(xs) + max(xs)) / 2, min(zs)), ((min(xs) + max(xs)) / 2, max(zs)), max(xs) - min(xs),
                surface, 0.04 + 0.002 * (k % 4))
    return draped


def cover_item(rng, c):
    """(asset, yaw, options) for one piece of mock-up cover, or None."""
    kind, (w, d), rot = c['kind'], c['size'], c.get('rotation', 0)
    lie, stand = -rot, 90 - rot                            # prefabs that run along x, along z

    def crate(high, texture, shrink=1.0):
        return 'fit_crate', lie, {'w': r2(w * shrink), 'd': r2(d * shrink), 'high': high, 'texture': texture}

    table = {
        'fountain': ('fountain', 0, {'radius': r2(min(w, d) * 0.45)}),
        'planter': ('planter', lie, {'length': r2(w)}),
        'kiosk': ('kiosk', lie, {}),
        'bench': ('bench', lie, {'length': r2(w)}),
        # the game's own vehicles (read from the player's copy when the map is built)
        'car': (rng.choice(('chevi', 'benz', 'ford', 'willys', 'gaz', 'uaz', 'hilux')), stand, {}),
        'truck': (rng.choice(('ural_tent', 'ural', 'unimog')), stand, {}),
        'bus': (rng.choice(('ural_civ', 'ural_tent')), stand, {}),
        'barrier': ('barricade', lie, {'length': r2(w)}),
        'sandbags': ('sandbags', lie, {'length': r2(w)}),
        'stall': ('market_stall', lie, {}),
        'crates': ('crates', lie, {}),
        'rubble': ('rubble_pile', lie, {'radius': r2(min(w, d) / 2 * 0.8)}),
        'shed': crate(2.5, 'corrugated_rust'),
        'container': ('container', stand, {}),
        'stack': ('stack', stand, {'high': 2, 'wide': 2}),
        'statue': ('monument', lie, {}),
        'wagon': crate(2.8, 'wood_dark'),
        'tank': crate(5.0, 'corrugated_galv', 0.8),
        'boat': crate(1.2, 'wood_blue'),
        'pipes': crate(1.1, 'corrugated_rust'),
        'grave': crate(0.9, 'concrete_stained'),
    }
    return table.get(kind)


def corners_of(x, z, w, d, rot):
    a = math.radians(-rot)
    for u in (-w / 2, 0, w / 2):
        for v in (-d / 2, 0, d / 2):
            dx, dz = turn(u, v, a)
            yield x + dx, z + dz


def backdrop(rng, half, roads, out, field=None):
    """Two rows of scenery blocks just beyond the walking square: the first leaves the streets open, the second
    closes the view."""
    def clear(x, z, pad):
        for road in roads:
            for (ax, az), (bx, bz) in zip(road['points'], road['points'][1:]):
                dx, dz = bx - ax, bz - az
                t = ((x - ax) * dx + (z - az) * dz) / max(dx * dx + dz * dz, 1e-9)
                if math.dist((x, z), (ax + dx * t, az + dz * t)) < road['width'] / 2 + pad:
                    return False
        return True

    for row, (off, deep, tall) in enumerate(((7.0, 11.0, (2, 3)), (25.0, 14.0, (3, 5)))):
        for side in range(4):
            end = half + (off + deep / 2 if side % 2 == 0 else -0.5)      # north and south take the corners
            t = -end
            while t < end - 4:
                wide = min(rng.uniform(10.0, 17.0), end - t)
                mid, t = t + wide / 2, t + wide
                at = half + off
                x, z = ((mid, at), (at, mid), (mid, -at), (-at, mid))[side]
                if row == 0 and not all(clear(x + (s if side % 2 == 0 else 0), z + (0 if side % 2 == 0 else s), 1.0)
                                        for s in (-wide / 2, 0, wide / 2)):
                    continue
                if field:                                   # none in the water or across a cliff
                    size_ = (wide, deep) if side % 2 == 0 else (deep, wide)
                    low, high = field.spread(x, z, *size_)
                    if high - low > 1.0 or any(field.wet(x + u * size_[0] / 2, z + v * size_[1] / 2)
                                               for u in (-1, 0, 1) for v in (-1, 0, 1)):
                        continue
                out.append(item('city_block', x, z, (180, 270, 0, 90)[side], w=r2(wide), d=deep,
                                storeys=rng.randint(*tall), colour=rng.choice(COLOURS),
                                ground=rng.choice(('windows', 'shopfront', 'boarded')),
                                roof='tile' if rng.random() < 0.5 else 'flat', signs=1 if row == 0 else 0))


def convert(mock, name=None, overrides=None, keepouts=(), extra=(), scenery=True, seed=7, log=print):
    """-> a layout dict.  overrides: {building index: options}; keepouts: (x0, z0, x1, z1) that doors, cover and
    litter must leave clear; extra: layout items added as they are."""
    overrides = overrides or {}
    rng = random.Random(seed)
    warnings = []
    warn = warnings.append
    size = int(max(mock['size']))
    half = size / 2.0
    field = None
    elevation = mock.get('elevation') or {}
    if mock.get('water') or mock.get('bridges') or any(elevation.values()):
        boxes = [rect_of(b['polygon'], b.get('rotation', 0))[:4] for b in mock['buildings']]
        field = urban_terrain.Field(mock, boxes, warn)
    plan = Plan(half, field)

    def dry(x, z, w=0.6, d=0.6, rise=0.8):
        """May something w x d stand here: not in water, on a stair or over a cliff."""
        if not field:
            return True
        low, high = field.spread(x, z, w, d)
        return not field.wet(x, z) and not field.on_stair(x, z, max(w, d) / 2) and high - low <= rise \
            and not field.on_bridge(x, z, grow=max(w, d) / 2)

    for b in mock['buildings']:
        cx, cz, w, d, _ = rect_of(b['polygon'], b.get('rotation', 0))
        plan.add_rect(cx, cz, w, d, b.get('rotation', 0))
    for x0, z0, x1, z1 in keepouts:
        plan.add_rect((x0 + x1) / 2, (z0 + z1) / 2, x1 - x0, z1 - z0)
    for wall in mock.get('walls', []):
        plan.walls += list(zip(wall['points'], wall['points'][1:]))

    place = []
    draped = streets(mock, place, field)
    for k, b in enumerate(mock['buildings']):
        entry = building(rng, plan, k, b, overrides.get(k, {}), warn)
        place.append(entry)
        if entry['asset'] in ('fit_hall', 'fit_tower', 'fit_church') + tuple(getattr(landmarks, 'DOORED', ())):
            piece = piece_of(entry)
            outer = outer_doors(piece) if piece.footprint else piece.doors
            plan.doors += [(d[0], d[1]) for d in outer]

    for wall in mock.get('walls', []):
        for a, b in zip(wall['points'], wall['points'][1:]):
            length, yaw = along(a, b)
            many = max(1, int(math.ceil(length / 2.0))) if field else 1      # short pieces follow the ground
            kind = wall['kind']                                     # one top for the whole stretch
            top = rng.choice(('glass', 'tile', 'none')) if kind != 'fence' and wall.get('full_height') else None
            for i in range(many):
                t = (i + 0.5) / many
                x, z = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                each = r2(length / many)
                if field and (field.wet(x, z) or field.on_stair(x, z, 0.5) or field.on_bridge(x, z) or
                              field.spread(x, z, 0.8, 0.8)[1] - field.spread(x, z, 0.8, 0.8)[0] > 0.8):
                    continue
                if kind == 'fence':
                    place.append(item('railing', x, z, yaw, length=each))
                elif wall.get('full_height'):
                    place.append(item('compound_wall', x, z, yaw, length=each, high=2.6, wear='worn', top=top))
                else:
                    place.append(item('low_wall', x, z, yaw, length=each))

    dropped = {}
    for c in mock.get('cover', []):
        x, z = c['at']
        make = landmarks.COVER.get(c['kind']) if landmarks else None
        found = make(rng, c) if make else cover_item(rng, c)
        if not found:
            warn('cover of kind "%s" has no prefab' % c['kind'])
            continue
        spots = list(corners_of(x, z, c['size'][0], c['size'][1], c.get('rotation', 0)))
        if any(plan.inside(u, v, 0.1) for u, v in spots) or max(abs(x), abs(z)) > half - 2 or \
                any(math.dist(s, door) < 1.6 for s in spots for door in plan.doors):
            dropped.setdefault(c['kind'], []).append(tuple(c['at']))
            continue
        if field:
            if c['kind'] == 'boat' and field.wet(x, z):                       # afloat
                found = ('terrain_floating', found[1], {'of': found[0], 'options': found[2]})
            elif not dry(x, z, *((c['size'][1], c['size'][0]) if abs(c.get('rotation', 0)) % 180 == 90
                                  else c['size'])):
                dropped.setdefault(c['kind'], []).append(tuple(c['at']))
                continue
        place.append(item(found[0], x, z, found[1], **found[2]))
    if dropped:
        warn('cover left out because it lay on a building, a door, a kept-clear spot, water, a cliff or the edge: %s'
             % dropped)

    for x, z in mock.get('trees', []):
        if not plan.inside(x, z, 1.0) and dry(x, z):
            place.append(item('jungle_tree', x, z, rng.uniform(0, 360), high=r2(rng.uniform(6.5, 8.0))))

    # poles and wires down one side of every street, litter against the walls
    for road in mock['roads']:
        if road['kind'] not in ('street', 'avenue'):
            continue
        for a, b in zip(road['points'], road['points'][1:]):
            length, yaw = along(a, b)
            ux, uz = (b[0] - a[0]) / length, (b[1] - a[1]) / length
            off, t = road['width'] / 2 + 1.7, 9.0
            while t < length - 6:
                x, z = a[0] + ux * t - uz * off, a[1] + uz * t + ux * off
                t += 27.0
                if max(abs(x), abs(z)) < half - 3 and not plan.inside(x, z, 0.8) and dry(x, z) and \
                        all(math.dist((x, z), d) > 2.0 for d in plan.doors):
                    place.append(item('utility_pole', x, z, yaw, span=27.0 if t < length - 6 else 0.0))
    litter, tries = 0, 0
    while litter < size // 4 and tries < 3000 and plan.rects:
        tries += 1
        cx, cz, hx, hz, turned = rng.choice(plan.rects)
        u, v = rng.choice(((rng.uniform(-hx, hx), hz + 0.7), (rng.uniform(-hx, hx), -hz - 0.7),
                           (hx + 0.7, rng.uniform(-hz, hz)), (-hx - 0.7, rng.uniform(-hz, hz))))
        dx, dz = turn(u, v, turned)
        x, z = cx + dx, cz + dz
        if max(abs(x), abs(z)) < half - 2 and not plan.inside(x, z, 0.2) and dry(x, z, 1.8, 1.8, 0.3) and \
                all(math.dist((x, z), d) > 2.0 for d in plan.doors):
            place.append(item('rubbish', x, z, rng.uniform(0, 360)))
            litter += 1

    if mock.get('rails'):
        place += urban_terrain.rails(mock['rails'], field.height if field else lambda x, z: 0.0,
                                     lambda x, z: plan.inside(x, z, 0.5) or bool(
                                         field and (field.wet(x, z) or field.on_stair(x, z))), half)
    if field:
        place += field.items()

    if scenery:
        backdrop(rng, half, mock['roads'], place, field)
    place += list(extra)

    entries = [[r2(e['at'][0]), r2(max(-half + 4, min(half - 4, e['at'][1])))] for e in mock.get('entries', [])]
    layout = {
        'name': name or 'mk_' + mock['id'].lower(), 'title': mock['name'], 'seed': seed, 'size': size,
        'description': mock.get('description', mock['name']),
        'rough': 0.0, 'peak': 5.0, 'sparse': True,
        'blend_textures': ['ground_sand_j03', 'ground_sand_n01', 'ground_dirt_j03'],
        'hill_textures': ['ground_dirt_j03', 'ground_stone@rock002a', 'ground_sand_j03'],
        'roads': [{'points': r['points'], 'width': r['width']} for r in mock['roads']] + draped,
        'start': entries[0] if entries else [0, 0], 'entries': entries or [[0, 0]], 'exits': entries or [[0, 0]],
        'place': place,
    }
    if field:
        layout['plateaus'] = [field.plateau()]
        layout['sheer'] = True                       # the ground drawn every metre; no walking points on cliffs
    for line in warnings:
        log('warning: ' + line)
    return layout


def save(layout, path):
    """One placed item to a line, so that a layout can be edited by hand."""
    lines = ['{']
    keys = list(layout)
    for k in keys:
        tail = '' if k == keys[-1] else ','
        if k == 'place':
            lines.append(' "place": [')
            lines.append(',\n'.join('  ' + json.dumps(i) for i in layout[k]))
            lines.append(' ]' + tail)
        else:
            lines.append(' %s: %s%s' % (json.dumps(k), json.dumps(layout[k]), tail))
    lines.append('}')
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('mockup')
    ap.add_argument('layout', nargs='?')
    ap.add_argument('--name')
    ap.add_argument('--no-backdrop', action='store_true')
    args = ap.parse_args()
    with open(args.mockup, encoding='utf-8') as f:
        mock = json.load(f)
    result = convert(mock, args.name, scenery=not args.no_backdrop)
    path = args.layout or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'layouts',
                                       result['name'] + '.json')
    save(result, path)
    print('%s: %d pieces -> %s' % (result['name'], len(result['place']), path))
