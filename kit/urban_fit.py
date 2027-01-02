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
                           _pick, _quad, _roof_access, _shell, _shelves, _sides, _sign, _skin, _slab, _table, _trim, _upper, _wall)
from urban_textures import T, sign_uv

SIDES = ('front', 'back', 'left', 'right')
HALL = 1.1              # half the width of a hallway
PASS = 1.2              # half the width of an entrance passage
ENDS = DOOR_W / 2 + THICK + 0.1
STAIR_W = 1.3           # the inside stair: width,
STAIR_GOING = 0.3       # depth of a step (rise 0.2),
STAIR_RUN = round(STOREY / 0.2) * STAIR_GOING
STAIR_FOOT = 1.2        # floor to stand on before its foot,
STAIR_HEAD = 1.4        # and upper floor past its top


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


def _stair_place(w, d, doors):
    """(x of the foot, x of the top, z side nearer the wall, z side nearer the room) for the inside stair: along the
    back wall, climbing towards +x, clear of the back doors and their passages."""
    halls = d >= 8.0
    half = PASS if halls else DOOR_W / 2 + 0.4
    spans, last = [], -w / 2 + THICK
    for c in sorted(c for s, c in doors if s == 'back'):
        spans.append((last, c - half))
        last = max(last, c + half)
    spans.append((last, w / 2 - THICK))
    a, b = max(spans, key=lambda v: v[1] - v[0])
    need = STAIR_FOOT + STAIR_RUN + STAIR_HEAD
    deep = (d / 2 - HALL - THICK) if halls else (d - 2 * THICK)
    if b - a < need or deep < STAIR_W + 1.2:
        raise ValueError('an inside stair needs %.1f m of back wall between doors and a %.1f m deep room; a %.1f x '
                         '%.1f m building has %.1f and %.1f' % (need, STAIR_W + 1.2, w, d, b - a, deep))
    foot = a + STAIR_FOOT + (b - a - need) / 2
    return foot, foot + STAIR_RUN, -d / 2 + THICK, -d / 2 + THICK + STAIR_W


def _inside_stair(p, stair):
    """The flight itself: steps and a rail on the room side, all level 1 (it lifts nothing while he climbs), and the
    walking surface from the floor to the upper floor."""
    foot, top, z0, z1 = stair
    steps = round(STOREY / 0.2)
    up, tex = STOREY / steps, T('wood_dark')
    for i in range(steps):
        _trim(p, foot + i * STAIR_GOING, z0, foot + (i + 1) * STAIR_GOING, z1, i * up, (i + 1) * up + 0.02, tex,
              bottom=True)
    p.tube([(foot, 0.95, z1), (top, STOREY + 0.95, z1)], [0.04, 0.04], T('iron'), sides=5)
    for i in range(0, steps + 1, 3):
        x = foot + i * STAIR_GOING
        _trim(p, x - 0.025, z1 - 0.025, x + 0.025, z1 + 0.025, i * up, i * up + 0.95, T('iron'), lid=False)
    for z in (z0 + 0.03, z1 - 0.03):                      # the strings the steps sit on
        _quad(p, [(foot, 0.0, z), (top, STOREY - 0.22, z), (top, STOREY, z), (foot + STAIR_GOING, 0.02, z)],
              [(0, 1), (2, 0), (2, -0.1), (0.1, 0.9)], tex)
    mid = (z0 + z1) / 2
    p.decks.append(((foot, 0.0, mid), (top, STOREY + 0.03, mid), STAIR_W))
    p.doors.append((foot - 0.8, mid, 1.0, 0.0))        # entered like a door: nothing is scattered at its foot


def _hall_interior(p, w, d, doors, free, inside, keep=None):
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
            if keep and sign < 0 and keep[0] < v < keep[1]:   # no cross wall through the stair
                continue
            if x0 + THICK + 0.3 < v < x1 - THICK - 0.3:
                _wall(p, 2, v, za + (0.1 if sign > 0 else 0), zb - (0 if sign > 0 else 0.1), [], STOREY, inside)
        # the hallway wall, with a doorway into every room and an opening where a passage meets it
        holes = [(c - 0.6, c + 0.6, 0, 2.3) for c in hall_doors]
        holes += [(max(c - PASS, x0 + THICK) + 0.1, min(c + PASS, x1 - THICK) - 0.1, 0, STOREY) for c in passes]
        _wall(p, 0, sign * HALL, x0 + THICK, x1 - THICK, sorted(holes), STOREY, inside)
        for c in hall_doors:
            p.doors.append((c, sign * HALL, 0, 1))
    return rooms, windows


def _row_interior(p, w, d, doors, free, inside, keep=None):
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
            if not (keep and keep[0] < v < keep[1]):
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
    roof 'upper': a walkable second floor with windows instead of painted storeys (_upper_floor).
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
    stair = _stair_place(w, d, doors) if roof == 'upper' else None
    keep = (stair[0] - STAIR_FOOT, stair[1] + STAIR_HEAD) if stair else None
    rooms, windows = (_hall_interior if halls else _row_interior)(p, w, d, doors, free, inside, keep)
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
        if keep and side == 'back' and a < keep[1] and b > keep[0]:      # the stair's room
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
    elif roof == 'upper':
        _inside_stair(p, stair)
        _upper_floor(p, rect, skin, stair)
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


def _upper_floor(p, rect, skin, stair):
    """A second floor people can fight from: one room with open windows (four to the front), reached by the inside
    stair (`stair` from _stair_place), under a flat roof.  Levels, as the roof-lifting rule wants: this floor and its
    walls are level 2, the roof over it level 3."""
    x0, z0, x1, z1 = rect
    foot, top, sz0, sz1 = stair
    ix0, iz0, ix1, iz1 = x0 + THICK, z0 + THICK, x1 - THICK, z1 - THICK
    hx, hz = foot + 0.6, sz1 + 0.05                          # the stairwell: from x = hx to the top, back of z = hz
    for r in ((ix0, hz, ix1, iz1), (ix0, iz0, hx, hz), (top, iz0, ix1, hz)):
        _flat(p, *r, STOREY + 0.025, T('tile_red'), 2, scale=2.0)
        _flat(p, *r, STOREY - 0.16, T('concrete_stained'), 2, scale=2.5, up=-1)
    for r in ((hx - 0.04, iz0, hx, hz), (hx, hz, top, hz + 0.04)):                 # the cut edge of the floor
        _trim(p, *r, STOREY - 0.16, STOREY + 0.025, T('wood_dark'), 2, lid=False)
    for a, b in (((hx, iz0), (hx, hz)), ((hx, hz), (top, hz))):                    # a rail round the well
        p.tube([(a[0], STOREY + 0.95, a[1]), (b[0], STOREY + 0.95, b[1])], [0.035, 0.035], T('iron'), sides=5,
               level=2)
        many = max(1, int(math.dist(a, b) / 0.45))
        for i in range(many + 1):
            x, z = a[0] + (b[0] - a[0]) * i / many, a[1] + (b[1] - a[1]) * i / many
            _trim(p, x - 0.02, z - 0.02, x + 0.02, z + 0.02, STOREY, STOREY + 0.95, T('iron'), 2, lid=False)
    y = STOREY + 0.03
    _deck_area(p, ix0, hz + 0.05, ix1, iz1, y)
    for a, b in ((ix0, hx), (top, ix1)):                     # beside the well: at its foot end, and off the top step
        p.decks.append(((a, y, (iz0 + hz + 0.6) / 2), (b, y, (iz0 + hz + 0.6) / 2), hz + 0.6 - iz0))
    z = hz + 3.2                                             # stock kept up here: cover, staggered, waist high
    while z < iz1 - 2.0:
        x = ix0 + 2.4 + (2.6 if int((z - hz) / 3.4) % 2 else 0.0)
        while x < ix1 - 2.4:
            _box(p, x - 0.8, z - 0.35, x + 0.8, z + 0.35, STOREY, STOREY + 1.1, T('wood_bare'), level=2, base=STOREY,
                 scale=(2.0, 1.2))
            x += 5.4
        z += 3.4
    wide = x1 - x0
    windows = {'front': [(x - 0.6, x + 0.6, 0.9, 2.3) for x in (-0.36 * wide, -0.14 * wide, 0.14 * wide, 0.36 * wide)],
               'back': [(x - 0.6, x + 0.6, 0.9, 2.3) for x in (-0.25 * wide, 0.25 * wide)
                        if not hx - 0.9 < x < top + 0.9],
               'left': [(-0.6, 0.6, 0.9, 2.3)], 'right': [(-0.6, 0.6, 0.9, 2.3)]}
    for side, (axis, at, a, b, _) in _sides(*rect).items():
        _wall(p, axis, at, a, b, windows[side], STOREY, skin, base=STOREY, level=2)
    green = T('shutter_green')                              # sills and open shutters, as on the floor below
    for side, n, face in (('front', (0, 1), z1), ('back', (0, -1), z0)):
        for lo, hi, sill, head in windows[side]:
            for c in (lo - 0.25, hi + 0.25):
                _panel(p, n, c, face, STOREY + sill, STOREY + head, 0.45, green, level=2)
            out = face + 0.14 * n[1]
            _trim(p, lo - 0.08, min(face, out), hi + 0.08, max(face, out), STOREY + sill - 0.1, STOREY + sill,
                  T('concrete_stained'), 2, bottom=True)
    _slab(p, rect, 2 * STOREY, T('tar'), level=3)
    for r in ((x0, z0, x1, z0 + 0.2), (x0, z1 - 0.2, x1, z1), (x0, z0, x0 + 0.2, z1), (x1 - 0.2, z0, x1, z1)):
        _trim(p, *r, 2 * STOREY, 2 * STOREY + 0.5, skin, 3, base=2 * STOREY - 3.0)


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
    _gable_z(p, -nave, z0, nave, z1 - 0.55, high, 3.0, T('rooftile_old'), skin)     # roof stops behind the parapet
    _mission_parapet(p, nave + 1.0, z1, high, skin)
    _trim(p, -0.12, z1 - 0.16, 0.12, z1 - 0.04, high + 3.8, high + 5.6, T('iron'), 2)
    _trim(p, -0.65, z1 - 0.16, 0.65, z1 - 0.04, high + 4.7, high + 4.95, T('iron'), 2)
    for x in (-w / 2 + 0.3, -nave, -2.4, 2.4, nave, w / 2 - 0.3):
        _trim(p, x - 0.3, z1, x + 0.3, z1 + 0.18, 0, high, T('concrete_plain'))
    _panel(p, (0, 1), 0.0, z1, 4.3, 6.6, 3.4, T('shutter_brown'))
    _flat(p, -6.0, z1, 6.0, z1 + 2.6, 0.075, T('concrete_stained'), kind='road')      # the apron at the doors
    if wear == 'worn':                          # the worn pictures repeat their holes in a grid on so big a wall
        for holed, smooth in ((skin, 'plaster_%s_smooth_foot'), (_upper(skin), 'plaster_%s_smooth')):
            for key in [k for k in p.meshes if k[0] == holed]:
                p.meshes[(T(smooth % colour),) + key[1:]] = p.meshes.pop(key)
    return p


def _mission_parapet(p, half, z1, high, skin):
    """The curved head of a mission front: rounded shoulders, a hollow sweep and a rounded middle gable, under a
    thin coping.  Scenery: blocks nothing."""
    turn = [math.pi / 2 * i / 8 for i in range(9)]
    side = [(1.0, 0.0)]                                                   # (share of `half`, height above `high`)
    side += [(1.0 - 0.16 * (1 - math.cos(a)), 0.9 + 1.1 * math.sin(a)) for a in turn]
    side += [(0.62 - 0.16 * math.sin(a), 2.0 + 0.7 * (1 - math.cos(a))) for a in turn]
    side += [(0.46 * math.cos(a), 2.7 + 1.1 * math.sin(a)) for a in turn[1:]]
    line = [(t * half, high + h) for t, h in side]
    line += [(-x, y) for x, y in reversed(line[:-1])]                     # from +x over the top to -x
    base, back = high - 3.0, z1 - 0.2
    wall = p.mesh(_upper(skin), 2, 'trim')
    uv = lambda x, y: (x / 3.0, -(y - base) / 3.0)
    for (ax, ay), (bx, by) in zip(line, line[1:]):
        if abs(ax - bx) < 1e-6:                                           # the upright ends
            end = 1 if ax > 0 else -1
            wall.poly([(ax, ay, back), (ax, ay, z1), (bx, by, z1), (bx, by, back)],
                      [uv(back, ay), uv(z1, ay), uv(z1, by), uv(back, by)], (end, 0, 0))
            continue
        for z, way in ((z1, 1), (back, -1)):
            q = [(ax, high), (bx, high), (bx, by), (ax, ay)]
            if ay - high < 1e-6:
                q = q[:3]
            elif by - high < 1e-6:
                q = [q[0], q[1], q[3]]
            wall.poly([(x, y, z) for x, y in q], [uv(x, y) for x, y in q], (0, 0, way))
    # the coping: a band along the curve, a little proud of the wall on both faces
    curve = line[1:-1]
    outer = []
    for i, (x, y) in enumerate(curve):
        (ax, ay), (bx, by) = curve[max(i - 1, 0)], curve[min(i + 1, len(curve) - 1)]
        nx, ny = by - ay, ax - bx
        n = math.hypot(nx, ny) or 1.0
        if i in (0, len(curve) - 1):                                      # square to the upright ends
            nx, ny, n = (1.0 if x > 0 else -1.0), 0.0, 1.0
        outer.append((x + 0.14 * nx / n, y + 0.14 * ny / n))
    stone = p.mesh(T('concrete_plain'), 2, 'trim')
    front, rear = z1 + 0.08, back - 0.08
    for i in range(len(curve) - 1):
        a, b, c, d = curve[i], curve[i + 1], outer[i + 1], outer[i]
        u, v = i * 0.25, (i + 1) * 0.25
        for z, way in ((front, 1), (rear, -1)):
            stone.poly([(x, y, z) for x, y in (a, b, c, d)], [(u, 0.1), (v, 0.1), (v, 0), (u, 0)], (0, 0, way))
        up = (d[0] - a[0] + c[0] - b[0], d[1] - a[1] + c[1] - b[1], 0)
        for (s, t), facing in (((d, c), up), ((a, b), (-up[0], -up[1], 0))):
            stone.poly([(s[0], s[1], rear), (t[0], t[1], rear), (t[0], t[1], front), (s[0], s[1], front)],
                       [(u, 0), (v, 0), (v, 0.15), (u, 0.15)], facing)
    for (x, y), (ox, oy) in ((curve[0], outer[0]), (curve[-1], outer[-1])):
        stone.poly([(x, y, rear), (ox, oy, rear), (ox, oy, front), (x, y, front)],
                   [(0, 0), (0.1, 0), (0.1, 0.15), (0, 0.15)], (0, -1, 0))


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
