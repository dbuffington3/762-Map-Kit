"""Ground dressing for a built map: litter, stains, weeds, rubble and clusters of things left lying about.

    add(layout, ground, placed)  ->  pieces to add to `placed`

The pass is seeded from the layout, so a map builds the same way every time.  It looks at what has already been
placed and works out, on a fine grid, where the walls, corners, road edges, yards, doors and quest places are, then
dresses each according to the map's style (the lamp styles of kit/lamps.py: city, barrio, industrial, military, road,
rural, derelict), or 'affluent' for a well-kept quarter (kit/tiers.py).

Layout keys:  "clutter": false      leave the map as it is
              "clutter": 0.5        half as much (2 = twice as much)
              "clutter_style": ...  a style other than the lamps'

Two sorts of thing are placed:
  * flat and small things (stains, litter, weeds, chips of brick) are drawn only, like paint on a wall: they are not
    in the physics, stop nobody and make no turn points;
  * larger things (crates, drums, wrecks, stalls; in a well-kept quarter pots, hedges and benches) block walking.  One is placed only where it leaves every way that
    was open still open, makes no new narrow gap, and keeps clear of doors, roads, stairs and quest places.

The three textures are drawn by the code here; nothing is taken from the game.
"""
import collections
import heapq
import io
import math
import random
import zlib

import numpy as np
from PIL import Image, ImageDraw

import assets
import clutter_models as M
import geom
import images
import lamps
import terrain as land
import textures as own_textures
from geom import Piece

LITTER, STAINS, TUFTS = 'ground_mk_litter', 'ground_mk_stains', 'plant_grass@mk_tufts'
WALK = 'ground_mku_sidewalk'
CELL = 0.25                     # metres of one square of the working grid


# =================================================================================================== textures
def _tga(image):
    return images.tga_write((image.width, image.height, image.convert('RGBA').tobytes()))


class _Fine:
    """Draws in a cell's 128-wide coordinates onto a picture `k` times that."""

    def __init__(self, draw, k):
        self.d, self.k = draw, k

    def _pts(self, pts):
        if pts and not isinstance(pts[0], (tuple, list)):
            return [v * self.k for v in pts]
        return [(x * self.k, y * self.k) for x, y in pts]

    def polygon(self, pts, fill):
        self.d.polygon(self._pts(pts), fill=fill)

    def ellipse(self, box, fill):
        self.d.ellipse(self._pts(box), fill=fill)

    def line(self, pts, fill, width=1):
        self.d.line(self._pts(pts), fill=fill, width=max(1, int(width * self.k * 0.8)))


def _scrap(draw, rng, x, y, rx, ry, colour):
    """A small torn, creased bit: a ragged outline, a darker edge on one side and a fold across it."""
    a = rng.uniform(0, math.pi)
    n = rng.randint(6, 10)
    pts = []
    for k in range(n):
        t = math.tau * (k + rng.uniform(-0.3, 0.3)) / n
        r = rng.uniform(0.62, 1.3)
        u, v = rx * r * math.cos(t), ry * r * math.sin(t)
        pts.append((x + u * math.cos(a) - v * math.sin(a), y + u * math.sin(a) + v * math.cos(a)))
    shade = rng.uniform(0.82, 1.08)
    tone = lambda k: tuple(min(255, int(c * shade * k)) for c in colour) + (255,)
    draw.polygon([(px + 0.6, py + 0.8) for px, py in pts], fill=tone(0.52))
    draw.polygon(pts, fill=tone(1.0))
    if min(rx, ry) > 2:
        i = rng.randrange(n)
        draw.polygon([pts[i], pts[(i + 1) % n], pts[(i + n // 2) % n]], fill=tone(rng.choice((0.8, 0.88, 1.14))))


def _spread(rng, size=128, reach=0.2):
    while True:
        x, y = rng.gauss(size / 2, size * reach), rng.gauss(size / 2, size * reach)
        if 9 < x < size - 9 and 9 < y < size - 9:
            return x, y


def litter_texture():
    """4 x 4 cut-out pictures of loose things on the ground, each a metre or so across."""
    rng = random.Random(7101)
    paper = [(140, 132, 112), (120, 110, 90), (102, 96, 82), (128, 104, 70)]
    trash = paper + [(112, 58, 46), (62, 86, 70), (62, 74, 100), (140, 112, 62)]
    brick = [(128, 74, 52), (146, 92, 66), (104, 62, 46), (150, 138, 116)]
    stone = [(120, 114, 100), (96, 90, 78), (142, 134, 118), (78, 72, 62)]
    leaf = [(122, 92, 44), (96, 70, 36), (140, 112, 52), (84, 74, 34)]
    green = [(70, 92, 42), (86, 106, 48), (58, 78, 36), (104, 112, 56)]

    def bits(colours, count, lo, hi, thin=0.6, reach=0.2):
        def paint(d):
            for _ in range(count):
                x, y = _spread(rng, reach=reach)
                r = rng.uniform(lo, hi)
                _scrap(d, rng, x, y, r, r * rng.uniform(thin * 0.6, thin * 1.4), rng.choice(colours))
        return paint

    def both(*painters):
        def paint(d):
            for p in painters:
                p(d)
        return paint

    def sticks(colours, count, long, width, reach=0.2):
        def paint(d):
            for _ in range(count):
                x, y = _spread(rng, reach=reach)
                a, n = rng.uniform(0, math.tau), rng.uniform(long * 0.5, long)
                end = (x + n * math.cos(a), y + n * math.sin(a))
                d.line([(x + 2, y + 2), (end[0] + 2, end[1] + 2)], fill=(30, 26, 20, 255), width=width)
                d.line([(x, y), end], fill=rng.choice(colours) + (255,), width=width)
        return paint

    def cans(d):
        for _ in range(7):
            x, y = _spread(rng)
            a = rng.uniform(0, math.tau)
            colour = rng.choice(((142, 136, 124), (132, 54, 42), (66, 96, 66), (170, 150, 90), (90, 60, 40)))
            end = (x + 11 * math.cos(a), y + 11 * math.sin(a))
            d.line([(x + 3, y + 3), (end[0] + 3, end[1] + 3)], fill=(28, 24, 20, 255), width=7)
            d.line([(x, y), end], fill=colour + (255,), width=7)
            d.line([(x, y - 1), (end[0], end[1] - 1)], fill=(160, 154, 140, 255), width=1)
        for _ in range(12):
            x, y = _spread(rng)
            d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(150, 140, 120, 255))

    cells = [
        both(bits(paper, 9, 2.5, 7), bits(stone, 30, 0.8, 2)),                                                                       # 0 paper
        both(bits(trash, 26, 2, 9), sticks([(150, 142, 120)], 8, 12, 2)),                        # 1 mixed rubbish
        both(bits(paper, 8, 2, 6), cans),                                                        # 2 tins and bottles
        both(bits([(132, 104, 68), (116, 90, 58)], 4, 12, 24, 0.8), bits(paper, 8, 2, 5)),       # 3 cardboard
        both(bits(leaf, 70, 2.5, 6, 0.55, 0.22), sticks([(72, 54, 34)], 6, 20, 1)),              # 4 dead leaves
        bits(stone, 90, 1.2, 4, 0.8, 0.22),                                                      # 5 grit, pebbles
        both(bits(brick, 55, 1.5, 5, 0.7, 0.2), bits(brick, 6, 7, 11, 0.55)),                    # 6 broken brick
        both(bits(stone, 50, 2, 6, 0.75, 0.2), bits(stone, 4, 9, 14, 0.6)),                      # 7 broken concrete
        sticks([(150, 128, 74), (172, 150, 94), (116, 98, 56)], 90, 28, 2),                      # 8 straw, dry grass
        both(sticks(green, 70, 20, 2, 0.17), bits(green, 24, 2, 5, 0.6, 0.15)),                  # 9 low weeds
        bits(green, 130, 1.5, 4, 0.8, 0.19),                                                     # 10 clover and moss
        both(bits([(104, 70, 62), (78, 82, 96), (128, 120, 104)], 3, 12, 20, 0.5), bits(trash, 6, 2, 4)),  # 11 rags
        both(sticks([(128, 98, 62), (104, 78, 48), (142, 116, 76)], 14, 46, 5), bits(stone, 16, 1, 3)),    # 12 splinters
        both(bits(paper, 22, 1, 3, 0.7, 0.24), bits(stone, 22, 1, 2.5, 0.9, 0.24)),             # 13 fine trash
        both(sticks([(170, 140, 70), (150, 120, 58)], 40, 7, 3, 0.18), bits(stone, 20, 1, 3)),  # 14 spent cases
        both(bits([(92, 106, 44), (122, 108, 40)], 40, 2.5, 6, 0.5), sticks([(80, 62, 36)], 12, 28, 2)),  # 15 fallen green
    ]
    sheet = Image.new('RGBA', (1024, 1024), (110, 100, 80, 0))
    grime = np.random.default_rng(7111)
    for k, paint in enumerate(cells):
        cell = Image.new('RGBA', (256, 256), (110, 100, 80, 0))
        paint(_Fine(ImageDraw.Draw(cell), 2))
        rgba = np.array(cell, float)
        rgba[..., :3] *= (0.72 + 0.34 * _noise(grime, 256, 34) + 0.22 * _noise(grime, 256, 128))[..., None]
        sheet.paste(Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8), 'RGBA'), (k % 4 * 256, k // 4 * 256))
    return _tga(sheet)


def _noise(rng, size, scale):
    small = Image.fromarray((rng.random((scale, scale)) * 255).astype(np.uint8))
    return np.asarray(small.resize((size, size), Image.BICUBIC), float) / 255.0


def stains_texture():
    """4 x 2 soft-edged patches: dirt, puddle, oil, green, sand, soot, mud with ruts, pale dust."""
    rng = np.random.default_rng(7202)
    size = 256
    yy, xx = (np.mgrid[0:size, 0:size] - size / 2) / (size / 2)
    fall = np.clip(1.3 - np.hypot(xx, yy) * 1.4, 0, 1)
    edge = np.clip((1.0 - np.maximum(np.abs(xx), np.abs(yy))) * 6, 0, 1)
    sheet = np.zeros((size * 2, size * 4, 4), np.uint8)

    def mix(a, b, c):
        return _noise(rng, size, a) * 0.5 + _noise(rng, size, b) * 0.32 + _noise(rng, size, c) * 0.18

    for k, (colour, strength, grain) in enumerate((
            ((84, 66, 46), 0.85, 26), ((44, 46, 42), 0.86, 6), ((24, 21, 18), 0.80, 14), ((70, 84, 40), 0.82, 40),
            ((142, 122, 88), 0.70, 40), ((30, 26, 22), 0.78, 20), ((72, 56, 38), 0.82, 18), ((136, 126, 106), 0.55, 40))):
        n = mix(5, 13, 44)
        a = np.clip((n - 0.5) * 2.6 + fall * 1.25 - 0.35, 0, 1) * fall.clip(0, 0.6) / 0.6
        img = np.array(colour, float)[None, None] * (0.78 + 0.44 * mix(9, grain, 90))[..., None]
        if k == 1:                                  # a puddle: a hard wet edge and the sky in the middle of it
            a = np.clip((n - 0.5) * 3 + fall * 2.4 - 1.0, 0, 1)
            sky = np.clip((a - 0.7) * 3, 0, 1) * np.clip(_noise(rng, size, 7) * 2 - 0.6, 0, 1)
            img = img * (1 - sky[..., None] * 0.6) + np.array((126, 136, 146), float) * (sky[..., None] * 0.6)
        if k == 6:                                  # wheel ruts
            rut = np.exp(-((np.abs(yy) - 0.34) / 0.1) ** 2)
            a = np.clip(a * 0.7 + rut * np.clip(1.4 - np.abs(xx) * 1.4, 0, 1) * 0.8, 0, 1)
            img *= (1 - rut * 0.45)[..., None]
        if k in (3, 7):
            a *= np.clip(_noise(rng, size, 60) * 2.4 - 0.45, 0, 1)
        y, x = k // 4 * size, k % 4 * size
        sheet[y:y + size, x:x + size, :3] = np.clip(img, 0, 255)
        sheet[y:y + size, x:x + size, 3] = np.clip(a * strength * edge, 0, 1) * 255
    return _tga(Image.fromarray(sheet, 'RGBA'))


def tufts_texture():
    """4 x 2 upright cut-outs: grass, dry grass, broad-leaved weed, flowering weed, low clump, yellow weed,
    dead brush, reeds.  The foot of each is at the bottom of its picture."""
    rng = random.Random(7303)
    green = [(62, 84, 34), (82, 104, 42), (102, 118, 52), (52, 70, 30)]
    dry = [(150, 128, 76), (170, 148, 92), (122, 102, 58), (98, 86, 50)]
    sheet = Image.new('RGBA', (1024, 512), (80, 92, 44, 0))

    def blades(d, colours, count, tall, spread, width):
        for _ in range(count):
            x = 128 + rng.gauss(0, spread)
            h = rng.uniform(tall * 0.45, tall)
            lean = rng.gauss(0, 34) + (x - 128) * 0.7
            colour = rng.choice(colours) + (255,)
            pts = [(x + lean * t * t, 255 - h * t) for t in (0, 0.35, 0.7, 1.0)]
            for k in range(3):
                d.line([pts[k], pts[k + 1]], fill=colour, width=max(1, width - k * 2))

    def leaves(d, colours, count, tall, spread, size):
        for _ in range(count):
            x, y = 128 + rng.gauss(0, spread), 250 - abs(rng.gauss(0, tall * 0.45))
            if not (14 < x < 242 and y > 20):
                continue
            d.line([(128 + (x - 128) * 0.2, 255), (x, y)], fill=(66, 70, 36, 255), width=2)
            _leaf(d, x, y, size, rng.choice(colours))

    def _leaf(d, x, y, size, colour):
        a = rng.uniform(0, math.tau)
        u, v = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        r = rng.uniform(size * 0.6, size * 1.2)
        d.polygon([(x + u[0] * r, y + u[1] * r), (x + v[0] * r * 0.5, y + v[1] * r * 0.5),
                   (x - u[0] * r, y - u[1] * r), (x - v[0] * r * 0.5, y - v[1] * r * 0.5)], fill=colour + (255,))

    def dots(d, colour, count, top, spread):
        for _ in range(count):
            x, y = 128 + rng.gauss(0, spread), rng.uniform(top, top + 80)
            d.line([(128 + (x - 128) * 0.25, 255), (x, y)], fill=(84, 90, 44, 255), width=2)
            d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=colour + (255,))

    def brush(d, x, y, angle, length, width):
        end = (x + length * math.sin(angle), y - length * math.cos(angle))
        d.line([(x, y), end], fill=rng.choice(((92, 74, 52), (116, 96, 68), (74, 60, 44))) + (255,), width=width)
        if length > 18:
            for _ in range(rng.randint(2, 3)):
                brush(d, *end, angle + rng.uniform(-0.8, 0.8), length * rng.uniform(0.55, 0.75), max(1, width - 1))

    painters = (
        lambda d: blades(d, green, 90, 190, 36, 6),
        lambda d: blades(d, dry, 80, 235, 32, 5),
        lambda d: (blades(d, green, 20, 110, 40, 5), leaves(d, green, 80, 170, 38, 17)),
        lambda d: (leaves(d, green, 34, 120, 34, 13), dots(d, (176, 170, 150), 11, 60, 40), dots(d, (130, 84, 120), 4, 40, 30)),
        lambda d: (blades(d, green, 70, 110, 46, 6), leaves(d, green, 40, 80, 46, 12)),
        lambda d: (blades(d, green, 40, 150, 34, 4), dots(d, (186, 160, 60), 12, 80, 40)),
        lambda d: [brush(d, 128 + rng.uniform(-18, 18), 255, rng.uniform(-0.8, 0.8), rng.uniform(60, 90), 4)
                   for _ in range(5)],
        lambda d: (blades(d, dry + green, 46, 250, 40, 6),
                   [d.ellipse([x - 4, y, x + 4, y + 26], fill=(92, 62, 40, 255))
                    for x, y in ((rng.uniform(70, 190), rng.uniform(20, 90)) for _ in range(6))]),
    )
    for k, paint in enumerate(painters):
        cell = Image.new('RGBA', (256, 256), (80, 92, 44, 0))
        paint(ImageDraw.Draw(cell))
        sheet.paste(cell, (k % 4 * 256, k // 4 * 256))
    return _tga(sheet)


own_textures.MAKERS.update({LITTER: litter_texture, STAINS: stains_texture, TUFTS: tufts_texture})


# ================================================================================================= the styles
# amounts are per 1000 square metres of open ground; "clusters" are heaps of related things round one spot
STYLES = {
    'city': dict(
        litter={0: 4, 1: 2, 2: 2, 4: 3, 5: 3, 13: 6},
        stains={0: 2, 1: 1.5, 2: 1, 4: 1, 7: 2},
        flats=67.6, wall=30, tufts={0: 2, 4: 3, 2: 1}, weeds=11.9, patches=1.0, bushes=0.25, stones=0.3, clusters=2.6,
        themes={'bins': 4, 'cafe': 2, 'planters': 3, 'vendor': 2, 'delivery': 3, 'refuse': 1, 'pots': 2, 'seats': 1}),
    # a well-kept quarter: flowers, stone and iron; no litter, stains or weeds
    'affluent': dict(
        litter={}, stains={}, flats=0, wall=0, tufts={}, weeds=0, patches=0, bushes=0, stones=0, clusters=4.6,
        most=300,                                   # nothing flat competes, so more places may have something
        themes={'pots': 5, 'troughs': 3, 'hedges': 3, 'urns': 2, 'topiary': 2, 'seats': 2, 'bollards': 1,
                'tables': 1, 'blossom': 2}),
    'barrio': dict(
        litter={0: 4, 1: 5, 2: 3, 3: 2, 5: 3, 6: 1, 11: 1, 13: 3},
        stains={0: 4, 1: 2, 3: 1, 4: 1, 5: 0.3},
        flats=114.4, wall=48, tufts={0: 4, 1: 2, 2: 2, 4: 3, 5: 1}, weeds=30.6, patches=4, bushes=0.9, stones=1.2,
        clusters=5.2,
        themes={'refuse': 3, 'crates': 3, 'washing': 2, 'builders': 2, 'household': 3, 'growth': 3, 'vendor': 1, 'garage': 1}),
    'industrial': dict(
        litter={1: 2, 3: 1, 5: 4, 7: 2, 12: 3, 14: 0.5, 13: 2},
        stains={0: 3, 1: 1, 2: 4, 6: 2, 5: 1, 7: 2},
        flats=88.4, wall=36, tufts={1: 3, 2: 1, 4: 2, 6: 1}, weeds=17, patches=2, bushes=0.3, stones=1.0, clusters=4.8,
        themes={'pallets': 4, 'drums': 4, 'crates': 3, 'garage': 2, 'builders': 2, 'bins': 1}),
    'military': dict(
        litter={5: 4, 7: 1, 12: 1, 14: 2, 2: 1, 13: 2},
        stains={0: 3, 1: 1, 2: 2, 6: 3},
        flats=67.6, wall=24, tufts={0: 3, 1: 2, 4: 3}, weeds=15.3, patches=2.5, bushes=0.4, stones=1.0, clusters=3.6,
        themes={'ammo': 4, 'drums': 2, 'sandbags': 3, 'barricade': 2, 'crates': 2, 'garage': 2, 'camp': 1}),
    'road': dict(
        litter={0: 2, 1: 2, 2: 2, 5: 5, 8: 2, 13: 2},
        stains={0: 4, 2: 2, 4: 3, 6: 3},
        flats=83.2, wall=36, tufts={0: 4, 1: 4, 2: 1, 5: 1}, weeds=44.2, patches=5, bushes=1.2, stones=1.8, clusters=3.6,
        themes={'garage': 3, 'drums': 2, 'vendor': 2, 'refuse': 2, 'crates': 1, 'growth': 3, 'wood': 1}),
    'rural': dict(
        litter={4: 3, 5: 4, 8: 5, 9: 4, 10: 3, 15: 3, 1: 0.4},
        stains={0: 4, 1: 1.5, 3: 4, 6: 2},
        flats=109.2, wall=42, tufts={0: 5, 1: 4, 2: 3, 3: 1, 4: 5, 5: 1, 6: 1}, weeds=127.5, patches=14, bushes=4,
        stones=4, clusters=3.2,
        themes={'growth': 6, 'rocks': 3, 'wood': 3, 'deadfall': 2, 'farm': 2}),
    'derelict': dict(
        litter={0: 3, 1: 4, 6: 5, 7: 4, 12: 3, 11: 1, 5: 3, 14: 0.5},
        stains={0: 4, 1: 2, 3: 3, 5: 3, 7: 2},
        flats=143, wall=66, tufts={0: 3, 1: 5, 2: 4, 4: 3, 6: 3}, weeds=74.8, patches=8, bushes=2.4, stones=2.5,
        clusters=5.2,
        themes={'rubble': 5, 'growth': 4, 'wreck': 1, 'refuse': 2, 'drums': 1, 'wood': 2, 'deadfall': 1, 'barricade': 1}),
}
# the most of each sort on one map: what keeps the light maps and the level's object count in hand
MOST = {'flats': 4200, 'stains': 420, 'tufts': 1500, 'bushes': 130, 'stones': 160, 'clusters': 180, 'wrecks': 7,
        'stalls': 8, 'charts': 36000}


def style_of(layout):
    return layout.get('clutter_style') or lamps.style_of(layout)


# ============================================================================================== the ground map
class Field:
    """What is where, on a grid of CELL squares over the playing area.  Arrays are indexed [z, x]."""

    def __init__(self, layout, ground, placed):
        self.ground, self.half = ground, ground.half
        self.n = n = int(2 * ground.half / CELL)
        xs = -self.half + (np.arange(n) + 0.5) * CELL
        self.x, self.z = np.meshgrid(xs, xs)
        self.solid = np.zeros((n, n), bool)            # something stands here at body height
        self.building = np.zeros((n, n), bool)         # the floor of a building
        self.nothing = np.zeros((n, n), bool)          # leave alone: water, rails, bridges
        self.nosolid = np.zeros((n, n), bool)          # nothing that blocks walking here
        self.road = np.zeros((n, n), bool)             # where vehicles drive
        if layout.get('deep'):                         # shorter north to south: nothing behind its walls there
            self.nothing |= np.abs(self.z) > layout['deep'] / 2.0
        self.paved = np.zeros((n, n), bool)            # any made surface
        self.fat = {r: np.zeros((n, n), bool) for r in (0.3, 0.65)}      # the solids grown by a walker's half width
        self.height = self._surface(layout, placed)
        textures = layout.get('textures', {})
        self.grassy = textures.get('flat', '').startswith('ground_grass')

        for p in placed:
            if p.building and not p.hollow and p.footprint:
                self.rect(self.building, *p.footprint)
        self.strict = False                             # set where things may only stand against a wall or house
        self.masonry = np.zeros((n, n), bool)           # yard walls and houses, as against posts, trees and props
        for item, p in zip(layout.get('place', []), placed):
            if p.building or item['asset'] in ('compound_wall', 'low_wall'):
                for s in p.solids:
                    w = self.window(s.cx - s.reach(), s.cz - s.reach(), s.cx + s.reach(), s.cz + s.reach())
                    self.masonry[w] |= self.covered(s, 0.02, w)
        self.by_masonry = self._distance(self.masonry | self.building, 12)
        for p in placed:
            for s in p.solids:
                self.add_solid(s)
            for dx, dz, ox, oz in p.doors:
                for far in (-1.2, -0.4, 0.4, 1.2, 2.0):
                    self.disc(self.nosolid, dx + ox * far, dz + oz * far, 1.3)
            for a, b, wide in p.decks:                      # flights and catwalks: keep their feet and undersides
                many = int(math.dist((a[0], a[2]), (b[0], b[2])) / 0.8) + 1
                for k in range(many + 1):
                    self.disc(self.nosolid, a[0] + (b[0] - a[0]) * k / many, a[2] + (b[2] - a[2]) * k / many,
                              wide / 2 + 1.6)
        for item, p in zip(layout.get('place', []), placed):
            name = item['asset']
            if any(word in name for word in ('water', 'bridge', 'floating', 'canal', 'river', 'pool', 'fountain')):
                grid = self.nothing if 'fountain' not in name else self.nosolid
                faces = item.get('options', {}).get('faces')     # a sea drawn as many strips: its box is the map
                if faces and not item.get('yaw'):
                    ax, az = item['at'][:2]
                    for x0, z0, x1, z1 in faces:
                        self.rect(grid, ax + x0, az + z0, ax + x1, az + z1)
                    continue
                box = p.footprint or _box_of(p)
                if box:
                    self.rect(grid, *box)
            elif any(word in name for word in ('stair', 'ramp', 'goal', 'gate', 'boom', 'helipad', 'rail_track', 'ladder')):
                box = p.footprint or _box_of(p)
                if box:
                    self.rect(self.nosolid, box[0] - 1.5, box[1] - 1.5, box[2] + 1.5, box[3] + 1.5)
        for zone in layout.get('open_ground', []):           # open by design (a runway): nothing that could be cover
            xs, zs = zip(*zone['polygon']) if 'polygon' in zone else (zone['area'][::2], zone['area'][1::2])
            self.rect(self.nosolid, min(xs) - 1.5, min(zs) - 1.5, max(xs) + 1.5, max(zs) + 1.5)
        for road in layout.get('roads', []):
            wide = road.get('width', 3.0)
            for a, b in zip(road['points'], road['points'][1:]):
                d = self._to_segment(a, b)
                self.nosolid |= d < wide / 2 + 0.3
                self.road |= d < wide / 2
        for strip in layout.get('paving', []):          # pavements laid by kit/grounds.py: kept clear
            for a, b in zip(strip['points'], strip['points'][1:]):
                self.nosolid |= self._to_segment(a, b) < strip['width'] / 2
        self.nosolid |= self.road
        self.quiet = np.zeros((n, n), bool)             # round quest places: no large things, fewer small ones
        for x, z in _places(layout, self.half):
            self.disc(self.quiet, x, z, 3.0)
        self.nosolid |= self.quiet
        h = self.height
        gz, gx = np.gradient(h, CELL)
        self.steep = np.hypot(gx, gz) > 0.3
        self.nothing |= (np.hypot(gx, gz) > 0.9) | (h < -1.2)
        edge = int(1.5 / CELL)
        for side in (np.s_[:edge, :], np.s_[-edge:, :], np.s_[:, :edge], np.s_[:, -edge:]):
            self.nothing[side] = True
        self.open = ~(self.solid | self.building | self.nothing)
        self.wall = self._distance(self.solid | self.building, 12)      # metres to the nearest wall, at most 3
        self.wz, self.wx = np.gradient(self.wall)

    # --- painting shapes -----------------------------------------------------------------------------------
    def cells(self, x, z):
        return (min(self.n - 1, max(0, int((z + self.half) / CELL))),
                min(self.n - 1, max(0, int((x + self.half) / CELL))))

    def window(self, x0, z0, x1, z1):
        """Index slices of the squares a box covers."""
        a = lambda v: max(0, int(math.floor((v + self.half) / CELL)))
        b = lambda v: min(self.n, int(math.ceil((v + self.half) / CELL)))
        return slice(a(z0), max(a(z0), b(z1))), slice(a(x0), max(a(x0), b(x1)))

    def rect(self, grid, x0, z0, x1, z1):
        grid[self.window(x0, z0, x1, z1)] = True

    def disc(self, grid, x, z, r):
        w = self.window(x - r, z - r, x + r, z + r)
        grid[w] |= (self.x[w] - x) ** 2 + (self.z[w] - z) ** 2 < r * r

    def covered(self, s, gap, w):
        """Which squares of window w lie within gap of the solid s."""
        c, si = math.cos(s.yaw), math.sin(s.yaw)
        dx, dz = self.x[w] - s.cx, self.z[w] - s.cz
        return (np.abs(c * dx - si * dz) < s.hx + gap) & (np.abs(si * dx + c * dz) < s.hz + gap)

    def add_solid(self, s):
        r = s.reach() + 0.8
        w = self.window(s.cx - r, s.cz - r, s.cx + r, s.cz + r)
        if not self.height[w].size:
            return
        h = self.ground.height(min(self.half, max(-self.half, s.cx)), min(self.half, max(-self.half, s.cz)))
        if not (s.y1 > h + 0.15 and s.y0 < h + 1.7):
            return
        self.solid[w] |= self.covered(s, 0.02, w)
        for gap, grid in self.fat.items():
            grid[w] |= self.covered(s, gap, w)

    def _to_segment(self, a, b):
        dx, dz = b[0] - a[0], b[1] - a[1]
        t = np.clip(((self.x - a[0]) * dx + (self.z - a[1]) * dz) / max(dx * dx + dz * dz, 1e-9), 0, 1)
        return np.hypot(self.x - a[0] - t * dx, self.z - a[1] - t * dz)

    def _distance(self, mask, steps):
        d = np.where(mask, 0.0, steps * CELL)
        for _ in range(steps):
            for dz, dx, cost in ((1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.41), (-1, -1, 1.41),
                                 (1, -1, 1.41), (-1, 1, 1.41)):
                np.minimum(d, np.roll(d, (dz, dx), (0, 1)) + cost * CELL, out=d)
        return d

    def _surface(self, layout, placed):
        """The height of what is walked on: the terrain's own triangles, and paving laid over them."""
        names = dict({'flat': 'ground_dirt_j03', 'grass': 'ground_grass_j04', 'rock': 'ground_stone@rock002j'},
                     **layout.get('textures', {}))
        out = np.full((self.n, self.n), -1e9)
        for _, _, mesh, far in land.ground_meshes(self.ground, names):
            if not far:
                self._raster(out, mesh, None)
        missing = out < -1e8
        for j, i in zip(*np.nonzero(missing)):
            out[j, i] = self.ground.height(self.x[j, i], self.z[j, i])
        base = out.copy()
        flat = [(road['surface'], road) for road in layout.get('roads', []) + layout.get('paving', [])
                if road.get('surface')]
        for surface, road in flat:
            for a, b in zip(road['points'], road['points'][1:]):
                on = self._to_segment(a, b) < road.get('width', 3.0) / 2
                out[on] = np.maximum(out[on], base[on] + 0.07)
                self.paved |= on
        for p in placed:
            if p.building and not p.hollow:
                continue
            for (texture, level, kind), mesh in p.meshes.items():
                if level == 1 and kind in ('road', 'solid'):
                    found = np.full((self.n, self.n), -1e9)
                    self._raster(found, mesh, base)
                    on = found > -1e8
                    out[on] = np.maximum(out[on], found[on])
                    if kind == 'road':
                        self.paved |= on
                        if 'asphalt' in texture or 'cobble' in texture:
                            self.road |= on
        return out

    def _raster(self, out, mesh, base):
        """The upward faces of a mesh into a height grid; with `base`, only those lying on the ground."""
        if not mesh.faces:
            return
        v = np.array(mesh.verts, float)
        for face in mesh.faces:
            a, b, c = v[face[0]], v[face[1]], v[face[2]]
            x0, x1 = min(a[0], b[0], c[0]), max(a[0], b[0], c[0])
            z0, z1 = min(a[2], b[2], c[2]), max(a[2], b[2], c[2])
            if x1 < -self.half or x0 > self.half or z1 < -self.half or z0 > self.half:
                continue
            det = (b[2] - c[2]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[2] - c[2])
            if abs(det) < 1e-6:
                continue
            w = self.window(x0, z0, x1, z1)
            x, z = self.x[w], self.z[w]
            l1 = ((b[2] - c[2]) * (x - c[0]) + (c[0] - b[0]) * (z - c[2])) / det
            l2 = ((c[2] - a[2]) * (x - c[0]) + (a[0] - c[0]) * (z - c[2])) / det
            l3 = 1 - l1 - l2
            inside = (l1 > -1e-4) & (l2 > -1e-4) & (l3 > -1e-4)
            y = l1 * a[1] + l2 * b[1] + l3 * c[1]
            if base is not None:
                inside &= (y > base[w] - 0.02) & (y < base[w] + 0.3)
            out[w][inside] = np.maximum(out[w][inside], y[inside])

    def y(self, x, z):
        """Height of the walked surface at a point, between the grid squares."""
        fx = min(self.n - 1.001, max(0.0, (x + self.half) / CELL - 0.5))
        fz = min(self.n - 1.001, max(0.0, (z + self.half) / CELL - 0.5))
        i, j = int(fx), int(fz)
        u, v = fx - i, fz - j
        h = self.height
        return float(h[j, i] * (1 - u) * (1 - v) + h[j, i + 1] * u * (1 - v)
                     + h[j + 1, i] * (1 - u) * v + h[j + 1, i + 1] * u * v)

    def lay(self, x, z, r):
        """The height a flat thing of radius r needs so that it is not half buried."""
        return max(self.y(x + a * r, z + b * r) for a, b in ((0, 0), (0.6, 0.6), (-0.6, 0.6), (0.6, -0.6),
                                                            (-0.6, -0.6)))

    def is_open(self, x, z, r=0.0):
        if max(abs(x), abs(z)) > self.half - 1.5:
            return False
        return bool(self.open[self.window(x - r - 0.01, z - r - 0.01, x + r + 0.01, z + r + 0.01)].all())

    def away(self, x, z):
        """The level direction away from the nearest wall, as a yaw."""
        j, i = self.cells(x, z)
        dx, dz = self.wx[j, i], self.wz[j, i]
        return math.atan2(dx, dz) if abs(dx) + abs(dz) > 1e-6 else None

    # --- may a solid thing stand here? ---------------------------------------------------------------------
    def fits(self, solids):
        for s in solids:
            r = s.reach()
            if max(abs(s.cx), abs(s.cz)) + r > self.half - 2.0:
                return False
            w = self.window(s.cx - r - 0.3, s.cz - r - 0.3, s.cx + r + 0.3, s.cz + r + 0.3)
            own = self.covered(s, 0.05, w)
            if (own & (self.solid[w] | self.building[w] | self.nosolid[w] | self.nothing[w] | self.steep[w])).any():
                return False
        reach = 2.2
        x0 = min(s.cx - s.reach() for s in solids) - reach
        x1 = max(s.cx + s.reach() for s in solids) + reach
        z0 = min(s.cz - s.reach() for s in solids) - reach
        z1 = max(s.cz + s.reach() for s in solids) + reach
        w = self.window(x0, z0, x1, z1)
        hard = self.solid[w] | self.building[w] | self.nothing[w]
        own = np.zeros(hard.shape, bool)
        near = np.zeros(hard.shape, bool)               # within 1.4 m: a gap this narrow must not be made
        touch = np.zeros(hard.shape, bool)
        for s in solids:
            own |= self.covered(s, 0.02, w)
            near |= self.covered(s, 1.4, w)
            touch |= self.covered(s, 0.35, w)
        for label in _parts(hard):
            if (label & near).any() and not (label & touch).any():
                return False
        for gap, grid in self.fat.items():              # every way that was open stays open
            grown = np.zeros(hard.shape, bool)
            for s in solids:
                grown |= self.covered(s, gap, w)
            before = ~(grid[w] | self.building[w] | self.nothing[w])
            after = before & ~grown
            pieces = [p for p in _parts(after) if p.sum() >= 3]
            for part in _parts(before):
                if sum(bool((p & part).any()) for p in pieces) > 1:
                    return False
        return True

    def take(self, solids):
        for s in solids:
            self.add_solid(s)
            r = s.reach()
            w = self.window(s.cx - r - 0.3, s.cz - r - 0.3, s.cx + r + 0.3, s.cz + r + 0.3)
            self.open[w] &= ~self.covered(s, 0.0, w)


def _parts(mask):
    """The connected patches of a small boolean grid, each as a grid of its own."""
    rest = mask.copy()
    while rest.any():
        part = np.zeros(mask.shape, bool)
        part.flat[int(np.argmax(rest))] = True
        while True:
            grown = part.copy()
            grown[1:] |= part[:-1]
            grown[:-1] |= part[1:]
            grown[:, 1:] |= grown[:, :-1].copy()
            grown[:, :-1] |= grown[:, 1:].copy()
            grown &= rest
            if grown.sum() == part.sum():
                break
            part = grown
        rest &= ~part
        yield part


def _box_of(piece):
    if not piece.meshes:
        return None
    lo, hi = piece.bounds()
    return float(lo[0]), float(lo[2]), float(hi[0]), float(hi[2])


def _places(layout, half):
    """Every [x, z] the layout's play uses: starts, ways in and out, fighters' places, patrols, quest places."""
    found = []

    def walk(value):
        if isinstance(value, dict):
            for v in value.values():
                walk(v)
        elif isinstance(value, (list, tuple)):
            if 2 <= len(value) <= 3 and all(type(v) in (int, float) for v in value):
                if max(abs(value[0]), abs(value[1])) <= half:
                    found.append((value[0], value[1]))
            else:
                for v in value:
                    walk(v)
    for key in ('start', 'entries', 'exits', 'battle_places', 'patrols', 'game', 'map_places', 'npcs',
                'clutter_keep'):          # [x, z] of places only the installed sector files know
        walk(layout.get(key, []))
    return found


# ==================================================================================================== things
class Dressing:
    def __init__(self, field, rng):
        self.f, self.rng = field, rng
        self.flat = Piece()             # all the drawn-only things
        self.pieces = []                # the things that block, one piece each
        self.counts = collections.Counter()
        self.charts = 0

    # --- drawn only ----------------------------------------------------------------------------------------
    def quad(self, texture, kind, uv, x, z, wide, deep, yaw, lift):
        """A rectangle lying on the ground, cut in four where the ground is uneven."""
        f = self.f
        u0, v0, u1, v1 = uv
        def at(a, b):
            dx, dz = geom.turn((a - 0.5) * wide, (b - 0.5) * deep, yaw)
            px, pz = x + dx, z + dz
            return (px, f.y(px, pz) + lift, pz), (u0 + (u1 - u0) * a, v0 + (v1 - v0) * b)
        cuts = 1
        if max(wide, deep) > 1.6:
            corners = [at(a, b)[0][1] for a in (0, 0.5, 1) for b in (0, 0.5, 1)]
            flat = (corners[0] + corners[2] + corners[6] + corners[8]) / 4
            if max(abs(corners[4] - flat), abs(corners[1] - (corners[0] + corners[2]) / 2),
                   abs(corners[3] - (corners[0] + corners[6]) / 2)) > 0.02:
                cuts = 2
        mesh = self.flat.mesh(texture, 1, kind)
        for i in range(cuts):
            for j in range(cuts):
                q = [at(a / cuts, b / cuts) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
                mesh.poly([p for p, _ in q], [t for _, t in q], (0, 1, 0))
                self.charts += 1

    def litter(self, x, z, cell, size=None, lift=0.022):
        rng = self.rng
        size = size or rng.uniform(0.8, 1.7)
        if not self.f.is_open(x, z, size * 0.3):
            return
        u, v = cell % 4 / 4, cell // 4 / 4
        self.quad(LITTER, 'decal', (u, v, u + 0.25, v + 0.25), x, z, size, size, rng.uniform(0, math.tau),
                  lift + rng.uniform(0, 0.006))
        self.counts['litter patches'] += 1

    def stain(self, x, z, cell, size=None):
        rng = self.rng
        size = size or rng.uniform(1.6, 4.0)
        if not self.f.is_open(x, z, min(size * 0.25, 0.5)):
            return
        u, v = cell % 4 / 4, cell // 4 / 2
        self.quad(STAINS, 'blend', (u, v, u + 0.25, v + 0.5), x, z, size, size * rng.uniform(0.6, 1.0),
                  rng.uniform(0, math.tau), 0.014 + rng.uniform(0, 0.006))
        self.counts['stains'] += 1

    def tuft(self, x, z, cell, high=None):
        """A clump of grass or a weed: two crossed cut-outs."""
        f, rng = self.f, self.rng
        high = high or rng.uniform(0.25, 0.65)
        if not f.is_open(x, z, 0.1):
            return
        wide = high * rng.uniform(1.0, 1.5)
        u, v = cell % 4 / 4, cell // 4 / 2
        uv = [(u, v + 0.5), (u + 0.25, v + 0.5), (u + 0.25, v), (u, v)]
        mesh = self.flat.mesh(TUFTS, 1, 'decal')
        turn, y = rng.uniform(0, math.pi), f.y(x, z) - 0.02
        for k in range(2):
            a = turn + k * math.pi / 2 + rng.uniform(-0.3, 0.3)
            dx, dz = math.cos(a) * wide / 2, math.sin(a) * wide / 2
            q = [(x - dx, y, z - dz), (x + dx, y, z + dz), (x + dx, y + high, z + dz), (x - dx, y + high, z - dz)]
            for side in (1, -1):
                mesh.poly(q, uv, (-dz * side, 0, dx * side))
                self.charts += 1
        self.counts['grass and weeds'] += 1

    def chunk(self, x, z, size, texture, flat=0.6):
        """A broken bit of something: a lopsided box with no underside."""
        f, rng = self.f, self.rng
        if not f.is_open(x, z, size * 0.5):
            return
        yaw, y = rng.uniform(0, math.tau), f.y(x, z) - 0.01
        hx, hz, h = size / 2, size / 2 * rng.uniform(0.5, 1.0), size * flat * rng.uniform(0.5, 1.1)
        low, top = [], []
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            for out, k, up in ((low, 1.0, 0.0), (top, 0.7, h)):
                dx, dz = geom.turn(a * hx * k * rng.uniform(0.7, 1.2), b * hz * k * rng.uniform(0.7, 1.2), yaw)
                out.append((x + dx, y + up * (rng.uniform(0.6, 1.3) if up else 1), z + dz))
        mesh = self.flat.mesh(texture, 1, 'decal')
        for i in range(4):
            q = [low[i], low[(i + 1) % 4], top[(i + 1) % 4], top[i]]
            out = np.mean(q, axis=0) - (x, y, z)
            mesh.poly(q, [(0, .3), (.3, .3), (.3, 0), (0, 0)], out)
            self.charts += 1
        mesh.poly(top, [(0, 0), (.3, 0), (.3, .3), (0, .3)], (0, 1, 0))
        self.charts += 1

    def plank(self, x, z, texture, long=None):
        f, rng = self.f, self.rng
        long = long or rng.uniform(0.8, 2.0)
        if not f.is_open(x, z, long * 0.35):
            return
        yaw, y = rng.uniform(0, math.tau), f.lay(x, z, long / 2) + 0.02
        m = self.flat.mesh(texture, 1, 'decal')
        ring = lambda h: [(x + dx, y + h, z + dz) for dx, dz in
                          (geom.turn(a * long / 2, b * 0.08, yaw) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)))]
        low, top = ring(-0.01), ring(0.05)
        m.poly(top, [(0, 0), (long / 2, 0), (long / 2, 0.15), (0, 0.15)], (0, 1, 0))
        for i in (0, 2):
            q = [low[i], low[i + 1], top[i + 1], top[i]]
            m.poly(q, [(0, .05), (long / 2, .05), (long / 2, 0), (0, 0)], np.mean(q, axis=0) - (x, y, z))
        self.charts += 3

    def borrow(self, piece, x, z, yaw):
        """A kit piece drawn without anything to walk into."""
        if not self.f.is_open(x, z, 0.3):
            return
        placed = piece.place(x, self.f.y(x, z), z, yaw)
        for (texture, level, kind), mesh in placed.meshes.items():
            m = self.flat.mesh(texture, level, kind if kind == 'leaf' else 'decal')
            base = len(m.verts)
            m.verts += mesh.verts
            m.uvs += mesh.uvs
            m.faces += [tuple(i + base for i in f) for f in mesh.faces]
            if kind != 'leaf':
                self.charts += max(1, len(mesh.faces) // 2)

    def bag(self, x, z, r=None):
        p = Piece()
        M._lump(p, M.BAG, self.rng, 0.0, 0.0, 0.0, r or self.rng.uniform(0.2, 0.3), self.rng.uniform(0.3, 0.45))
        self.borrow(p, x, z, self.rng.uniform(0, math.tau))

    def bush(self, x, z, size=None):
        rng = self.rng
        size = size or rng.uniform(0.6, 1.3)
        if not self.f.is_open(x, z, 0.3):
            return
        self.borrow(assets.bush(rng, size), x, z, rng.uniform(0, math.tau))
        self.counts['bushes'] += 1

    def stone(self, x, z, size=None):
        self.chunk(x, z, size or self.rng.uniform(0.12, 0.4), assets.ROCK, 0.7)

    # --- things that block ---------------------------------------------------------------------------------
    def stand(self, name, piece, x, z, yaw):
        """Put a blocking piece down if it may stand there."""
        f = self.f
        if not piece.solids:
            return False
        probe = piece.place(x, 0.0, z, yaw)
        ys = [f.y(s.cx + a * s.hx, s.cz + b * s.hz) for s in probe.solids for a in (-1, 0, 1) for b in (-1, 0, 1)]
        if max(ys) - min(ys) > 0.25:
            return False
        out = piece.place(x, min(ys) + (max(ys) - min(ys)) * 0.5, z, yaw)
        if not f.fits(out.solids):
            return False
        clear = []                                      # ground a piece needs left free, such as a bench's front
        if getattr(piece, 'keep', None):
            front = Piece()
            x0, z0, x1, z1 = piece.keep
            front.block(x0, z0, x1, z1, 0, 1.0)
            clear = front.place(x, out.solids[0].y0, z, yaw).solids
            for s in clear:
                w = f.window(s.cx - s.reach(), s.cz - s.reach(), s.cx + s.reach(), s.cz + s.reach())
                if (f.covered(s, 0.0, w) & (f.solid[w] | f.building[w])).any():
                    return False
        f.take(out.solids)
        for s in clear:
            w = f.window(s.cx - s.reach(), s.cz - s.reach(), s.cx + s.reach(), s.cz + s.reach())
            f.nosolid[w] |= f.covered(s, 0.0, w)
        self.pieces.append(out)
        self.counts[name] += 1
        self.charts += _charts_of(out)
        return True

    def against(self, name, piece, x, z, spin=0.0):
        """Stand a piece with its back to the nearest wall, or anywhere if there is none near."""
        f, rng = self.f, self.rng
        j, i = f.cells(x, z)
        yaw = f.away(x, z) if f.wall[j, i] < 2.5 else None
        if f.strict and (yaw is None or f.by_masonry[j, i] >= 2.0):
            return False                                # never out in the open
        if yaw is None:
            return self.stand(name, piece, x, z, rng.uniform(0, math.tau))
        lo, _ = piece.bounds()
        back = -float(lo[2]) + 0.06                       # how far the piece reaches behind its origin
        dx, dz = math.sin(yaw), math.cos(yaw)
        for _ in range(12):                              # walk to the wall
            j, i = f.cells(x, z)
            if f.wall[j, i] <= CELL:
                break
            x, z = x - dx * CELL, z - dz * CELL
        j, i = f.cells(x, z)
        start = f.wall[j, i]
        for extra in (0.0, 0.15, 0.3):
            far = back - start + extra
            if self.stand(name, piece, x + dx * far, z + dz * far, yaw + spin + rng.uniform(-0.05, 0.05)):
                return True
        return False


def _charts_of(piece):
    total = 0
    for (_, _, kind), mesh in piece.meshes.items():
        if kind != 'unseen':
            total += max(1, len(mesh.faces) // 2)
    return total


def _barrel(rng):
    p = Piece()
    assets._drum(p, 0.0, 0.0, rng.choice(('obj_metal@barrel_001j', 'obj_metal@barrel_002j')))
    return p


# Each theme lays one cluster round (x, z): something to block with where there is room, and the small things that
# go with it.
def _theme(d, name, x, z):
    rng, f = d.rng, d.f
    A = assets.ASSETS
    seed = lambda: random.Random(rng.randrange(1 << 30))

    def near(r=1.6):
        return x + rng.uniform(-r, r), z + rng.uniform(-r, r)

    def litter(cells, count, r=1.8):
        for _ in range(count):
            d.litter(*near(r), rng.choice(cells))

    def bits(texture, count, lo, hi, r=1.6):
        for _ in range(count):
            d.chunk(*near(r), rng.uniform(lo, hi), texture)

    def weeds(cells, count, r=1.8):
        for _ in range(count):
            d.tuft(*near(r), rng.choice(cells))

    def small(model, at):                              # drawn only: walked over
        d.borrow(model(seed()), at[0], at[1], rng.uniform(0, math.tau))
        d.counts['small things'] += 1

    def put(label, model, at, spin=0.0):
        return d.against(label, model(seed()), at[0], at[1], spin)

    def flush(count, reach=2.2):                       # blossom and petals: flat, walked over
        for _ in range(count):
            d.borrow(M.blossom(seed()), *near(reach), rng.uniform(0, math.tau))

    here = (x, z)
    if name == 'pots':
        put('flower pots', M.flower_pots, here)
        if rng.random() < 0.4:
            put('flower pots', M.flower_pots, near(2.4))
    elif name == 'troughs':
        put('planter boxes', M.planter_box, here)
    elif name == 'hedges':
        put('clipped hedges', M.clipped_hedge, here)
    elif name == 'urns':
        put('stone urns', M.stone_urn, here)
    elif name == 'topiary':
        put('topiary', M.topiary, here)
        if rng.random() < 0.5:
            put('topiary', M.topiary, near(1.6))
    elif name == 'seats':
        if not (rng.random() < 0.7 and put('bench sets', M.bench_set, here)):
            put('benches', M.garden_bench, here)
    elif name == 'bollards':
        d.stand('bollards', M.bollard_row(seed()), x, z, (f.away(x, z) or 0.0))
    elif name == 'tables':
        d.stand('cafe tables', M.cafe_table(seed()), x, z, rng.uniform(0, math.tau))
    elif name == 'blossom':
        flush(rng.randint(2, 4), 1.6)
        d.counts['blossom'] += 1
    elif name == 'bins':
        d.against('bins and skips', A['bin_cluster' if rng.random() < 0.65 else 'skip'](seed()), x, z)
        if rng.random() < 0.6:
            put('rubbish bags', M.bin_bags, near(1.4))
        for _ in range(rng.randint(1, 3)):
            d.bag(*near(1.3))
        litter((1, 2, 13), 3)
        d.stain(x, z, 2, 1.8)
    elif name == 'refuse':
        put('rubbish bags', M.bin_bags, here)
        if rng.random() < 0.6:
            put('cartons', M.cardboard_boxes, near(1.8))
        for _ in range(rng.randint(1, 4)):
            d.bag(*near(1.4))
        if rng.random() < 0.3:
            small(M.broken_chair, near(2.0))
        litter((1, 1, 2, 3, 11), 5, 2.4)
        d.stain(x, z, 0, 3.0)
        weeds((2, 1), 2)
    elif name == 'crates':
        put('wooden crates', M.wooden_crates, here)
        if rng.random() < 0.5:
            put('cartons' if rng.random() < 0.5 else 'sacks', M.cardboard_boxes if rng.random() < 0.5 else M.sacks, near(2.0))
        litter((12, 3, 13), 3)
    elif name == 'pallets':
        if rng.random() < 0.65:
            put('pallet stacks', M.pallet_stack, here)
        else:
            d.against('pallets leaning', _leaning(seed()), x, z)
        if rng.random() < 0.4:
            put('wooden crates', M.wooden_crates, near(2.5))
        for _ in range(2):
            d.plank(*near(), M.TIMBER)
        litter((12, 12, 5), 3)
    elif name == 'drums':
        put('oil drums', M.oil_drums, here)
        d.stain(*near(1.0), 2, rng.uniform(1.4, 2.8))
        if rng.random() < 0.3:
            put('tyre piles', M.tyre_pile, near(2.5))
        litter((5, 12, 13), 2)
    elif name == 'garage':
        put('tyre piles', M.tyre_pile, here)
        if rng.random() < 0.6:
            put('jerrycans' if rng.random() < 0.5 else 'oil drums', M.jerrycans if rng.random() < 0.5 else M.oil_drums,
                near(1.8))
        small(M.buckets, near(1.8))
        d.stain(*near(1.0), 2, rng.uniform(2.0, 3.2))
        litter((5, 2, 13), 3)
        weeds((1, 4), 2)
    elif name == 'builders':
        put('blocks and bricks', M.cinder_blocks if rng.random() < 0.5 else M.brick_pile, here)
        if rng.random() < 0.6:
            put('plank piles', M.plank_pile, near(2.2))
        small(M.buckets, near(1.8))
        d.stain(x, z, 4, 2.6)
        litter((7, 6, 12), 3)
    elif name == 'household':
        put('gas bottles', M.gas_bottles, here)
        small(M.buckets, near(1.4))
        if rng.random() < 0.5:
            small(M.broken_chair, near(2.0))
        litter((0, 13, 11), 2)
        d.stain(x, z, 1, 1.6)
        weeds((2, 4, 5), 3)
    elif name == 'washing':
        line = A['washing'](seed())
        if not d.stand('washing lines', _posts_only(line), x, z, (f.away(x, z) or 0.0) + rng.uniform(-0.1, 0.1)):
            put('sacks', M.sacks, here)
        small(M.buckets, near(1.5))
        d.stain(x, z, 1, 1.8)
        weeds((0, 4, 5), 3)
    elif name == 'vendor':
        if d.counts['stalls and carts'] < MOST['stalls'] and rng.random() < 0.6:
            made = A[rng.choice(('produce_cart', 'produce_cart', 'umbrella_stall', 'stall_slope'))](seed())
            d.against('stalls and carts', made, x, z)
        else:
            put('wooden crates', M.wooden_crates, here)
        put('bottle crates', M.bottle_crates, near(2.0))
        litter((15, 0, 13, 3), 5, 2.2)
    elif name == 'cafe':
        put('bottle crates', M.bottle_crates, here)
        if rng.random() < 0.4:
            put('gas bottles', M.gas_bottles, near(1.6))
        litter((13, 0, 2), 3)
        d.stain(x, z, 7, 2.4)
    elif name == 'planters':
        for _ in range(rng.randint(2, 4)):
            px, pz = near(1.4)
            d.bush(px, pz, rng.uniform(0.45, 0.8))
        weeds((3, 5, 4), 4, 1.4)
        litter((4, 4, 13), 3)
    elif name == 'delivery':
        put('cartons', M.cardboard_boxes, here)
        if rng.random() < 0.6:
            put('bottle crates', M.bottle_crates, near(1.8))
        litter((3, 3, 0, 13), 4)
    elif name == 'sandbags':
        put('sandbag piles', M.sandbag_pile, here)
        put('ammunition', M.ammo_crates, near(2.6))
        small(M.dropped_kit, near(2.0))
        litter((14, 5, 13), 3)
        d.stain(x, z, 0, 3.0)
    elif name == 'ammo':
        put('ammunition', M.ammo_crates if rng.random() < 0.6 else M.ammo_cans, here)
        if rng.random() < 0.5:
            put('jerrycans', M.jerrycans, near(1.8))
        small(M.dropped_kit, near(2.0))
        litter((14, 3, 13), 3)
    elif name == 'barricade':
        d.stand('hedgehogs' if rng.random() < 0.6 else 'wire coils',
                (M.hedgehog if rng.random() < 0.6 else M.wire_coil)(seed()), x, z, rng.uniform(0, math.tau))
        put('sandbag piles', M.sandbag_pile, near(2.4))
        small(M.dropped_kit, near(2.2))
        d.stain(x, z, 5, 3.0)
        litter((14, 7, 5), 4, 2.4)
    elif name == 'camp':
        if rng.random() < 0.6:
            small(M.stretcher, near(1.0))
        put('sacks', M.sacks, here)
        put('jerrycans', M.jerrycans, near(2.0))
        litter((2, 14, 13), 4)
        d.stain(x, z, 5, 1.6)
    elif name == 'wood':
        d.against('wood piles', A['woodpile'](seed()), x, z)
        put('plank piles', M.plank_pile, near(2.0))
        litter((12, 8), 3)
        weeds((1, 4), 3)
    elif name == 'growth':
        for _ in range(rng.randint(1, 3)):
            d.bush(*near(1.4))
        weeds((0, 1, 2, 2, 4, 5), rng.randint(7, 13), 2.2)
        litter((9, 10, 4), 3, 2.0)
        d.stain(*near(), 3, rng.uniform(2.2, 4.0))
    elif name == 'rocks':
        if rng.random() < 0.55:
            d.stand('boulders', A['boulder'](seed(), size=rng.uniform(0.6, 1.1)), x, z, rng.uniform(0, math.tau))
        for _ in range(rng.randint(3, 7)):
            d.stone(*near(2.2))
        weeds((0, 4, 1), 5, 2.2)
        litter((5,), 2)
    elif name == 'deadfall':
        d.stand('logs and stumps', A['log' if rng.random() < 0.6 else 'stump'](seed()), x, z, rng.uniform(0, math.tau))
        weeds((6, 1, 2), 5)
        litter((4, 12), 4)
    elif name == 'farm':
        if rng.random() < 0.5:
            put('carts', A['produce_cart'], here)
        else:
            put('sacks', M.sacks, here)
        small(M.buckets, near(1.8))
        litter((8, 8, 15), 5, 2.4)
        d.stain(x, z, 6, 3.6)
    elif name == 'rubble':
        if rng.random() < 0.3:
            d.against('rubble heaps', A['rubble_pile'](seed(), radius=rng.uniform(0.8, 1.2), high=rng.uniform(0.45, 0.8)),
                      x, z)
        small(M.brick_rubble, near(1.2))
        if rng.random() < 0.5:
            small(M.scrap_sheets, near(2.0))
        litter((6, 7, 6, 12), 5, 2.4)
        d.plank(*near(), M.TIMBER)
        weeds((1, 6, 2), 3)
    elif name == 'wreck':
        if d.counts['wrecked cars'] < MOST['wrecks']:
            d.stand('wrecked cars', A['burnt_car'](seed()), x, z, (f.away(x, z) or 0.0) + math.pi / 2)
        d.stain(x, z, 5, 4.0)
        small(M.scrap_sheets, near(2.4))
        litter((7, 1, 2), 5, 2.6)
        weeds((1, 2), 4, 2.6)


def _leaning(rng):
    import urban_props_alley
    p = urban_props_alley.pallet_lean(rng)
    p.block(-0.75, 0.0, 0.75, 0.55, 0, 1.0)
    return p


def _posts_only(line):
    """A washing line that stops walkers only at its two posts."""
    line.solids = [geom.Solid(x, 0.0, 0.08, 0.08, 0, 2.0) for x in (-2.0, 2.0)]
    return line


# ====================================================================================================== the pass
def _pick(rng, weights):
    return rng.choices(list(weights), list(weights.values()))[0]


def entry_walks(d, layout, placed, wide=1.8, longest=45.0):
    """Concrete walks from each house's doors to the pavement, turning square corners, through whatever gap the
    yard wall leaves.  They are drawn only, and nothing that blocks may be put on them."""
    f = d.f
    step = 2                                            # path squares of 0.5 m
    blocked = (f.fat[0.65] | f.building | f.nothing)[::step, ::step]
    goal = f.paved[::step, ::step].copy()
    n = blocked.shape[0]
    cell = CELL * step
    world = lambda j, i: ((i * step + 0.5) * CELL - f.half, (j * step + 0.5) * CELL - f.half)
    moves = ((0, 1), (1, 0), (0, -1), (-1, 0))
    for item, p in zip(layout.get('place', []), placed):
        if not p.building:
            continue
        found = []
        for dx, dz, ox, oz in p.doors:
            sx, sz = dx + ox * 1.0, dz + oz * 1.0
            j0, i0 = (int((v + f.half) / cell) for v in (sz, sx))
            if not (0 <= j0 < n and 0 <= i0 < n) or blocked[j0, i0]:
                continue
            ahead = min(range(4), key=lambda k: -(moves[k][1] * ox + moves[k][0] * oz))
            start = (j0, i0, ahead)
            cost, back, queue = {start: 0.0}, {start: None}, [(0.0, start)]
            while queue:
                c, at = heapq.heappop(queue)
                j, i, way = at
                if c > cost[at] or c > longest:
                    continue
                if goal[j, i]:
                    path = []
                    while at:
                        path.append(world(at[0], at[1]))
                        at = back[at]
                    found.append((c, [(dx + ox * 0.1, dz + oz * 0.1)] + path[::-1]))
                    break
                for k, (mj, mi) in enumerate(moves):
                    to = (j + mj, i + mi, k)
                    if not (0 <= to[0] < n and 0 <= to[1] < n) or blocked[to[0], to[1]]:
                        continue
                    new = c + cell + (4.0 if k != way else 0.0)      # a turn costs: walks run straight
                    if new < cost.get(to, 1e9):
                        cost[to], back[to] = new, at
                        heapq.heappush(queue, (new, to))
        for _, path in sorted(found)[:2]:               # the front door and at most one more
            corners = [path[0]]
            for a, b, c in zip(path, path[1:], path[2:]):
                if abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) > 1e-6:
                    corners.append(b)
            corners.append(path[-1])
            for a, b in zip(corners, corners[1:]):
                long = math.dist(a, b)
                if long < 0.05:
                    continue
                ux, uz = (b[0] - a[0]) / long, (b[1] - a[1]) / long
                many = int(math.ceil((long + wide) / 1.6))
                piece = (long + wide) / many
                for k in range(many):                   # short slabs, so that they follow the ground
                    mid = -wide / 2 + piece * (k + 0.5)
                    x, z = a[0] + ux * mid, a[1] + uz * mid
                    d.quad(WALK, 'decal', (0, 0, piece / 2.0, wide / 2.0), x, z, piece, wide,
                           math.atan2(-uz, ux), 0.025 + 0.0015 * ((d.counts['entry walks'] * 3 + corners.index(a)) % 8))
                    for s in range(-2, 3):
                        f.disc(f.nosolid, x + ux * s * piece / 4, z + uz * s * piece / 4, wide / 2 + 0.2)
                        f.disc(f.paved, x + ux * s * piece / 4, z + uz * s * piece / 4, wide / 2)
            d.counts['entry walks'] += 1


def entry_pots(d, layout, placed):
    """Flower pots by each house door, at the house's corners and at the ends of yard walls (gateways), always
    against the masonry.  Only where d.stand finds they block no way."""
    f, rng = d.f, d.rng

    def pot(x, z, yaw, what):
        model = rng.choice((M.stone_urn, M.topiary)) if what == 'corner pots' else M.flower_pots
        return d.stand(what, model(random.Random(rng.randrange(1 << 30))), x, z, yaw)

    houses = [p for p in placed if p.building and p.footprint]
    for p in houses:
        for dx, dz, ox, oz in p.doors:
            for side in (-1, 1):                        # one each side of the door, a step further if in the way
                for along in (1.35, 1.8, 2.4):
                    if pot(dx - oz * side * along + ox * 0.35, dz + ox * side * along + oz * 0.35,
                           math.atan2(ox, oz), 'door pots'):
                        break
        x0, z0, x1, z1 = p.footprint
        for x, sx in ((x0, -1), (x1, 1)):
            for z, sz in ((z0, -1), (z1, 1)):
                for out in (0.35, 0.5):
                    if pot(x + sx * out, z + sz * out, 0.0, 'corner pots'):
                        break
    walls = []                                          # (end, end) of each wall piece
    for item in layout.get('place', []):
        if item['asset'] in ('compound_wall', 'low_wall'):
            o = item.get('options', {})
            half = o.get('length', 4.0 if item['asset'] == 'low_wall' else 8.0) / 2
            a = math.radians(item.get('yaw', 0))
            x, z = item['at'][:2]
            walls.append([(x + s * math.cos(a) * half, z - s * math.sin(a) * half) for s in (-1, 1)])
    done = []
    for k, ends in enumerate(walls):
        for end, other in (ends, ends[::-1]):
            if max(abs(end[0]), abs(end[1])) > f.half - 4 or any(math.dist(end, q) < 3.0 for q in done):
                continue
            if any(_near_wall(end, w) < 0.6 for j, w in enumerate(walls) if j != k):
                continue                                # the wall goes on, or turns: not a gateway
            ux, uz = (other[0] - end[0]), (other[1] - end[1])
            long = math.hypot(ux, uz) or 1.0
            ux, uz = ux / long, uz / long
            for side in (-1, 1):
                if pot(end[0] + ux * 0.6 - uz * side * 0.5, end[1] + uz * 0.6 + ux * side * 0.5,
                       math.atan2(-uz * side, ux * side), 'gate pots'):
                    done.append(end)


def _near_wall(p, wall):
    (ax, az), (bx, bz) = wall
    dx, dz = bx - ax, bz - az
    t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - az) * dz) / max(dx * dx + dz * dz, 1e-9)))
    return math.dist(p, (ax + dx * t, az + dz * t))


class Spots:
    """Random points among the squares of a mask, each at most once."""

    def __init__(self, field, mask, rng):
        j, i = np.nonzero(mask)
        order = list(range(len(j)))
        rng.shuffle(order)
        self.at = [(float(field.x[j[k], i[k]]), float(field.z[j[k], i[k]])) for k in order[:20000]]
        self.rng = rng

    def __bool__(self):
        return bool(self.at)

    def next(self):
        x, z = self.at.pop()
        return x + self.rng.uniform(-0.12, 0.12), z + self.rng.uniform(-0.12, 0.12)


def add(layout, ground, placed):
    """The pieces that dress this map's ground (none for an opted-out, small or ported map)."""
    amount = layout.get('clutter', True)
    if amount is False or not amount or layout.get('e5') or ground.half < 32:
        return []
    amount = 1.0 if amount is True else float(amount)
    style_name = style_of(layout)
    style = STYLES[style_name]
    rng = random.Random(zlib.crc32(layout.get('name', '').encode()) ^ layout.get('seed', 1))
    f = Field(layout, ground, placed)
    d = Dressing(f, rng)
    if style_name == 'affluent':
        f.strict = True
        entry_walks(d, layout, placed)
        if layout.get('grounds'):
            entry_pots(d, layout, placed)               # before the random clusters: these places first

    free = f.open & ~f.quiet
    area = float(f.open.sum()) * CELL * CELL / 1000.0                  # thousands of square metres
    count = lambda rate, most: int(min(rate * area * amount, most * max(amount, 1.0)))

    # where things gather
    wallbase = free & (f.wall > 0.2) & (f.wall < 0.9)
    blocked = (f.solid | f.building).astype(float)
    crowd = sum(np.roll(blocked, (a, b), (0, 1)) for a in (-6, -3, 0, 3, 6) for b in (-6, -3, 0, 3, 6)) / 25.0
    corner = free & (f.wall > 0.2) & (f.wall < 1.0) & (crowd > 0.42)
    edge = free & ~f.road & (np.roll(f.road, 4, 0) | np.roll(f.road, -4, 0) | np.roll(f.road, 4, 1) | np.roll(f.road, -4, 1))
    gutter = free & f.road & (np.roll(~f.road, 3, 0) | np.roll(~f.road, -3, 0) | np.roll(~f.road, 3, 1) | np.roll(~f.road, -3, 1))
    soil = free & ~f.paved
    wide_open = free & (f.wall > 2.0) & ~f.road
    anywhere = free

    spots = {name: Spots(f, mask, rng) for name, mask in (
        ('corner', corner), ('wall', wallbase), ('edge', edge | gutter), ('soil', soil), ('open', wide_open),
        ('any', anywhere), ('yard', free & (f.wall > 0.5) & (f.wall < 2.5) & ~f.road))}

    def somewhere(wanted):
        """A point from one of the named sorts of place, by weight."""
        for _ in range(6):
            name = _pick(rng, wanted)
            if spots[name]:
                return spots[name].next()
        return spots['any'].next() if spots['any'] else None

    # clusters of things first, so that the blocking ones get the best places
    for _ in range(count(style['clusters'], style.get('most', MOST['clusters']))):
        if d.charts > MOST['charts'] * 0.62:
            break
        theme = _pick(rng, style['themes'])
        where = {'corner': 5, 'wall': 3, 'yard': 1}
        if f.strict and theme in ('pots', 'urns', 'topiary'):
            where = {'corner': 6, 'wall': 1}
        if theme in ('growth', 'rocks', 'deadfall', 'farm'):
            where = {'soil': 3, 'corner': 2, 'open': 2, 'wall': 1}
        elif theme == 'wreck':
            where = {'open': 1, 'yard': 2}
        for _ in range(4):
            at = somewhere(where)
            before = len(d.pieces)
            if at is None:
                break
            x, z = at
            if not f.is_open(x, z, 0.2):
                continue
            _theme(d, theme, x, z)
            break
        d.counts['clusters'] += 1

    def budget():
        return d.charts < MOST['charts']

    # a well-kept quarter grows hedges: straight rows out in the gardens, a few stretches long
    if style_name == 'affluent':
        gardens = Spots(f, free & (f.wall > 1.8) & ~f.road & ~f.paved, rng)
        rows = count(2.5, 45)
        for _ in range(rows * 6):
            if rows <= 0 or not gardens or d.charts > MOST['charts'] * 0.8:
                break
            x, z = gardens.next()
            yaw = rng.choice((0.0, math.pi / 2))
            dx, dz = math.cos(yaw), -math.sin(yaw)
            laid = 0
            for k in range(rng.randint(3, 6)):
                px, pz = x + dx * 2.0 * k, z + dz * 2.0 * k
                if not f.is_open(px, pz, 0.3) or f.paved[f.cells(px, pz)]:
                    break
                if not d.stand('hedge rows (stretches)', M.hedge_row(rng), px, pz, yaw):
                    break
                laid += 1
            rows -= laid >= 3

    # stains and patches of ground cover
    for _ in range(count(sum(style['stains'].values()), MOST['stains'])):
        at = somewhere({'any': 3, 'open': 2, 'wall': 1})
        if at and budget():
            d.stain(*at, _pick(rng, style['stains']))
    # grass and weeds: in runs along wall bases and road edges, in patches on bare soil
    total = count(style['weeds'] * (1.0 if not f.grassy else 1.4), MOST['tufts'])
    while total > 0 and budget():
        at = somewhere({'wall': 5, 'corner': 3, 'edge': 2, 'soil': 3})
        if not at:
            break
        x, z = at
        run = rng.randint(2, 6)
        along = (f.away(x, z) or rng.uniform(0, math.tau)) + math.pi / 2
        for k in range(run):
            step = (k - run / 2) * rng.uniform(0.25, 0.6)
            px = x + math.sin(along) * step + rng.uniform(-0.12, 0.12)
            pz = z + math.cos(along) * step + rng.uniform(-0.12, 0.12)
            j, i = f.cells(px, pz)
            if f.road[j, i] or (f.paved[j, i] and f.wall[j, i] > 0.7 and rng.random() < 0.8):
                continue
            d.tuft(px, pz, _pick(rng, style['tufts']), rng.uniform(0.2, 0.5 if f.paved[j, i] else 0.7))
        total -= run
    for _ in range(count(style['patches'], 110)):               # whole patches of long grass on open soil
        at = somewhere({'soil': 3, 'open': 1})
        if at and budget():
            x, z = at
            j, i = f.cells(x, z)
            if f.paved[j, i] or f.road[j, i]:
                continue
            d.stain(x, z, 3, rng.uniform(2.0, 4.0))
            kind = _pick(rng, style['tufts'])
            for _ in range(rng.randint(3, 7)):
                px, pz = x + rng.gauss(0, 0.7), z + rng.gauss(0, 0.7)
                if not f.paved[f.cells(px, pz)]:
                    d.tuft(px, pz, kind)
    for _ in range(count(style['bushes'], MOST['bushes'])):
        at = somewhere({'corner': 3, 'wall': 2, 'soil': 2})
        if at:
            j, i = f.cells(*at)
            if not f.paved[j, i] and not f.nosolid[j, i] and budget():
                d.bush(*at)
    for _ in range(count(style['stones'], MOST['stones'])):
        at = somewhere({'soil': 3, 'edge': 2, 'wall': 1})
        if at and budget():
            for _ in range(rng.randint(1, 4)):
                d.stone(at[0] + rng.gauss(0, 0.4), at[1] + rng.gauss(0, 0.4))
    # litter: thickest along wall bases, in corners and gutters, thin in the open
    for share, where, rate in (('wall', {'wall': 3, 'corner': 3, 'edge': 2}, style['wall']),
                               ('open', {'any': 3, 'open': 2}, style['flats'] - style['wall'])):
        for _ in range(count(rate, MOST['flats'] * (0.4 if share == 'wall' else 0.6))):
            at = somewhere(where)
            if not at or not budget():
                continue
            d.litter(*at, _pick(rng, style['litter']), rng.uniform(0.7, 1.3) if share == 'wall' else None)

    pieces = [p for p in [d.flat] + d.pieces if p.meshes]
    for p in pieces:
        p.clutter = True
    tris = sum(len(m.faces) for p in pieces for m in p.meshes.values())
    print('clutter (%s): %d triangles, about %d light-map charts, %d things that block; %s' % (
        style_name, tris, d.charts, len(d.pieces),
        ', '.join('%s %d' % (k, v) for k, v in sorted(d.counts.items()) if v)))
    return pieces
