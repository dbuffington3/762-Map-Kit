"""Landmarks: the things that make a map read as a station, a port, a tank farm, a cemetery, a stadium.

urban_prefabs.py imports every urban_props*.py, so everything in PROPS is in kit.assets.ASSETS and layout files
can name it.  Importing this module on its own works too.  Textures: urban_textures_landmarks.py.

HOOKS FOR THE MOCK-UP CONVERTER (kit/urban_mockup.py)
    import urban_props_landmarks as landmarks

    landmarks.COVER      {mock-up cover kind: function(rng, cover) -> (asset, yaw, options)}
        cover: the mock-up's dict (kind, at, size, rotation).  yaw is absolute, in layout degrees (the rotation is
        already in it).  Kinds: shed, tank, wagon, boat, pipes, grave, bus, stack, statue.  Use these before the
        converter's own table.
        'statue': a 9 m one is a column monument, a 5 m one the radio mast, smaller ones a plinth and figure.

    landmarks.BUILDINGS  [(label keyword, function(rng, building, cx, cz, w, d, yaw, free) -> (asset, yaw, options)
                         or None)]
        keyword: a lower-case substring of the building's label; try them in order and take the first that does not
        return None.  cx, cz: the footprint's middle; w, d: its size in its own axes; yaw: -rotation in degrees;
        free: Plan.free_sides for it.  The returned yaw is absolute.  Place the item at (cx, cz).  Try these BEFORE
        the converter's own rules, ruined buildings included.

    landmarks.DOORED     asset names that are walk-in buildings or have stairs: register their doors (as for
        fit_hall) so that no cover is put in front of them.

COVER HEIGHTS: waist (about 1 m) to crouch behind: tombs, pipes, flat wagons, boats, barriers.  Full (over 2 m):
sheds, box wagons, buses, wreck stacks, vaults, walls.  Stairs, never ladders.

PIECES A MAP SCRIPT PLACES ITSELF (through `extra`), x along the length, front +z:
    rail_track(length)  locomotive  platform_canopy(length)  wagon(kind='box'|'flat'|'cane'|'tank')
    jetty(length, width)  lighthouse(high)  dock_crane  tower_crane(high)  scaffold(length)
    watch_tower(high, masonry)  prison_wall(length)  fort_wall(length)  hoarding(length)
    aqueduct_pier(w, d, span)  bullring_barrier(length)  stand(w, d, rooms)  market_roof(w, d)
    tent(w, d, collapsed)  radio_mast(high)  floodlight(high)  goal_posts(width)  headframe(high)
    helipad(size)  windsock  fuel_pumps  loading_rack(length)  boom_barrier(length)  vault  niche_wall(length)
    fallen_span(length, width)  c47_wreck(length)  chimney_stack(size, high)
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import urban_textures_landmarks           # noqa: F401,E402  (registers the textures)
import urban_prefabs                      # noqa: E402  (may import this module again, half made: see the end)
import assets                             # noqa: E402
import urban_fit                          # noqa: E402
import assets
from geom import Piece, turn              # noqa: E402
from urban_prefabs import (_box, _deck_area, _flat, _floor, _join, _panel, _quad, _roof_access, _shell,  # noqa: E402
                           _sign, _slab, _trim, _wall)
from urban_props_shapes import T, ball, lathe, poly, put, sheet, tube        # noqa: E402

import urban_textures_props               # noqa: F401,E402
from urban_textures import SIGNS            # noqa: E402
from urban_textures_art import cell_uv      # noqa: E402

STOREY, THICK = 3.0, 0.2
DOOR_W = 1.4


# ================================================================================================ helpers
def _turned(part, yaw):
    return part.place(0.0, 0.0, 0.0, math.radians(yaw))


def _along_z(build):
    """Build something lying along z, give it back lying along x."""
    p = Piece()
    build(p)
    return _turned(p, 90)


def _wheel(p, x, z, r=0.45, w=0.3, tex=None):
    """A wheel whose axle runs along z.  Rubber wheels are mapped as the game maps them; tex: a plain disc instead
    (railway wheels)."""
    if tex is None:
        assets.wheel(p, x, r, z, r, w, 2)
        return
    n = 12
    rim = [(x + r * math.cos(math.tau * i / n), r + r * math.sin(math.tau * i / n)) for i in range(n)]
    for side in (-1, 1):
        zz = z + side * w / 2
        poly(p, tex, [(a, b, zz) for a, b in rim], (0, 0, side))
        poly(p, T('iron'), [(x + (a - x) * .45, r + (b - r) * .45, zz + side * .012) for a, b in rim], (0, 0, side))
    for i in range(n):
        (a0, b0), (a1, b1) = rim[i], rim[(i + 1) % n]
        poly(p, tex, [(a0, b0, z - w / 2), (a1, b1, z - w / 2), (a1, b1, z + w / 2), (a0, b0, z + w / 2)],
             ((a0 + a1) / 2 - x, (b0 + b1) / 2 - r, 0))


def _round_block(p, cx, cz, r, y1, y0=0.0):
    """Stop walkers at a round thing: eight turned boxes make a sixteen-sided outline."""
    side = r * math.tan(math.pi / 16)
    for k in range(8):
        p.block(cx - r, cz - side, cx + r, cz + side, y0, y1, yaw=k * math.pi / 8)


def _bar(p, tex, a, b, r=0.05, sides=4):
    tube(p, tex, [a, b], r, sides=sides, cap=False)


def _lattice(p, tex, low, high, y0, y1, bays, r=0.09, brace=0.045, cx=0.0, cz=0.0, bands=None):
    """A square lattice mast from half width `low` at y0 to `high` at y1."""
    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    ring = lambda k: [(cx + u * (low + (high - low) * k / bays), y0 + (y1 - y0) * k / bays,
                       cz + v * (low + (high - low) * k / bays)) for u, v in corners]
    for k in range(bays):
        a, b = ring(k), ring(k + 1)
        t = bands[k % len(bands)] if bands else tex
        for i in range(4):
            j = (i + 1) % 4
            _bar(p, t, a[i], b[i], r, 5)
            _bar(p, t, b[i], b[j], brace)
            _bar(p, t, a[i], b[j], brace, 3)


def _arch_roof(p, x0, z0, x1, z1, eave, rise, tex, n=10, level=2):
    """A barrel roof whose ridge runs along z, with the two end walls filled."""
    mid, half = (x0 + x1) / 2, (x1 - x0) / 2
    pts = [(mid - half * math.cos(math.pi * k / n), eave + rise * math.sin(math.pi * k / n)) for k in range(n + 1)]
    long = (z1 - z0) / 3.0
    for k in range(n):
        (ax, ay), (bx, by) = pts[k], pts[k + 1]
        q = [(ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1)]
        uv = [(0, k * .6), (0, (k + 1) * .6), (long, (k + 1) * .6), (long, k * .6)]
        out = ((ax + bx) / 2 - mid, (ay + by) / 2 - eave + .2, 0)
        poly(p, tex, q, out, uv, 'solid', level)
        poly(p, T('rust'), [(a, b - .06, c) for a, b, c in q], tuple(-v for v in out), uv, 'trim', level)
    for z, s in ((z0 + .1, -1), (z1 - .1, 1)):
        for k in range(n):
            (ax, ay), (bx, by) = pts[k], pts[k + 1]
            sheet(p, tex, [(ax, eave, z), (bx, eave, z), (bx, by, z), (ax, ay, z)], level=level)


def _gable_roof(p, x0, z0, x1, z1, eave, rise, tex, over=0.35, level=2):
    """A two-slope roof, ridge along the longer side."""
    if z1 - z0 > x1 - x0:
        part = Piece()
        _gable_roof(part, -(z1 - z0) / 2, -(x1 - x0) / 2, (z1 - z0) / 2, (x1 - x0) / 2, eave, rise, tex, over, level)
        _join(p, part.place((x0 + x1) / 2, 0.0, (z0 + z1) / 2, math.pi / 2))
        return
    mid = (z0 + z1) / 2
    for edge, s in ((z0 - over, -1), (z1 + over, 1)):
        q = [(x0 - over, eave - .05, edge), (x1 + over, eave - .05, edge), (x1 + over, eave + rise, mid),
             (x0 - over, eave + rise, mid)]
        uv = [(0, 0), ((x1 - x0) / 2.5, 0), ((x1 - x0) / 2.5, (mid - z0) / 2.5), (0, (mid - z0) / 2.5)]
        poly(p, tex, q, (0, 1, s * .4), uv, 'solid', level)
        poly(p, T('rust'), [(a, b - .06, c) for a, b, c in q], (0, -1, -s * .4), uv, 'trim', level)
    for x, s in ((x0 + .05, -1), (x1 - .05, 1)):
        sheet(p, tex, [(x, eave, z0), (x, eave, z1), (x, eave + rise - .05, mid)], level=level)


def _sides_free(free, w, d):
    return free if free is not None else {'front': [[-w / 2, w / 2]], 'back': [[-w / 2, w / 2]],
                                          'left': [[-d / 2, d / 2]], 'right': [[-d / 2, d / 2]]}


def _door_at(spans, want, width, lo, hi):
    """A doorway centre of `width` on a side, as near `want` as open ground allows, or None."""
    best = None
    for a, b in spans:
        a, b = max(a + width / 2 + .1, lo + width / 2 + .4), min(b - width / 2 - .1, hi - width / 2 - .4)
        if a <= b:
            c = min(max(want, a), b)
            if best is None or abs(c - want) < abs(best - want):
                best = c
    return best


def _openings(free, w, d, width, sides=('front', 'back', 'left', 'right')):
    """{side: [centre]}: one wide doorway on every side with open ground, two on long ones."""
    out = {}
    for side in sides:
        half = (w if side in ('front', 'back') else d) / 2
        wants = (-half * .5, half * .5) if half > 17 else (0.0,)
        for want in wants:
            c = _door_at(free.get(side, ()), want, width, -half, half)
            if c is not None and all(abs(c - o) > width + 1.0 for o in out.get(side, ())):
                out.setdefault(side, []).append(round(c, 2))
    if sum(map(len, out.values())) < 2:
        for side in ('front', 'back'):
            out.setdefault(side, [0.0])
    return out


def _big_shell(p, w, d, doors, high, skin, width, head, scale=(3.0, 3.0)):
    """Four walls with wide doorways (no leaves: they stand open)."""
    x0, z0, x1, z1 = -w / 2, -d / 2, w / 2, d / 2
    h = THICK / 2
    for side, axis, at, a, b, out in (('front', 0, z1 - h, x0, x1, (0, 1)), ('back', 0, z0 + h, x0, x1, (0, -1)),
                                      ('left', 2, x0 + h, z0 + THICK, z1 - THICK, (-1, 0)),
                                      ('right', 2, x1 - h, z0 + THICK, z1 - THICK, (1, 0))):
        holes = [(c - width / 2, c + width / 2, 0.0, head) for c in doors.get(side, ())]
        _wall(p, axis, at, a, b, holes, high, skin, scale=scale)
        for c in doors.get(side, ()):
            x, z = (c, at) if axis == 0 else (at, c)
            p.doors.append((x, z, *out))
            for s in (-1, 1):                                   # the sliding leaves, pushed aside
                e = c + s * (width / 2 + .45)
                if a + .5 < e < b - .5:
                    fx, fz = (e, at + out[1] * (h + .06)) if axis == 0 else (at + out[0] * (h + .06), e)
                    _panel(p, out, fx, fz, 0.05, head + .1, .85, T('rust'), off=0.0)
        for c in range(int((b - a) / 6)):
            u = a + 3.0 + c * 6.0
            if all(abs(u - v) > width / 2 + 1.2 for v in doors.get(side, ())):
                x, z = (u, at + out[1] * h) if axis == 0 else (at + out[0] * h, u)
                _panel(p, out, x, z, high - 1.5, high - .5, 1.6, T('glass'))


def _stacked_goods(p, rng, x, z, high):
    """A heap of crates and drums: something to fight from inside a big shed."""
    w, d = rng.uniform(1.6, 2.6), rng.uniform(1.0, 1.6)
    import urban_props_alley                               # one picture to a crate face, not planks cut at random
    nx, ny, nz = max(1, round(w / 1.0)), max(1, round(high / 1.0)), max(1, round(d / 1.0))
    cw, ch, cd = w / nx, high / ny, d / nz
    for i in range(nx):
        for j in range(ny):
            for k in range(nz):
                urban_props_alley._crate_faces(p, x - w / 2 + (i + .5) * cw, j * ch, z - d / 2 + (k + .5) * cd,
                                               cw - .02, ch - .01, cd - .02, rng.choice(('crate', 'crate_stencil')))
    p.block(x - w / 2, z - d / 2, x + w / 2, z + d / 2, 0, high)


def _result(asset, yaw, **options):
    return asset, round(float(yaw) % 360, 2), options


# ================================================================================================ rail
def rail_track(rng, length=24.0):
    """Track on the ground, along x.  Walked over."""
    p = Piece()
    h = length / 2
    _flat(p, -h, -1.5, h, 1.5, 0.03, T('rubble'), kind='road')
    x = -h + .35
    while x < h - .2:
        if rng.random() < .96:
            _trim(p, x - .12, -1.2, x + .12, 1.2, 0.0, 0.09 + rng.random() * .02, T('wood_dark'))
        x += .68
    for z in (-.75, .75):
        _trim(p, -h, z - .06, h, z + .06, 0.08, 0.2, T('rust'))
        _trim(p, -h, z - .035, h, z + .035, 0.2, 0.23, T('alum'))
    return p


def _bogies(p, half, r=0.45):
    """For a car lying along z (built that way, then turned): wheels drawn by the caller's turn."""
    for c in (-half + 1.6, half - 1.6):
        for x in (c - .65, c + .65):
            for z in (-.9, .9):
                _wheel(p, x, z, r, .16, T('rust'))
        _trim(p, c - 1.1, -1.1, c + 1.1, -.98, .35, .75, T('worn_black'))
        _trim(p, c - 1.1, .98, c + 1.1, 1.1, .35, .75, T('worn_black'))


def wagon(rng, length=12.0, width=3.0, kind=None):
    """A railway wagon along x.  'box' full cover, 'tank' full, 'cane' full, 'flat' waist high."""
    kind = kind or rng.choice(('box', 'box', 'box', 'flat', 'tank'))
    p = Piece()
    h, w = length / 2 - .25, min(width, 3.0) / 2
    _bogies(p, h)
    for s in (-1, 1):                                                       # couplers and buffers
        _trim(p, s * h - .05, -.12, s * (h + .25) + .05, .12, .8, 1.0, T('rust'))
    if kind == 'box':
        # walls in the game's own container picture: ribbed steel with the same grime as its real wagon-sized boxes
        side = rng.choice(assets.CONTAINERS)
        for s in (-1, 1):
            z = s * (w - .1)
            for a, b in ((-h, 0.0), (0.0, h)):
                left, right = (1, 0) if s > 0 else (0, 1)
                poly(p, side, [(a, .95, z), (b, .95, z), (b, 3.5, z), (a, 3.5, z)], (0, 0, s),
                     [(left, .492), (right, .492), (right, .008), (left, .008)], kind='solid')
        for x, s in ((-h, -1), (h, 1)):
            left, right = (.496, .004) if s < 0 else (.004, .496)
            poly(p, side, [(x, .95, -w + .1), (x, .95, w - .1), (x, 3.5, w - .1), (x, 3.5, -w + .1)], (s, 0, 0),
                 [(left, .995), (right, .995), (right, .508), (left, .508)], kind='solid')
        for x in (-h - .02, -.05, h - .1):
            for s in (-1, 1):
                _trim(p, x, s * (w - .1) - .05, x + .12, s * (w - .1) + .05, .95, 3.5, T('rust'))
        for s in (-1, 1):
            z = s * (w - .02)
            poly(p, side, [(-1.3, 1.05, z + s * .04), (1.3, 1.05, z + s * .04), (1.3, 3.25, z + s * .04),
                           (-1.3, 3.25, z + s * .04)], (0, 0, s), [(.996, .99), (.504, .99), (.504, .508), (.996, .508)] if s > 0 else
                 [(.504, .99), (.996, .99), (.996, .508), (.504, .508)])
            _bar(p, T('rust'), (-2.6, 3.34, z), (2.6, 3.34, z), .05)
        ring = [(-w, 3.45), (-w * .6, 3.75), (0, 3.85), (w * .6, 3.75), (w, 3.45)]
        for (a, ya), (b, yb) in zip(ring, ring[1:]):
            poly(p, side, [(-h - .06, ya, a), (h + .06, ya, a), (h + .06, yb, b), (-h - .06, yb, b)], (0, 1, (a + b) / 2),
                 [(0, .48), (1, .48), (1, .3), (0, .3)])
        for x in (-h - .02, h + .02):
            poly(p, side, [(x, y, z) for z, y in ring], (x, 0, 0),
                 [(.25 + z * math.copysign(1, x) / 13.0, .75 - (y - 3.45) / 13.0) for z, y in ring])
            _bar(p, T('rust'), (x, 1.0, -.5), (x, 3.3, -.5), .03)
    elif kind == 'flat':
        _box(p, -h, -w + .1, h, w - .1, .55, 1.15, T('rust'), top=T('wood_dark'), scale=(3, 2))
        x = -h + .4
        while x < h - 2:
            if rng.random() < .55:
                _box(p, x, -w + .4, x + rng.uniform(1.0, 1.8), w - .5, 1.15, rng.uniform(1.5, 2.1),
                     T(rng.choice(('wood_bare', 'rust', 'worn_olive'))), scale=(1.4, 1.4))
            x += 2.6
    elif kind == 'tank':
        _box(p, -h, -w + .25, h, w - .25, .55, 1.25, T('rust'), scale=(3, 2))
        skin = T(rng.choice(('worn_black', 'worn_white', 'worn_black')))
        r = w - .15
        n = 12
        for i in range(n):
            a0, a1 = math.tau * i / n, math.tau * (i + 1) / n
            q = [(-h + .4, 2.3 + r * math.sin(a0), r * math.cos(a0)), (h - .4, 2.3 + r * math.sin(a0), r * math.cos(a0)),
                 (h - .4, 2.3 + r * math.sin(a1), r * math.cos(a1)), (-h + .4, 2.3 + r * math.sin(a1), r * math.cos(a1))]
            poly(p, skin, q, (0, math.sin((a0 + a1) / 2), math.cos((a0 + a1) / 2)))
        for x, s in ((-h + .4, -1), (h - .4, 1)):
            poly(p, skin, [(x, 2.3 + r * math.sin(math.tau * i / n), r * math.cos(math.tau * i / n)) for i in range(n)],
                 (s, 0, 0))
        lathe(p, T('rust'), [(.45, 2.3 + r - .1), (.45, 2.3 + r + .35), (.3, 2.3 + r + .45)], 0, 0, 10)
    else:                                                                    # cane
        _box(p, -h, -w + .1, h, w - .1, .7, 1.25, T('rust'), scale=(3, 2))
        for x in [-h + .06 + i * (2 * h - .12) / 8 for i in range(9)]:
            for s in (-1, 1):
                _trim(p, x - .06, s * (w - .15) - .06, x + .06, s * (w - .15) + .06, 1.25, 3.0, T('rust'))
        _box(p, -h + .2, -w + .3, h - .2, w - .3, 1.25, 2.4, T('produce_brown'), lid=False, scale=(1.5, 1.5))
        for _ in range(150):
            x, z = rng.uniform(-h + .2, h - 1.4), rng.uniform(-w + .3, w - .3)
            y = rng.uniform(2.3, 2.85)
            _bar(p, T(rng.choice(('produce_brown', 'produce_yellow', 'wood_bare'))), (x, y, z),
                 (x + rng.uniform(.8, 1.5), y + rng.uniform(-.25, .25), z + rng.uniform(-.5, .5)), .045, 3)
    p.block(-h, -w + .1, h, w - .1, 0, {'flat': 1.15}.get(kind, 3.2))
    return p


def locomotive(rng, length=13.0):
    """A shunting diesel along x, long hood towards +x."""
    p = Piece()
    h = length / 2
    skin = T(rng.choice(('worn_orange', 'worn_yellow', 'worn_green')))
    _bogies(p, h - .2)
    _box(p, -h + .3, -1.45, h - .3, 1.45, .7, 1.3, T('worn_black'), scale=(3, 2))
    _box(p, -h + 1.0, -1.35, -h + 4.0, 1.35, 1.3, 3.55, skin, scale=(3, 3))          # cab
    _box(p, -h + 4.0, -.95, h - .7, .95, 1.3, 2.85, skin, scale=(3, 3))              # hood
    _trim(p, -h + .9, -1.45, -h + 4.1, 1.45, 3.55, 3.7, T('rust'), bottom=True)
    for s in (-1, 1):
        for x in (-h + 1.75, -h + 3.2):
            _panel(p, (0, s), x, s * 1.35, 2.3, 3.25, 1.1, T('glass'))
        for k in range(6):
            _panel(p, (0, s), -h + 5.0 + k * 1.15, s * .95, 1.55, 2.6, .9, T('rust'))
        _bar(p, T('worn_yellow'), (-h + 4.1, 2.2, s * 1.38), (h - .5, 2.2, s * 1.38), .04)
        for x in (-h + 4.2, -h / 2 + 3, h - .5):
            _bar(p, T('worn_yellow'), (x, 1.3, s * 1.38), (x, 2.2, s * 1.38), .035)
    for x in (-h + 1.0, -h + 4.0):
        for z in (-.65, .65):
            _panel(p, (-1 if x < -h + 2 else 1, 0), x, z, 2.9 if x > -h + 2 else 2.3, 3.45, 1.0, T('glass'))
    lathe(p, T('rust'), [(.28, 2.85), (.24, 3.5), (.3, 3.55)], h - 2.0, 0, 8)
    p.block(-h + .3, -1.45, h - .3, 1.45, 0, 3.0)
    return p


def platform_canopy(rng, length=20.0, width=4.0):
    """A station platform shelter along x: iron posts and a tin roof.  Only the posts stop anyone."""
    p = Piece()
    h = length / 2
    for i in range(int(length / 4) + 1):
        x = -h + .2 + i * (length - .4) / int(length / 4)
        _box(p, x - .12, -.12, x + .12, .12, 0, 3.2, T('paint_green'), scale=(1, 2))
        for s in (-1, 1):
            _bar(p, T('paint_green'), (x, 2.5, 0), (x, 3.15, s * width * .4), .05)
    for s in (-1, 1):
        sheet(p, T('corrugated_rust' if rng.random() < .5 else 'corrugated_galv'),
              [(-h, 3.55, 0), (h, 3.55, 0), (h, 3.1, s * width / 2), (-h, 3.1, s * width / 2)], level=2)
        x = -h
        while x < h - .4:
            sheet(p, T('paint_white'), [(x, 3.1, s * width / 2), (x + .4, 3.1, s * width / 2),
                                        (x + .2, 2.82, s * width / 2)], level=2)
            x += .4
    return p


# ================================================================================================ water
def boat(rng, length=7.0, width=2.6, cabin=None):
    """A fishing launch drawn up on chocks, bow towards +x: waist-high cover, a wheelhouse on some."""
    p = Piece()
    h, w = length / 2, width / 2
    hull = T(rng.choice(('worn_blue', 'worn_white', 'worn_red', 'worn_green', 'worn_yellow')))
    band = T(rng.choice(('worn_white', 'worn_red', 'worn_black', 'worn_yellow')))
    top = [(-h, -w * .85), (h * .3, -w), (h * .75, -w * .6), (h, 0.0), (h * .75, w * .6), (h * .3, w), (-h, w * .85)]
    centre = (0.0, 0.0)
    for a, b in zip(top, top[1:] + top[:1]):
        out = ((a[0] + b[0]) / 2 - centre[0], 0, (a[1] + b[1]) / 2 - centre[1])
        if a[0] == b[0]:
            out = (-1, 0, 0)
        for y0, y1, tex in ((.4, .85, hull), (.85, 1.1, band)):
            poly(p, tex, [(a[0], y0, a[1]), (b[0], y0, b[1]), (b[0], y1, b[1]), (a[0], y1, a[1])], out, kind='solid')
        inner = lambda q: (q[0] * .93, q[1] * .88)
        ia, ib = inner(a), inner(b)
        poly(p, T('wood_bare'), [(ia[0], .65, ia[1]), (ib[0], .65, ib[1]), (ib[0], 1.1, ib[1]), (ia[0], 1.1, ia[1])],
             tuple(-v for v in out))
        poly(p, T('wood_dark'), [(a[0], 1.1, a[1]), (b[0], 1.1, b[1]), (ib[0], 1.1, ib[1]), (ia[0], 1.1, ia[1])],
             (0, 1, 0))
        poly(p, T('worn_black'), [(a[0], .4, a[1]), (b[0], .4, b[1]), (b[0] * .8, .12, b[1] * .25),
                                  (a[0] * .8, .12, a[1] * .25)], (out[0], -.6, out[2]))
    poly(p, T('wood_dark'), [(x * .93, .66, z * .88) for x, z in top], (0, 1, 0))
    for x in (-h * .45, h * .1):
        _trim(p, x - .15, -w * .85, x + .15, w * .85, .88, .95, T('wood_bare'))
    _trim(p, -h - .28, -.16, -h - .02, .16, .55, 1.3, T('worn_black'))           # outboard
    _bar(p, T('rust'), (-h - .16, .55, 0), (-h - .2, .05, 0), .05)
    for x in (-h * .6, h * .4):
        _trim(p, x - .2, -w * .7, x + .2, w * .7, 0, .2, T('wood_dark'))
    for _ in range(3):
        x, z = rng.uniform(-h * .7, h * .4), rng.uniform(-w * .5, w * .5)
        assets._rock(p, rng, x, z, .35, .2, .3, base=.66, texture=T(rng.choice(('canvas_green', 'rubble', 'canvas_cream'))))
    cabin = cabin if cabin is not None else rng.random() < .35
    if cabin and length >= 6:
        _box(p, -h * .75, -w * .5, -h * .2, w * .5, .66, 2.2, T('worn_white'), scale=(2, 2))
        _trim(p, -h * .8, -w * .58, -h * .15, w * .58, 2.2, 2.32, hull, bottom=True)
        for s in (-1, 1):
            _panel(p, (0, s), -h * .47, s * w * .5, 1.45, 2.0, h * .45, T('glass'))
        _panel(p, (1, 0), -h * .2, 0, 1.45, 2.0, w * .8, T('glass'))
    p.block(-h, -w * .86, h * .45, w * .86, 0, 1.1)
    p.block(h * .45, -w * .5, h * .82, w * .5, 0, 1.1)
    return p


def jetty(rng, length=10.0, width=2.4):
    """Planking on piles along x, at ground level, so that it can carry walkers across a dry channel."""
    p = Piece()
    h, w = length / 2, width / 2
    x = -h
    while x < h - .05:
        b = min(h, x + .42)
        _trim(p, x + .02, -w + rng.uniform(0, .08), b - .02, w - rng.uniform(0, .08), -.08, .05,
              T(rng.choice(('wood_bare', 'wood_dark', 'wood_bare'))), bottom=True)
        x = b
    for i in range(int(length / 2.5) + 1):
        x = -h + .2 + i * (length - .4) / max(1, int(length / 2.5))
        for z in (-w - .1, w + .1):
            _trim(p, x - .11, z - .11, x + .11, z + .11, -2.6, .45 + rng.uniform(-.1, .15), T('wood_dark'))
    p.decks.append(((-h, 0.05, 0.0), (h, 0.05, 0.0), width))
    p.doors += [(-h - .6, 0.0, 1.0, 0.0), (h + .6, 0.0, -1.0, 0.0)]      # keeps walking points at both ends
    return p


def lighthouse(rng, radius=2.6, high=15.0):
    """A banded tower with a gallery and lantern.  Solid: it cannot be entered."""
    p = Piece()
    n = 14
    bands = (T('paint_white'), T('worn_red'))
    for k in range(5):
        y0, y1 = high * k / 5, high * (k + 1) / 5
        r0, r1 = radius * (1 - .4 * k / 5), radius * (1 - .4 * (k + 1) / 5)
        lathe(p, bands[k % 2], [(r0, y0), (r1, y1)], 0, 0, n, 'solid', cap=False)
    r = radius * .6
    lathe(p, T('concrete_stained'), [(r, high), (r + .75, high + .05), (r + .75, high + .25), (r, high + .3)], 0, 0, n)
    for i in range(n):
        a = math.tau * i / n
        x, z = (r + .7) * math.sin(a), (r + .7) * math.cos(a)
        b = math.tau * (i + 1) / n
        _bar(p, T('iron'), (x, high + .25, z), (x, high + 1.2, z), .03)
        _bar(p, T('iron'), (x, high + 1.2, z), ((r + .7) * math.sin(b), high + 1.2, (r + .7) * math.cos(b)), .035)
    lathe(p, T('glass'), [(r * .8, high + .3), (r * .8, high + 2.2)], 0, 0, n, cap=False)
    lathe(p, T('rust'), [(r, high + 2.2), (r * .5, high + 3.0), (.05, high + 3.4)], 0, 0, n)
    _bar(p, T('rust'), (0, high + 3.4, 0), (0, high + 4.6, 0), .05)
    _panel(p, (0, 1), 0, radius * .985, 0, 2.2, 1.1, T('shutter_green'), off=.05)
    for k in (1, 2, 3):
        _panel(p, (0, 1), 0, radius * (1 - .4 * (k * high / 4) / high) * .99, k * high / 4, k * high / 4 + .9, .6,
               T('glass'), off=.07)
    p.block(-radius * .7, -radius * .7, radius * .7, radius * .7, 0, 3.0)
    p.block(-radius * .7, -radius * .7, radius * .7, radius * .7, 0, 3.0, yaw=math.pi / 4)
    return p


def dock_crane(rng, high=12.0):
    """A portal crane: four legs to shoot between, a slewing cab and a jib out towards +z."""
    p = Piece()
    skin = T(rng.choice(('worn_yellow', 'worn_orange', 'worn_blue')))
    for x in (-3.2, 3.2):
        for z in (-3.0, 3.0):
            _box(p, x - .3, z - .3, x + .3, z + .3, 0, high * .55, skin, scale=(1, 3))
            _box(p, x - .7, z - .5, x + .7, z + .5, 0, 1.05, T('rust'), scale=(1.4, 1))
    _trim(p, -3.6, -3.4, 3.6, 3.4, high * .55, high * .55 + .7, skin, bottom=True)
    lathe(p, T('rust'), [(1.6, high * .55 + .7), (1.6, high * .55 + 1.1)], 0, 0, 12)
    y = high * .55 + 1.1
    _trim(p, -1.6, -2.6, 1.6, 1.8, y, y + 2.6, skin, bottom=True)
    _panel(p, (0, 1), .6, 1.8, y + .8, y + 2.2, 1.6, T('glass'))
    _trim(p, -1.4, -3.6, 1.4, -2.6, y + .2, y + 1.8, T('concrete_stained'), bottom=True)
    tip = (0, high + 7.0, 13.0)
    for x in (-.8, .8):
        _bar(p, skin, (x, y + .6, 1.8), (x * .2, tip[1], tip[2]), .16, 6)
        _bar(p, T('rust'), (x, y + 2.6, -1.6), (x * .2, tip[1], tip[2]), .04)
    for k in range(1, 8):
        t = k / 8
        a = .8 - .64 * t
        yy, zz = y + .6 + (tip[1] - y - .6) * t, 1.8 + (tip[2] - 1.8) * t
        _bar(p, skin, (-a, yy, zz), (a, yy, zz), .06)
    _bar(p, T('rust'), tip, (0, 4.5, tip[2]), .035)
    _trim(p, -.3, tip[2] - .3, .3, tip[2] + .3, 4.0, 4.6, T('worn_yellow'), bottom=True)
    return p


# ================================================================================================ tanks, pipes
def storage_tank(rng, radius=4.0, high=None):
    """A welded storage tank with stiffening rings, a rail round the lid and its draw-off pipes.  Full cover all
    round; too sheer to climb."""
    p = Piece()
    high = high or round(min(11.0, max(4.5, radius * .8)), 2)
    skin = T(rng.choice(('worn_white', 'worn_white', 'alum', 'rust')))
    n = 16
    lathe(p, T('concrete_stained'), [(radius + .35, 0), (radius + .35, .35), (radius, .4)], 0, 0, n, cap=False)
    lathe(p, skin, [(radius, .35), (radius, high)], 0, 0, n, 'solid', scale=3.0, cap=False)
    lathe(p, skin, [(radius, high), (radius * .5, high + radius * .09), (.05, high + radius * .13)], 0, 0, n,
          scale=3.0, cap=False)
    for y in [high * k / 3 for k in (1, 2, 3)]:
        lathe(p, T('rust'), [(radius + .03, y - .12), (radius + .11, y - .06), (radius + .11, y),
                             (radius + .03, y + .03)], 0, 0, n, cap=False)
    for i in range(n):
        a, b = math.tau * i / n, math.tau * (i + 1) / n
        r = radius - .1
        _bar(p, T('rust'), (r * math.sin(a), high, r * math.cos(a)), (r * math.sin(a), high + 1.0, r * math.cos(a)), .035)
        _bar(p, T('rust'), (r * math.sin(a), high + 1.0, r * math.cos(a)),
             (r * math.sin(b), high + 1.0, r * math.cos(b)), .035)
    lathe(p, T('rust'), [(.35, high + radius * .12), (.35, high + radius * .12 + .5), (.55, high + radius * .12 + .6),
                         (.1, high + radius * .12 + .85)], 0, 0, 8)
    # draw-off pipe, valve wheel and manhole on the front
    z = radius + .25
    tube(p, T('rust'), [(.8, 1.0, radius - .1), (.8, 1.0, z), (.8, .3, z + .25), (.8, .3, z + .9)], .16, sides=6)
    tube(p, T('worn_red'), [(.8, 1.0, z + .02), (.8, 1.45, z + .02)], .05, sides=4)
    lathe(p, T('worn_red'), [(.22, 1.45), (.22, 1.52)], .8, z + .02, 8)
    tube(p, skin, [(-radius * .45, high - .1, radius * .9), (-radius * .45, .4, radius * .94)], .1, sides=5)
    _panel(p, (0, 1), -.6, radius * .982, .6, 1.5, .9, T('rust'), off=.06)
    _round_block(p, 0, 0, radius + .2, 3.0)
    return p


def pipe_run(rng, length=6.0, width=2.0):
    """Two big pipes on concrete saddles along x: waist high."""
    p = Piece()
    h = length / 2
    skin = T(rng.choice(('rust', 'worn_olive', 'alum')))
    for x in (-h + .5, 0.0, h - .5):
        _box(p, x - .2, -width / 2 + .1, x + .2, width / 2 - .1, 0, .42, T('concrete_stained'), scale=(1, 1))
    for z, r, tex in ((-.42, .33, skin), (.4, .33, T(rng.choice(('rust', 'worn_green', 'worn_yellow'))))):
        tube(p, tex, [(-h, .72, z), (h, .72, z)], r, sides=9)
        for x in (-h + .12, -h * .3, h * .45, h - .12):
            tube(p, T('rust'), [(x - .07, .72, z), (x + .07, .72, z)], r + .07, sides=9)
    x = rng.uniform(-1, 1)
    tube(p, T('rust'), [(x, .9, .4), (x, 1.2, .4)], .08, sides=5)
    lathe(p, T('worn_red'), [(.24, 1.18), (.24, 1.25)], x, .4, 8)
    p.block(-h, -.8, h, .8, 0, 1.05)
    return p


def pipe_stack(rng, length=6.0, width=2.0):
    """Loose concrete pipes stacked along x: waist to chest high."""
    p = Piece()
    h = length / 2
    r = min(.38, width / 5.4)
    for row, count in enumerate((3, 2)):
        for i in range(count):
            z = (i - (count - 1) / 2) * 2.05 * r
            y = r + row * 1.75 * r
            dx = rng.uniform(-.25, .25)
            tube(p, T('concrete_stained'), [(-h + .3 + dx, y, z), (h - .3 + dx, y, z)], r, sides=10, cap=False)
            for x, s in ((-h + .3 + dx, -1), (h - .3 + dx, 1)):
                ring = [(y + r * math.sin(math.tau * k / 10), z + r * math.cos(math.tau * k / 10)) for k in range(10)]
                poly(p, T('concrete_plain'), [(x, a, b) for a, b in ring], (s, 0, 0))
                poly(p, T('tar'), [(x + s * .012, y + (a - y) * .68, z + (b - z) * .68) for a, b in ring], (s, 0, 0))
    for s in (-1, 1):
        _trim(p, -h + .8, s * 3.1 * r - .09, -h + 1.1, s * 3.1 * r + .09, 0, .3, T('wood_dark'))
    p.block(-h + .1, -3.0 * r, h - .1, 3.0 * r, 0, 1.05)
    return p


# ================================================================================================ the dead
def tomb(rng, length=2.4, width=1.1, kind=None):
    """A grave along x, head at -x: a raised stone box to crouch behind, with a slab, cross or figure."""
    kind = kind or rng.choice(('slab', 'slab', 'chest', 'cross', 'cross', 'headstone', 'angel'))
    p = Piece()
    h, w = length / 2 - .06, width / 2 - .04
    stone = T(rng.choice(('old_stone', 'old_stone', 'stone_white', 'paint_white', 'concrete_stained')))
    top = rng.uniform(.82, .98)
    _box(p, -h, -w, h, w, 0, top, stone, scale=(1.5, 1.5))
    _trim(p, -h - .06, -w - .05, h + .06, w + .05, top, top + .09, T('old_stone'), bottom=True)
    if kind == 'chest':
        _trim(p, -h + .25, -w + .16, h - .25, w - .16, top + .09, top + .22, stone)
    head = -h + .12
    if kind in ('cross', 'slab'):
        tall = top + (rng.uniform(.9, 1.3) if kind == 'cross' else .5)
        iron = T('iron') if rng.random() < .4 else stone
        _trim(p, head - .07, -.07, head + .07, .07, top, tall, iron)
        _trim(p, head - .06, -.3, head + .06, .3, tall - .36, tall - .22, iron)
    elif kind == 'headstone':
        _trim(p, head - .1, -w + .08, head + .1, w - .08, top, top + .65, stone)
        ring = [(math.cos(math.pi * k / 8) * (w - .08), top + .65 + math.sin(math.pi * k / 8) * .25) for k in range(9)]
        for s in (-1, 1):
            poly(p, stone, [(head + s * .1, y, z) for z, y in ring], (s, 0, 0))
        _panel(p, (1, 0), head + .1, 0, top + .15, top + .6, w, T('niches'), uv=(0, 0, .25, .25))
    elif kind == 'angel':
        lathe(p, stone, [(.27, top), (.13, top + .65), (.17, top + .95), (.07, top + 1.05)], head + .15, 0, 8)
        ball(p, stone, (head + .15, top + 1.17, 0), .12)
        for s in (-1, 1):
            sheet(p, stone, [(head + .08, top + .9, s * .1), (head + .08, top + 1.35, s * .5),
                             (head + .08, top + .55, s * .42), (head + .08, top + .45, s * .13)])
    for _ in range(rng.randint(0, 2)):
        x, z = rng.uniform(-h * .3, h * .7), rng.uniform(-w * .5, w * .5)
        lathe(p, T('rust'), [(.07, top + .09), (.09, top + .28)], x, z, 6)
        ball(p, T(rng.choice(('produce_red', 'produce_yellow', 'produce_orange', 'produce_green'))), (x, top + .36, z), .1)
    return p


def vault(rng, width=3.0, depth=2.6):
    """A family vault: full cover, iron door and pediment on +z."""
    p = Piece()
    h, d = width / 2, depth / 2
    stone = T(rng.choice(('old_stone', 'stone_white', 'concrete_stained')))
    _box(p, -h, -d, h, d, 0, 2.4, stone, scale=(2, 2))
    _trim(p, -h - .14, -d - .14, h + .14, d + .14, 2.4, 2.56, T('old_stone'), bottom=True)
    for z, s in ((d + .02, 1), (-d - .02, -1)):
        poly(p, stone, [(-h, 2.56, z), (h, 2.56, z), (0, 3.2, z)], (0, 0, s))
    for s in (-1, 1):
        poly(p, T('old_stone'), [(s * (h + .1), 2.56, -d - .1), (s * (h + .1), 2.56, d + .1), (0, 3.24, d + .1),
                                 (0, 3.24, -d - .1)], (s, 1.6, 0))
    _trim(p, -.05, d - .1, .05, d, 3.2, 3.85, T('iron'))
    _trim(p, -.24, d - .09, .24, d - .01, 3.55, 3.66, T('iron'))
    _panel(p, (0, 1), 0, d, 0, 1.95, 1.0, T('worn_black'))
    for x in (-.35, -.12, .12, .35):
        _bar(p, T('iron'), (x, 0, d + .08), (x, 1.9, d + .08), .02)
    for s in (-1, 1):
        lathe(p, T('old_stone'), [(.14, 0), (.11, .2), (.11, 2.2), (.16, 2.4)], s * (h - .22), d + .16, 8)
    return p


def niche_wall(rng, length=6.0, high=2.3):
    """A wall of burial niches along x: full cover, both faces."""
    p = Piece()
    h = length / 2
    _box(p, -h, -.4, h, .4, 0, high, T('niches'), top=T('old_stone'), scale=(2.4, 2.3))
    _trim(p, -h - .08, -.5, h + .08, .5, high, high + .14, T('rooftile_old'), bottom=True)
    return p


# ================================================================================================ sheds, vehicles
def shed(rng, w=4.0, d=3.0, kind=None):
    """A yard shed, store or privy: full cover, shut."""
    kind = kind or rng.choice(('tin', 'tin', 'plank', 'brick', 'block', 'tarp'))
    p = Piece()
    h, dd = w / 2 - .12, d / 2 - .12
    skin, roof = {'tin': (('corrugated_rust', 'corrugated_galv', 'corrugated_green'), ('corrugated_rust',)),
                  'plank': (('wood_bare', 'wood_dark', 'wood_blue', 'wood_green'), ('corrugated_galv', 'corrugated_rust')),
                  'brick': (('brick_red', 'brick_brown', 'brick_sooty'), ('rooftile_old',)),
                  'block': (('block', 'block_painted', 'plaster_turquoise_wrecked', 'plaster_ochre_wrecked'),
                            ('corrugated_rust',)),
                  'tarp': (('corrugated_rust', 'wood_dark'), ('canvas_green', 'canvas_blue'))}[kind]
    skin, roof = T(rng.choice(skin)), T(rng.choice(roof))
    lo, hi = rng.uniform(2.15, 2.3), rng.uniform(2.45, 2.65)
    _box(p, -h, -dd, h, dd, 0, lo, skin, lid=False, scale=(2, 2))
    for x, s in ((-h, -1), (h, 1)):
        poly(p, skin, [(x, lo, -dd), (x, lo, dd), (x, hi, -dd)], (s, 0, 0), kind='solid')
    poly(p, skin, [(-h, lo, -dd), (h, lo, -dd), (h, hi, -dd), (-h, hi, -dd)], (0, 0, -1), kind='solid')
    o = .14
    sheet(p, roof, [(-h - o, hi + .1, -dd - o), (h + o, hi + .1, -dd - o), (h + o, lo - .02, dd + o),
                    (-h - o, lo - .02, dd + o)], level=2)
    dx = rng.uniform(-h + .65, h - .65)
    _panel(p, (0, 1), dx, dd, 0, 1.95, .95, T(rng.choice(('wood_dark', 'rust', 'shutter_brown', 'shutter_green'))))
    if h - abs(dx) > 1.5 or w >= 4:
        _panel(p, (0, 1), dx + (1.15 if dx < 0 else -1.15), dd, 1.15, 1.75, .7, T('glass'))
    if rng.random() < .5:
        z, paper = rng.uniform(-.4, .4), rng.random() < .5
        if paper:
            _panel(p, (-1, 0), -h, z, .3, 1.6, 1.3, T('bills'), cell_uv('bills', rng.randrange(4)), kind='decal')
        else:
            _panel(p, (-1, 0), -h, z, .3, 1.7, 1.3, T('rust'))
    if kind == 'brick' or rng.random() < .25:
        x = rng.uniform(-h * .4, h * .4)
        lathe(p, T(rng.choice(('worn_black', 'worn_blue'))), [(.5, hi), (.55, hi + .85), (.2, hi + 1.0)], x, -dd * .4, 10)
    for _ in range(rng.randint(1, 4)):                                      # junk on the roof and by the door
        x, z = rng.uniform(-h + .3, h - .3), rng.uniform(-dd + .3, dd - .3)
        y = hi + .1 - (hi + .12 - lo) * (z + dd) / (2 * dd)
        _trim(p, x - .28, z - .16, x + .28, z + .16, y, y + .14, T(rng.choice(('wood_dark', 'rust', 'brick_red'))))
    return p


def bus(rng, length=10.5, width=2.7, state=None, colour=None):
    """A country bus along x, nose towards +x: full cover.  state: 'ok', 'wreck' (on blocks) or 'burnt';
    colour: 'yellow', 'blue', 'green', 'red' or 'white'."""
    state = state or rng.choice(('ok', 'ok', 'ok', 'wreck', 'burnt'))
    p = Piece()
    h, w = length / 2 - .1, min(width, 2.6) / 2
    body, stripe, roof = (T(t) for t in rng.choice((
        ('paint_yellow', 'worn_red', 'worn_white'), ('paint_blue', 'worn_white', 'paint_blue'),
        ('paint_green', 'worn_yellow', 'paint_green'), ('paint_red', 'worn_white', 'paint_red'),
        ('paint_white', 'worn_green', 'paint_white'), ('paint_white', 'worn_blue', 'paint_white'))))
    if colour in ('yellow', 'blue', 'green', 'red', 'white'):
        body = T('paint_' + colour)
        stripe = T({'yellow': 'worn_red', 'white': 'worn_blue'}.get(colour, 'worn_white'))
        roof = T('paint_' + colour)
    burnt = state == 'burnt'
    if burnt:
        body = stripe = roof = T('rust')
    sink = .25 if state == 'wreck' else 0.0
    nose = h - 1.5                                    # where the passenger body ends and the bonnet begins
    front, rear = nose + .55, -h + 2.2
    r = .52
    y0, belt, head, eave = .5 - sink, 1.5 - sink, 2.35 - sink, 2.62 - sink

    def face(tex, pts, way, scale=2.0, uvs=None, kind='solid'):
        poly(p, tex, pts, way, uvs, kind=kind, scale=scale)

    for s in (-1, 1):
        z = s * w
        # the lower side, cut round the wheel arches
        x = -h
        for c in (rear, None):
            end = c - .72 if c is not None else nose
            face(body, [(x, y0, z), (end, y0, z), (end, belt, z), (x, belt, z)], (0, 0, s))
            if c is None:
                break
            arch = [(c - .72, y0), (c - .5, 1.1 - sink), (c - .2, 1.22 - sink), (c + .2, 1.22 - sink),
                    (c + .5, 1.1 - sink), (c + .72, y0)]
            for (ax, ay), (bx, by) in zip(arch, arch[1:]):
                face(body, [(ax, ay, z), (bx, by, z), (bx, belt, z), (ax, belt, z)], (0, 0, s))
            x = c + .72
        # window band: dark glass set back between pillars
        gz = s * (w - .05)
        face(T('tar' if burnt else 'glass'), [(-h, belt, gz), (nose, belt, gz), (nose, head, gz), (-h, head, gz)],
             (0, 0, s), uvs=[(0, 1), (7, 1), (7, 0), (0, 0)])
        for k in range(8):
            x = -h + k * (nose + h - .1) / 7
            face(body, [(x, belt, z), (x + .1, belt, z), (x + .1, head, z), (x, head, z)], (0, 0, s))
        face(body, [(-h, head, z), (nose, head, z), (nose, eave, z), (-h, eave, z)], (0, 0, s))
        for yy in (belt, head):                                                  # sill and lintel returns
            face(body, [(-h, yy, gz), (nose, yy, gz), (nose, yy, z), (-h, yy, z)], (0, 1 if yy == belt else -1, 0))
        # two mouldings and the passenger door
        for yy, tall, tex in ((1.28 - sink, .14, stripe), (belt - .03, .05, T('iron'))):
            face(tex, [(-h, yy, z + s * .012), (nose, yy, z + s * .012), (nose, yy + tall, z + s * .012),
                       (-h, yy + tall, z + s * .012)], (0, 0, s), kind='trim')
        # bonnet side and front wing
        bz = s * (w - .28)
        face(body, [(nose, y0 + .1, bz), (h, y0 + .1, bz), (h, 1.32 - sink, bz), (nose, 1.52 - sink, bz)], (0, 0, s))
        wing = [(front - .68, .62 - sink), (front - .45, 1.08 - sink), (front, 1.2 - sink), (front + .45, 1.08 - sink),
                (front + .68, .62 - sink)]
        for (ax, ay), (bx, by) in zip(wing, wing[1:]):
            face(body, [(ax, ay, bz), (bx, by, bz), (bx, by, z), (ax, ay, z)], (0, 1, 0), kind='trim')
            face(body, [(ax, ay - .12, z), (bx, by - .12, z), (bx, by, z), (ax, ay, z)], (0, 0, s), kind='trim')
    face(T('iron'), [(nose - .6, belt - 1.0, w + .014), (nose - .6, head, w + .014), (nose - .55, head, w + .014),
                     (nose - .55, belt - 1.0, w + .014)], (0, 0, 1), kind='trim')
    # roof: a rounded section
    ring = [(-w, eave), (-w * .86, eave + .2), (-w * .5, eave + .33), (0, eave + .37), (w * .5, eave + .33),
            (w * .86, eave + .2), (w, eave)]
    for (a, ya), (b, yb) in zip(ring, ring[1:]):
        face(roof, [(-h, ya, a), (nose, ya, a), (nose, yb, b), (-h, yb, b)], (0, 1, (a + b) / 2), kind='trim')
    for x, s in ((-h, -1), (nose, 1)):
        face(body, [(x, y, z) for z, y in ring], (s, 0, 0))
    # back: panel, rear window, ladder; front: windscreen over the bonnet
    face(body, [(-h, y0, -w), (-h, y0, w), (-h, belt, w), (-h, belt, -w)], (-1, 0, 0))
    face(body, [(-h, head, -w), (-h, head, w), (-h, eave, w), (-h, eave, -w)], (-1, 0, 0))
    face(T('tar' if burnt else 'glass'), [(-h, belt, -w), (-h, belt, w), (-h, head, w), (-h, head, -w)], (-1, 0, 0),
         uvs=[(0, 1), (2, 1), (2, 0), (0, 0)])
    for z in (-w, -.04, w - .08):
        face(body, [(-h - .012, belt, z), (-h - .012, belt, z + .08), (-h - .012, head, z + .08), (-h - .012, head, z)],
             (-1, 0, 0), kind='trim')
    for z in (.45, .85):
        _bar(p, T('iron'), (-h - .05, .9 - sink, z), (-h - .05, eave + .2, z), .025)
    for y in range(6):
        _bar(p, T('iron'), (-h - .05, 1.05 - sink + y * .32, .45), (-h - .05, 1.05 - sink + y * .32, .85), .02)
    face(body, [(nose, y0, -w), (nose, y0, w), (nose, belt, w), (nose, belt, -w)], (1, 0, 0))
    face(T('tar' if burnt else 'glass'), [(nose, belt, -w), (nose, belt, w), (nose, head, w), (nose, head, -w)],
         (1, 0, 0), uvs=[(0, 1), (2, 1), (2, 0), (0, 0)])
    for z in (-w, -.035, w - .07):
        face(body, [(nose + .012, belt, z), (nose + .012, belt, z + .07), (nose + .012, head, z + .07),
                    (nose + .012, head, z)], (1, 0, 0), kind='trim')
    face(body, [(nose, head, -w), (nose, head, w), (nose, eave, w), (nose, eave, -w)], (1, 0, 0))
    # bonnet top and grille
    bw = w - .28
    face(body, [(nose, 1.52 - sink, -bw), (h, 1.32 - sink, -bw), (h, 1.32 - sink, bw), (nose, 1.52 - sink, bw)],
         (0, 1, 0))
    face(body, [(h, y0 + .1, -bw), (h, y0 + .1, bw), (h, 1.32 - sink, bw), (h, 1.32 - sink, -bw)], (1, 0, 0))
    for k in range(7):
        y = .7 - sink + k * .08
        face(T('iron'), [(h + .015, y, -.45), (h + .015, y, .45), (h + .015, y + .045, .45), (h + .015, y + .045, -.45)],
             (1, 0, 0), kind='trim')
    for z in (-bw + .2, bw - .2):
        lamp = [(h + .02, 1.05 - sink + .12 * math.sin(math.tau * i / 8), z + .12 * math.cos(math.tau * i / 8))
                for i in range(8)]
        face(T('iron' if burnt else 'worn_white'), lamp, (1, 0, 0), kind='trim')
    for x in (-h - .1, h + .02):
        _trim(p, x, -w + .02, x + .1, w - .02, .48 - sink, .68 - sink, T('iron'))
    # underside, so nothing shows through under the body
    face(T('iron'), [(-h, y0 + .12, -w + .1), (nose, y0 + .12, -w + .1), (nose, y0 + .12, w - .1),
                     (-h, y0 + .12, w - .1)], (0, -1, 0), kind='trim')
    for x in (rear, front):
        for s in (-1, 1):
            if state == 'wreck':
                _trim(p, x - .3, s * (w - .35) - .2, x + .3, s * (w - .35) + .2, 0, .35, T('concrete_stained'))
            else:
                assets.wheel(p, x, r - (.08 if burnt else 0), s * (w - .17), r - (.08 if burnt else 0), .32, 2)
            _trim(p, x - .72, s * (w - .42) - .02, x + .72, s * (w - .42) + .02, .45 - sink, 1.22 - sink, T('iron'))
    if state == 'ok' and rng.random() < .6:                                      # luggage rack and bundles
        for z in (-w + .3, w - .3):
            _bar(p, T('iron'), (-h + .6, eave + .52, z), (nose - .9, eave + .52, z), .03)
            for k in range(4):
                x = -h + .6 + k * (nose + h - 1.5) / 3
                _bar(p, T('iron'), (x, eave + .2, z), (x, eave + .52, z), .02)
        x = -h + .8
        while x < nose - 2.0:
            _trim(p, x, -w + .4, x + rng.uniform(.6, 1.1), w - .4, eave + .34, eave + .34 + rng.uniform(.25, .5),
                  T(rng.choice(('canvas_cream', 'canvas_green', 'wood_bare', 'canvas_blue'))))
            x += 1.4
    iron, dark = T('iron'), T('tar')
    for s in (-1, 1):
        for k in range(7):                                       # the sliding bar across each window
            x0, x1 = -h + .1 + k * (nose + h - .1) / 7, -h + (k + 1) * (nose + h - .1) / 7
            _trim(p, x0, s * (w - .045) - .008, x1, s * (w - .045) + .008, head - .28, head - .24, iron)
        _bar(p, iron, (nose, 1.9 - sink, s * w), (nose + .3, 2.0 - sink, s * (w + .2)), .018)        # mirrors
        _trim(p, nose + .28, s * (w + .2) - .03, nose + .34, s * (w + .2) + .09, 1.75 - sink, 2.08 - sink, dark)
        for y, z, tex in ((1.05, w - .22, 'worn_red'), (1.3, w - .22, 'worn_orange')):               # tail lamps
            _trim(p, -h - .03, s * z - .09, -h, s * z + .09, y - sink, y + .16 - sink, T(tex), bottom=True)
        for c in (rear, front):                                   # mud flaps and arch lips
            _trim(p, c - .82, s * (w - .12) - .1, c - .76, s * (w - .12) + .1, .22 - sink, .7 - sink, dark)
    for x, s in ((-h, -1), (nose, 1)):                            # destination board over the glass
        _trim(p, x + s * .02 - .02, -.75, x + s * .02 + .02, .75, head + .03, head + .24, dark, bottom=True)
    for y in (.3, .5):                                            # step under the passenger door
        _trim(p, nose - .75, w - .1, nose - .1, w + .03, y - sink, y + .04 - sink, iron, bottom=True)
    _bar(p, dark, (-h + .5, .45 - sink, -w + .35), (-h - .2, .42 - sink, -w + .35), .06, 6)          # exhaust
    p.block(-h, -w, nose, w, 0, 2.6)
    p.block(nose, -w + .22, h, w - .22, 0, 1.5 - sink)
    return p


def _extrude(p, tex, outline, z0, z1, kind='solid'):
    """A convex side profile [(x, y)] given a thickness from z0 to z1."""
    cx = sum(q[0] for q in outline) / len(outline)
    cy = sum(q[1] for q in outline) / len(outline)
    for z, s in ((z0, -1), (z1, 1)):
        poly(p, tex, [(x, y, z) for x, y in outline], (0, 0, s), kind=kind)
    for a, b in zip(outline, outline[1:] + outline[:1]):
        out = ((a[0] + b[0]) / 2 - cx, (a[1] + b[1]) / 2 - cy, 0)
        poly(p, tex, [(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)], out, kind=kind)


def car_stack(rng, length=6.0, width=3.0):
    """Wrecks piled up along x in a breaker's yard, the game's own cars in their burnt skins: full cover."""
    p = Piece()
    h, w = length / 2 - .1, min(width, 3.0) / 2 - .2
    y = 0.0
    for tier in range(3):
        name = rng.choice(('game_car_sedan', 'game_car_hatch', 'game_car_coupe', 'game_car_hatch_red',
                           'game_police_car'))
        flat = 0.62 if tier < 2 else 0.85
        assets._stamp(p, name, rng.uniform(-.35, .35), y - (0.08 if tier else 0.0), rng.uniform(-.15, .15),
                      rng.choice((1, -1)) * math.pi / 2 + rng.uniform(-.1, .1), (1.0, flat, 1.0),
                      wreck=rng.random() < 0.65)
        y += 1.37 * flat - 0.04
    p.block(-h, -w, h, w, 0, min(y, 2.6))
    return p


# ================================================================================================ tall things
def radio_mast(rng, high=30.0):
    """A red and white lattice mast with dishes over its equipment cabin.  Footprint about 5 x 5 m."""
    p = Piece()
    _box(p, -1.2, -1.2, 1.2, 1.2, 0, 2.4, T('block'), top=T('tar'), scale=(2, 2))
    _panel(p, (0, 1), .2, 1.2, 0, 2.0, 1.0, T('rust'))
    for x in (-2.2, 2.2):
        for z in (-2.2, 2.2):
            _box(p, x - .3, z - .3, x + .3, z + .3, 0, .9, T('concrete_stained'), scale=(1, 1))
    _lattice(p, T('worn_red'), 2.2, .45, .9, high, int(high / 2.6), bands=(T('worn_red'), T('worn_red'), T('paint_white'), T('paint_white')))
    _bar(p, T('rust'), (0, high, 0), (0, high + 4.0, 0), .08)
    for y, a, r in ((high * .72, 0.3, .9), (high * .81, 2.6, .7), (high * .9, 4.2, .55)):
        k = 2.2 + (.45 - 2.2) * (y - .9) / (high - .9)
        cx, cz = (k + .35) * math.sin(a), (k + .35) * math.cos(a)
        ring = [(cx + r * math.cos(a) * math.cos(t), y + r * math.sin(t), cz - r * math.sin(a) * math.cos(t))
                for t in (math.tau * i / 10 for i in range(10))]
        sheet(p, T('paint_white'), ring)
        _bar(p, T('rust'), (cx, y, cz), (0, y, 0), .05)
    for x, z in ((12.0, 0), (-12.0, 0), (0, -12.0)):
        _bar(p, T('iron'), (0, high * .66, 0), (x * .55, 0, z * .55), .02)
    return p


def floodlight(rng, high=16.0):
    """A stadium or yard floodlight on a lattice leg."""
    p = Piece()
    _box(p, -.6, -.6, .6, .6, 0, 1.05, T('concrete_stained'), scale=(1, 1))
    _lattice(p, T('rust'), .5, .25, 1.05, high, int(high / 2), r=.07)
    for y in (high, high + .8):
        _bar(p, T('rust'), (-1.6, y, .2), (1.6, y, .2), .07)
        for x in (-1.3, -.45, .45, 1.3):
            _trim(p, x - .3, .2, x + .3, .5, y - .28, y + .28, T('worn_black'), bottom=True)
            _panel(p, (0, 1), x, .5, y - .2, y + .2, .44, T('alum'))
    return p


def tower_crane(rng, high=26.0):
    """A building-site crane: ballast blocks to hide behind, a mast and a long jib along +x."""
    p = Piece()
    paint = T('worn_yellow')
    _box(p, -2.0, -2.0, 2.0, 2.0, 0, .5, T('concrete_stained'), scale=(2, 2))
    for x in (-1.4, 1.4):
        _box(p, x - .5, -1.9, x + .5, 1.9, .5, 1.6, T('concrete_plain'), scale=(1.5, 1.5))
    _lattice(p, paint, .8, .8, .5, high, int(high / 2.4), r=.1)
    _trim(p, -1.1, -1.1, 1.1, 1.1, high, high + .3, paint, bottom=True)
    _trim(p, .9, -1.9, 2.4, -.7, high - 1.3, high + .5, paint, bottom=True)
    _panel(p, (1, 0), 2.4, -1.3, high - .9, high + .2, 1.0, T('glass'))
    top = high + 3.4
    for z in (-.55, .55):
        _bar(p, paint, (-9, high + .5, z), (22, high + .5, z), .1, 5)
        _bar(p, paint, (0, high + .3, z), (0, top, 0), .1, 5)
    _bar(p, paint, (0, high + 1.5, 0), (20, high + 1.5, 0), .08, 5)
    for x in range(-9, 22, 2):
        _bar(p, paint, (x, high + .5, -.55), (x + 2 if x < 20 else x, high + 1.5 if x >= 0 else high + .5, 0), .045, 3)
        _bar(p, paint, (x, high + .5, .55), (x, high + .5, -.55), .045, 3)
    for x in (-9, 20):
        _bar(p, T('iron'), (0, top, 0), (x, high + .6, 0), .03)
    _trim(p, -9.0, -.8, -6.6, .8, high - .6, high + .45, T('concrete_stained'), bottom=True)
    _bar(p, T('iron'), (16, high + .5, 0), (16, 6.0, 0), .025)
    for y, s in ((6.0, .5), (5.4, .2)):
        _trim(p, 16 - s, -s, 16 + s, s, y - .5, y, T('worn_red'), bottom=True)
    return p


def monument_column(rng, size=9.0):
    """A column with a figure on a stepped plinth: the middle of a roundabout.  The plinth is waist-high cover."""
    p = Piece()
    h = size / 2 - .1
    _trim(p, -h, -h, h, h, 0, .35, T('stone_dark'))
    k = h * .55
    _box(p, -k, -k, k, k, .35, 1.2, T('old_stone'), scale=(2, 2))
    j = h * .28
    _box(p, -j, -j, j, j, 1.2, 3.0, T('stone_light'), scale=(2, 2))
    _trim(p, -j - .2, -j - .2, j + .2, j + .2, 3.0, 3.25, T('old_stone'), bottom=True)
    lathe(p, T('stone_light'), [(j * .55, 3.25), (j * .4, 10.5), (j * .7, 11.0)], 0, 0, 12, 'solid')
    lathe(p, T('bronze'), [(.55, 11.0), (.28, 12.2), (.4, 12.9), (.14, 13.1)], 0, 0, 8)
    ball(p, T('bronze'), (0, 13.35, 0), .26)
    tube(p, T('bronze'), [(.25, 12.7, 0), (.9, 13.4, 0), (1.0, 14.3, 0)], [.13, .09, .05], sides=5)
    for s in (-1, 1):
        _panel(p, (0, s), 0, s * k, .55, 1.05, k * 1.1, T('bronze'))
        for x in (-k - .5, k + .5):
            _box(p, x - .3, s * (k + .5) - .3, x + .3, s * (k + .5) + .3, .35, 1.0, T('stone_dark'), solid=False)
            ball(p, T('old_stone'), (x, 1.2, s * (k + .5)), .28)
    return p


def statue_plinth(rng, size=3.0):
    """A figure on a stone plinth: cover on all sides."""
    p = Piece()
    h = min(size, 4.0) / 2 - .1
    _trim(p, -h, -h, h, h, 0, .3, T('stone_dark'))
    k = h * .65
    _box(p, -k, -k, k, k, .3, 2.2, T('old_stone'), scale=(2, 2))
    _trim(p, -k - .14, -k - .14, k + .14, k + .14, 2.2, 2.38, T('stone_dark'), bottom=True)
    lathe(p, T('bronze'), [(.45, 2.38), (.27, 3.5), (.38, 4.1), (.13, 4.3)], 0, 0, 8)
    ball(p, T('bronze'), (0, 4.52, 0), .23)
    tube(p, T('bronze'), [(.25, 3.95, 0), (.7, 3.7, .35), (.85, 4.3, .55)], [.11, .08, .06], sides=5)
    _panel(p, (0, 1), 0, k, 1.0, 1.6, k * 1.4, T('bronze'))
    return p


def chimney_stack(rng, size=6.0, high=24.0):
    """A brick factory chimney on a square base that gives full cover."""
    p = Piece()
    h = size / 2 - .1
    _box(p, -h, -h, h, h, 0, 3.2, T('chimney'), top=T('concrete_stained'), scale=(2, 2))
    _trim(p, -h - .15, -h - .15, h + .15, h + .15, 3.2, 3.45, T('concrete_stained'), bottom=True)
    r = h * .62
    lathe(p, T('chimney'), [(r, 3.45), (r * .6, high)], 0, 0, 12, 'solid', scale=2.0, cap=False)
    for k in (.3, .55, .8, .96):
        y = 3.45 + (high - 3.45) * k
        rr = r * (1 - .4 * k)
        lathe(p, T('rust'), [(rr + .02, y), (rr + .09, y + .05), (rr + .02, y + .22)], 0, 0, 12, cap=False)
    lathe(p, T('tar'), [(r * .6, high), (r * .7, high + .4), (r * .5, high + .5)], 0, 0, 12)
    _panel(p, (0, 1), 0, h, 0, 1.6, 1.3, T('rust'))
    return p


def headframe(rng, high=13.0):
    """A mine shaft head: braced legs, two winding wheels and a shaft collar to crouch behind."""
    p = Piece()
    for x in (-2.4, 2.4):
        for z, tz in ((-2.4, -1.1), (2.4, 1.1)):
            _bar(p, T('rust'), (x, 0, z), (x * .45, high, tz), .18, 6)
            p.block(x - .25, z - .25, x + .25, z + .25, 0, 3.0)
        _bar(p, T('rust'), (x, 0, -6.5), (x * .45, high, -1.1), .14, 6)
        p.block(x - .25, -6.75, x + .25, -6.25, 0, 3.0)
    for k in (.3, .62, 1.0):
        y = high * k
        a, b = 2.4 - (2.4 * .55) * k, 2.4 - 1.3 * k
        for u, v in (((-a, -b), (a, -b)), ((a, -b), (a, b)), ((a, b), (-a, b)), ((-a, b), (-a, -b))):
            _bar(p, T('rust'), (u[0], y, u[1]), (v[0], y, v[1]), .09)
    for x in (-.6, .6):
        ring = [(x, high + .6 + 1.2 * math.sin(math.tau * i / 14), 1.2 * math.cos(math.tau * i / 14)) for i in range(15)]
        tube(p, T('worn_black'), ring, .09, sides=4, cap=False)
        for i in range(0, 14, 2):
            _bar(p, T('rust'), (x, high + .6, 0), ring[i], .035, 3)
        _bar(p, T('iron'), (x, high + 1.8, 0), (x, .9, 1.2), .025)
    for r in ((-1.3, -1.3, 1.3, -1.0), (-1.3, 1.0, 1.3, 1.3), (-1.3, -1.0, -1.0, 1.0), (1.0, -1.0, 1.3, 1.0)):
        _box(p, *r, 0, 1.05, T('concrete_stained'), scale=(1, 1))
    _flat(p, -1.0, -1.0, 1.0, 1.0, .06, T('tar'), kind='road')
    p.block(-1.0, -1.0, 1.0, 1.0, 0, 1.0)
    return p


# ================================================================================================ walls
def watch_tower(rng, high=4.0, masonry=True):
    """A guard post: a stair up its back to a platform with a parapet and a tin roof.  About 3.6 m square and
    a further 7 m of stair towards -z."""
    p = Piece()
    h = 1.8
    stone = T('block' if masonry else 'wood_dark')
    if masonry:
        _box(p, -h, -h, h, h, 0, high - .12, T('concrete_stained'), lid=False, scale=(2, 2))
        _panel(p, (0, 1), 0, h, 0, 2.0, 1.1, T('rust'))
        _panel(p, (1, 0), h, 0, high - 1.6, high - 1.0, .9, T('tar'))
    else:
        for x in (-h + .12, h - .12):
            for z in (-h + .12, h - .12):
                _box(p, x - .12, z - .12, x + .12, z + .12, 0, high - .12, stone, scale=(1, 2))
    _trim(p, -h - .1, -h - .1, h + .1, h + .1, high - .12, high, T('wood_dark'), bottom=True)
    for r in ((-h, h - .14, h, h), (-h, -h, -h + .14, h), (h - .14, -h, h, h),
              (-h, -h, -.85, -h + .14), (.85, -h, h, -h + .14)):
        _box(p, *r, high, high + 1.05, stone, base=high, scale=(1.5, 1.5))
    for x in (-h + .07, h - .07):
        for z in (-h + .07, h - .07):
            _trim(p, x - .06, z - .06, x + .06, z + .06, high + 1.05, high + 2.3, T('wood_dark'))
    _gable_roof(p, -h, -h, h, h, high + 2.3, .6, T('corrugated_rust'))
    _deck_area(p, -h + .15, -h, h - .15, h - .15, high)
    run = round(high / .2) * .3
    flight = assets.stairs(rng, high, 1.4, panel='steel')
    put(p, flight, 0.0, -h - run - .05)
    p.doors.append((0.0, -h - run - .05, 0.0, -1.0))
    return p


def prison_wall(rng, length=12.0, high=4.2):
    """A tall concrete wall with coiled wire, along x."""
    p = Piece()
    h = length / 2
    _box(p, -h, -.25, h, .25, 0, high, T('concrete_stained'), top=T('concrete_plain'), scale=(3, 3))
    x = -h + 3.0
    while x < h - 1.0:
        _trim(p, x - .2, -.36, x + .2, .36, 0, high - .4, T('concrete_panels'))
        x += 4.0
    x = -h
    while x < h - .2:
        pts = [(x + .5 * i / 8, high + .3 + .26 * math.sin(math.tau * i / 8), .26 * math.cos(math.tau * i / 8))
               for i in range(9)]
        tube(p, T('rust'), pts, .014, sides=3, cap=False)
        x += .5
    return p


def fort_wall(rng, length=10.0, high=3.4):
    """A thick old stone wall with battlements, along x."""
    p = Piece()
    h = length / 2
    _box(p, -h, -.6, h, .6, 0, high, T('old_stone'), top=T('stone_dark'), scale=(2.5, 2.5))
    _trim(p, -h, -.68, h, .68, 0, .5, T('stone_dark'))
    _trim(p, -h, -.7, h, .7, high - .3, high - .12, T('stone_dark'), bottom=True)
    x = -h
    while x < h - .4:
        b = min(h, x + 1.0)
        for z0, z1 in ((-.6, -.25), (.25, .6)):
            _trim(p, x, z0, b, z1, high, high + .7, T('old_stone'))
        x += 1.7
    return p


def hoarding(rng, length=8.0, high=2.3):
    """A building-site fence of mismatched tin sheets, patched with posters.  Full cover, thin."""
    p = Piece()
    h = length / 2
    x = -h
    while x < h - .05:
        b = min(h, x + 1.2)
        _box(p, x, -.05, b, .05, 0, high + rng.uniform(-.15, .2),
             T(rng.choice(('corrugated_rust', 'corrugated_galv', 'corrugated_green', 'corrugated_blue', 'wood_bare'))),
             solid=False, scale=(1.5, 2.3))
        if rng.random() < .2:
            _panel(p, (0, 1), (x + b) / 2, .05, .8, 1.9, min(.55, b - x - .1), T('posters'),
                   cell_uv('posters', rng.randrange(8)))
        x = b
    p.block(-h, -.1, h, .1, 0, high)
    return p


def aqueduct_pier(rng, w=11.0, d=6.0, span=8.5):
    """One pier of an old aqueduct with the half arches either side, along x: put piers `w + span` apart and the
    arches meet.  The pier is solid; walk and shoot through the arches."""
    p = Piece()
    hw, hd = w / 2, min(d, 6.0) / 2
    stone, dark = T('old_stone'), T('stone_dark')
    _box(p, -hw, -hd, hw, hd, 0, 3.0, stone, scale=(2.5, 2.5))
    _trim(p, -hw - .12, -hd - .12, hw + .12, hd + .12, 2.75, 3.0, dark, bottom=True)
    _box(p, -hw, -hd + .4, hw, hd - .4, 3.0, 6.0, stone, solid=False, scale=(2.5, 2.5))
    half = span / 2
    n = 6
    for s in (-1, 1):
        pts = [(s * (hw + half - half * math.cos(math.pi / 2 * k / n)), 3.0 + 2.2 * math.sin(math.pi / 2 * k / n))
               for k in range(n + 1)]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            for z, sz in ((-hd + .4, -1), (hd - .4, 1)):
                poly(p, stone, [(ax, ay, z), (bx, by, z), (bx, 6.0, z), (ax, 6.0, z)], (0, 0, sz))
                poly(p, dark, [(ax, ay, z + sz * .08), (bx, by, z + sz * .08), (bx, by + .35, z + sz * .08),
                               (ax, ay + .35, z + sz * .08)], (0, 0, sz))
            poly(p, stone, [(ax, ay, -hd + .4), (bx, by, -hd + .4), (bx, by, hd - .4), (ax, ay, hd - .4)],
                 (s * .3, -1, 0))
    x0, x1 = -hw - half, hw + half
    _trim(p, x0, -hd + .15, x1, hd - .15, 6.0, 6.3, dark, bottom=True)
    for z in (-hd + .25, hd - .75):
        _trim(p, x0, z, x1, z + .5, 6.3, 7.0, stone)
    for _ in range(10):
        x, z = rng.uniform(-hw, hw), rng.choice((-1, 1)) * (hd - .35)
        assets._spray(p, rng, (x, rng.uniform(5.2, 7.0), z), rng.uniform(.4, .8), assets.BRANCH, .5)
    return p


def bullring_barrier(rng, length=5.0, high=1.35):
    """The red plank fence round the sand, along x: cover to crouch behind."""
    p = Piece()
    h = length / 2
    _box(p, -h, -.09, h, .09, 0, high, T('worn_red'), top=T('wood_dark'), scale=(1.5, 1.35))
    _trim(p, -h, -.11, h, .11, high - .22, high - .1, T('paint_white'))
    _trim(p, -h, -.16, h, .16, .28, .38, T('wood_bare'))
    x = -h + .1
    while x < h:
        _trim(p, x - .06, -.13, x + .06, .13, 0, high + .05, T('wood_dark'))
        x += 1.6
    return p


def boom_barrier(rng, length=7.0, raised=False):
    """A checkpoint boom along x from its post at -x, with a sandbag sentry post."""
    p = Piece()
    h = length / 2
    _box(p, -h - .25, -.25, -h + .25, .25, 0, 1.15, T('worn_white'), scale=(1, 1))
    for k in range(int(length)):
        a = -h + k * (length / int(length))
        b = a + length / int(length)
        ya, yb = (1.05 + (a + h) * .9, 1.05 + (b + h) * .9) if raised else (1.05, 1.05)
        _bar(p, T('worn_red' if k % 2 else 'paint_white'), (a, ya, 0), (b, yb, 0), .09, 5)
    for r in ((h + .1, -1.1, h + 1.9, -.6), (h + .1, .6, h + 1.9, 1.1), (h + 1.45, -.6, h + 1.9, .6)):
        _box(p, *r, 0, 1.05, T('canvas_cream'), scale=(.8, .35))
    return p


# ================================================================================================ sport and air
def goal_posts(rng, width=7.3):
    """Goal frame with a torn net, mouth towards +z."""
    p = Piece()
    h = width / 2
    for x in (-h, h):
        _bar(p, T('paint_white'), (x, 0, 0), (x, 2.44, 0), .08, 6)
        _bar(p, T('rust'), (x, 2.44, 0), (x, .1, -1.8), .035)
        p.block(x - .09, -.09, x + .09, .09, 0, 2.4)
    _bar(p, T('paint_white'), (-h, 2.44, 0), (h, 2.44, 0), .08, 6)
    _bar(p, T('rust'), (-h, .1, -1.8), (h, .1, -1.8), .035)
    for i in range(13):
        x = -h + width * i / 12
        _bar(p, T('alum'), (x, 2.44, 0), (x, .1, -1.8), .007, 3)
    for k in range(1, 5):
        _bar(p, T('alum'), (-h, 2.44 - .47 * k, -.36 * k), (h, 2.44 - .47 * k, -.36 * k), .007, 3)
    return p


def helipad(rng, size=12.0):
    """A painted landing circle and H on the ground."""
    p = Piece()
    r = size / 2
    _flat(p, -r, -r, r, r, .03, T('concrete_stained'), kind='road')
    n = 28
    for i in range(n):
        a, b = math.tau * i / n, math.tau * (i + 1) / n
        poly(p, T('paint_yellow'), [(rr * math.sin(t), .045, rr * math.cos(t)) for rr, t in
                                    ((r * .9, a), (r * .9, b), (r * .8, b), (r * .8, a))], (0, 1, 0), kind='road')
    for x0, z0, x1, z1 in ((-.32, -.45, -.18, .45), (.18, -.45, .32, .45), (-.18, -.08, .18, .08)):
        _flat(p, x0 * r, z0 * r, x1 * r, z1 * r, .05, T('paint_white'), kind='road')
    return p


def windsock(rng):
    p = Piece()
    _box(p, -.1, -.1, .1, .1, 0, 6.0, T('paint_white'), scale=(1, 2))
    pts = [(0, 6.0, 0), (.9, 5.85, 0), (1.8, 5.55, 0), (2.5, 5.2, 0)]
    for k, (a, b) in enumerate(zip(pts, pts[1:])):
        tube(p, T('canvas_red' if k % 2 == 0 else 'canvas_cream'), [a, b], [.36 - .08 * k, .28 - .08 * k], sides=8,
             cap=False)
    return p


def c47_wreck(rng, length=22.0):
    """A dead transport plane on its belly, nose towards +x, broken open behind the wing: walk through the break,
    shoot from either half."""
    p = Piece()
    h = length / 2
    n = 12
    skin = T('alum')

    def hull(sections):
        rings = [[(x, y + r * math.sin(math.tau * i / n + math.pi / n), r * math.cos(math.tau * i / n + math.pi / n))
                  for i in range(n)] for x, y, r in sections]
        for k in range(len(rings) - 1):
            for i in range(n):
                j = (i + 1) % n
                a = math.tau * (i + .5) / n + math.pi / n
                poly(p, skin, [rings[k][i], rings[k + 1][i], rings[k + 1][j], rings[k][j]],
                     (0, math.sin(a), math.cos(a)), kind='solid')
        for ring, s in ((rings[0], -1), (rings[-1], 1)):
            poly(p, T('tar'), ring, (s, 0, 0))

    hull([(h, 1.3, .12), (h - .9, 1.55, .95), (h - 3.0, 1.65, 1.45), (h - 6.0, 1.6, 1.55), (1.0, 1.6, 1.55)])
    hull([(-1.6, 1.5, 1.5), (-h + 6.0, 1.7, 1.2), (-h + 2.0, 2.1, .65), (-h, 2.4, .2)])
    for x in range(3, int(h) - 2):
        for s in (-1, 1):
            _panel(p, (0, s), x + .4, s * 1.5, 1.75, 2.15, .5, T('glass'))
    for s in (-1, 1):
        _panel(p, (0, s), h - 2.1, s * 1.3, 2.25, 2.75, 1.0, T('glass'), off=.1)
        sheet(p, skin, [(4.8, 1.15, s * 1.4), (1.2, 1.15, s * 1.4), (.6, .5 if s < 0 else 1.0, s * 9.5),
                        (2.2, .5 if s < 0 else 1.0, s * 9.5)])
        tube(p, T('rust'), [(5.6, 1.0, s * 4.0), (3.2, 1.05, s * 4.0)], [.75, .65], sides=10)
        for a in (.3, 2.4, 4.5):
            _bar(p, T('worn_black'), (5.7, 1.0, s * 4.0),
                 (5.9, max(.05, 1.0 + 1.5 * math.sin(a)), s * 4.0 + 1.5 * math.cos(a)), .07, 3)
        sheet(p, skin, [(-h + 3.0, 2.0, s * .5), (-h + 1.2, 2.1, s * .4), (-h + .4, 2.3, s * 4.0),
                        (-h + 1.4, 2.3, s * 4.0)])
    sheet(p, skin, [(-h + 3.6, 2.5, 0), (-h + .6, 2.5, 0), (-h - .1, 5.4, 0), (-h + 1.2, 5.4, 0)])
    for _ in range(14):
        x, z = rng.uniform(-2.2, 1.4), rng.choice((-1, 1)) * rng.uniform(1.6, 3.4)
        assets._rock(p, rng, x, z, .35, .15, .3, texture=T(rng.choice(('rust', 'alum'))))
    p.block(1.0, -1.55, h - 1.0, 1.55, 0, 2.8)
    p.block(-h + 2.5, -1.4, -1.6, 1.4, 0, 2.8)
    return p


# ================================================================================================ camps, works
def tent(rng, w=4.0, d=3.0, collapsed=None):
    """A relief tent along x, or what is left of one.  Canvas: it hides, it does not stop much."""
    collapsed = collapsed if collapsed is not None else rng.random() < .15
    p = Piece()
    h, dd = w / 2 - .15, d / 2 - .15
    skin = T(rng.choice(('canvas_green', 'canvas_blue', 'canvas_cream', 'canvas_cream', 'canvas_red')))
    eave, ridge = (.5, .8) if collapsed else (1.2, 2.2)
    for s in (-1, 1):
        mid = rng.uniform(-.2, .2) if collapsed else 0
        sheet(p, skin, [(-h, eave, s * dd), (h, eave, s * dd), (h, ridge, mid), (-h, ridge * (.6 if collapsed else 1), mid)])
        sheet(p, skin, [(-h, 0, s * dd), (h, 0, s * dd), (h, eave, s * dd), (-h, eave, s * dd)])
        for x in (-h, h):
            _bar(p, T('wood_dark'), (x, eave, s * dd), (x + (.35 if x > 0 else -.35), 0, s * (dd + .45)), .012, 3)
    for x in (-h, h):
        sheet(p, skin, [(x, 0, -dd), (x, 0, -.45), (x, eave, -.45), (x, eave, -dd)])
        sheet(p, skin, [(x, 0, dd), (x, 0, .45), (x, eave, .45), (x, eave, dd)])
        sheet(p, skin, [(x, eave, -dd), (x, eave, dd), (x, ridge, 0)])
        _bar(p, T('wood_dark'), (x, 0, 0), (x, ridge + .12, 0), .035)
    p.block(-h, -dd, h, dd, 0, eave if collapsed else 1.5)
    return p


def scaffold(rng, length=8.0, high=3.2):
    """A plank walk on scaffold poles along x, with its stair: a firing step against a wall or a frame."""
    p = assets.catwalk_stairs(rng, length, 1.8, high, panel='wood')
    h = length / 2
    for i in range(int(length / 2) + 1):
        x = -h + .1 + i * (length - .2) / int(length / 2)
        for z in (-1.0, .9):
            _bar(p, T('rust'), (x, 0, z), (x, high + 3.0, z), .045)
    for y in (high + 2.9, high - .2):
        for z in (-1.0, .9):
            _bar(p, T('rust'), (-h, y, z), (h, y, z), .045)
    sheet(p, T('canvas_blue'), [(-h * .2, high + 1.1, -1.02), (h * .9, high + 1.2, -1.02), (h * .8, high + 2.9, -1.02),
                                (-h * .1, high + 2.9, -1.02)])
    p.doors.append((-h + 1.0, .9 + round(high / .2) * .3 + .1, 0.0, 1.0))
    return p


def fallen_span(rng, length=20.0, width=7.0):
    """A blown bridge deck in broken slabs along x: waist-high cover to cross behind."""
    p = Piece()
    h, w = length / 2, width / 2
    x = -h
    while x < h - 1.0:
        b = min(h, x + rng.uniform(3.0, 4.5))
        top = rng.uniform(.75, 1.15)
        z0, z1 = -w + rng.uniform(0, 1.4), w - rng.uniform(0, 1.4)
        _box(p, x, z0, b - rng.uniform(.5, 1.0), z0 + rng.uniform(.8, 1.4), 0, top, T('concrete_stained'), scale=(2, 2))
        _box(p, x + .8, z1 - .9, b - .4, z1, 0, rng.uniform(.5, 1.1), T('concrete_panels'), scale=(2, 2))
        sheet(p, T('asphalt_cracked'), [(x, .1, z0 + 1.2), (b - .6, top * .9, z0 + .9), (b - .6, .5, z1 - .8),
                                        (x, .08, z1 - .7)])
        for _ in range(5):
            u, v = rng.uniform(x, b), rng.uniform(z0, z1)
            tube(p, T('rust'), [(u, .3, v), (u + rng.uniform(-.8, .8), 1.3, v + rng.uniform(-.8, .8))], .02, sides=3)
        x = b
    return p


def fuel_pumps(rng, length=8.0):
    """A filling-station forecourt along x: a canopy on posts over two pumps on their island."""
    p = Piece()
    h = length / 2
    _trim(p, -h + .6, -.5, h - .6, .5, 0, .16, T('concrete_stained'))
    for x in (-h + 1.0, h - 1.0):
        _box(p, x - .2, -.2, x + .2, .2, 0, 4.2, T('paint_white'), scale=(1, 2))
    for x in (-1.3, 1.3):
        _box(p, x - .45, -.3, x + .45, .3, 0, 1.7, T(rng.choice(('worn_red', 'worn_green', 'worn_yellow'))), scale=(1, 2))
        for s in (-1, 1):
            _panel(p, (0, s), x, s * .3, 1.05, 1.55, .65, T('glass'))
        tube(p, T('worn_black'), [(x + .45, 1.2, 0), (x + .85, .7, .1), (x + .55, .2, .2)], .03, sides=4)
    _trim(p, -h, -3.2, h, 3.2, 4.2, 4.45, T('corrugated_galv'), bottom=True)
    for r in ((-h - .05, 3.15, h + .05, 3.3), (-h - .05, -3.3, h + .05, -3.15), (-h - .15, -3.2, -h, 3.2),
              (h, -3.2, h + .15, 3.2)):
        _trim(p, *r, 4.1, 4.75, T('worn_red'), bottom=True)
    _sign(p, (0, 1), 0, 3.3, 4.12, SIGNS[6], 3.2)
    return p


def loading_rack(rng, length=14.0):
    """A tanker loading gantry along x: a railed walk with its stair over the bay (+z side free for a lorry), pipes
    and drop arms."""
    p = assets.catwalk_stairs(rng, length, 2.0, 3.2)
    h = length / 2
    for x in [-h + .15 + i * (length - .3) / int(length / 4) for i in range(int(length / 4) + 1)]:
        _bar(p, T('rust'), (x, 3.2, -.9), (x, 5.8, -.9), .08, 6)
    _trim(p, -h - .2, -1.6, h + .2, 3.6, 5.8, 5.95, T('corrugated_rust'), bottom=True)
    for z, y, r in ((-.55, 2.6, .18), (-.15, 2.6, .12), (.3, 2.7, .1)):
        tube(p, T(rng.choice(('rust', 'worn_yellow', 'alum'))), [(-h, y, z), (h, y, z)], r, sides=8)
    for x in (-h * .1, h * .35, h * .75):
        tube(p, T('worn_red'), [(x, 2.7, .3), (x, 4.6, 1.0), (x, 4.6, 2.4), (x, 3.3, 2.6)], .08, sides=6)
    p.doors.append((-h + 1.0, 1.0 + round(3.2 / .2) * .3 + .1, 0.0, 1.0))
    return p


# ================================================================================================ big buildings
def shed_hall(rng, w=40.0, d=24.0, high=4.6, skin=None, free=None):
    """A working shed: wide doorways standing open on every free side, a tin gable roof, goods stacked inside."""
    free = _sides_free(free, w, d)
    skin = skin or rng.choice(('corrugated_rust', 'corrugated_galv', 'corrugated_green', 'brick_red', 'brick_sooty', 'block'))
    p = Piece(building=True)
    p.footprint = (-w / 2, -d / 2, w / 2, d / 2)
    width = 3.2
    doors = _openings(free, w, d, width)
    _big_shell(p, w, d, doors, high, T(skin), width, 3.4)
    _floor(p, p.footprint, T('concrete_stained'))
    _gable_roof(p, -w / 2, -d / 2, w / 2, d / 2, high, min(3.0, min(w, d) / 8),
                T(rng.choice(('corrugated_rust', 'corrugated_galv'))))
    # goods in a loose grid, never across a doorway's way in
    xs = [-w / 2 + 6 + i * 7.0 for i in range(int((w - 8) / 7))]
    zs = [-d / 2 + 5 + j * 6.0 for j in range(int((d - 6) / 6))]
    front = doors.get('front', []) + doors.get('back', [])
    side = doors.get('left', []) + doors.get('right', [])
    for x in xs:
        for z in zs:
            if rng.random() < .3 or any(abs(x - c) < 3.2 for c in front) or any(abs(z - c) < 3.0 for c in side):
                continue
            _stacked_goods(p, rng, x + rng.uniform(-.8, .8), z + rng.uniform(-.6, .6), rng.choice((1.05, 1.05, 2.2)))
    for x in xs[::2]:
        for z in (-d / 6, d / 6):
            _bar(p, T('rust'), (x + 3.4, 0, z), (x + 3.4, high, z), .09)
            p.block(x + 3.3, z - .1, x + 3.5, z + .1, 0, high)
    return p


def hangar(rng, w=50.0, d=40.0, high=4.5, free=None):
    """An aircraft hangar, its big doorway towards +z, barrel roof, workbenches and crates inside."""
    free = _sides_free(free, w, d)
    p = Piece(building=True)
    p.footprint = (-w / 2, -d / 2, w / 2, d / 2)
    skin = T(rng.choice(('corrugated_galv', 'corrugated_green', 'corrugated_rust')))
    doors = _openings(free, w, d, 3.2, ('back', 'left', 'right'))
    big = min(18.0, w * .45)
    _big_shell(p, w, d, {k: v for k, v in doors.items()}, high, skin, 3.2, 3.2)
    p.solids = [s for s in p.solids if not (abs(s.cz - (d / 2 - THICK / 2)) < .01 and s.hz <= THICK)]
    for key, mesh in list(p.meshes.items()):                      # take the whole front wall out again
        keep = [f for f in mesh.faces if not all(mesh.verts[i][2] > d / 2 - THICK - .001 for i in f)]
        mesh.faces = keep
    for a, b in ((-w / 2, -big / 2), (big / 2, w / 2)):
        _box(p, a, d / 2 - THICK, b, d / 2, 0, high, skin, scale=(3, 3))
    p.doors.append((0.0, d / 2 - THICK / 2, 0, 1))
    for s in (-1, 1):
        _box(p, s * (big / 2 + 2.6) - 2.4, d / 2 + .02, s * (big / 2 + 2.6) + 2.4, d / 2 + .16, 0, high - .2,
             T('rust'), solid=False, scale=(1.5, 3))
    _floor(p, p.footprint, T('concrete_plain'))
    _arch_roof(p, -w / 2, -d / 2, w / 2, d / 2, high, w / 7, skin)
    for k in range(10):
        side = -1 if k % 2 else 1
        x = side * rng.uniform(w * .25, w / 2 - 3)
        z = -d / 2 + 4 + (k // 2) * (d - 9) / 5
        _stacked_goods(p, rng, x, z, rng.choice((1.05, 1.05, 2.2)))
    for x in (-4.0, 4.0):                                          # an engine stand and a trolley of parts
        _box(p, x - 1.4, -d / 2 + 6, x + 1.4, -d / 2 + 7.4, 0, 1.05, T('worn_olive'), scale=(1.4, 1.4))
    return p


def market_hall(rng, w=16.0, d=40.0, free=None):
    """An open-sided iron market hall: posts, low counters to fight behind, a double tin roof."""
    free = _sides_free(free, w, d)
    p = Piece(building=True)
    hw, hd = w / 2, d / 2
    p.footprint = (-hw, -hd, hw, hd)
    iron = T(rng.choice(('paint_green', 'worn_green', 'paint_red')))
    nx, nz = max(1, round((w - .6) / 5.0)), max(1, round((d - .6) / 5.0))
    xs = [-hw + .3 + i * (w - .6) / nx for i in range(nx + 1)]
    zs = [-hd + .3 + j * (d - .6) / nz for j in range(nz + 1)]
    for i, x in enumerate(xs):
        for j, z in enumerate(zs):
            if i in (0, nx) or j in (0, nz):
                _box(p, x - .24, z - .24, x + .24, z + .24, 0, 1.05, T('brick_red'), scale=(1, 1))
                _bar(p, iron, (x, 1.05, z), (x, 4.0, z), .09, 6)
                for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    if abs(x + dx) <= hw and abs(z + dz) <= hd:
                        _bar(p, iron, (x, 3.2, z), (x + dx * .8, 3.95, z + dz * .8), .04)
    for x0, z0, x1, z1 in ((-hw, -hd, hw, -hd + .14), (-hw, hd - .14, hw, hd), (-hw, -hd, -hw + .14, hd),
                           (hw - .14, -hd, hw, hd)):
        _trim(p, x0, z0, x1, z1, 3.9, 4.25, iron, 2, bottom=True)
    _floor(p, p.footprint, T('cobbles'))
    _gable_roof(p, -hw, -hd, hw, hd, 4.2, min(2.0, min(w, d) / 7), T('corrugated_rust'))
    for j in range(nz):                                              # counters in two rows, gaps between
        za, zb = zs[j] + 1.1, zs[j + 1] - 1.1
        if zb - za < 1.2:
            continue
        for x in (-hw * .45, hw * .45):
            _box(p, x - .5, za, x + .5, zb, 0, 1.05, T(rng.choice(('wood_dark', 'wood_bare', 'tile_checker'))),
                 top=T('concrete_stained'), scale=(1.5, 1.1))
            for _ in range(3):
                z = rng.uniform(za + .4, zb - .4)
                _trim(p, x - .35, z - .3, x + .35, z + .3, 1.05, 1.3, T(rng.choice(
                    ('produce_orange', 'produce_green', 'produce_red', 'produce_yellow', 'goods'))))
    for x, z, ox, oz in ((0, hd - .1, 0, 1), (0, -hd + .1, 0, -1), (hw - .1, 0, 1, 0), (-hw + .1, 0, -1, 0)):
        p.doors.append((x, z, ox, oz))
    return p


def market_roof(rng, w=100.0, d=90.0, bay=10.0):
    """Just the great roof on posts over a yard of stalls (place the stalls separately)."""
    p = Piece(building=True)
    hw, hd = w / 2, d / 2
    p.footprint = (-hw, -hd, hw, hd)
    nx, nz = max(1, round((w - .6) / bay)), max(1, round((d - .6) / bay))
    for i in range(nx + 1):
        for j in range(nz + 1):
            x, z = -hw + .3 + i * (w - .6) / nx, -hd + .3 + j * (d - .6) / nz
            _box(p, x - .22, z - .22, x + .22, z + .22, 0, 5.0, T('concrete_stained'), scale=(1, 2.5))
    _floor(p, p.footprint, T('cobbles'))
    for j in range(nz):
        z0, z1 = -hd + j * d / nz, -hd + (j + 1) * d / nz
        _gable_roof(p, -hw, z0 + .35, hw, z1 - .35, 5.0, 1.6, T(rng.choice(('corrugated_rust', 'corrugated_galv'))))
    return p


def stand(rng, w=60.0, d=18.0, rooms=True, free=None, shade=True):
    """A stand with its terraces facing +z: concrete steps with two stair aisles up to a walk along the top.
    rooms: changing rooms and offices under the back, with doors (else it is solid)."""
    free = _sides_free(free, w, d)
    p = Piece(building=True)
    rd = max(6.5, min(9.0, d * .45))
    zr1 = -d / 2 + rd                                      # where the rooms end and the terraces begin
    top = STOREY + .02
    if rooms:
        shift = -d / 2 + rd / 2
        side = lambda s: [[max(-rd / 2, a - shift), min(rd / 2, b - shift)] for a, b in free.get(s, ())
                          if min(rd / 2, b - shift) - max(-rd / 2, a - shift) > 2.4]
        lay = {'back': free.get('back', []), 'front': [], 'left': side('left'), 'right': side('right')}
        if not lay['back']:
            lay['back'] = [[-w / 2, w / 2]]
        if sum(bool(v) for v in lay.values()) < 2:
            lay['left'] = lay['right'] = [[-rd / 2, rd / 2]]
        hall = urban_fit.fit_hall(rng, w, rd, 1, rng.choice(('cream', 'white', 'turquoise', 'yellow')), 'worn', lay,
                                  ('back',), None, None, 'slab')
        _join(p, hall.place(0.0, 0.0, shift, 0.0))
        p.footprint = (-w / 2, -d / 2, w / 2, zr1)
    else:
        p.footprint = (-w / 2, -d / 2, w / 2, zr1)
        _box(p, -w / 2, -d / 2, w / 2, zr1, 0, STOREY, T('concrete_stained'), top=T('concrete_plain'))
    # the terraces
    run = d / 2 - zr1
    rows = max(3, int(run / .95))
    step = run / rows
    aisles = [-w * .27, w * .27] if w > 30 else [0.0]
    spans, a = [], -w / 2
    for c in aisles:
        spans.append((a, c - .9))
        a = c + .9
    spans.append((a, w / 2))
    for i in range(rows):
        za, zb = d / 2 - (i + 1) * step, d / 2 - i * step
        y = .9 + (STOREY - .9) * i / (rows - 1)
        seat = T(('worn_blue', 'worn_red', 'worn_yellow')[(i // 3) % 3])
        for x0, x1 in spans:
            _trim(p, x0, za, x1, zb, 0, y, T('concrete_stained'))
            _trim(p, x0 + .1, za + .06, x1 - .1, za + .36, y, y + .07, seat)
            p.block(x0, za, x1, zb, 0, y)
        under = STOREY * i / rows
        for c in aisles:
            for k in range(2):
                u = za + (1 - k) * step / 2
                yy = STOREY * (i + (k + 1) / 2) / rows
                _trim(p, c - .9, u, c + .9, u + step / 2, 0, yy, T('concrete_plain'))
            if under > .45:
                p.block(c - .9, za, c + .9, zb, 0, under - .1)
    for c in aisles:
        p.decks.append(((c, 0.0, d / 2 + .15), (c, top, zr1 - .05), 1.7))
        p.doors.append((c, d / 2 + .9, 0.0, 1.0))
    for x in (-w / 2, w / 2 - .25):                                           # end walls, stepped
        for i in range(rows):
            za, zb = d / 2 - (i + 1) * step, d / 2 - i * step
            y = .9 + (STOREY - .9) * i / (rows - 1)
            _box(p, x, za, x + .25, zb, 0, y + 1.0, T('concrete_panels'), solid=True)
    _deck_area(p, -w / 2 + .3, -d / 2 + .3, w / 2 - .3, zr1, top)
    for r in ((-w / 2, -d / 2, w / 2, -d / 2 + .22), (-w / 2, -d / 2, -w / 2 + .22, zr1),
              (w / 2 - .22, -d / 2, w / 2, zr1)):
        _box(p, *r, top, top + 1.05, T('concrete_panels'), base=top)
    if shade:
        x = -w / 2 + .6
        while x <= w / 2 - .5:
            _bar(p, T('rust'), (x, top, -d / 2 + .35), (x, 6.6, -d / 2 + .35), .1, 6)
            _bar(p, T('rust'), (x, 5.2, -d / 2 + .35), (x, 6.1, zr1), .06)
            x += (w - 1.2) / max(1, int(w / 7))
        sheet(p, T('corrugated_rust'), [(-w / 2, 6.6, -d / 2), (w / 2, 6.6, -d / 2), (w / 2, 6.0, zr1 + 1.2),
                                        (-w / 2, 6.0, zr1 + 1.2)], level=2)
    return p


def unfinished_tower(rng, w=36.0, d=36.0, floors=6, climb=2, bay=8.5):
    """An abandoned concrete frame: columns and bare floors, open all round, stairs to the lower floors, scaffold,
    tarpaulins and bent rods above."""
    p = Piece(building=True)
    hw, hd = w / 2, d / 2
    p.footprint = (-hw, -hd, hw, hd)
    lift = 3.2
    climb = min(climb, floors - 1)
    nx, nz = max(2, round((w - .8) / bay)), max(2, round((d - .8) / bay))
    xs = [-hw + .4 + i * (w - .8) / nx for i in range(nx + 1)]
    zs = [-hd + .4 + j * (d - .8) / nz for j in range(nz + 1)]
    run = round(lift / .2) * .3
    # one stair well in a corner bay; flights alternate so that each starts where the last one landed
    wx0, wx1 = xs[0] + .5, xs[0] + .5 + run + 2.4
    wz0, wz1 = zs[0] + .5, zs[0] + .5 + 3.4
    stair = (wx0, wz0, wx1, wz1)
    top_of = lambda k: k * lift
    for i, x in enumerate(xs):
        for j, z in enumerate(zs):
            if wx0 - .4 < x < wx1 + .4 and wz0 - .4 < z < wz1 + .4:
                continue
            tall = top_of(floors) if (i in (0, nx) or j in (0, nz)) else top_of(floors - rng.randint(0, 1))
            _box(p, x - .3, z - .3, x + .3, z + .3, 0, tall, T('concrete_panels'), scale=(2, 2))
            for a in (-.18, .18):
                _bar(p, T('rust'), (x + a, tall, z + a), (x + a * 1.8, tall + rng.uniform(.6, 1.3), z - a), .025, 3)
    for k in range(1, floors):
        y = top_of(k)
        holes = stair if k <= climb else None
        parts = [(-hw, -hd, hw, hd)] if holes is None else \
            [(-hw, -hd, wx0, hd), (wx1, -hd, hw, hd), (wx0, wz1, wx1, hd), (wx0, -hd, wx1, wz0)]
        broken = k > climb and rng.random() < .7
        if broken:
            parts = [(-hw, -hd, hw, rng.uniform(0, hd * .7)), (-hw, 0, rng.uniform(-hw * .5, hw * .5), hd)]
        for x0, z0, x1, z1 in parts:
            if x1 - x0 > .05 and z1 - z0 > .05:
                _flat(p, x0, z0, x1, z1, y, T('concrete_plain'), 2, scale=3.0)
                _flat(p, x0, z0, x1, z1, y - .22, T('concrete_stained'), 2, scale=3.0, up=-1)
        for x0, z0, x1, z1 in ((-hw, -hd, hw, -hd + .05), (-hw, hd - .05, hw, hd), (-hw, -hd, -hw + .05, hd),
                               (hw - .05, -hd, hw, hd)):
            _trim(p, x0, z0, x1, z1, y - .22, y - .002, T('concrete_stained'), 2)
    for k in range(1, climb + 1):                                          # walkable floors
        y = top_of(k) + .02
        for x0, z0, x1, z1 in ((-hw + .3, wz1 + .1, hw - .3, hd - .3), (wx1 - .1, -hd + .3, hw - .3, wz1 + .6)):
            _deck_area(p, x0, z0, x1, z1, y)
        for side in (0, 1):                                                # half walls along some edges
            z = -hd + .12 if side == 0 else hd - .12
            x = -hw + .4
            while x < hw - 4:
                if rng.random() < .4 and not (side == 0 and x < wx1 + 1):
                    _box(p, x, z - .1, x + 3.2, z + .1, y, y + 1.05, T('block'), base=y, scale=(2, 2))
                x += 4.6
    # flights: odd ones climb +x along the near strip of the well, even ones climb -x along the far strip
    for k in range(climb):
        y = top_of(k)
        up = k % 2 == 0
        z = wz0 + .75 if up else wz1 - .75
        x_foot, x_top = (wx0 + 1.2, wx0 + 1.2 + run) if up else (wx0 + 1.2 + run, wx0 + 1.2)
        steps = round(lift / .2)
        for s in range(steps):
            xa = x_foot + (.3 * s if up else -.3 * s)
            xb = xa + (.3 if up else -.3)
            _trim(p, min(xa, xb), z - .6, max(xa, xb), z + .6, y + s * .2, y + (s + 1) * .2, T('concrete_stained'),
                  bottom=True)
        _quad(p, [(x_foot, y + .05, z + .62), (x_top, y + lift + .05, z + .62), (x_top, y + lift + .95, z + .62),
                  (x_foot, y + .95, z + .62)], [(0, 1), (2, 0), (2, -.3), (0, .7)], T('rust'))
        p.decks.append(((x_foot, y + .01 if k else 0.0, z), (x_top, y + lift + .01, z), 1.2))
        yt = y + lift + .02
        lx0, lx1 = (x_top, wx1 + .5) if up else (wx0 - .5, x_top)
        # the landing: from the head of the flight out on to the floor, and across to the foot of the next
        p.decks.append(((lx0 - .1, yt, z), (lx1 + .1, yt, z), 1.3))
        end = lx1 - .5 if up else lx0 + .5
        p.decks.append(((end, yt, wz0 + .1), (end, yt, wz1 + .9), 1.2))
        _flat(p, lx0, z - .7, lx1, z + .7, yt - .02, T('concrete_plain'), 2)
    p.doors.append((wx0 + .4, wz0 + .75, -1.0, 0.0))
    # scaffold and tarpaulins outside the upper floors
    for k in range(climb + 1, floors):
        y = top_of(k)
        for x in xs:
            _bar(p, T('rust'), (x, top_of(climb), hd + .5), (x, y + 2.0, hd + .5), .05, 3)
        _trim(p, -hw, hd + .02, hw, hd + .9, y, y + .08, T('wood_bare'), 2, bottom=True)
        for i in range(nx):
            if rng.random() < .35:
                sheet(p, T(rng.choice(('canvas_blue', 'canvas_green', 'canvas_cream'))),
                      [(xs[i], y + rng.uniform(-.5, .3), hd + .55), (xs[i + 1] - 1, y + .1, hd + .55),
                       (xs[i + 1] - .5, y + 2.4, hd + .55), (xs[i] + .3, y + 2.3, hd + .55)], level=2)
    for _ in range(int(w * d / 90)):                                       # block stacks and spoil on the ground
        x, z = rng.uniform(-hw + 2, hw - 2), rng.uniform(wz1 + 2, hd - 2)
        if all(math.dist((x, z), (a, b)) > 1.9 for a in xs for b in zs):
            _box(p, x - .7, z - .45, x + .7, z + .45, 0, rng.choice((.95, 1.05)), T(rng.choice(('block', 'brick_red'))),
                 scale=(1.2, 1.0))
    for x, z, ox, oz in ((0, hd, 0, 1), (0, -hd, 0, -1), (hw, 0, 1, 0), (-hw, 0, -1, 0)):
        p.doors.append((x, z, ox, oz))
    return p


def control_tower(rng, w=14.0, d=14.0, floors=4, free=None):
    """An airfield tower: a walk-in ground floor with a stair to its roof, a shaft and a glass cab above."""
    free = _sides_free(free, w, d)
    p = Piece(building=True)
    hw = w - 1.6
    shift = -.8
    stair = Piece()
    rect = (shift - hw / 2, -d / 2, shift + hw / 2, d / 2)
    gaps = _roof_access(stair, rect, STOREY)
    lay = dict(free, right=[])
    body = urban_fit.fit_hall(rng, hw, d, 1, 'white', 'worn', lay, ('front', 'left'), None, None, 'deck', gaps=gaps)
    _join(p, body.place(shift, 0.0, 0.0, 0.0))
    _join(p, stair)
    p.footprint = (rect[0], rect[1], rect[2], rect[3])
    k, cx = 2.2, shift - 1.0
    y = STOREY
    high = 3.0 * floors
    _box(p, cx - k, -k, cx + k, k, y, high, T('plaster_white_wrecked'), scale=(3, 3), base=y)
    for f in range(1, floors):
        _panel(p, (0, 1), cx, k, y + (f - 1) * 3 + 1.0, y + (f - 1) * 3 + 2.2, 1.2, T('glass'))
    _trim(p, cx - k - 1.0, -k - 1.0, cx + k + 1.0, k + 1.0, high, high + .25, T('concrete_stained'), 2, bottom=True)
    lathe(p, T('glass'), [(k * 1.05, high + .25), (k * 1.5, high + 2.6)], cx, 0, 8, cap=False, level=2)
    lathe(p, T('worn_white'), [(k * 1.65, high + 2.6), (k * 1.5, high + 2.95), (.1, high + 3.4)], cx, 0, 8, level=2)
    for i in range(8):
        a, b = math.tau * i / 8 + math.pi / 8, math.tau * (i + 1) / 8 + math.pi / 8
        r = k * 1.9
        _bar(p, T('rust'), (cx + r * .8 * math.sin(a), high + .25, r * .8 * math.cos(a)),
             (cx + r * .8 * math.sin(a), high + 1.2, r * .8 * math.cos(a)), .03)
        _bar(p, T('rust'), (cx + r * .8 * math.sin(a), high + 1.2, r * .8 * math.cos(a)),
             (cx + r * .8 * math.sin(b), high + 1.2, r * .8 * math.cos(b)), .03)
    _bar(p, T('rust'), (cx, high + 3.4, 0), (cx, high + 7.0, 0), .06)
    return p


def civic_hall(rng, w=30.0, d=20.0, storeys=2, colour=None, free=None, want=('front',), dome=False, clock=False,
               stone=False, crosses=False, sign=None):
    """A public building on any footprint: a walk-in ground floor with cornices, pilasters and a parapet, and on
    top of it what tells it apart: a dome, a clock pediment (station) or crosses (tomb house)."""
    colour = colour or rng.choice(('cream', 'ochre', 'white', 'rose'))
    free = _sides_free(free, w, d)
    p = urban_fit.fit_hall(rng, w, d, storeys, colour, 'worn', free, want, sign, None, 'flat',
                           'windows' if not stone else 'office', 'offices')
    trim = T('old_stone' if stone else 'stone_light')
    top = storeys * STOREY
    for y in (STOREY - .1, top - .05):
        for x0, z0, x1, z1 in ((-w / 2 - .15, d / 2, w / 2 + .15, d / 2 + .18),
                               (-w / 2 - .15, -d / 2 - .18, w / 2 + .15, -d / 2),
                               (-w / 2 - .18, -d / 2, -w / 2, d / 2), (w / 2, -d / 2, w / 2 + .18, d / 2)):
            _trim(p, x0, z0, x1, z1, y, y + .22, trim, 2, bottom=True)
    n = max(2, int(w / 4.5))
    for i in range(n + 1):
        x = -w / 2 + i * w / n
        for s in (-1, 1):
            _trim(p, x - .22, s * d / 2 - .1, x + .22, s * d / 2 + .1, STOREY, top, trim, 2)
    for x in (-w / 2 + .5, w / 2 - .5):
        for z in (-d / 2 + .5, d / 2 - .5):
            lathe(p, trim, [(.35, top + .6), (.2, top + 1.0), (.28, top + 1.2), (.05, top + 1.6)], x, z, 8, level=2)
    if dome:
        r = min(w, d) * .3
        lathe(p, T('stone_white'), [(r, top), (r, top + 1.8), (r * 1.08, top + 2.0)], 0, 0, 16, level=2, cap=False)
        for i in range(12):
            a = math.tau * (i + .5) / 12
            _panel(p, (math.sin(a), math.cos(a)), r * math.sin(a), r * math.cos(a), top + .4, top + 1.5, r * .22,
                   T('glass'), level=2, off=.05)
        lathe(p, T(rng.choice(('rooftile_old', 'worn_green', 'bronze'))),
              [(r, top + 1.95), (r * .92, top + 1.95 + r * .42), (r * .66, top + 1.95 + r * .72),
               (r * .34, top + 1.95 + r * .9), (.1, top + 1.95 + r * .98)], 0, 0, 16, level=2, cap=False)
        lathe(p, trim, [(r * .18, top + 1.9 + r * .95), (r * .14, top + 1.9 + r * 1.25), (.05, top + 1.9 + r * 1.45)],
              0, 0, 8, level=2)
    if clock or crosses:
        z = d / 2 + .05
        a = min(5.0, w * .2)
        for s in (-1, 1):
            poly(p, trim if stone else T('plaster_%s_worn' % colour), [(-a, top, z - (s < 0) * .4), (a, top, z - (s < 0) * .4),
                                                                     (0, top + a * .55, z - (s < 0) * .4)], (0, 0, s), level=2)
        for s in (-1, 1):
            _bar(p, trim, (s * a, top, z - .2), (0, top + a * .55, z - .2), .2)
        if clock:
            _panel(p, (0, 1), 0, z, top + .25, top + .25 + min(1.6, a * .34), min(1.6, a * .34), T('clock'), level=2, off=.05)
    if crosses:
        for x in (0.0,):
            y = top + min(5.0, w * .2) * .55
            _trim(p, x - .1, d / 2 - .25, x + .1, d / 2 - .1, y, y + 1.4, trim, 2)
            _trim(p, x - .45, d / 2 - .24, x + .45, d / 2 - .11, y + .8, y + 1.0, trim, 2, bottom=True)
    return p


def station_hall(rng, w=60.0, d=20.0, storeys=2, free=None, want=('front', 'back')):
    return civic_hall(rng, w, d, storeys, 'ochre', free, want, clock=True)


def signal_cabin(rng, w=10.0, d=10.0, free=None):
    """A railway signal box: walk-in brick base, glazed cabin and lever frame windows above."""
    free = _sides_free(free, w, d)
    p = urban_fit.fit_hall(rng, w, d, 1, 'ochre', 'worn', free, ('front', 'back'), None, None, 'slab')
    a, b = w / 2 - .9, d / 2 - 1.4
    _trim(p, -a - .7, -b - .7, a + .7, b + .7, 3.0, 3.18, T('wood_dark'), 2, bottom=True)
    _trim(p, -a, -b, a, b, 3.18, 4.0, T('wood_green'), 2)
    for s in (-1, 1):
        _panel(p, (0, s), 0, s * b, 4.0, 5.2, a * 2, T('glass'), level=2, off=0.0)
        _panel(p, (s, 0), s * a, 0, 4.0, 5.2, b * 2, T('glass'), level=2, off=0.0)
    for x in (-a, 0, a):
        for z in (-b, b):
            _trim(p, x - .09, z - .09, x + .09, z + .09, 4.0, 5.2, T('wood_green'), 2)
    _gable_roof(p, -a - .3, -b - .3, a + .3, b + .3, 5.2, 1.3, T('rooftile_old'))
    return p


def boiler_house(rng, w=14.0, d=14.0):
    """A shut brick boiler house with its stack: scenery and full cover."""
    p = Piece()
    hw, hd = w / 2, d / 2
    _box(p, -hw, -hd, hw, hd, 0, 7.0, T('brick_sooty'), top=T('tar'), scale=(3, 3))
    for side in (-1, 1):
        for i in range(int(w / 3.5)):
            _panel(p, (0, side), -hw + 2 + i * 3.5, side * hd, 3.5, 6.0, 1.6, T('glass'))
    _panel(p, (0, 1), 0, hd, 0, 3.0, 2.8, T('rust'))
    _gable_roof(p, -hw, -hd, hw, hd, 7.0, 1.8, T('corrugated_rust'))
    lathe(p, T('chimney'), [(1.3, 7.0), (.85, 22.0)], -hw / 2, -hd / 2, 12, cap=False)
    for y in (12.0, 17.0, 21.6):
        lathe(p, T('rust'), [(1.32 - (y - 7) * .03, y), (1.38 - (y - 7) * .03, y + .05), (1.3 - (y - 7) * .03, y + .2)],
              -hw / 2, -hd / 2, 12, cap=False)
    tube(p, T('rust'), [(hw, 4.5, 0), (hw + .5, 4.5, 0), (hw + .5, .4, 0)], .3, sides=8)
    return p


# ================================================================================================ the hooks
def _lie(c):
    return -c.get('rotation', 0)


def _cover_shed(rng, c):
    w, d = c['size']
    return _result('shed', _lie(c) + rng.choice((0, 180)), w=round(w, 2), d=round(d, 2))


def _cover_tank(rng, c):
    r = round(min(c['size']) / 2 - .4, 2)
    return _result('storage_tank', rng.choice((0, 90, 180, 270)), radius=r)


def _cover_wagon(rng, c):
    w, d = c['size']
    return _result('wagon', _lie(c), length=round(w, 2), width=round(d, 2),
                   kind=rng.choice(('box', 'box', 'box', 'flat', 'tank')))


def _cover_boat(rng, c):
    w, d = c['size']
    return _result('boat', _lie(c) + rng.choice((0, 180)), length=round(w, 2), width=round(d, 2))


def _cover_pipes(rng, c):
    w, d = c['size']
    return _result(rng.choice(('pipe_run', 'pipe_run', 'pipe_stack')), _lie(c), length=round(w, 2), width=round(d, 2))


def _cover_grave(rng, c):
    w, d = c['size']
    return _result('tomb', _lie(c) + rng.choice((0, 0, 0, 180)), length=round(w, 2), width=round(d, 2))


def _cover_bus(rng, c):
    w, d = c['size']
    return _result('bus', _lie(c) + rng.choice((0, 180)), length=round(w, 2), width=round(d, 2))


def _cover_stack(rng, c):
    w, d = c['size']
    if d < 4:
        return _result('car_stack', _lie(c), length=round(w, 2), width=round(d, 2))
    return _result('stack', 90 + _lie(c), high=2, wide=2)


def _cover_statue(rng, c):
    size = min(c['size'])
    if size >= 8:
        return _result('monument_column', _lie(c), size=size)
    if size == 5:
        return _result('radio_mast', _lie(c))
    return _result('statue_plinth', _lie(c), size=size)


COVER = {'shed': _cover_shed, 'tank': _cover_tank, 'wagon': _cover_wagon, 'boat': _cover_boat, 'pipes': _cover_pipes,
         'grave': _cover_grave, 'bus': _cover_bus, 'stack': _cover_stack, 'statue': _cover_statue}


def _facing_side(building, cx, cz, yaw, prefer=None):
    """The building's own side ('front', ...) that looks at the middle of the map (or north if it has `prefer`)."""
    if prefer and any(x['facing'] == prefer for x in building.get('doors', [])):
        u, v = 0.0, 1.0
    else:
        u, v = -cx, -cz
    u, v = turn(u, v, math.radians(-yaw))
    if abs(u) > abs(v):
        return 'right' if u > 0 else 'left'
    return 'front' if v > 0 else 'back'


def _faced(side, w, d, free):
    """(extra yaw, width, depth, free sides) for a prefab whose front is to lie on `side` of the footprint."""
    if side == 'front':
        return 0, w, d, free
    neg = lambda spans: [[-b, -a] for a, b in spans]
    f = lambda k: free.get(k, [])
    if side == 'back':
        return 180, w, d, {'front': neg(f('back')), 'back': neg(f('front')), 'left': neg(f('right')), 'right': neg(f('left'))}
    if side == 'right':
        return 90, d, w, {'front': neg(f('right')), 'back': neg(f('left')), 'left': f('front'), 'right': f('back')}
    return 270, d, w, {'front': f('left'), 'back': f('right'), 'left': neg(f('back')), 'right': neg(f('front'))}


def _spans(free):
    return {k: [[round(a, 2), round(b, 2)] for a, b in v] for k, v in free.items()}


def _b_shed(rng, b, cx, cz, w, d, yaw, free):
    if not b.get('enterable') or b.get('ruined') or min(w, d) < 9:
        return None
    label = b.get('label', '').lower()
    skin = None
    if any(k in label for k in ('boiling', 'vat', 'engine', 'mess', 'transmitter')):
        skin = rng.choice(('brick_red', 'brick_brown', 'brick_sooty'))
    if any(k in label for k in ('gym', 'stables', 'bull pens')):
        skin = rng.choice(('block_painted', 'plaster_cream_wrecked', 'brick_pale'))
    return _result('shed_hall', yaw, w=round(w, 2), d=round(d, 2), skin=skin, free=_spans(free))


def _b_hangar(rng, b, cx, cz, w, d, yaw, free):
    if not b.get('enterable'):
        return None
    extra, fw, fd, ff = _faced(_facing_side(b, cx, cz, yaw, 'N'), w, d, free)
    return _result('hangar', yaw + extra, w=round(fw, 2), d=round(fd, 2), free=_spans(ff))


def _b_stand(rng, b, cx, cz, w, d, yaw, free):
    side = _facing_side(b, cx, cz, yaw)
    if side in ('front', 'back') and d > w or side in ('left', 'right') and w > d:      # terraces along the long side
        if w >= d:
            side = 'front' if turn(-cx, -cz, math.radians(-yaw))[1] > 0 else 'back'
        else:
            side = 'right' if turn(-cx, -cz, math.radians(-yaw))[0] > 0 else 'left'
    extra, fw, fd, ff = _faced(side, w, d, free)
    return _result('stand', yaw + extra, w=round(fw, 2), d=round(fd, 2), rooms=bool(b.get('enterable')),
                   free=_spans(ff))


def _b_tower_frame(rng, b, cx, cz, w, d, yaw, free):
    if not b.get('ruined'):
        return None
    floors = max(2, b.get('floors', 4))
    return _result('unfinished_tower', yaw, w=round(w, 2), d=round(d, 2), floors=floors, climb=min(2, floors - 1))


def _b_control(rng, b, cx, cz, w, d, yaw, free):
    return _result('control_tower', yaw, w=round(w, 2), d=round(d, 2), floors=max(3, b.get('floors', 4)),
                   free=_spans(free))


def _b_tall(rng, b, cx, cz, w, d, yaw, free):
    """A tall block the mock-up calls a tower (hotel, library), not a bell tower."""
    if min(w, d) < 20 or not b.get('enterable') or b.get('ruined'):
        return None
    return _result('fit_hall', yaw, w=round(w, 2), d=round(d, 2), storeys=b.get('floors', 6),
                   colour=rng.choice(('white', 'cream', 'turquoise', 'grey')), wear='worn', free=_spans(free),
                   want=['front', 'back'], upper='windows', use='offices', roof='flat')


def _b_civic(**more):
    def build(rng, b, cx, cz, w, d, yaw, free):
        if not b.get('enterable') or b.get('ruined'):
            return None
        compass = {'N': 'front', 'S': 'back', 'W': 'left', 'E': 'right'}
        want = [compass[x['facing']] for x in b.get('doors', [])] or ['front']
        return _result('civic_hall', yaw, w=round(w, 2), d=round(d, 2), storeys=max(1, b.get('floors', 2)),
                       free=_spans(free), want=want, **more)
    return build


def _b_station(rng, b, cx, cz, w, d, yaw, free):
    if b.get('label', '').lower() != 'station':
        return None
    return _result('station_hall', yaw, w=round(w, 2), d=round(d, 2), storeys=b.get('floors', 2), free=_spans(free))


def _b_signal(rng, b, cx, cz, w, d, yaw, free):
    return _result('signal_cabin', yaw, w=round(w, 2), d=round(d, 2), free=_spans(free))


def _b_market(rng, b, cx, cz, w, d, yaw, free):
    return _result('market_hall', yaw, w=round(w, 2), d=round(d, 2), free=_spans(free))


def _b_chimney(rng, b, cx, cz, w, d, yaw, free):
    return _result('chimney_stack', yaw, size=round(min(w, d), 2), high=26.0)


def _b_boiler(rng, b, cx, cz, w, d, yaw, free):
    return _result('boiler_house', yaw, w=round(w, 2), d=round(d, 2))


def _b_plane(rng, b, cx, cz, w, d, yaw, free):
    return _result('c47_wreck', yaw + (0 if w >= d else 90), length=round(min(26.0, max(w, d)), 2))


BUILDINGS = [
    ('c-47', _b_plane), ('chimney', _b_chimney), ('boiler house', _b_boiler), ('control tower', _b_control),
    ('signal cabin', _b_signal), ('tower a', _b_tower_frame), ('tower b', _b_tower_frame), ('podium', _b_tower_frame),
    ('tower', _b_tall), ('hangar', _b_hangar), ('stand', _b_stand), ('terrace', _b_stand),
    ('meat hall', _b_market), ('fish market', _b_market),
    ('station', _b_station), ('terminal', _b_civic(colour='cream')),
    ('rotunda', _b_civic(colour='grey', dome=True)), ('congress', _b_civic(colour='white', dome=True, stone=True)),
    ('bishop', _b_civic(colour='rose')), ('mansion', _b_civic(colour='white')),
    ('mausoleum', _b_civic(colour='grey', stone=True, crosses=True)),
    ('ossuary', _b_civic(colour='cream', stone=True, crosses=True)),
    ('shed', _b_shed), ('motor pool', _b_shed), ('repair bays', _b_shed), ('repair shop', _b_shed),
    ('engine works', _b_shed), ('foundry', _b_shed), ('workshop', _b_shed), ('truck depot', _b_shed),
    ('gym', _b_shed), ('bull pens', _b_shed), ('stables', _b_shed), ('vat hall', _b_shed),
    ('boiling house', _b_shed), ('mess hall', _b_shed), ('transmitter hall', _b_shed), ('loading rack', _b_shed),
]

_MADE = [rail_track, wagon, locomotive, platform_canopy, boat, jetty, lighthouse, dock_crane, storage_tank, pipe_run,
         pipe_stack, tomb, vault, niche_wall, shed, bus, car_stack, radio_mast, floodlight, tower_crane,
         monument_column, statue_plinth, chimney_stack, headframe, watch_tower, prison_wall, fort_wall, hoarding,
         aqueduct_pier, bullring_barrier, boom_barrier, goal_posts, helipad, windsock, c47_wreck, tent, scaffold,
         fallen_span, fuel_pumps, loading_rack, shed_hall, hangar, market_hall, market_roof, stand, unfinished_tower,
         control_tower, civic_hall, station_hall, signal_cabin, boiler_house]
PROPS = {f.__name__: f for f in _MADE}
DOORED = ('shed_hall', 'hangar', 'market_hall', 'market_roof', 'stand', 'unfinished_tower', 'control_tower',
          'civic_hall', 'station_hall', 'signal_cabin', 'watch_tower', 'scaffold', 'loading_rack', 'jetty')

_clash = sorted(n for n, f in PROPS.items() if n in assets.ASSETS and assets.ASSETS[n].__module__ != f.__module__)
assert not _clash, 'landmarks with the names of existing assets: %s' % _clash
assets.ASSETS.update(PROPS)
assets.CATALOGUE['landmarks'] = _MADE
