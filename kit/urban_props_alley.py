"""Alley and street dressing: paint and paper on walls, pipes, meters, cables, bins, bags, pallets, skips.

Wall pieces stand like the other facade pieces: the origin is on the ground at the face of the wall, the wall is
behind (-z) and the piece sticks out towards +z.  Nothing here makes turn points; paint and paper stop nothing.
`dressed_wall` puts a whole stretch of them up in one layout entry, and `dress_alley` writes the entries for both
sides of an alley.  See docs/ASSETS-URBAN.md.
"""
import math
import random

import assets
import urban_textures
import urban_textures_art as art
from geom import Piece, turn
from urban_props_shapes import T, box, pick, poly, tube


def _decal(p, key, n, x, y, width, z=0.025):
    """Picture n of one of the art atlases on the wall, its bottom edge at y.  Cut-out: drawn like foliage, so it
    stops neither walkers nor bullets."""
    wide_m, high_m = art.CELLS[key][2:]
    height = width * high_m / wide_m
    u0, v0, u1, v1 = art.cell_uv(key, n)
    h = width / 2
    # read from the front, whose left is +x
    p.mesh(T(key), 1, 'decal').poly([(x - h, y, z), (x + h, y, z), (x + h, y + height, z), (x - h, y + height, z)],
                                   [(u1, v1), (u0, v1), (u0, v0), (u1, v0)], (0, 0, 1))


def graffiti(rng, n=None, width=3.0, y=0.45):
    """A slogan or tag in spray paint or brush.  n: which of the eight."""
    p = Piece()
    _decal(p, 'graffiti', rng.randrange(8) if n is None else n, 0.0, y, width)
    return p


def wall_advert(rng, n=None, width=3.2, y=1.3):
    """A faded advert painted on a blank wall."""
    p = Piece()
    _decal(p, 'wall_ads', rng.randrange(8) if n is None else n, 0.0, y, width, 0.02)
    return p


def wall_bills(rng, n=None, width=2.0, y=0.35):
    """A patch of pasted and torn bills."""
    p = Piece()
    _decal(p, 'bills', rng.randrange(4) if n is None else n, 0.0, y, width, 0.03)
    return p


def wall_patch(rng, n=None, width=1.8, y=0.05):
    """Fallen render with the brick showing."""
    p = Piece()
    _decal(p, 'patches', rng.randrange(4) if n is None else n, 0.0, y, width, 0.015)
    return p


WIDE = (3.0, 3.0)                   # metres to a picture on thin bars: as coarse as the game's own


def wall_pipes(rng, high=5.5, runs=None):
    """Two or three service pipes up a wall with their brackets, elbows and a stopcock."""
    p = Piece()
    x = -0.35
    for k in range(runs or rng.randint(2, 3)):
        tex = T(rng.choice(('rust', 'iron', 'paint_green', 'paint_white')))
        r = rng.choice((0.03, 0.045, 0.06))
        top = high * rng.uniform(0.7, 1.0)
        bend = rng.uniform(1.6, 2.6)
        if k == 1:                                            # one dives into the wall part way up
            tube(p, tex, [(x, 0, 0.09), (x, bend - 0.12, 0.09), (x + 0.1, bend, 0.09), (x + 0.55, bend, 0.09),
                          (x + 0.62, bend, 0.0)], r, sides=5, scale=WIDE)
        else:
            tube(p, tex, [(x, 0, 0.09), (x, top, 0.09), (x, top + 0.05, 0.0)], r, sides=5, scale=WIDE)
        y = 0.4
        while y < (bend if k == 1 else top):
            box(p, T('iron'), x - r - 0.025, 0.0, x + r + 0.025, 0.09, y, y + 0.05, bottom=True)
            y += 1.5
        if k == 0:
            box(p, T('paint_red'), x - 0.08, 0.1, x + 0.08, 0.2, 1.1, 1.14, bottom=True)
        x += rng.uniform(0.2, 0.34)
    return p


def meter_bank(rng, count=None, y=1.2):
    """Electricity meters in steel cases with their conduits and a fuse box: a back-wall clutter."""
    p = Piece()
    count = count or rng.randint(2, 4)
    x = -count * 0.18
    skin = T(rng.choice(('iron', 'rust', 'paint_white')))
    for k in range(count):
        yy = y + rng.uniform(-0.05, 0.08)
        box(p, skin, x, 0.0, x + 0.28, 0.14, yy, yy + 0.42, bottom=True, scale=2.2)
        dial = [(x + 0.14 + 0.075 * math.cos(math.tau * i / 8), yy + 0.27 + 0.075 * math.sin(math.tau * i / 8), 0.145)
                for i in range(8)]
        poly(p, T('clock'), dial, (0, 0, 1))
        tube(p, T('iron'), [(x + 0.14, yy + 0.42, 0.05), (x + 0.14, y + 0.75, 0.05), (x + 0.14, y + 0.8 + k * 0.03, 0.02)],
             0.016, sides=4, scale=WIDE)
        x += 0.36
    box(p, T('paint_green'), x + 0.05, 0.0, x + 0.4, 0.12, y - 0.1, y + 0.45, bottom=True, scale=2.2)
    tube(p, T('iron'), [(-count * 0.18, y + 0.8, 0.04), (x + 0.25, y + 0.8, 0.04), (x + 0.25, y + 0.45, 0.04)], 0.022,
         sides=4, scale=WIDE)
    tube(p, T('iron'), [(x + 0.22, y - 0.1, 0.04), (x + 0.22, 0.0, 0.04)], 0.022, sides=4, scale=WIDE)
    return p


def cable_run(rng, length=8.0, y=3.6):
    """Sagging power and telephone cables stapled along a wall, one of them hanging loose."""
    p = Piece()
    h = length / 2
    for k in range(3):
        yy = y - k * 0.14 + rng.uniform(-0.04, 0.04)
        at = [-h, -h / 2 + rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), h / 2 + rng.uniform(-0.5, 0.5), h]
        path = []
        for a, b in zip(at, at[1:]):
            path += [(a, yy, 0.05), ((a + b) / 2, yy - rng.uniform(0.05, 0.22), 0.07)]
        path.append((h, yy, 0.05))
        tube(p, T('tar'), path, 0.011, sides=3, cap=False)
    for x in (-h + 0.1, 0.0, h - 0.1):
        box(p, T('iron'), x - 0.03, 0.0, x + 0.03, 0.08, y - 0.34, y + 0.05, bottom=True)
    x = rng.uniform(-h / 2, h / 2)
    tube(p, T('tar'), [(x, y - 0.1, 0.06), (x + 0.1, y - 0.9, 0.09), (x + 0.05, y - 1.5, 0.05)], 0.01, sides=3)
    return p


def vent_duct(rng, y=2.2, high=5.0):
    """A kitchen or workshop extractor: louvred box and a galvanised duct climbing the wall."""
    p = Piece()
    skin = T(rng.choice(('corrugated_galv', 'paint_white', 'rust')))
    box(p, skin, -0.3, 0.0, 0.3, 0.3, y, y + 0.55, bottom=True, scale=1.0)
    for k in range(5):
        box(p, T('iron'), -0.24, 0.3, 0.24, 0.33, y + 0.08 + k * 0.09, y + 0.12 + k * 0.09, bottom=True)
    box(p, skin, -0.14, 0.0, 0.14, 0.24, y + 0.55, high, scale=1.0)
    box(p, T('iron'), -0.2, 0.0, 0.2, 0.3, high, high + 0.08, bottom=True)
    return p


def skip(rng, colour=None, lid=None):
    """A wheeled steel refuse container in the town's colours, long side along x: half cover.
    colour: green, blue, rust; lid: 'shut', 'open' or 'half'."""
    colour = pick(rng, colour, ('green', 'green', 'blue', 'rust'))
    lid = pick(rng, lid, ('shut', 'shut', 'open', 'half'))
    side, iron = T('dumpster_' + colour), T('iron')
    p = Piece()
    low, high = 0.22, 1.18
    b, t = (0.82, 0.48), (0.98, 0.62)                    # half sizes at the bottom and at the rim

    def face(pts, way, uv=((0, 1), (1, 1), (1, 0), (0, 0)), tex=side):
        poly(p, tex, pts, way, list(uv))
    for s in (-1, 1):                                    # the lettering reads from whichever side
        face([(-b[0], low, s * b[1]), (b[0], low, s * b[1]), (t[0], high, s * t[1]), (-t[0], high, s * t[1])],
             (0, -0.1, s), ((1, 1), (0, 1), (0, 0), (1, 0)) if s > 0 else ((0, 1), (1, 1), (1, 0), (0, 0)))
        face([(s * b[0], low, -b[1]), (s * b[0], low, b[1]), (s * t[0], high, t[1]), (s * t[0], high, -t[1])],
             (s, -0.1, 0), ((0.05, 1), (0.6, 1), (0.65, 0), (0, 0)) if s > 0 else
             ((0.65, 1), (0.05, 1), (0, 0), (0.6, 0)))
        for x in (s * (b[0] - 0.14),):                   # castors and lifting pins
            for z in (-b[1] + 0.1, b[1] - 0.1):
                assets.wheel(p, x, 0.11, z, 0.11, 0.07, 0, sides=8)
                box(p, iron, x - 0.04, z - 0.04, x + 0.04, z + 0.04, 0.18, low + 0.02)
        box(p, iron, s * t[0] - 0.05, -0.12, s * t[0] + 0.07, 0.12, 0.86, 0.96, bottom=True)
    for z0, z1 in ((-t[1] - 0.04, -t[1] + 0.03), (t[1] - 0.03, t[1] + 0.04)):     # rim
        box(p, iron, -t[0] - 0.04, z0, t[0] + 0.04, z1, high - 0.05, high + 0.03, bottom=True)
    for x0, x1 in ((-t[0] - 0.04, -t[0] + 0.03), (t[0] - 0.03, t[0] + 0.04)):
        box(p, iron, x0, -t[1] + 0.03, x1, t[1] - 0.03, high - 0.05, high + 0.03, bottom=True)
    for half, x0, x1 in ((0, -t[0], -0.01), (1, 0.01, t[0])):
        up = lid == 'open' or (lid == 'half' and half)
        if up:                                                # thrown back against the hinge side
            pts = [(x0, high + 0.02, -t[1]), (x1, high + 0.02, -t[1]), (x1, high + 0.95, -t[1] - 0.32),
                   (x0, high + 0.95, -t[1] - 0.32)]
            for way, (near, far) in (((0, 0.3, 1), (.5, 0)), ((0, -0.3, -1), (0, .5))):
                face(pts, way, ((near, .9), (far, .9), (far, .2), (near, .2)))
        else:
            pts = [(x0, high + 0.14, -t[1]), (x1, high + 0.14, -t[1]), (x1, high + 0.05, t[1]),
                   (x0, high + 0.05, t[1])]
            for way, (near, far) in (((0, 1, 0.07), (.5, 0)), ((0, -1, -0.07), (0, .5))):
                face(pts, way, ((near, .2), (far, .2), (far, .9), (near, .9)))
    if lid != 'shut':                                          # heaped refuse inside
        heap = [(-t[0] + 0.06, 1.0, -t[1] + 0.06), (t[0] - 0.06, 1.0, -t[1] + 0.06),
                (t[0] - 0.06, 1.0, t[1] - 0.06), (-t[0] + 0.06, 1.0, t[1] - 0.06)]
        top = (rng.uniform(-0.3, 0.3), high + 0.04, 0.0)
        for a, c in zip(heap, heap[1:] + heap[:1]):
            poly(p, 'obj_metal@container_004j', [a, c, top], (0, 1, 0), [(0.53, 0.45), (0.97, 0.45), (0.75, 0.08)])
    p.block(-t[0], -t[1], t[0], t[1], 0, high)
    return p


def _trimmed(part):
    """The same piece with nothing that could make a turn point."""
    out = Piece()
    for (texture, level, kind), mesh in part.meshes.items():
        m = out.mesh(texture, level, 'trim' if kind == 'solid' else kind)
        base = len(m.verts)
        m.verts += mesh.verts
        m.uvs += mesh.uvs
        m.faces += [tuple(i + base for i in f) for f in mesh.faces]
    out.solids = part.solids
    return out


def _add(p, part, x, z=0.0, yaw=0.0, solid=True):
    """Put a piece into p at (x, 0, z), turned by yaw radians."""
    part = _trimmed(part).place(x, 0.0, z, yaw)
    for key, mesh in part.meshes.items():
        m = p.mesh(*key)
        base = len(m.verts)
        m.verts += mesh.verts
        m.uvs += mesh.uvs
        m.faces += [tuple(i + base for i in f) for f in mesh.faces]
    if solid:
        p.solids += part.solids


def bin_cluster(rng, count=None):
    """The game's own dustbins and drums stood by a wall."""
    p = Piece()
    x = 0.0
    names = []
    for _ in range(count or rng.randint(2, 3)):
        names.append(rng.choice(('game_trash_can', 'game_trash_can', 'game_barrel', 'game_wood_barrel')))
    x = -0.4 * (len(names) - 1)
    for name in names:
        dz = rng.uniform(-0.06, 0.06)
        assets._stamp(p, name, x, 0.0, dz, rng.uniform(0, math.tau), (0.9, 0.9, 0.9))
        p.block(x - 0.32, dz - 0.32, x + 0.32, dz + 0.32, 0, 0.95)
        x += 0.8
    return p


def bin_bags(rng, count=None):
    """A heap of tied rubbish bags with litter round them.  Walked over."""
    import urban_prefabs
    p = Piece()
    urban_prefabs._litter(p, rng, 0.0, 0.0, rng.uniform(0.5, 0.75), 0.08)
    for _ in range(count or rng.randint(3, 6)):
        urban_prefabs._sack(p, rng, rng.uniform(-0.55, 0.55), rng.uniform(-0.2, 0.2), rng.uniform(0.2, 0.3))
    return p


def litter(rng, radius=0.8):
    """Loose paper and tins drifted on the ground.  Walked over."""
    import urban_prefabs
    p = Piece()
    urban_prefabs._litter(p, rng, 0.0, 0.0, radius, 0.05)
    return p


def pallet_lean(rng, count=None):
    """Pallets stood on edge against a wall."""
    p = Piece()
    x = -0.6
    for k in range(count or rng.randint(2, 4)):
        lean = 0.22 + k * 0.02
        z = 0.06 + k * 0.17
        wood = rng.choice(assets.PLANKS)
        def at(u, v, d=0.0, x=x + rng.uniform(-0.15, 0.15), z=z, lean=lean):
            return (x + u, v * math.cos(lean), z + (1.1 - v) * math.sin(lean) + d)
        for v in (0.0, 0.24, 0.5, 0.76, 1.0):                                    # boards
            q = [at(0, v, .1), at(1.2, v, .1), at(1.2, v + .12, .1), at(0, v + .12, .1)]
            poly(p, wood, q, (0, 0, 1), [(0, v + .12), (.8, v + .12), (.8, v), (0, v)])
        for u in (0.0, 0.54, 1.08):                                              # bearers behind them
            q = [at(u, 0, .0), at(u + .12, 0, .0), at(u + .12, 1.12, .0), at(u, 1.12, .0)]
            poly(p, wood, q, (0, 0, 1), [(0, 1), (.1, 1), (.1, 0), (0, 0)])
    return p


def fit_crate(rng, w=4.0, d=3.0, high=2.4, texture='corrugated_rust'):
    """A solid box of any size.  Wooden ones are stacks of crates, each face of a crate one picture."""
    import urban_prefabs
    p = Piece()
    if not texture.startswith('wood') or high > 2.6:
        urban_prefabs._box(p, -w / 2, -d / 2, w / 2, d / 2, 0, high, T(texture), scale=(2.0, 2.0))
        return p
    cube = min(1.1, max(0.55, min(high, d)))
    nx, ny, nz = max(1, round(w / cube)), max(1, round(high / cube)), max(1, round(d / cube))
    cw, ch, cd = w / nx, high / ny, d / nz
    for i in range(nx):
        for j in range(ny):
            for k in range(nz):
                x, y, z = -w / 2 + (i + .5) * cw, j * ch, -d / 2 + (k + .5) * cd
                key = rng.choice(('crate', 'crate', 'crate_stencil'))
                _crate_faces(p, x, y, z, cw - .02, ch - .01, cd - .02, key)
    p.block(-w / 2, -d / 2, w / 2, d / 2, 0, high)
    return p


def _crate_faces(p, x, y, z, w, h, d, key):
    x0, x1, z0, z1, y1 = x - w / 2, x + w / 2, z - d / 2, z + d / 2, y + h
    uv = [(0, 1), (1, 1), (1, 0), (0, 0)]
    for pts, way in (([(x0, y, z0), (x1, y, z0), (x1, y1, z0), (x0, y1, z0)], (0, 0, -1)),
                     ([(x1, y, z1), (x0, y, z1), (x0, y1, z1), (x1, y1, z1)], (0, 0, 1)),
                     ([(x0, y, z1), (x0, y, z0), (x0, y1, z0), (x0, y1, z1)], (-1, 0, 0)),
                     ([(x1, y, z0), (x1, y, z1), (x1, y1, z1), (x1, y1, z0)], (1, 0, 0))):
        poly(p, T(key), pts, way, uv, kind='solid')
    poly(p, T('crate_lid'), [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], (0, 1, 0), uv, kind='solid')


def fit_bus(rng, colour=None):
    """A country bus lying along z (the footprint urban_fit asks for), in place of its plain box."""
    import urban_props_landmarks
    return urban_props_landmarks.bus(rng, 10.4, 2.6, 'ok', colour).place(0.0, 0.0, 0.0, math.pi / 2)


def dressed_wall(rng, length=10.0, height=3.0, paint=1.0, ground=1.0, services=True):
    """A stretch of back wall dressed in one go: paint, bills and patches on it, pipes, meters and cables, and
    clutter at its foot (never more than 0.9 m out).  paint, ground: 0 none, 1 usual, 2 crowded.  height: the wall's
    top, nothing goes above it but the duct."""
    p = Piece()
    h = length / 2
    slots, x = [], -h + 0.3
    while x < h - 1.5:
        wide = rng.uniform(2.4, 3.6)
        wide = min(wide, h - 0.3 - x)
        slots.append((x + wide / 2, wide))
        x += wide + rng.uniform(0.1, 0.5)
    for i, (c, wide) in enumerate(slots):
        if rng.random() < 0.55 * paint:
            kind = rng.choice(('graffiti', 'graffiti', 'graffiti', 'bills', 'ads' if height >= 3 else 'bills'))
            if kind == 'graffiti':
                width = min(wide, 3.0)
                _add(p, graffiti(rng, None, width, rng.uniform(0.3, min(0.8, height - width / 2))), c)
            elif kind == 'bills':
                _add(p, wall_bills(rng, None, min(wide, 2.0)), c)
            else:
                _add(p, wall_advert(rng, None, min(wide, 3.2), height - min(wide, 3.2) / 2 - 0.15), c)
        if rng.random() < 0.3:
            _add(p, wall_patch(rng, None, rng.uniform(1.0, min(wide, 2.0)), rng.choice((0.02, height * 0.4))),
                 c + rng.uniform(-0.4, 0.4))
    if services:
        if length >= 5:
            _add(p, cable_run(rng, length - 0.6, height - 0.25), 0.0)
        spots = [-h + 0.5, h - 0.9] + ([0.0] if length >= 9 else [])
        rng.shuffle(spots)
        _add(p, wall_pipes(rng, height), spots[0])
        if rng.random() < 0.6:
            _add(p, meter_bank(rng), spots[1])
        elif height >= 3:
            _add(p, vent_duct(rng, 1.9, height + 0.6), spots[1])
    if ground:
        x = -h + 0.9
        while x < h - 0.9:
            if rng.random() < 0.5 * ground:
                what = rng.choice(('bags', 'bins', 'crates', 'pallets', 'litter', 'skip'))
                if what == 'bags':
                    _add(p, bin_bags(rng, rng.randint(2, 4)), x, 0.42)
                elif what == 'bins':
                    _add(p, bin_cluster(rng, 2), x, 0.45)
                elif what == 'crates':
                    part = Piece()
                    assets._stamp(part, 'game_box', yaw=rng.uniform(-0.2, 0.2), scale=(0.8, 1.0, 0.8))
                    assets._stamp(part, 'game_box_small', rng.uniform(-0.15, 0.15), 0.5, 0.0, rng.uniform(0, 1.5))
                    part.block(-0.42, -0.42, 0.42, 0.42, 0, 1.0)
                    _add(p, part, x, 0.48)
                elif what == 'pallets':
                    _add(p, pallet_lean(rng), x)
                elif what == 'skip' and length - abs(x) * 2 > 0.6:
                    _add(p, skip(rng, None, rng.choice(('shut', 'half'))), x, 0.66)
                else:
                    _add(p, litter(rng, 0.6), x, 0.45)
                x += 1.9
            else:
                if rng.random() < 0.3:
                    _add(p, litter(rng, rng.uniform(0.35, 0.6)), x, 0.3)
                x += 1.2
    return p


def dress_alley(a, b, width, seed=1, height=3.0, **options):
    """Layout entries ("place") for both sides of an alley whose centre line runs a = (x, z) to b and whose walls
    stand `width` apart.  options go to dressed_wall.  Keep width at 3 m or more if there is clutter on the ground
    (narrower: ground=0)."""
    (ax, az), (bx, bz) = a, b
    long = math.hypot(bx - ax, bz - az)
    ux, uz = (bx - ax) / long, (bz - az) / long
    rng, out = random.Random(seed), []
    many = max(1, round(long / 9.0))
    for side in (-1, 1):
        nx, nz = -uz * side, ux * side                      # out from the middle towards this wall
        for i in range(many):
            t = long * (i + 0.5) / many
            more = dict({'length': round(long / many, 2), 'height': height}, **options)
            if width < 3.0:
                more.setdefault('ground', 0)
            elif side > 0:
                more.setdefault('ground', 0.5)              # clutter mostly on one side, so there is a way through
            out.append({'asset': 'dressed_wall',
                        'at': [round(ax + ux * t + nx * width / 2, 2), round(az + uz * t + nz * width / 2, 2)],
                        'yaw': round(math.degrees(math.atan2(-nx, -nz)) % 360, 1), 'options': more})
            rng.random()
    return out


CATALOGUE = [graffiti, wall_advert, wall_bills, wall_patch, wall_pipes, meter_bank, cable_run, vent_duct, skip,
             bin_cluster, bin_bags, litter, pallet_lean, dressed_wall]
PROPS = {f.__name__: f for f in CATALOGUE}
assets.CATALOGUE['alley dressing'] = CATALOGUE
assets.ASSETS['fit_crate'] = fit_crate                     # in place of the plain boxes of urban_fit
assets.ASSETS['fit_bus'] = fit_bus
