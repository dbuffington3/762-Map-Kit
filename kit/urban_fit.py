"""Urban buildings fitted to any footprint, for maps converted from mock-ups (kit/urban_mockup.py).

urban_prefabs imports this module last, so these are in kit.assets.ASSETS whenever the urban prefabs are.
Unlike the other prefabs, these are built in MAP orientation: front = +z = north, right = +x = east; `w` is the
east-west size and `d` the north-south size.  Place them with yaw 0 (or the small turn of a skewed block).

`free` is {side: [[from, to], ...]}: the stretches of each outer wall that have open ground outside, measured
along x (front, back) or z (left, right).  `want` lists the sides that should have a door if they can.
"""
import math

import assets
from geom import Piece
from urban_prefabs import (_gable, _lean_box, COLOURS, DOOR_W, STOREY, THICK, URBAN, _awning, _balcony, _box, _building, _counter,
                           _deck_area, _facade, _flat, _flight, _floor, _gable_z, _join, _panel, _partition,
                           _pick, _quad, _shell, _shelves, _sides, _sign, _skin, _slab, _table, _trim, _wall)
from urban_textures import T, sign_uv

SIDES = ('front', 'back', 'left', 'right')
HALL = 1.1              # half the width of a hallway
PASS = 1.2              # half the width of an entrance passage
ENDS = DOOR_W / 2 + THICK + 0.1


def _fits(free, side, c, half=DOOR_W / 2 + 0.2):
    return any(a + half <= c <= b - half for a, b in free.get(side, ()))


def _nearest_free(free, side, want=0.0, lo=-1e9, hi=1e9):
    """The door centre on `side` closest to `want` with open ground outside, or None."""
    best = None
    for a, b in free.get(side, ()):
        a, b = max(a + DOOR_W / 2 + 0.2, lo), min(b - DOOR_W / 2 - 0.2, hi)
        if a <= b:
            c = min(max(want, a), b)
            if best is None or abs(c - want) < abs(best - want):
                best = c
    return best


def _plan_doors(w, d, free, want, halls, forced=None):
    """[(side, centre)]: the forced doors, then every wanted side that has room, and always at least two ways
    out."""
    doors = [(side, c) for side, at in (forced or {}).items() for c in at]
    for side in [s for s in SIDES if s in want] + [s for s in SIDES if s not in want]:
        if side in (forced or {}):
            continue
        if side not in want and len(doors) >= 2:
            break
        if side in ('left', 'right'):
            c = 0.0 if halls and _fits(free, side, 0.0) else _nearest_free(free, side, 0.0, -d / 2 + ENDS, d / 2 - ENDS)
            if halls and c is not None and abs(c) > 0.01:
                c = None                                # an end door belongs to the hallway
        else:
            c = _nearest_free(free, side, 0.0 if side == 'front' else w * 0.18, -w / 2 + ENDS + 0.6, w / 2 - ENDS - 0.6)
        if c is not None:
            doors.append((side, c))
    if len(doors) < 2:
        raise ValueError('a %.1f x %.1f m building has room for only %d doors' % (w, d, len(doors)))
    return doors


def _split(a, b, most=10.0):     # big rooms: every wall corner costs turn points
    n = max(1, int(math.ceil((b - a) / most - 0.05)))
    return [(a + (b - a) * i / n, a + (b - a) * (i + 1) / n) for i in range(n)]


def _hall_interior(p, w, d, doors, free, inside):
    """A hallway along x with rooms either side; returns [(room rect, side)] and the windows wanted."""
    x0, x1, z0, z1 = -w / 2, w / 2, -d / 2, d / 2
    rooms, windows = [], []
    for side, sign, edge in (('front', 1, z1), ('back', -1, z0)):
        passes = sorted(c for s, c in doors if s == side)
        cuts, last = [], x0 + THICK
        for c in passes:
            a, b = max(c - PASS, x0 + THICK), min(c + PASS, x1 - THICK)
            cuts.append((last, a))
            last = max(last, b)
        cuts.append((last, x1 - THICK))
        za, zb = sorted((sign * HALL, edge - sign * THICK))
        hall_doors, solid = [], []
        for a, b in cuts:
            if b - a < 2.0:                                  # too narrow to be a room: part of the passage
                continue
            solid.append((a, b))
            for ra, rb in _split(a, b):
                hall_doors.append((ra + rb) / 2)
                rooms.append(((ra, za, rb, zb), side))
                if _fits(free, side, (ra + rb) / 2, 0.8) and rb - ra > 2.2:
                    windows.append((side, (ra + rb) / 2))
        walls = sorted({round(v, 3) for a, b in solid for ra, rb in _split(a, b) for v in (ra, rb)})
        for v in walls:
            if x0 + THICK + 0.3 < v < x1 - THICK - 0.3:
                _wall(p, 2, v, za + (0.1 if sign > 0 else 0), zb - (0 if sign > 0 else 0.1), [], STOREY, inside)
        # the hallway wall, with a doorway into every room and an opening where a passage meets it
        holes = [(c - 0.6, c + 0.6, 0, 2.3) for c in hall_doors]
        holes += [(max(c - PASS, x0 + THICK) + 0.1, min(c + PASS, x1 - THICK) - 0.1, 0, STOREY) for c in passes]
        _wall(p, 0, sign * HALL, x0 + THICK, x1 - THICK, sorted(holes), STOREY, inside)
        for c in hall_doors:
            p.doors.append((c, sign * HALL, 0, 1))
    return rooms, windows


def _row_interior(p, w, d, doors, free, inside):
    """A shallow building: rooms in a row, a doorway through each cross wall."""
    x0, x1, z0, z1 = -w / 2, w / 2, -d / 2, d / 2
    rooms, windows = [], []
    used = [c for s, c in doors if s in ('front', 'back')]
    parts = _split(x0 + THICK, x1 - THICK, 7.5)
    for i, (a, b) in enumerate(parts):
        if i:
            v = a
            for c in used:                                   # not across an outer doorway
                if abs(v - c) < 1.1:
                    v = c + (1.1 if v >= c else -1.1)
            _partition(p, 2, v, z0 + THICK, z1 - THICK, [0.0], inside, width=min(1.4, d - 2 * THICK - 0.8))
        rooms.append(((a, z0 + THICK, b, z1 - THICK), 'back'))
        for side in ('front', 'back'):
            c = (a + b) / 2
            if _fits(free, side, c, 0.8) and all(abs(c - u) > 1.6 for s, u in doors if s == side):
                windows.append((side, c))
    return rooms, windows


def fit_hall(rng, w=14.0, d=12.0, storeys=2, colour=None, wear=None, free=None, want=('front',), sign=None,
             awning=None, roof='flat', upper='windows', use='rooms', gaps=None, doors_at=None, leaf=None):
    """An enterable building of any size: a hallway with an exit at each open end (rooms in a row if it is too
    shallow for one), painted storeys above.  roof: 'flat', 'tile', or 'deck' (one storey, walkable, parapet
    with `gaps` {side: [[from, to]]}).  use: 'rooms', 'shop', 'cafe' or 'offices' (the furniture).
    doors_at {side: [centre]}: doors that must be exactly there.  leaf {side: colour}: the doors on that side are
    that colour ('green', 'blue', 'brown', 'red'), to tell a door by."""
    colour, wear = _pick(rng, colour, COLOURS), _pick(rng, wear, ('worn', 'worn', 'worn', 'wrecked'))
    free = free if free is not None else {'front': [[-w / 2, w / 2]], 'back': [[-w / 2, w / 2]],
                                          'left': [[-d / 2, d / 2]], 'right': [[-d / 2, d / 2]]}
    turned = d > w + 0.01                     # the hallway runs the long way: build lying down, then stand it up
    if turned:
        neg = lambda spans: [[-b, -a] for a, b in spans]
        back_map = {'front': 'left', 'back': 'right', 'right': 'front', 'left': 'back'}     # map side -> built side
        flip = {'front': 1, 'back': 1, 'right': -1, 'left': -1}                             # along-wall sense
        moved = {back_map[s]: [c * flip[s] for c in at] for s, at in (doors_at or {}).items()}
        lay = {'left': free.get('front', []), 'right': free.get('back', []),
               'front': neg(free.get('right', [])), 'back': neg(free.get('left', []))}
        p = fit_hall(rng, d, w, storeys, colour, wear, lay, [back_map[s] for s in want], sign, awning,
                     'slab' if roof == 'deck' else roof,       # the walkable roof is added below, in map terms
                     upper, use, None, moved, {back_map[s]: c for s, c in (leaf or {}).items()})
        out = p.place(0.0, 0.0, 0.0, math.pi / 2)
        if roof == 'deck':
            _deck_roof(out, w, d, _skin(colour, wear), gaps)
        return out
    skin, inside = _skin(colour, wear), _skin('cream', 'worn')
    rect = (-w / 2, -d / 2, w / 2, d / 2)
    x0, z0, x1, z1 = rect
    p = _building(rect)
    halls = d >= 8.0
    doors = _plan_doors(w, d, free, want, halls, doors_at)
    rooms, windows = (_hall_interior if halls else _row_interior)(p, w, d, doors, free, inside)
    openings = {s: [] for s in SIDES}
    for side, c in doors:
        openings[side].append(('door', c, DOOR_W))
    for side, c in windows:
        if side == 'front':                                 # only the front can be shot from: each opening costs
            openings[side].append(('window', c, 2.4, 0.5, 2.45) if use == 'cafe' else ('window', c, 1.1))  # four turn points
        else:                                               # the rest are barred shutters on a whole wall
            face = d / 2 if side == 'front' else -d / 2
            _panel(p, (0, 1 if side == 'front' else -1), c, face, 1.0, 2.2, 1.2, T('shutter_brown'))
    for side in openings:                                   # no window may run into a door
        kept = []
        for o in sorted(openings[side], key=lambda o: o[0] != 'door'):
            if all(abs(o[1] - k[1]) >= (o[2] + k[2]) / 2 + 0.3 for k in kept):
                kept.append(o)
        openings[side] = kept
    paint = T('shutter_' + rng.choice(('green', 'blue', 'brown')))
    hues = {s: T('shutter_' + hue) for s, hue in (leaf or {}).items()}
    _shell(p, rect, openings, skin, shutter=paint, door={s: hues.get(s, paint) for s in SIDES})
    _floor(p, rect, T('tile_' + rng.choice(('red', 'checker', 'pattern'))))
    for (a, za, b, zb), side in rooms:                      # one piece of furniture a room, against a wall
        if b - a < 2.8 or zb - za < 2.6:
            continue
        cx, cz = (a + b) / 2, (za + zb) / 2
        far = zb - 0.75 if side == 'front' else za + 0.75
        if use == 'cafe':
            _table(p, cx, cz)
        elif use == 'shop' and side == 'front':
            _counter(p, a + 0.9, cz - 0.3, min(b - 0.9, a + 3.4), cz + 0.3)
        elif use == 'offices':
            _box(p, a + 0.9, cz - 0.35, a + 2.3, cz + 0.35, 0, 0.78, T('wood_dark'), scale=(2, 1.5))
        elif rng.random() < 0.6:
            _box(p, a + 0.7, far - 0.35, a + 1.9, far + 0.35, 0, 0.9, T('wood_bare'))
    if roof in ('deck', 'slab'):
        _slab(p, rect, STOREY, T('tar'))
        if roof == 'deck':
            _deck_roof(p, w, d, skin, gaps)
    else:
        if storeys > 1:
            _facade(p, rect, STOREY, storeys - 1, upper, colour)
            if upper == 'windows':
                for k in range(1, storeys):
                    x = x0 + 2.4
                    while x < x1 - 2.2:
                        if rng.random() < 0.35 and use != 'cafe':       # nothing in front of its sign
                            _balcony(p, (0, 1), x, z1, 2.2, y=k * STOREY + 0.1)
                        x += 4.5
        top = storeys * STOREY
        if roof == 'tile':
            _slab(p, rect, top, T('concrete_stained'))
            _gable(p, x0, z0, x1, z1, top, min(2.2, d / 7), T('rooftile_old'), skin)
        else:
            _slab(p, rect, top, T('tar'))
            for r in ((x0, z0, x1, z0 + 0.2), (x0, z1 - 0.2, x1, z1), (x0, z0, x0 + 0.2, z1), (x1 - 0.2, z0, x1, z1)):
                _trim(p, *r, top, top + 0.6, skin, 2, base=top - 3.0)
    front_door = next((c for s, c in doors if s == 'front'), None)
    if sign and front_door is not None:
        _sign(p, (0, 1), front_door, z1, 2.42, sign, min(2.4, w - 2.0))
    if awning and front_door is not None:
        _awning(p, (0, 1), front_door, z1, 2.6, T('awning_' + awning), y=2.4, out=0.9, drop=0.3)
    return p


def _deck_roof(p, w, d, skin, gaps):
    """A walkable roof on a one-storey block: parapet (level 1, for turn points) and deck strips."""
    x0, z0, x1, z1 = -w / 2, -d / 2, w / 2, d / 2
    for side, axis, at, a, b in (('front', 0, z1 - 0.1, x0, x1), ('back', 0, z0 + 0.1, x0, x1),
                                 ('left', 2, x0 + 0.1, z0 + 0.2, z1 - 0.2), ('right', 2, x1 - 0.1, z0 + 0.2, z1 - 0.2)):
        start = a
        for g0, g1 in sorted((gaps or {}).get(side, [])) + [[b, b]]:
            if g0 - start > 0.05:
                r = (start, at - 0.1, g0, at + 0.1) if axis == 0 else (at - 0.1, start, at + 0.1, g0)
                _box(p, *r, STOREY, STOREY + 1.0, skin, base=STOREY)
            start = max(start, g1)
    _deck_area(p, x0 + THICK, z0 + THICK, x1 - THICK, z1 - THICK, STOREY + 0.01)


def fit_church(rng, w=30.0, d=40.0, colour=None, wear=None, high=8.0):
    """A large church, front = +z: great door, a door in each other wall, two rows of piers, pews, tile roof."""
    colour, wear = _pick(rng, colour, ('white', 'cream', 'ochre')), _pick(rng, wear, ('worn',))
    skin = _skin(colour, wear)
    rect = (-w / 2, -d / 2, w / 2, d / 2)
    x0, z0, x1, z1 = rect
    p = _building(rect)
    windows = [z0 + d * k for k in (0.2, 0.34, 0.68, 0.82)]
    openings = {'front': [('door', 0.0, 3.2, 0, 4.2)], 'back': [('door', 0.0, DOOR_W)],
                'left': [('door', 0.0, 1.8)] + [('window', z, 1.1, 3.4, 6.2) for z in windows],
                'right': [('door', 0.0, 1.8)] + [('window', z, 1.1, 3.4, 6.2) for z in windows]}
    if w >= 24:
        openings['front'] += [('door', -w * 0.34, DOOR_W), ('door', w * 0.34, DOOR_W)]
    _shell(p, rect, openings, skin, high=high)
    _floor(p, rect, T('tile_checker'))
    nave = w * 0.22
    z = z0 + 8.0
    while z < z1 - 5.0:
        if abs(z) > 1.8:
            for x in (-nave, nave):
                _box(p, x - 0.4, z - 0.4, x + 0.4, z + 0.4, 0, high, T('concrete_plain'))
        z += 6.0
    z = z0 + 9.5
    while z < z1 - 7.0:
        if abs(z) > 2.0:
            for a, b in ((-nave + 1.4, -1.4), (1.4, nave - 1.4)):
                if b - a > 1.0:
                    _box(p, a, z - 0.2, b, z + 0.2, 0, 0.72, T('wood_dark'), scale=(2, 1))
        z += 2.4
    _box(p, -2.5, z0 + 2.4, 2.5, z0 + 3.6, 0, 1.15, _skin('white', 'worn'))
    _trim(p, -0.12, z0 + THICK, 0.12, z0 + THICK + 0.12, 2.0, 5.0, T('wood_dark'))
    _trim(p, -0.9, z0 + THICK, 0.9, z0 + THICK + 0.12, 3.9, 4.1, T('wood_dark'))
    _slab(p, (x0, z0, -nave, z1), high, T('rooftile_old'))
    _slab(p, (nave, z0, x1, z1), high, T('rooftile_old'))
    _gable_z(p, -nave, z0, nave, z1, high, 3.0, T('rooftile_old'), skin)
    _trim(p, -nave - 1.0, z1 - 0.2, nave + 1.0, z1, high, high + 2.0, skin, 2, base=high - 3.0)
    _trim(p, -nave * 0.55, z1 - 0.2, nave * 0.55, z1, high + 2.0, high + 3.8, skin, 2, base=high - 3.0)
    _trim(p, -0.12, z1 - 0.16, 0.12, z1 - 0.04, high + 3.8, high + 5.6, T('iron'), 2)
    _trim(p, -0.65, z1 - 0.16, 0.65, z1 - 0.04, high + 4.7, high + 4.95, T('iron'), 2)
    for x in (-w / 2 + 0.3, -nave, -2.4, 2.4, nave, w / 2 - 0.3):
        _trim(p, x - 0.3, z1, x + 0.3, z1 + 0.18, 0, high, T('concrete_plain'))
    _panel(p, (0, 1), 0.0, z1, 4.3, 6.6, 3.4, T('shutter_brown'))
    _flat(p, -6.0, z1, 6.0, z1 + 2.6, 0.075, T('concrete_stained'), kind='road')      # the apron at the doors
    return p


def fit_tower(rng, w=12.0, d=14.0, floors=4, colour=None, wear=None, want=('front', 'back'), free=None):
    """A bell tower: an enterable room below, blind storeys and an open belfry above."""
    colour, wear = _pick(rng, colour, ('white', 'cream', 'ochre')), _pick(rng, wear, ('worn',))
    skin = _skin(colour, wear)
    free = free if free is not None else {s: [[-20, 20]] for s in SIDES}
    rect = (-w / 2, -d / 2, w / 2, d / 2)
    x0, z0, x1, z1 = rect
    p = _building(rect)
    openings = {s: [] for s in SIDES}
    for side in [s for s in SIDES if s in want] + [s for s in SIDES if s not in want]:
        if side not in want and sum(map(len, openings.values())) >= 2:
            break
        span = d if side in ('left', 'right') else w
        c = _nearest_free(free, side, 0.0, -span / 2 + ENDS, span / 2 - ENDS)
        if c is not None:
            openings[side].append(('door', c, DOOR_W))
    _shell(p, rect, openings, skin)
    _floor(p, rect, T('tile_red'))
    _table(p, x0 + 1.8, z0 + 1.8)
    top = floors * STOREY
    _slab(p, rect, STOREY, T('concrete_stained'))
    _box(p, x0, z0, x1, z1, STOREY, top, skin, level=2, solid=False, base=STOREY, lid=True)
    for k in range(1, floors):
        _trim(p, x0 - 0.15, z0 - 0.15, x1 + 0.15, z1 + 0.15, k * STOREY - 0.1, k * STOREY + 0.1,
              T('concrete_plain'), 2)
    for x in (x0, x1 - 1.2):
        for z in (z0, z1 - 1.2):
            _trim(p, x, z, x + 1.2, z + 1.2, top, top + 3.4, skin, 2, base=top)
    _trim(p, -0.9, -0.9, 0.9, 0.9, top + 1.2, top + 2.6, T('iron'), 2, bottom=True)          # the bell
    _slab(p, rect, top + 3.4, T('concrete_stained'), over=0.3)
    _gable(p, x0, z0, x1, z1, top + 3.4, 2.4, T('rooftile_old'), skin)
    return p


def arcade(rng, length=12.0, depth=3.0, colour=None, wear=None, high=3.1):
    """A covered walk along x, open to +z: piers with turn points, a beam and a roof.  It counts as a building so
    that the roof lifts when a fighter walks under it."""
    colour, wear = _pick(rng, colour, ('cream', 'ochre', 'white', 'rose')), _pick(rng, wear, ('worn',))
    skin = _skin(colour, wear)
    rect = (-length / 2, -depth / 2, length / 2, depth / 2)
    x0, z0, x1, z1 = rect
    p = _building(rect)
    n = max(1, int(round((length - 0.5) / 3.6)))
    for i in range(n + 1):
        x = x0 + 0.26 + (length - 0.52) * i / n
        _box(p, x - 0.25, z1 - 0.5, x + 0.25, z1, 0, high, skin)
    _trim(p, x0, z1 - 0.5, x1, z1, high - 0.45, high, skin, 2, base=0.0)
    _slab(p, rect, high, T('rooftile_old'))
    _flat(p, x0, z0, x1, z1, 0.06, T('pavers'), kind='road')
    _flat(p, x0 + 0.3, z0 + 0.3, x1 - 0.3, z1 - 0.6, 0.02, T('pavers'), kind='inner')
    return p


def roof_stair(rng, rise=3.0, width=1.2, wall=1):
    """An outside stair climbing towards -z beside a wall on its +x (wall=1) or -x (wall=-1) side, with a landing
    whose deck reaches 0.9 m past the wall face (0.7 m from the stair's centre line) onto the roof."""
    p = Piece()
    top = _flight(p, 0.0, 0.0, rise, width, outer=-wall)
    h = width / 2
    a, b = sorted((-h * wall, 0.72 * wall))
    _trim(p, a, top - 1.4, b, top, rise - 0.16, rise, T('concrete_stained'), bottom=True)
    at = -(h - 0.02) * wall
    u, v = sorted((at, at + 0.12 * wall))
    _trim(p, u, top - 1.38, v, top - 1.26, 0, rise - 0.16, T('concrete_plain'), solid=True)
    for (ax, az), (bx, bz) in (((-h * wall, top - 1.4), (-h * wall, top)), ((-h * wall, top - 1.4), (0.7 * wall, top - 1.4))):
        _quad(p, [(ax, rise, az), (bx, rise, bz), (bx, rise + 0.95, bz), (ax, rise + 0.95, az)],
              [(0, 1), (1, 1), (1, 0.7), (0, 0.7)], T('concrete_stained'))
    p.decks.append(((-(h - 0.05) * wall, rise + 0.01, top - 0.7), ((0.7 + 0.9) * wall, rise + 0.01, top - 0.7), 1.4))
    return p


def roof_link(rng, length=2.0, width=1.6, high=3.0, rails=False, solid=False):
    """A walkway along z at roof height.  Joins the roofs of two houses (the parapets need matching gaps); a long
    one with `rails` is a footbridge over a street, on posts at its quarter points.
    `solid` gives it closed sides chest high to a crouching man, in place of the bars: cover all the way over."""
    p = Piece()
    h = width / 2
    _trim(p, -h, -length / 2 + 0.6, h, length / 2 - 0.6, high - (0.14 if rails else 0.05), high + 0.005,
          T('concrete_stained'), bottom=True)
    if rails and solid:
        end = length / 2 - 0.6
        for x in (-h - 0.08, h):
            _trim(p, x, -end, x + 0.08, end, high - 0.14, high + 1.25, T('concrete_stained'), bottom=True)
    if rails:
        end = length / 2 - 1.2
        for x in (() if solid else (-h - 0.02, h + 0.02)):
            p.tube([(x, high + 0.95, -end), (x, high + 0.95, end)], [0.035, 0.035], T('iron'), sides=4, cap=False)
            for i in range(int(2 * end / 0.45) + 1):
                z = -end + i * 0.45
                _trim(p, x - 0.015, z - 0.015, x + 0.015, z + 0.015, high, high + 0.95, T('iron'), lid=False)
        for z in (-length / 4, length / 4):
            for x in (-h + 0.02, h - 0.18):
                _trim(p, x, z - 0.08, x + 0.16, z + 0.08, 0, high - 0.14, T('wood_dark'), solid=True)
    p.decks.append(((0.0, high + 0.01, -length / 2), (0.0, high + 0.01, length / 2), width))
    return p


def roof_perch(rng, length=4.0, width=1.2, high=3.0):
    """Walking points along z on a roof nobody can climb to: a place to stand someone.  Nothing is drawn; the roof
    is already there.  The layout must also list it under "perches", or the build leaves the points out."""
    p = Piece()
    p.hollow = True                                     # nothing here takes up ground
    p.decks.append(((0.0, high + 0.01, -length / 2), (0.0, high + 0.01, length / 2), width))
    return p


def cafe_table(rng):
    p = Piece()
    _table(p, 0.0, 0.0)
    return p


def fit_bus(rng, colour=None):
    """A country bus along z: full cover."""
    p = Piece()
    paint = T('paint_' + _pick(rng, colour, ('green', 'blue', 'red', 'yellow', 'white')))
    _box(p, -1.3, -5.2, 1.3, 5.2, 0.6, 2.9, paint, solid=False, bottom=True)
    for s in (-1, 1):
        _panel(p, (s, 0), s * 1.3, -0.3, 1.6, 2.5, 8.6, T('shutter_blue'), (0, 0, 8, 1))
        for z in (-3.6, 3.4):
            _box(p, s * 1.15 - 0.2, z - 0.5, s * 1.15 + 0.2, z + 0.5, 0, 0.95, T('iron'), kind='trim')
    _trim(p, -1.1, -4.6, 1.1, 3.6, 2.9, 3.2, T('wood_bare'))
    p.block(-1.3, -5.2, 1.3, 5.2, 0, 2.9)
    return p


def fit_booth(rng, w=4.0, d=3.0, colour=None, cloth=None):
    """A feast-day booth: painted boarding (full cover) under one sheet of striped canvas, high at the front."""
    p = Piece()
    paint = T('paint_' + _pick(rng, colour, ('green', 'blue', 'red', 'yellow', 'white')))
    stripe = T('awning_' + _pick(rng, cloth, ('red', 'blue', 'green', 'yellow')))
    x, z = w / 2, d / 2
    _lean_box(p, x, z, 2.2, 2.8, paint, stripe)
    for side in (-1, 1):
        _panel(p, (0, side), 0.0, side * z, 1.0, 1.9, w - 0.8, T('goods'), (0, 0, 1.5, 1))
    return p


def fit_crate(rng, w=4.0, d=3.0, high=2.4, texture='corrugated_rust'):
    """A solid box of any size: a shed, a stack, a wagon body or a tank."""
    p = Piece()
    _box(p, -w / 2, -d / 2, w / 2, d / 2, 0, high, T(texture), scale=(2.0, 2.0))
    return p


FIT = {f.__name__: f for f in (fit_hall, fit_church, fit_tower, arcade, roof_stair, roof_link, roof_perch,
                             cafe_table, fit_bus, fit_booth, fit_crate)}
assets.ASSETS.update(FIT)
assets.CATALOGUE['urban, fitted'] = list(FIT.values())
URBAN_FIT = FIT
