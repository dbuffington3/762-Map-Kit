"""Kiosks, market stalls and carts.  Every roof is one slope, high at the front (+z) and low at the back, sitting on
walls or posts that reach it: nothing floats and nothing is open under it except the selling front.
"""
import math

from geom import Piece
from urban_props_shapes import T, ball, box, heap, lathe, pick, poly, put, sheet, tube
from urban_textures import SIGNS, sign_uv
from urban_textures_art import map_sign

PRODUCE = ('orange', 'green', 'red', 'yellow', 'brown')
GOODS = ('fruit', 'vegetables', 'cloth', 'pottery', 'fish', 'hats')


def _lean_box(p, tex, x0, z0, x1, z1, back, front, kind='solid', scale=2.0):
    """One box whose front wall is taller than its back wall, the sides sloping between.  No lid."""
    def face(pts, facing):
        uvs = [((v[2] if facing[0] else v[0]) / scale, -v[1] / scale) for v in pts]
        poly(p, tex, pts, facing, uvs, kind)
    face([(x0, 0, z1), (x1, 0, z1), (x1, front, z1), (x0, front, z1)], (0, 0, 1))
    face([(x0, 0, z0), (x1, 0, z0), (x1, back, z0), (x0, back, z0)], (0, 0, -1))
    for x, s in ((x0, -1), (x1, 1)):
        face([(x, 0, z0), (x, 0, z1), (x, front, z1), (x, back, z0)], (s, 0, 0))


def _lean_roof(p, tex, x0, z0, x1, z1, back, front, over=0.22, thick=0.09):
    """A closed slab lying on those walls, a little past them all round."""
    rise = (front - back) / (z1 - z0)
    a, b = z0 - over, z1 + over
    ya, yb = back - rise * over, front + rise * over
    xa, xb = x0 - over, x1 + over
    top = [(xa, ya + thick, a), (xb, ya + thick, a), (xb, yb + thick, b), (xa, yb + thick, b)]
    low = [(x, y - thick, z) for x, y, z in top]
    poly(p, tex, top, (0, 1, -rise), [(x / 2.0, z / 2.0) for x, _, z in top])
    poly(p, T('wood_dark'), low, (0, -1, rise), [(x / 2.0, z / 2.0) for x, _, z in low])
    for i, facing in ((0, (0, 0, -1)), (1, (1, 0, 0)), (2, (0, 0, 1)), (3, (-1, 0, 0))):
        j = (i + 1) % 4
        poly(p, T('wood_dark'), [low[i], low[j], top[j], top[i]], facing)


def _booth(rng, w, d, paint, roof, sign, front_high, back_high):
    p = Piece()
    x, z = w / 2, d / 2
    _lean_box(p, paint, -x, -z, x, z, back_high, front_high)
    _lean_roof(p, roof, -x, -z, x, z, back_high, front_high)
    # the selling window: dark recess of goods, counter, frame, a shutter propped above it
    wide = w - 0.5
    sheet(p, T('goods'), [(-wide / 2, 1.05, z + .012), (wide / 2, 1.05, z + .012), (wide / 2, 1.85, z + .012),
                          (-wide / 2, 1.85, z + .012)], [(0, 1), (wide / 1.6, 1), (wide / 1.6, 0), (0, 0)])
    box(p, T('wood_bare'), -wide / 2 - .08, z, wide / 2 + .08, z + .26, .97, 1.05, bottom=True)
    for a, b in ((-wide / 2 - .08, -wide / 2), (wide / 2, wide / 2 + .08)):
        box(p, T('wood_dark'), a, z, b, z + .05, 1.05, 1.93)
    box(p, T('wood_dark'), -wide / 2 - .08, z, wide / 2 + .08, z + .05, 1.85, 1.93, bottom=True)
    for k in range(int(wide / .42)):                            # jars on the counter
        cx = -wide / 2 + .25 + k * .42 + rng.uniform(-.05, .05)
        lathe(p, T(rng.choice(('paint_red', 'paint_yellow', 'paint_green', 'paint_white'))),
              [(.07, 1.05), (.085, 1.16), (.045, 1.22), (.045, 1.26)], cx, z + .14, 6)
    name = pick(rng, sign, SIGNS)
    u0, v0, u1, v1 = sign_uv(map_sign(p, name))
    half = min(wide, 2.2) / 2
    y = 1.98
    tall = min(half / 2, front_high - y - .04)
    poly(p, T('signs'), [(-half, y, z + .02), (half, y, z + .02), (half, y + tall, z + .02), (-half, y + tall, z + .02)],
         (0, 0, 1), [(u1, v1), (u0, v1), (u0, v0), (u1, v0)])
    for s in (-1, 1):                                           # boards and a poster on the sides
        for bz in (-z + .06, z - .1):
            box(p, T('wood_dark'), s * x - .02, bz, s * x + .02, bz + .05, 0, back_high - .05)
        k = rng.randrange(8)
        u, v = (k % 4) / 4.0, (k // 4) / 2.0
        poly(p, T('posters'), [(s * (x + .025), .8, -.3 * s), (s * (x + .025), .8, .3 * s), (s * (x + .025), 1.75, .3 * s),
                               (s * (x + .025), 1.75, -.3 * s)], (s, 0, 0),
             [(u, v + .5), (u + .25, v + .5), (u + .25, v), (u, v)])
    p.block(-x, -z, x, z, 0, back_high)
    return p


def news_kiosk(rng, colour=None, sign=None):
    """A newsstand booth, 2.2 x 1.6: one box, front wall 2.75, back 2.25 (full cover), one sloped tin roof,
    a selling window with a shutter frame, counter, jars, name board and posters."""
    paint = T('paint_' + pick(rng, colour, ('green', 'red', 'blue', 'yellow')))
    roof = T(rng.choice(('corrugated_galv', 'corrugated_rust', 'corrugated_red', 'corrugated_green')))
    return _booth(rng, 2.2, 1.6, paint, roof, sign, 2.75, 2.25)


# --- stalls -------------------------------------------------------------------------------------------------
def _crate_of(p, rng, x0, z0, x1, z1, y_back, y_front, goods):
    """A shallow tray tipped towards the buyer, heaped."""
    tex = T('wood_bare')
    mid = (y_back + y_front) / 2
    box(p, tex, x0, z0, x1, z1, mid - .14, mid, bottom=True, scale=0.7)
    heap(p, T('produce_' + goods), x0 + .03, z0 + .03, x1 - .03, z1 - .03, mid + .002, .17, rng, 3)
    for k in range(3):
        ball(p, T('produce_' + goods), (rng.uniform(x0 + .1, x1 - .1), mid + .15, rng.uniform(z0 + .1, z1 - .1)),
             .065, sides=6, rings=3)


def _wares(p, rng, goods, h):
    if goods in ('fruit', 'vegetables'):
        among = ('orange', 'red', 'yellow') if goods == 'fruit' else ('green', 'brown', 'red')
        n = max(2, int(h * 2 / .62))
        wide = (2 * h - .2) / n
        for i in range(n):
            for row, (z0, z1, y) in enumerate(((.1, .5, 1.03), (.54, .92, .9))):
                _crate_of(p, rng, -h + .1 + i * wide + .02, z0, -h + .1 + (i + 1) * wide - .02, z1, y, y - .06,
                          among[(i + row) % 3])
        for i in range(3):                                      # sacks on the ground
            x = -h + .35 + i * .5
            lathe(p, T('canvas_cream'), [(.17, 0), (.22, .18), (.19, .4), (.22, .47)], x, 1.22, 9,
                  top=T('produce_' + among[i]))
    elif goods == 'cloth':
        for i in range(int((2 * h - .2) / .3)):
            x = -h + .25 + i * .3
            tex = T('awning_' + rng.choice(('red', 'blue', 'green', 'yellow')))
            tube(p, tex, [(x, .9, .15), (x, .9, .9)], rng.uniform(.09, .14), sides=8)
        for i in range(5):
            x = -h + .3 + i * (2 * h - .6) / 4
            tex = T(rng.choice(('canvas_red', 'canvas_blue', 'canvas_green', 'canvas_yellow', 'canvas_cream')))
            sheet(p, tex, [(x - .2, 2.3, -.62), (x + .2, 2.3, -.62), (x + .24, 1.15, -.6), (x - .24, 1.15, -.6)])
    elif goods == 'pottery':
        clay = T('brick_red')
        shapes = ([(.08, 0), (.17, .1), (.14, .24), (.06, .3), (.09, .36)], [(.1, 0), (.2, .06), (.22, .1)],
                  [(.09, 0), (.13, .16), (.05, .34), (.05, .44), (.08, .47)])
        for i in range(int((2 * h - .2) / .36)):
            for z, y in ((.3, .86), (.72, .86), (1.25, 0.0)):
                shape = rng.choice(shapes)
                lathe(p, clay, [(r, y + v) for r, v in shape], -h + .3 + i * .36 + rng.uniform(-.04, .04), z, 9,
                      scale=0.6)
    elif goods == 'fish':
        box(p, T('stone_white'), -h + .1, .08, h - .1, .95, .86, .96, scale=0.8)
        for i in range(int((2 * h - .4) / .2)):
            for z in (.3, .68):
                x = -h + .3 + i * .2 + rng.uniform(-.03, .03)
                tube(p, T('corrugated_galv'), [(x, .99, z - .2), (x, 1.0, z - .06), (x, .99, z + .1), (x, .98, z + .17)],
                     [.012, .06, .035, .012], sides=5)
    else:                                                       # hats and baskets
        for i in range(int((2 * h - .2) / .45)):
            for z, y in ((.3, .86), (.75, .86)):
                x = -h + .35 + i * .45
                lathe(p, T('rooftile' if rng.random() < .2 else 'canvas_cream'),
                      [(.21, y), (.2, y + .025), (.11, y + .035), (.1, y + .13), (.06, y + .16)], x, z, 10, scale=0.5)


def stall_slope(rng, cloth=None, wide=2.4, goods=None):
    """A market stall: canvas roof sloping from 2.75 at the front to 2.2 at the back, canvas back and side walls up
    to it, a counter of goods.  goods: fruit, vegetables, cloth, pottery, fish, hats."""
    colour = pick(rng, cloth, ('red', 'blue', 'green', 'yellow'))
    goods = pick(rng, goods, GOODS)
    stripe = T('awning_' + colour)
    wall = T(rng.choice(('canvas_cream', 'canvas_' + colour)))
    p = Piece()
    h = wide / 2
    zb, zf, back, front = -.75, 1.0, 2.2, 2.75
    for x in (-h, h):
        for z, y in ((zb, back), (zf, front)):
            tube(p, T('wood_dark'), [(x, 0, z), (x, y, z)], .045, sides=6)
    sheet(p, wall, [(-h, 0, zb), (h, 0, zb), (h, back, zb), (-h, back, zb)],
          [(0, 1.2), (wide / 2, 1.2), (wide / 2, 0), (0, 0)])
    for x in (-h, h):
        sheet(p, wall, [(x, 0, zb), (x, 0, 0.0), (x, back + (front - back) * -zb / (zf - zb), 0.0), (x, back, zb)],
              [(0, 1.2), (.4, 1.2), (.4, 0), (0, 0)])
        sheet(p, wall, [(x, 1.95, 0.0), (x, 1.95 + .3, zf), (x, front, zf),
                        (x, back + (front - back) * -zb / (zf - zb), 0.0)])
    slope = (front - back) / (zf - zb)
    a, b = zb - .15, zf + .3
    ya, yb = back - slope * .15 + .02, front + slope * .3 + .02
    sheet(p, stripe, [(-h - .15, ya, a), (h + .15, ya, a), (h + .15, yb, b), (-h - .15, yb, b)],
          [(0, 0), (wide / 2, 0), (wide / 2, 1), (0, 1)])
    n = int((wide + .3) / .3)
    for i in range(n):                                          # scalloped valance
        x0, x1 = -h - .15 + (wide + .3) * i / n, -h - .15 + (wide + .3) * (i + 1) / n
        sheet(p, stripe, [(x0, yb, b), (x1, yb, b), (x1, yb - .14, b + .01), ((x0 + x1) / 2, yb - .24, b + .01),
                          (x0, yb - .14, b + .01)])
    box(p, T('wood_bare'), -h + .1, .05, h - .1, .95, .72, .82, bottom=True, scale=1.0)
    for x in (-h + .15, h - .23):
        for z in (.1, .82):
            box(p, T('wood_dark'), x, z, x + .08, z + .08, 0, .72)
    sheet(p, stripe, [(-h + .1, .12, .96), (h - .1, .12, .96), (h - .1, .76, .96), (-h + .1, .76, .96)],
          [(0, 1), (wide / 2, 1), (wide / 2, .4), (0, .4)])
    _wares(p, rng, goods, h)
    p.block(-h, zb, h, zb + .12, 0, 2.2)
    p.block(-h + .1, .05, h - .1, .95, 0, .85)
    return p


def market_row(rng, count=4, spacing=3.0, goods=None):
    """A row of stalls side by side, no two selling the same thing next to each other."""
    p = Piece()
    order = rng.sample(GOODS, len(GOODS))
    for i in range(count):
        put(p, stall_slope(rng, goods=goods or order[i % len(order)], wide=rng.choice((2.2, 2.4, 2.7))),
            (i - (count - 1) / 2) * spacing, rng.uniform(-.2, .2), rng.uniform(-3, 3))
    return p


def umbrella_stall(rng, colour=None, goods=None):
    """A trader's low table under a big umbrella."""
    colour = pick(rng, colour, ('red', 'blue', 'green', 'yellow', 'cream'))
    goods = pick(rng, goods, ('fruit', 'vegetables', 'pottery', 'hats'))
    p = Piece()
    tube(p, T('wood_dark'), [(0, 0, -.3), (.05, 2.55, 0)], .035, sides=6)
    n, r = 10, 1.45
    ring = [(r * math.sin(math.tau * i / n), r * math.cos(math.tau * i / n)) for i in range(n)]
    for i in range(n):
        j = (i + 1) % n
        sheet(p, T('canvas_' + (colour if i % 2 else 'cream')),
              [(ring[i][0], 2.1, ring[i][1]), (ring[j][0], 2.1, ring[j][1]), (.05, 2.6, 0)])
    box(p, T('wood_bare'), -.85, .0, .85, .95, .72, .82, bottom=True, scale=1.0)
    for x in (-.8, .72):
        for z in (.05, .82):
            box(p, T('wood_dark'), x, z, x + .08, z + .08, 0, .72)
    _wares(p, rng, goods, .9)
    p.block(-.85, 0, .85, .95, 0, .85)
    return p


# --- carts --------------------------------------------------------------------------------------------------
def _wheel(p, x, z, radius, tex, spokes=8, thick=0.06):
    """A spoked wheel in the yz plane."""
    ring = [(x, radius + radius * math.sin(math.tau * i / 14), z + radius * math.cos(math.tau * i / 14))
            for i in range(15)]
    tube(p, tex, ring, thick / 2 + .008, sides=4, cap=False)
    for i in range(spokes):
        a = math.tau * i / spokes
        tube(p, tex, [(x, radius, z), (x, radius + radius * math.sin(a), z + radius * math.cos(a))], .016, sides=3,
             cap=False)
    tube(p, tex, [(x - .08, radius, z), (x + .08, radius, z)], .06, sides=8)


def produce_cart(rng, goods=None):
    """A two-wheeled barrow heaped with fruit, shafts resting on a leg."""
    goods = pick(rng, goods, PRODUCE)
    p = Piece()
    wood = T(rng.choice(('wood_blue', 'wood_green', 'wood_bare')))
    box(p, wood, -.55, -.8, .55, .7, .55, .66, bottom=True)
    for x0, z0, x1, z1 in ((-.6, -.85, -.53, .75), (.53, -.85, .6, .75), (-.53, -.85, .53, -.78), (-.53, .68, .53, .75)):
        box(p, wood, x0, z0, x1, z1, .66, .88, scale=0.8)
    heap(p, T('produce_' + goods), -.53, -.78, .53, .68, .74, .34, rng, 4)
    for _ in range(9):
        ball(p, T('produce_' + goods), (rng.uniform(-.4, .4), rng.uniform(.95, 1.05), rng.uniform(-.55, .45)), .075,
             sides=6, rings=3)
    for x in (-.68, .68):
        _wheel(p, x, -.15, .46, T('wood_dark'))
    for x in (-.42, .42):
        tube(p, wood, [(x, .6, .7), (x, .72, 1.35)], .032, sides=5)
    tube(p, wood, [(-.4, .55, .55), (-.4, 0, .65)], .035, sides=4)
    tube(p, wood, [(.4, .55, .55), (.4, 0, .65)], .035, sides=4)
    p.block(-.7, -.85, .7, .75, 0, 1.0)
    return p


def ice_cream_cart(rng, colour=None):
    """A pushcart freezer under a small umbrella."""
    paint = T('paint_' + pick(rng, colour, ('white', 'blue', 'yellow')))
    p = Piece()
    box(p, paint, -.42, -.6, .42, .6, .38, .98, bottom=True)
    box(p, T('stone_white'), -.45, -.63, .45, .63, .98, 1.03, bottom=True)
    for z in (-.3, .3):
        lathe(p, T('corrugated_galv'), [(.19, 1.03), (.19, 1.08), (.05, 1.11), (.04, 1.15), (0.0, 1.17)], 0, z, 10)
    for x in (-.47, .47):
        _wheel(p, x, .25, .32, T('iron'))
    tube(p, T('iron'), [(0, 0, -.45), (0, .38, -.45)], .03)
    tube(p, T('iron'), [(-.35, .8, -.6), (-.35, 1.0, -.85), (.35, 1.0, -.85), (.35, .8, -.6)], .022, sides=4)
    tube(p, T('iron'), [(.3, 1.0, -.5), (.3, 2.3, -.2)], .022, sides=5)
    n = 8
    for i in range(n):
        a, b = math.tau * i / n, math.tau * (i + 1) / n
        sheet(p, T('canvas_' + ('red' if i % 2 else 'cream')),
              [(.3 + .85 * math.cos(a), 2.05, -.2 + .85 * math.sin(a)),
               (.3 + .85 * math.cos(b), 2.05, -.2 + .85 * math.sin(b)), (.3, 2.38, -.2)])
    p.block(-.5, -.65, .5, .65, 0, 1.05)
    return p


def shoeshine(rng):
    """A shoe shiner's high chair and box."""
    p = Piece()
    wood = T(rng.choice(('wood_blue', 'wood_green', 'wood_dark')))
    box(p, wood, -.4, -.4, .4, .35, 0, .28)
    box(p, wood, -.3, -.3, .3, .2, .68, .74, bottom=True)
    for x in (-.28, .22):
        for z in (-.28, .12):
            box(p, wood, x, z, x + .06, z + .06, .28, .68)
        box(p, wood, x, -.33, x + .06, -.27, .74, 1.4)
    box(p, wood, -.28, -.33, .28, -.29, 1.05, 1.36, bottom=True)
    box(p, T('wood_bare'), -.16, .42, .16, .68, 0, .24)
    for x in (-.1, .06):
        lathe(p, T('paint_red'), [(.04, .24), (.045, .34), (.02, .36)], x, .55, 6)
    sheet(p, T('canvas_green'), [(-.6, 1.95, -.45), (.6, 1.95, -.45), (.6, 2.2, .6), (-.6, 2.2, .6)])
    for x in (-.4, .4):
        tube(p, T('iron'), [(x, .28, -.35), (x, 1.96, -.35), (x, 2.17, .5)], .018, sides=4)
    p.block(-.4, -.4, .4, .7, 0, .9)
    return p


MARKET = [news_kiosk, stall_slope, market_row, umbrella_stall, produce_cart, ice_cream_cart, shoeshine]
