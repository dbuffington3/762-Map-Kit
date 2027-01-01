"""Facade dressing and street furniture.

Facade pieces hang on a house: the origin is on the ground at the face of the wall, the wall is behind (-z) and the
piece sticks out towards +z.  Set the yaw so that +z points out of the house.  `y` is the height above the ground.
They stop bullets where drawn but are not cover, and nothing here blocks the pavement unless it says so.
"""
import math
import random

import urban_props_game as game
from geom import Piece
from urban_props_shapes import T, arc, ball, box, lathe, pick, poly, put, regular, sheet, tube
from urban_textures import SIGNS, sign_uv
from urban_textures_art import map_sign

SHUTTERS = ('green', 'blue', 'red', 'yellow', 'white')
CLOTHS = ('red', 'blue', 'green', 'yellow')


def _wall_quad(p, tex, x0, x1, y0, y1, z, uv=(0, 0, 1, 1)):
    """A picture on the wall, read from the front (whose left is +x)."""
    u0, v0, u1, v1 = uv
    poly(p, tex, [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], (0, 0, 1),
         [(u1, v1), (u0, v1), (u0, v0), (u1, v0)])


# ================================================================================================= openings
def _leaf(p, paint, x0, x1, y0, y1, z, swing=0.0, side=1):
    """One shutter leaf with slats, hinged at x0 (side 1) or x1 (side -1), swung `swing` degrees off the wall."""
    w = x1 - x0
    part = Piece()
    box(part, paint, 0, 0, w, .045, y0, y1, bottom=True, scale=1.0)
    for a, b in ((0, .07), (w - .07, w)):
        box(part, paint, a, .045, b, .065, y0, y1, bottom=True, scale=0.7)
    y = y0 + .04
    while y < y1 - .08:
        sheet(part, T('wood_dark'), [(.07, y, .047), (w - .07, y, .047), (w - .07, y + .045, .068), (.07, y + .045, .068)])
        y += .13
    if side > 0:
        put(p, part, x0, z, -swing)
    else:
        put(p, part.place(-w, 0, 0, 0), x1, z, swing)


def window(rng, y=1.0, wide=1.1, high=1.4, colour=None, shutters=None, arched=None, flowers=None):
    """A window with a moulded frame, sill, lintel and louvred shutters.  shutters: open, closed, ajar, none;
    arched: True or False; flowers: a box of flowers under the sill."""
    state = pick(rng, shutters, ('open', 'open', 'closed', 'ajar', 'none'))
    arched = arched if arched is not None else rng.random() < 0.35
    paint = T('paint_' + pick(rng, colour, SHUTTERS))
    trim = T(rng.choice(('stone_light', 'stone_white', 'paint_white')))
    p = Piece()
    h = wide / 2
    top = y + high
    sheet(p, T('tar') if rng.random() < .75 else T('canvas_cream'),
          [(-h, y, .015), (h, y, .015), (h, top, .015), (-h, top, .015)])
    for x in (-h - .09, h):
        box(p, trim, x, 0, x + .09, .09, y, top, bottom=True, scale=1.0)
    for x in (-.018,):
        box(p, paint, x, .0, x + .036, .05, y, top, bottom=True)
    box(p, paint, -h, 0, h, .045, y + high * .62, y + high * .62 + .035, bottom=True)
    box(p, trim, -h - .16, 0, h + .16, .19, y - .09, y, bottom=True, scale=1.0)
    if arched:
        ring = [(h * math.cos(math.pi * k / 8), top + h * .55 * math.sin(math.pi * k / 8)) for k in range(9)]
        for k in range(8):
            (ax, ay), (bx, by) = ring[k], ring[k + 1]
            poly(p, T('tar'), [(0, top, .016), (ax, ay, .016), (bx, by, .016)], (0, 0, 1))
        tube(p, trim, [(x, yy, .05) for x, yy in ring], .065, sides=6, cap=False)
        box(p, trim, -h - .09, 0, h + .09, .08, top - .03, top + .02, bottom=True)
        box(p, trim, -.07, 0, .07, .14, top + h * .5, top + h * .55 + .16, bottom=True)
    else:
        box(p, trim, -h - .14, 0, h + .14, .12, top, top + .13, bottom=True, scale=1.0)
        box(p, trim, -h - .2, 0, h + .2, .17, top + .13, top + .19, bottom=True, scale=1.0)
    if state == 'closed':
        _leaf(p, paint, -h, 0, y, top, .03)
        _leaf(p, paint, 0, h, y, top, .03, side=-1)
    elif state != 'none':
        swing = 172 if state == 'open' else rng.uniform(95, 140)
        _leaf(p, paint, -h - .09, -.09, y, top, .095, swing, 1)
        _leaf(p, paint, .09, h + .09, y, top, .095, swing, -1)
    if flowers if flowers is not None else rng.random() < 0.3:
        box(p, T('brick_red'), -h + .05, .05, h - .05, .29, y - .32, y - .1, top=T('soil'), bottom=True)
        bloom = rng.choice(('red', 'pink', 'white', 'purple', 'yellow'))
        x = -h + .2
        while x < h - .1:
            p.card([(x - .19, y - .16, .2), (x + .19, y - .16, .2), (x + .19, y + .2, .27), (x - .19, y + .2, .27)],
                   T('flowers_' + bloom))
            x += .24
    return p


def window_grille(rng, y=0.8, wide=1.2, high=1.5):
    """A ground-floor window behind a bellied wrought-iron grille."""
    p = window(rng, y, wide, high, shutters='none', arched=False, flowers=False)
    h = wide / 2
    iron = T('iron')
    for k in range(int(wide / .16) + 1):
        x = -h + k * wide / int(wide / .16)
        tube(p, iron, [(x, y - .05, .2), (x, y + .25, .3), (x, y + .55, .2), (x, y + high, .2)], .013, sides=4)
    for yy in (y - .05, y + .25, y + .55, y + high):
        z = .3 if yy == y + .25 else .2
        tube(p, iron, [(-h - .02, yy, .02), (-h, yy, z), (h, yy, z), (h + .02, yy, .02)], .016, sides=4)
    for k in (-1, 0, 1):
        tube(p, iron, arc(k * .34, y + high + .06, .2, .11, 0, 300, 8), .011, sides=3)
    return p


def door_surround(rng, wide=1.4, high=2.4, style=None, colour=None):
    """A dressed frame round a doorway already in a wall (nothing blocks the way): 'arch', 'pediment', 'lintel'."""
    style = pick(rng, style, ('arch', 'pediment', 'lintel'))
    trim = T('stone_light' if colour is None else 'paint_' + colour)
    p = Piece()
    h = wide / 2
    for s in (-1, 1):
        a, b = sorted((s * h, s * (h + .2)))
        box(p, trim, a, 0, b, .11, 0, high, bottom=True, scale=1.0)
        box(p, T('stone_dark'), a - .03, 0, b + .03, .15, 0, .28)
        box(p, T('stone_dark'), a - .03, 0, b + .03, .15, high - .16, high, bottom=True)
    if style == 'arch':
        ring = [((h + .1) * math.cos(math.pi * k / 10), high + (h + .1) * .6 * math.sin(math.pi * k / 10), .06)
                for k in range(11)]
        tube(p, trim, ring, .11, sides=4, cap=False)
        for k in range(10):
            (ax, ay, _), (bx, by, _) = ring[k], ring[k + 1]
            poly(p, T('wood_dark'), [(0, high, .02), (ax, ay, .02), (bx, by, .02)], (0, 0, 1))
        for k in range(1, 6):
            tube(p, T('iron'), [(0, high, .04), (h * math.cos(math.pi * k / 6), high + h * .6 * math.sin(math.pi * k / 6),
                                                   .04)], .012, sides=3)
    elif style == 'pediment':
        box(p, trim, -h - .3, 0, h + .3, .2, high, high + .18, bottom=True, scale=1.0)
        a, b, c = (-h - .34, high + .18), (h + .34, high + .18), (0, high + .68)
        poly(p, trim, [(a[0], a[1], .18), (b[0], b[1], .18), (c[0], c[1], .18)], (0, 0, 1))
        for (x0, y0), (x1, y1) in ((a, c), (c, b)):
            poly(p, T('stone_dark'), [(x0, y0, 0), (x1, y1, 0), (x1, y1, .24), (x0, y0, .24)], (x0 - x1 and -(y1 - y0), 1, 0))
            tube(p, T('stone_dark'), [(x0, y0, .2), (x1, y1, .2)], .05, sides=4)
    else:
        box(p, trim, -h - .34, 0, h + .34, .17, high, high + .26, bottom=True, scale=1.0)
        box(p, T('stone_dark'), -h - .42, 0, h + .42, .25, high + .26, high + .36, bottom=True, scale=1.0)
        box(p, T('stone_rose'), -.14, 0, .14, .23, high - .04, high + .3, bottom=True)
    return p


# ================================================================================================= balconies
def iron_balcony(rng, width=2.4, y=3.1, curved=None, awning=False, colour=None):
    """A first-floor balcony: a stone slab on brackets, a bellied or straight iron railing, a shuttered french
    window behind.  curved: True for the bellied front."""
    curved = curved if curved is not None else rng.random() < 0.5
    iron = T(rng.choice(('iron', 'iron', 'paint_green', 'paint_white')))
    p = Piece()
    h = width / 2
    deep = 0.75

    def front(x):
        return deep + (0.22 * (1 - (x / h) ** 2) if curved else 0.0)
    n = 10 if curved else 1
    xs = [-h + width * k / n for k in range(n + 1)]
    for a, b in zip(xs, xs[1:]):
        slab = [(a, 0.0), (a, front(a)), (b, front(b)), (b, 0.0)]
        for yy, up in ((y, 1), (y - .14, -1)):
            poly(p, T('stone_light'), [(x, yy, z) for x, z in slab], (0, up, 0))
        poly(p, T('stone_white'), [(a, y - .14, front(a)), (b, y - .14, front(b)), (b, y, front(b)), (a, y, front(a))],
             (0, 0, 1))
        for yy in (y + .1, y + 1.0):
            tube(p, iron, [(a, yy, front(a) - .04), (b, yy, front(b) - .04)], .022 if yy > y + .5 else .014, sides=4)
    for s in (-1, 1):
        poly(p, T('stone_white'), [(s * h, y - .14, 0), (s * h, y - .14, front(s * h)), (s * h, y, front(s * h)),
                                   (s * h, y, 0)], (s, 0, 0))
        for yy in (y + .1, y + 1.0):
            tube(p, iron, [(s * h, yy, 0), (s * h, yy, front(s * h) - .04)], .018, sides=4)
        z = .2
        while z < front(s * h) - .1:
            tube(p, iron, [(s * h, y, z), (s * h, y + 1.0, z)], .011, sides=3, cap=False)
            z += .18
        for x in (s * (h - .18),):                              # scrolled brackets
            tube(p, iron, [(x, y - .72, .03), (x, y - .5, .12), (x, y - .3, .4), (x, y - .14, deep - .1)], .028, sides=4)
            tube(p, iron, arc(x, y - .36, .16, .13, 20, 330, 9, 'zy'), .014, sides=3)
    x = -h + .08
    k = 0
    while x < h - .04:
        z = front(x) - .04
        if curved:
            tube(p, iron, [(x, y, z), (x, y + .3, z + .07), (x, y + .6, z), (x, y + 1.0, z)], .011, sides=3, cap=False)
        else:
            tube(p, iron, [(x, y, z), (x, y + 1.0, z)], .011, sides=3, cap=False)
            if k % 3 == 1:
                tube(p, iron, arc(x + .08, y + .55, z, .075, 0, 360, 8), .008, sides=3, cap=False)
        x += .16
        k += 1
    put(p, window(rng, y, 1.15, 2.1, colour, rng.choice(('open', 'ajar', 'closed')), None, False))
    if awning:
        put(p, shop_awning(rng, width + .2, y + 2.65, 'slope', None, .9))
    if rng.random() < .6:                                       # pot plants
        for x in (-h + .22, h - .22):
            lathe(p, T('brick_red'), [(.09, y), (.13, y + .24), (.14, y + .26)], x, .5, 8, top=T('soil'))
            for _ in range(3):
                p.card([(x - .2, y + .24, .5), (x + .2, y + .24, .5), (x + .2 + rng.uniform(-.06, .06), y + .66, .46),
                        (x - .2, y + .66, .46)], T('flowers_' + rng.choice(('red', 'pink', 'white'))))
    return p


# ================================================================================================= shade and signs
def shop_awning(rng, width=3.0, y=2.7, style=None, cloth=None, out=1.3):
    """A cloth awning with its own sides.  style: 'slope' (scalloped edge), 'dome' (a curved hood)."""
    style = pick(rng, style, ('slope', 'slope', 'dome'))
    stripe = T('awning_' + pick(rng, cloth, CLOTHS))
    p = Piece()
    h = width / 2
    if style == 'slope':
        front, low = out, y - .55
        sheet(p, stripe, [(-h, y, .02), (h, y, .02), (h, low, front), (-h, low, front)],
              [(0, 0), (width / 2, 0), (width / 2, 1), (0, 1)])
        for s in (-1, 1):
            sheet(p, stripe, [(s * h, y, .02), (s * h, low, front), (s * h, low - .16, front), (s * h, low - .16, .02)])
            tube(p, T('iron'), [(s * (h - .04), low - .35, .02), (s * (h - .04), low, front - .05)], .016, sides=4)
        n = max(4, int(width / .3))
        for i in range(n):
            a, b = -h + width * i / n, -h + width * (i + 1) / n
            sheet(p, stripe, [(a, low, front), (b, low, front), (b, low - .13, front), ((a + b) / 2, low - .24, front),
                              (a, low - .13, front)])
    else:
        ring = [(math.sin(math.radians(k * 18)) * out, y - .75 + math.cos(math.radians(k * 18)) * .75)
                for k in range(6)]                              # (z, y) from top to front
        for k in range(5):
            (z0, y0), (z1, y1) = ring[k], ring[k + 1]
            sheet(p, stripe, [(-h, y0, z0 + .02), (h, y0, z0 + .02), (h, y1, z1), (-h, y1, z1)],
                  [(0, k / 5), (width / 2, k / 5), (width / 2, (k + 1) / 5), (0, (k + 1) / 5)])
            for s in (-1, 1):
                sheet(p, stripe, [(s * h, y - .75, .02), (s * h, y0, z0 + .02), (s * h, y1, z1)])
        sheet(p, stripe, [(-h, y - .75, out), (h, y - .75, out), (h, y - .9, out), (-h, y - .9, out)])
    return p


def shop_sign(rng, name=None, style=None, width=2.8, y=2.9):
    """A shop name.  style: 'board' (framed, over the door), 'hanging' (double sided on an iron arm), 'painted'
    (straight on the wall).  name: one of the kit's invented names."""
    style = pick(rng, style, ('board', 'board', 'hanging', 'painted'))
    p = Piece()
    uv = sign_uv(map_sign(p, pick(rng, name, SIGNS)))
    h = width / 2
    if style == 'hanging':
        iron = T('iron')
        tube(p, iron, [(0, y + .55, 0), (0, y + .55, 1.3)], .022, sides=5)
        tube(p, iron, [(0, y + .1, .02), (0, y + .5, .5)], .016, sides=4)
        tube(p, iron, arc(0, y + .42, .28, .14, 0, 320, 9, 'zy'), .01, sides=3)
        for z in (.35, 1.2):
            tube(p, iron, [(0, y + .55, z), (0, y + .34, z)], .008, sides=3)
        box(p, T('wood_dark'), -.03, .24, .03, 1.31, y - .12, y + .36, bottom=True)
        u0, v0, u1, v1 = uv
        for s in (-1, 1):                                       # each side reads left to right
            a, b = (1.26, .29) if s < 0 else (.29, 1.26)
            poly(p, T('signs'), [(s * .032, y - .09, a), (s * .032, y - .09, b), (s * .032, y + .33, b),
                                 (s * .032, y + .33, a)], (s, 0, 0), [(u0, v1), (u1, v1), (u1, v0), (u0, v0)])
        return p
    tall = width / 4
    if style == 'board':
        box(p, T(rng.choice(('wood_dark', 'paint_green', 'paint_blue', 'paint_red'))), -h - .1, 0, h + .1, .08,
            y - .08, y + tall + .08, bottom=True)
        box(p, T('wood_bare'), -h - .16, 0, h + .16, .14, y + tall + .08, y + tall + .15, bottom=True)
        for x in (-h * .6, h * .6):                             # little lamps over the board
            tube(p, T('iron'), [(x, y + tall + .15, .06), (x, y + tall + .38, .22), (x, y + tall + .3, .36)], .012, sides=3)
            lathe(p, T('iron'), [(.09, y + tall + .22), (.03, y + tall + .31)], x, .36, 8)
    _wall_quad(p, T('signs'), -h, h, y, y + tall, .09 if style == 'board' else .012, uv)
    return p


# ================================================================================================= the wall itself
def cornice(rng, length=6.0, y=3.2, style=None, colour=None):
    """A moulded band along a wall or its top.  style: 'dentil', 'stepped', 'brick'."""
    style = pick(rng, style, ('dentil', 'stepped', 'brick'))
    tex = T('brick_red' if style == 'brick' else ('paint_' + colour if colour else 'stone_white'))
    p = Piece()
    h = length / 2
    for y0, y1, z in ((0, .07, .07), (.07, .15, .13), (.21, .29, .2), (.29, .34, .24)):
        box(p, tex, -h, 0, h, z, y + y0, y + y1, bottom=True, scale=1.0)
    box(p, tex, -h, 0, h, .09, y + .15, y + .21, bottom=True)
    if style != 'stepped':
        x = -h + .06
        while x < h - .12:
            box(p, tex, x, .09, x + .11, .18, y + .13, y + .21, bottom=True)
            x += .24
    return p


def tile_eave(rng, length=6.0, y=3.3, out=0.6):
    """A row of clay roof tiles over a wall head, with rafter ends under them."""
    p = Piece()
    h = length / 2
    clay = T('rooftile')
    rise = 0.34
    sheet(p, clay, [(-h, y + rise, -.1), (h, y + rise, -.1), (h, y, out), (-h, y, out)],
          [(0, 0), (length / 1.5, 0), (length / 1.5, .5), (0, .5)])
    x = -h + .14
    while x < h - .08:
        tube(p, clay, [(x, y + rise + .045, -.1), (x + rng.uniform(-.015, .015), y + .04, out + .05)], [.07, .08],
             sides=5)
        x += .27
    x = -h + .25
    while x < h - .2:
        box(p, T('wood_dark'), x, 0, x + .1, out - .12, y - .08, y + .03, bottom=True)
        x += .62
    return p


def drainpipe(rng, high=3.4, broken=None):
    """A rain pipe down a corner, with its hopper; some have lost their foot."""
    broken = broken if broken is not None else rng.random() < .25
    tex = T(rng.choice(('corrugated_galv', 'corrugated_rust', 'paint_green')))
    p = Piece()
    lathe(p, tex, [(.07, high - .28), (.16, high - .05), (.17, high)], 0, .17, 8)
    foot = .55 if broken else .18
    tube(p, tex, [(0, high - .28, .17), (.02, high - .6, .09), (0, foot, .09), (0, foot - .12, .24)], .055, sides=7)
    y = high - .8
    while y > foot:
        box(p, T('iron'), -.08, 0, .08, .12, y, y + .05, bottom=True)
        y -= .9
    return p


def ac_unit(rng, y=2.5):
    """A rusting window air conditioner on brackets, with its fan cage and drip pipe."""
    p = Piece()
    skin, iron = T(rng.choice(('corrugated_galv', 'paint_white'))), T('iron')
    box(p, skin, -.4, 0, .4, .34, y, y + .46, bottom=True, scale=1.8)
    _wall_quad(p, T('grille'), -.38, .14, y + .03, y + .43, .342)
    ring = [(.27 + .1 * math.cos(math.tau * i / 8), y + .23 + .1 * math.sin(math.tau * i / 8), .345) for i in range(8)]
    poly(p, iron, ring, (0, 0, 1))
    for a, b in zip(ring, ring[1:] + ring[:1]):
        tube(p, skin, [a, b], .012, sides=3, cap=False, scale=(3, 3))
    box(p, iron, -.42, 0, .42, .36, y + .46, y + .49, scale=2.5)                 # drip cap
    for x in (-.32, .28):                                                        # angle brackets
        box(p, iron, x, 0, x + .04, .3, y - .03, y, bottom=True, scale=2.5)
        tube(p, iron, [(x + .02, y - .02, .28), (x + .02, y - .3, .02)], .016, sides=3, scale=(3, 3))
        box(p, iron, x, 0, x + .04, .03, y - .34, y, scale=2.5)
    tube(p, T('rust'), [(.36, y + .04, .18), (.46, y - .02, .06), (.46, y - .7, .05)], .014, sides=4, scale=(3, 3))
    return p


def laundry_line(rng, length=5.0, y=3.6, out=0.6):
    """Washing on a line between two wall arms: shirts, trousers, sheets."""
    p = Piece()
    h = length / 2
    for s in (-1, 1):
        tube(p, T('iron'), [(s * h, y, 0), (s * h, y, out)], .02, sides=4)

    def line(x):
        return y - .14 * (1 - (x / h) ** 2)
    xs = [-h + length * k / 8 for k in range(9)]
    tube(p, T('wood_bare'), [(x, line(x), out) for x in xs], .008, sides=3)
    x = -h + .2
    while x < h - .7:
        kind = rng.choice(('shirt', 'trousers', 'sheet', 'towel'))
        tex = T('canvas_' + rng.choice(('cream', 'red', 'green', 'blue', 'yellow')))
        w = {'shirt': .62, 'trousers': .42, 'sheet': 1.1, 'towel': .45}[kind]
        w = min(w, h - x - .1)
        top = min(line(x), line(x + w)) - .01
        z = out + rng.uniform(-.02, .02)
        if kind == 'shirt':
            sheet(p, tex, [(x + .12, top - .66, z), (x + w - .12, top - .66, z), (x + w - .12, top, z), (x + .12, top, z)])
            for a, b in ((x, x + .12), (x + w, x + w - .12)):
                sheet(p, tex, [(a, top - .36, z), (b, top - .22, z), (b, top, z), (a, top - .1, z)])
        elif kind == 'trousers':
            sheet(p, tex, [(x, top - .2, z), (x + w, top - .2, z), (x + w, top, z), (x, top, z)])
            for a in (x, x + w * .56):
                sheet(p, tex, [(a, top - .82, z), (a + w * .44, top - .82, z), (a + w * .44, top - .2, z), (a, top - .2, z)])
        else:
            drop = 1.0 if kind == 'sheet' else .65
            sheet(p, tex, [(x, top - drop, z + .06), (x + w, top - drop - .05, z + .02), (x + w, top, z), (x, top, z)])
        x += w + rng.uniform(.12, .3)
    return p


def poster_wall(rng, count=None, width=3.0, y=0.8):
    """Bills pasted over one another at shoulder height."""
    count = count or rng.randint(3, 7)
    p = Piece()
    for k in range(count):
        which = rng.randrange(8)
        u, v = (which % 4) / 4.0, (which // 4) / 2.0
        x = -width / 2 + (width - .6) * (k + .5) / count + .3 + rng.uniform(-.2, .2)
        base = y + rng.uniform(-.12, .28)
        _wall_quad(p, T('posters'), x - .3, x + .3, base, base + 1.2, .008 + .002 * k, (u, v, u + .25, v + .5))
    return p


def mural(rng, kind=None, width=3.6, y=0.5, high=2.4):
    """A painted wall.  kind: 'coast', 'people'."""
    p = Piece()
    _wall_quad(p, T('mural_' + pick(rng, kind, ('coast', 'people'))), -width / 2, width / 2, y, y + high, .012)
    return p


def wall_lamp(rng, y=2.6, lit=True):
    """A lantern on a scrolled iron arm."""
    p = Piece()
    iron = T('iron')
    box(p, iron, -.06, 0, .06, .05, y - .2, y + .2, bottom=True)
    tube(p, iron, [(0, y - .12, .04), (0, y + .14, .2), (0, y + .18, .46), (0, y + .08, .54)], .02, sides=4)
    tube(p, iron, arc(0, y + .03, .2, .1, 0, 320, 9, 'zy'), .01, sides=3)
    lathe(p, T('lamp_lit' if lit else 'lamp_off'), [(.07, y - .24), (.11, y + .02)], 0, .54, 6, cap=False,
          kind='glow' if lit else 'trim')
    lathe(p, iron, [(.02, y - .3), (.075, y - .24)], 0, .54, 6, cap=False)
    lathe(p, iron, [(.15, y + .02), (.05, y + .11), (0.0, y + .16)], 0, .54, 6)
    lathe(p, iron, [(0.0, y + .0), (.15, y + .02)], 0, .54, 6, cap=False)
    return p


def _clock_disc(p, x, y, z, r, facing):
    """A clock face on the plane at z, looking to +z (facing 1) or -z."""
    pts = [(x + r * math.cos(math.tau * i / 16), y + r * math.sin(math.tau * i / 16), z) for i in range(16)]
    uvs = [(0.5 - facing * 0.48 * math.cos(math.tau * i / 16), 0.5 - 0.48 * math.sin(math.tau * i / 16))
           for i in range(16)]
    poly(p, T('clock'), pts, (0, 0, facing), uvs)
    tube(p, T('iron'), pts + [pts[0]], .045, sides=4, cap=False)


def wall_clock(rng, y=4.2, radius=0.55):
    """A clock on a house front in a moulded surround."""
    p = Piece()
    box(p, T('stone_white'), -radius - .12, 0, radius + .12, .07, y - radius - .12, y + radius + .12, bottom=True)
    _clock_disc(p, 0, y, .075, radius, 1)
    box(p, T('stone_dark'), -radius - .24, 0, radius + .24, .2, y + radius + .12, y + radius + .22, bottom=True)
    return p


def house_front(rng, width=10.0, storeys=2, colour=None):
    """A whole front's dressing for a plain wall `width` wide: windows with shutters, balconies, shop sign and
    awning, cornices or tiled eave, drainpipe, washing, air conditioners.  Every seed gives a different house.
    The ground floor keeps a 2 m gap in the middle for the building's own door."""
    colour = pick(rng, colour, SHUTTERS)
    p = Piece()
    h = width / 2
    top = 3.0 * storeys + 0.3
    bays = max(2, int(width // 2.6))
    step = width / bays
    shop = rng.random() < 0.55
    awn = rng.choice(CLOTHS)
    arched = rng.random() < 0.4
    for i in range(bays):
        x = -h + step * (i + .5)
        if abs(x) > 1.6:
            if shop:
                put(p, window(rng, .55, min(1.7, step - .7), 1.8, colour, 'none', False, False), x, 0.0)
                put(p, shop_awning(rng, min(2.2, step - .25), 2.85, 'slope' if not arched else 'dome', awn), x, 0.09)
            elif rng.random() < .5:
                put(p, window_grille(rng, .85, 1.1, 1.45), x, 0.0)
            else:
                put(p, window(rng, .9, 1.1, 1.4, colour, None, arched), x, 0.0)
        for floor in range(1, storeys):
            y = 3.0 * floor
            if rng.random() < 0.45 and step >= 2.3:
                put(p, iron_balcony(rng, min(2.4, step - .2), y + .15, None, False, colour), x, 0.0)
            else:
                put(p, window(rng, y + .85, 1.05, 1.45, colour, None, arched), x, 0.0)
                if rng.random() < .25:
                    put(p, ac_unit(rng, y + .25), x + rng.uniform(-.2, .2), 0.05)
    put(p, door_surround(rng, 1.5, 2.35))
    if shop:
        put(p, shop_sign(rng, None, 'board', min(3.4, width * .4), 2.92), 0.0, 0.1)
    put(p, wall_lamp(rng, 2.3), rng.choice((-1, 1)) * 1.25, 0.0)
    put(p, cornice(rng, width, 2.95 if not shop else top - .5))
    if rng.random() < .5:
        put(p, tile_eave(rng, width + .2, top))
    else:
        put(p, cornice(rng, width, top))
        for k in range(int(width // 1.6) + 1):                 # turned urns or posts along the parapet
            x = -h + .2 + k * (width - .4) / int(width // 1.6)
            lathe(p, T('stone_white'), [(.1, top + .34), (.06, top + .42), (.13, top + .6), (.05, top + .74),
                                        (.09, top + .82), (0.0, top + .9)], x, .08, 8)
    put(p, drainpipe(rng, top), rng.choice((-1, 1)) * (h - .12), 0.0)
    if rng.random() < .3:
        put(p, poster_wall(rng, 3, 1.6), rng.choice((-1, 1)) * (h - 1.3), 0.02)
    if storeys > 1 and rng.random() < .3:
        put(p, laundry_line(rng, min(4.0, width - 1), 3.0 * (storeys - 1) + 2.6), rng.uniform(-1, 1), 0.0)
    return p


# ================================================================================================= church
def bell_gable(rng, width=4.4, y=6.0, bell=True):
    """An espadana to stand on a church front's wall head: two arched openings with bells, a curved top, a cross."""
    p = Piece()
    tex = T(rng.choice(('stone_white', 'stone_light')))
    h = width / 2
    for x in (-h, -.3, h - .6):
        box(p, tex, x, -.35, x + .6, .15, y, y + 1.9, bottom=True)
    for s in (-1, 1):
        cx = s * (h - .3 + .3) / 2
        span = (h - .9) / 2
        tube(p, tex, [(cx + span * math.cos(math.pi * k / 8), y + 1.9 + span * .7 * math.sin(math.pi * k / 8), -.1)
                      for k in range(9)], .17, sides=4, cap=False)
        if bell:
            lathe(p, T('bronze'), [(.36, y + .75), (.27, y + .85), (.22, y + 1.2), (.14, y + 1.38), (0.0, y + 1.42)],
                  cx, -.1, 10)
            tube(p, T('wood_dark'), [(cx - span, y + 1.5, -.1), (cx + span, y + 1.5, -.1)], .06, sides=5)
    box(p, tex, -h, -.35, h, .15, y + 2.45, y + 2.75, bottom=True)
    box(p, T('stone_rose'), -h - .14, -.42, h + .14, .24, y + 2.75, y + 2.9, bottom=True)
    box(p, tex, -.9, -.3, .9, .1, y + 2.9, y + 3.5)
    for s in (-1, 1):                                           # scrolls down to the shoulders
        tube(p, tex, [(s * .9, y + 3.5, -.1), (s * 1.25, y + 3.05, -.1), (s * h, y + 2.95, -.1)], .14, sides=5)
        lathe(p, tex, [(.14, y + 2.9), (.08, y + 3.05), (.2, y + 3.3), (.06, y + 3.55), (0.0, y + 3.7)], s * (h - .15),
              -.1, 8)
    box(p, T('stone_rose'), -1.05, -.38, 1.05, .18, y + 3.5, y + 3.65, bottom=True)
    tube(p, T('iron'), [(0, y + 3.65, -.1), (0, y + 4.75, -.1)], .05, sides=5)
    tube(p, T('iron'), [(-.34, y + 4.4, -.1), (.34, y + 4.4, -.1)], .045, sides=5)
    return p


def rose_window(rng, y=5.0, radius=1.1):
    """A round window of coloured glass in a moulded stone ring."""
    p = Piece()
    pts = [(radius * math.cos(math.tau * i / 20), y + radius * math.sin(math.tau * i / 20), .03) for i in range(20)]
    uvs = [(0.5 - 0.45 * math.cos(math.tau * i / 20), 0.5 - 0.45 * math.sin(math.tau * i / 20)) for i in range(20)]
    poly(p, T('rose'), pts, (0, 0, 1), uvs)
    tube(p, T('stone_white'), [(x, yy, .08) for x, yy, _ in pts + pts[:1]], .13, sides=6, cap=False)
    for k in range(8):
        a = math.tau * k / 8
        tube(p, T('stone_white'), [(0, y, .07), (radius * math.cos(a), y + radius * math.sin(a), .07)], .025, sides=4)
    ball(p, T('stone_white'), (0, y, .08), .12)
    return p


def pilaster(rng, high=6.0):
    """A flat column with base and capital, to break up a church or town-hall front."""
    p = Piece()
    tex = T('stone_white')
    box(p, T('stone_light'), -.34, 0, .34, .24, 0, .55)
    box(p, tex, -.27, 0, .27, .17, .55, high - .42, scale=1.0)
    for x in (-.15, -.03, .09):
        box(p, T('stone_light'), x, .17, x + .06, .2, .8, high - .65, bottom=True)
    for y0, y1, w, z in ((high - .42, high - .3, .31, .2), (high - .3, high - .12, .36, .24), (high - .12, high, .43, .3)):
        box(p, tex, -w, 0, w, z, y0, y1, bottom=True)
    return p


def church_front(rng, width=12.0, high=6.0):
    """The dressing of a church front `width` wide whose wall is `high`: pilasters, a great door surround, a rose
    window, a cornice, the bell gable and its cross, two lamps."""
    p = Piece()
    h = width / 2
    for x in (-h + .4, -h * .42, h * .42, h - .4):
        put(p, pilaster(rng, high), x, 0.0)
    put(p, door_surround(rng, 2.4, 3.0, 'arch'))
    put(p, rose_window(rng, min(high - 1.2, 4.9), .85), 0.0, 0.0)
    put(p, cornice(rng, width, high, 'dentil'))
    put(p, bell_gable(rng, min(4.6, width - 1), high + .34), 0.0, 0.0)
    for s in (-1, 1):
        put(p, wall_lamp(rng, 2.9), s * 1.9, 0.0)
        put(p, window(rng, 2.0, .8, 1.5, 'white', 'none', True, False), s * h * .7, 0.0)
    return p


# ================================================================================================= street
def street_clock(rng, colour=None):
    """A four-metre iron clock post with two faces."""
    paint = T('paint_' + pick(rng, colour, ('green', 'blue', 'white')))
    p = Piece()
    lathe(p, paint, [(.34, 0), (.34, .12), (.24, .2), (.2, .55), (.25, .62), (.12, .7), (.09, 1.0), (.075, 2.9),
                     (.13, 3.0), (.07, 3.08), (.2, 3.2)], sides=10)
    box(p, paint, -.55, -.15, .55, .15, 3.2, 3.36, bottom=True)
    box(p, paint, -.52, -.13, .52, .13, 3.36, 4.24, lid=False)
    for s in (-1, 1):
        _clock_disc(p, 0, 3.8, s * .136, .4, s)
    lathe(p, paint, [(.6, 4.24), (.5, 4.36), (.24, 4.5), (.08, 4.6), (.12, 4.72), (0.0, 4.95)], sides=8, squash=0.45)
    p.block(-.3, -.3, .3, .3, 0, 2.6)
    return p


def festoon(rng, length=10.0, high=4.3, sag=0.55):
    """A string of small bulbs sagging from (-length/2, high) to (length/2, high), along x.  It blocks nothing;
    hang it over head height, between posts or walls.  The map lights it softly (kit/lamps.py)."""
    p, wire = Piece(), Piece()
    n = max(4, int(length / 1.1))
    def at(t):
        return (-length / 2 + length * t, high - sag * 4 * t * (1 - t), 0.0)
    wire.tube([at(i / 6) for i in range(7)], [0.018] * 7, T('iron'), sides=3, cap=False)
    for (texture, level, _), mesh in wire.meshes.items():          # drawn flat: it needs no light map
        m = p.mesh(texture, level, 'glow')
        m.verts, m.uvs, m.faces = mesh.verts, mesh.uvs, mesh.faces
    bulbs = p.mesh(T('lamp_bulb'), 1, 'glow')
    r = 0.075
    for i in range(n):
        x, y, z = at((i + 0.5) / n)
        y -= r + 0.02
        top, bottom = (x, y + r, z), (x, y - r * 1.3, z)
        round_ = [(x + r, y, z), (x, y, z + r), (x - r, y, z), (x, y, z - r)]
        for a, b in zip(round_, round_[1:] + round_[:1]):
            for tip, way in ((top, 1), (bottom, -1)):
                out = ((a[0] + b[0]) / 2 - x, way * r, (a[2] + b[2]) / 2 - z)
                bulbs.poly([a, b, tip], [(0.1, 0.55), (0.2, 0.55), (0.15, 0.45)], out)     # off centre: warmer
    return p


def ornate_lamp(rng, arms=None, colour=None, lit=True):
    """A cast-iron plaza lamp, one lantern on top or three."""
    arms = arms or rng.choice((1, 3, 3))
    paint = T('paint_' + colour) if colour else T('iron')
    p = Piece()
    lathe(p, paint, [(.3, 0), (.3, .1), (.2, .18), (.17, .6), (.22, .68), (.11, .8), (.08, 1.5), (.11, 1.6),
                     (.065, 1.7), (.05, 3.4), (.09, 3.5), (.04, 3.6)], sides=10)

    def lantern(x, y):
        lathe(p, paint, [(.04, y), (.12, y + .08)], x, 0, 6, cap=False)
        lathe(p, T('lamp_lit' if lit else 'lamp_off'), [(.12, y + .08), (.18, y + .4)], x, 0, 6, cap=False,
              kind='glow' if lit else 'trim')
        lathe(p, paint, [(.0, y + .38), (.24, y + .4), (.08, y + .54), (.03, y + .62), (0.0, y + .7)], x, 0, 6)
    lantern(0.0, 3.6)
    if arms == 3:
        for s in (-1, 1):
            tube(p, paint, [(0, 2.95, 0), (s * .25, 2.88, 0), (s * .5, 3.02, 0), (s * .6, 3.2, 0)], .028, sides=5)
            tube(p, paint, arc(s * .24, 3.08, 0, .13, -60 if s > 0 else 240, 240 if s > 0 else -60, 9), .012, sides=3)
            lantern(s * .6, 3.2)
    p.block(-.2, -.2, .2, .2, 0, 2.6)
    p.post = True
    return p


def flagpole(rng, flag=None):
    """A flag on a stepped base."""
    p = Piece()
    cloth = T('awning_' + pick(rng, flag, CLOTHS))
    box(p, T('stone_dark'), -.6, -.6, .6, .6, 0, .16)
    box(p, T('stone_light'), -.4, -.4, .4, .4, .16, .42)
    tube(p, T('paint_white'), [(0, .4, 0), (0, 7.0, 0)], [.07, .04], sides=8)
    ball(p, T('bronze'), (0, 7.08, 0), .09)
    n = 6
    for k in range(n):
        x0, x1 = .06 + 1.6 * k / n, .06 + 1.6 * (k + 1) / n
        z0, z1 = .14 * math.sin(k * 1.3) * (k / n), .14 * math.sin((k + 1) * 1.3) * ((k + 1) / n)
        sag0, sag1 = .35 * (k / n) ** 2, .35 * ((k + 1) / n) ** 2
        sheet(p, cloth, [(x0, 5.85 - sag0, z0), (x1, 5.85 - sag1, z1), (x1, 6.85 - sag1, z1), (x0, 6.85 - sag0, z0)],
              [(k / n, 1), ((k + 1) / n, 1), ((k + 1) / n, 0), (k / n, 0)])
    p.block(-.4, -.4, .4, .4, 0, .42)
    return p


def litter_bin(rng, style=None):
    """A bin: 'iron' (slatted on a post), 'barrel' (a painted drum), 'game' (the game's own can)."""
    style = pick(rng, style, ('iron', 'barrel', 'game'))
    if style == 'game':
        return game.prop('game_trash_can')(rng)
    p = Piece()
    if style == 'barrel':
        paint = T('paint_' + rng.choice(('green', 'blue', 'yellow')))
        lathe(p, paint, [(.27, 0), (.3, .06), (.29, .3), (.31, .33), (.29, .36), (.29, .62), (.31, .65), (.29, .68),
                         (.3, .92), (.33, .95), (.27, .95), (.27, .6)], sides=12, top=T('tar'))
    else:
        iron = T('iron')
        tube(p, iron, [(0, 0, -.3), (0, 1.15, -.3)], .03, sides=5)
        for k in range(10):
            a = math.tau * k / 10
            tube(p, iron, [(.18 * math.cos(a), .35, .18 * math.sin(a)), (.26 * math.cos(a), .9, .26 * math.sin(a))],
                 .014, sides=3)
        for r, y in ((.18, .35), (.23, .65), (.265, .9)):
            tube(p, iron, arc(0, y, 0, r, 0, 360, 10, 'xz'), .018, sides=4, cap=False)
        lathe(p, T('tar'), [(0.0, .35), (.18, .36)], sides=10, cap=False)
    p.block(-.3, -.3, .3, .3, 0, .95)
    return p


def bollard_chain(rng, length=6.0, style=None, chain=True):
    """Turned bollards along x with chains slung between.  style: 'iron', 'stone'.  Walked between."""
    style = pick(rng, style, ('iron', 'stone'))
    tex = T('iron' if style == 'iron' else 'stone_light')
    p = Piece()
    n = max(1, round(length / 1.5))
    xs = [-length / 2 + length * k / n for k in range(n + 1)]
    for x in xs:
        if style == 'iron':
            lathe(p, tex, [(.12, 0), (.1, .08), (.065, .15), (.055, .62), (.09, .68), (.05, .74), (.085, .82),
                           (0.0, .9)], x, 0, 8)
        else:
            lathe(p, tex, [(.17, 0), (.17, .1), (.12, .14), (.11, .62), (.16, .66), (.15, .72), (0.0, .86)], x, 0, 8)
        p.block(x - .12, -.12, x + .12, .12, 0, .8)
    if chain:
        for a, b in zip(xs, xs[1:]):
            tube(p, T('iron'), [(a, .7, 0), ((3 * a + b) / 4, .56, 0), ((a + b) / 2, .5, 0), ((a + 3 * b) / 4, .56, 0),
                                (b, .7, 0)], .018, sides=4, cap=False)
    return p


def poster_column(rng):
    """A round advertising column with a domed cap: full cover, small."""
    p = Piece()
    lathe(p, T('stone_dark'), [(.68, 0), (.68, .2), (.58, .3)], sides=14, cap=False)
    r = .58
    for i in range(12):
        a0, a1 = math.tau * i / 12, math.tau * (i + 1) / 12
        if not i % 2:
            pair = (rng.randrange(8), rng.randrange(8))
        for which, (y0, y1) in zip(pair, ((.3, 1.45), (1.45, 2.6))):
            u, v = (which % 4) / 4.0, (which // 4) / 2.0
            u0, u1 = (u + .125, u + .245) if not i % 2 else (u + .005, u + .125)
            poly(p, T('posters'), [(r * math.sin(a0), y0, r * math.cos(a0)), (r * math.sin(a1), y0, r * math.cos(a1)),
                                   (r * math.sin(a1), y1, r * math.cos(a1)), (r * math.sin(a0), y1, r * math.cos(a0))],
                 (math.sin((a0 + a1) / 2), 0, math.cos((a0 + a1) / 2)),
                 [(u1, v + .495), (u0, v + .495), (u0, v + .005), (u1, v + .005)], kind='trim')
    paint = T('paint_green')
    lathe(p, paint, [(.58, 2.6), (.72, 2.66), (.72, 2.76), (.55, 2.92), (.3, 3.08), (.1, 3.14), (.12, 3.28),
                     (0.0, 3.42)], sides=14)
    lathe(p, paint, [(0.0, 2.6), (.72, 2.66)], sides=14, cap=False)
    p.block(-.45, -.45, .45, .45, 0, 2.6)
    p.block(-.45, -.45, .45, .45, 0, 2.6, yaw=math.pi / 4)
    return p


STREET = [street_clock, ornate_lamp, festoon, flagpole, litter_bin, bollard_chain, poster_column]
FACADE = [house_front, church_front, window, window_grille, door_surround, iron_balcony, shop_awning, shop_sign,
          cornice, tile_eave, drainpipe, ac_unit, laundry_line, poster_wall, mural, wall_lamp, wall_clock, bell_gable,
          rose_window, pilaster]
