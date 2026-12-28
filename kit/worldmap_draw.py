"""Paint a strategic world map in the style of the game's own: a dim satellite picture with hill shading.

Everything comes from the world table (docs/WORLDMAP.md) and its seed.  No game art is read or copied.
World units are the game's: 0..500, x east, y SOUTH.  The picture is 2048 pixels square like the game's own, or any larger multiple of four (4096 for a 4K set-up): the
land is painted at 2048 and scaled, and the fine grain, roads, towns, frontiers and names are drawn at full size.
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SIZE = 2048
WORLD = 500.0
PX = SIZE / WORLD


# ------------------------------------------------------------ noise and lines
class Noise:
    def __init__(self, seed):
        self.rng = np.random.default_rng(seed)

    def value(self, cells, size=SIZE):
        """Smooth noise 0..1 with `cells` features across the picture."""
        small = self.rng.random((int(cells) + 3, int(cells) + 3)).astype(np.float32)
        big = Image.fromarray(small, 'F').resize((size + size // 2,) * 2, Image.BICUBIC)
        off = self.rng.integers(0, size // 2, 2)
        return np.clip(np.asarray(big, np.float32)[off[0]:off[0] + size, off[1]:off[1] + size], 0, 1)

    def fbm(self, cells, octaves=5, gain=0.55, size=SIZE):
        total, amp, norm = np.zeros((size, size), np.float32), 1.0, 0.0
        for k in range(octaves):
            total += amp * self.value(min(cells * 2 ** k, size // 2), size)
            norm += amp
            amp *= gain
        return total / norm


def stretch(a, lo=2, hi=98):
    p, q = np.percentile(a[::7, ::7], (lo, hi))
    return np.clip((a - p) / max(q - p, 1e-6), 0, 1)


def wiggle(points, seed, rough=0.16, step=3.0):
    """A natural-looking path through the given world points: midpoint displacement down to `step` units."""
    rng = np.random.default_rng(seed)
    out = [tuple(map(float, points[0]))]

    def split(a, b):
        d = math.dist(a, b)
        if d <= step:
            out.append(b)
            return
        nx, ny = -(b[1] - a[1]) / d, (b[0] - a[0]) / d
        k = rng.uniform(-rough, rough) * d * min(1.0, 18.0 / d)
        m = ((a[0] + b[0]) / 2 + nx * k, (a[1] + b[1]) / 2 + ny * k)
        split(a, m)
        split(m, b)

    for a, b in zip(points, points[1:]):
        split(out[-1], tuple(map(float, b)))
    return out


def paths(table):
    """The wiggled lines, shared by the picture and the travel graph."""
    seed = table.get('seed', 1) * 1000
    out = {}
    for n, (key, rough) in enumerate((('rivers', .30), ('roads', .13), ('tracks', .22), ('rail', .05), ('ferries', .06))):
        lines = []
        for i, item in enumerate(table.get(key, [])):
            pts = item['points'] if isinstance(item, dict) else item
            # seeded by the line's own ends, so that reordering the table does not move roads
            s = seed + n * 997 + int(pts[0][0] * 31 + pts[0][1] * 17 + pts[-1][0] * 7 + pts[-1][1] * 3) % 100003
            lines.append(wiggle(pts, abs(s), rough, 2.5))
        out[key] = lines
    return out


def _px(line, px=PX):
    return [(x * px, y * px) for x, y in line]


def polygon_mask(polys, noise, warp=9.0, size=SIZE):
    """Polygons (world units) as a 0/1 mask with a ragged edge."""
    im = Image.new('L', (size, size), 0)
    draw = ImageDraw.Draw(im)
    for poly in polys:
        draw.polygon([(x * size / WORLD, y * size / WORLD) for x, y in poly], fill=255)
    a = np.asarray(im)
    y, x = np.mgrid[0:size, 0:size]
    for cells, amp in ((13, warp * 2.0), (38, warp * 1.25), (110, warp * .55), (320, warp * .22)):
        x = x + ((noise.value(cells, size) - .5) * 2 * amp * size / SIZE).astype(np.int32)
        y = y + ((noise.value(cells, size) - .5) * 2 * amp * size / SIZE).astype(np.int32)
    return a[np.clip(y, 0, size - 1), np.clip(x, 0, size - 1)] > 127


def blur(mask, radius):
    im = Image.fromarray((np.clip(mask, 0, 1) * 255).astype(np.uint8), 'L').filter(ImageFilter.GaussianBlur(radius))
    return np.asarray(im, np.float32) / 255


def soften(a):
    """3 x 3 mean of a float array (PIL cannot blur float pictures)."""
    p = np.pad(a, 1, mode='edge')
    p = (p[:-2] + p[1:-1] + p[2:]) / 3
    return (p[:, :-2] + p[:, 1:-1] + p[:, 2:]) / 3


def line_mask(lines, width, size=SIZE):
    im = Image.new('L', (size, size), 0)
    draw = ImageDraw.Draw(im)
    for line in lines:
        draw.line([(x * size / WORLD, y * size / WORLD) for x, y in line], fill=255,
                  width=max(1, int(round(width))), joint='curve')
    return np.asarray(im, np.float32) / 255


# ------------------------------------------------------------ the land
def ridges(noise, octaves):
    """Ridged multifractal with bent co-ordinates: sharp crests with side spurs, not round hills."""
    y, x = np.mgrid[0:SIZE, 0:SIZE]
    total, weight, amp, norm = np.zeros((SIZE, SIZE), np.float32), 1.0, 1.0, 0.0
    bend = ((noise.fbm(16, 3) - .5) * 100).astype(np.int32), ((noise.fbm(16, 3) - .5) * 100).astype(np.int32)
    xi, yi = np.clip(x + bend[0], 0, SIZE - 1), np.clip(y + bend[1], 0, SIZE - 1)
    for cells in octaves:
        v = (1.0 - np.abs(noise.value(cells)[yi, xi] * 2 - 1)) ** 1.7
        total += amp * v * weight
        weight = np.clip(v * 1.8, .15, 1.0)
        norm += amp
        amp *= .66
    return stretch(total / norm, 1, 99.3)


def terrain(table):
    """Water mask, height (0..1), mountain weight and the wiggled lines: what both outputs are built from."""
    noise = Noise(table.get('seed', 1))
    lines = paths(table)
    sea = polygon_mask(table.get('sea', []), noise)
    islands = polygon_mask(table.get('islands', []), noise, 17.0)
    sea &= ~islands
    lakes = polygon_mask([lake['points'] for lake in table.get('lakes', [])], noise, 7.0)
    rivers = np.zeros((SIZE, SIZE), np.float32)
    for item, line in zip(table.get('rivers', []), lines['rivers']):
        w = item.get('width', 2.0) * PX
        n = len(line)
        for k, part in enumerate((line[:n // 3 + 1], line[n // 3:2 * n // 3 + 1], line[2 * n // 3:])):
            if len(part) > 1:                                     # narrow at the source, wide at the mouth
                rivers = np.maximum(rivers, line_mask([part], w * (.4, .65, .95)[k]))

    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32) / PX
    wx = (noise.fbm(14, 5, .65) - .5) * 90
    wy = (noise.fbm(14, 5, .65) - .5) * 90
    mass = np.zeros((SIZE, SIZE), np.float32)
    for x, y, r, h in table.get('mountains', []):
        d = np.hypot(xx + wx - x, yy + wy - y) / r
        mass = np.maximum(mass, h * np.clip(1.15 - d, 0, 1) ** .8)
    mass = np.clip(mass, 0, 1)
    ridged = ridges(noise, (22, 47, 99, 210, 430))
    foot = np.clip(mass * 1.6, 0, 1)
    land_low = 1.0 - blur((sea | lakes).astype(np.float32), 30)
    height = mass ** .9 * (.22 + .95 * ridged) + (ridges(noise, (26, 55, 120)) - .5) * (.07 + .05 * foot) * land_low
    height -= blur(rivers, 9) * .05
    height = np.where(sea, 0.0, height * np.clip(land_low * 1.6 - .4, 0, 1))
    return {'noise': noise, 'lines': lines, 'sea': sea, 'lakes': lakes, 'rivers': rivers,
            'height': height.astype(np.float32), 'mass': mass, 'xx': xx, 'yy': yy}


def normals(t, strength=55.0):
    """The game's normal map: R east-facing, G north-facing, B up."""
    h = soften(t['height'])
    dy, dx = np.gradient(h)
    n = np.dstack((-dx * strength, dy * strength, np.ones_like(h)))
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    rgb = n * 127.5 + 127.5
    water = t['sea'] | t['lakes']
    rgb[water] = (128, 128, 255)
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), 'RGB')


def _mix(img, colour, weight):
    w = np.clip(weight, 0, 1)[..., None]
    img *= 1 - w
    img += w * np.asarray(colour, np.float32)


def _ground(t, table):
    noise, xx, yy = t['noise'], t['xx'], t['yy']
    img = np.empty((SIZE, SIZE, 3), np.float32)
    img[:] = (66, 82, 34)
    dry = stretch(noise.fbm(5, 4))
    west = np.clip((190 - xx) / 140, 0, 1)
    _mix(img, (42, 60, 24), stretch(noise.fbm(11, 6, .6)) * 1.25 - .25)          # dense forest
    _mix(img, (110, 116, 44), stretch(noise.fbm(18, 6, .62)) * 1.7 - .9)           # open scrub
    _mix(img, (136, 112, 66), (dry * .7 + west * .75) * stretch(noise.fbm(26, 5, .62)) * 1.7 - .55)   # dry soil

    # cultivation: small irregular plots, thickest round towns, roads and the named farm districts
    zone = np.zeros((SIZE, SIZE), np.float32)
    for x, y, r in table.get('fields', []):
        zone = np.maximum(zone, np.clip(1.4 - np.hypot(xx - x, yy - y) / r, 0, 1))
    for town in table.get('towns', []):
        x, y = town['at']
        zone = np.maximum(zone, np.clip(1.3 - np.hypot(xx - x, yy - y) / (town.get('radius', 8) * 3.2), 0, 1))
    roadside = blur(line_mask(t['lines']['roads'], 5 * PX), 26)
    zone = np.clip(zone * 1.1 + roadside * .9 + stretch(noise.fbm(8, 3)) * .8 - .35, 0, 1) * np.clip(1 - t['mass'] * 2.2, 0, 1)
    y, x = np.mgrid[0:SIZE, 0:SIZE]
    xi = np.clip(x + ((noise.fbm(90, 3) - .5) * 40).astype(np.int32), 0, SIZE - 1)
    yi = np.clip(y + ((noise.fbm(90, 3) - .5) * 40).astype(np.int32), 0, SIZE - 1)
    for colour, cells, level, strength in (((142, 134, 52), 95, .62, .85), ((150, 116, 68), 120, .66, .80),
                                           ((104, 122, 40), 70, .60, .75), ((172, 156, 98), 160, .72, .70),
                                           ((44, 62, 26), 130, .66, .70)):
        plot = np.clip((noise.fbm(cells, 3, .5)[yi, xi] - level) * 14, 0, 1)
        _mix(img, colour, plot * strength * np.clip(zone * 1.5 + .22, 0, 1))
    return img


def diffuse(table, t=None, size=SIZE):
    t = t or terrain(table)
    noise, xx, yy = t['noise'], t['xx'], t['yy']
    h, mass, sea, lakes = t['height'], t['mass'], t['sea'], t['lakes']
    img = _ground(t, table)

    # river valleys are greener and lighter
    valley = blur(t['rivers'], 22)
    _mix(img, (128, 138, 50), valley * 2.6 * stretch(noise.fbm(60, 4)))
    bare = np.clip((noise.fbm(34, 6, .65) - .60) * 7, 0, 1) * stretch(noise.fbm(7, 3))
    _mix(img, (168, 140, 92), bare * .8)
    # mountains: dark forested flanks, brown shoulders, pale rock on the highest ridges
    _mix(img, (52, 58, 28), np.clip(mass * 1.8 - .25, 0, .7))
    _mix(img, (150, 128, 82), np.clip((h - .22) * 2.6, 0, 1) * stretch(noise.fbm(55, 5, .65)) * 1.25)
    _mix(img, (196, 182, 142), np.clip((h - .55) * 3.0, 0, 1) * stretch(noise.fbm(130, 4)))

    # satellite grain: tree clumps and ground mottle
    grain = (noise.value(520) - .5) * .55 + (noise.value(1024) - .5) * .40 + (noise.fbm(150, 3) - .5) * .5
    img *= (1.0 + grain * .62)[..., None]
    tint = noise.fbm(40, 4) - .5
    img[..., 0] *= 1 + tint * .34
    img[..., 2] *= 1 - tint * .12

    # baked light from the north-west, as in the game's picture
    dy, dx = np.gradient(soften(h))
    nz = 1.0 / np.sqrt(1.0 + (dx * 120) ** 2 + (dy * 120) ** 2)
    light = (.55 * dx * 120 + .55 * dy * 120 + .62) * nz
    light = np.where(h > 0, light / .62, 1.0)
    img *= np.clip(1.0 + (light - 1.0) * np.where(light > 1, .66, .72), .28, 1.75)[..., None]
    # cast shadow: ground that lies south-east of something much higher
    cast = np.zeros_like(h)
    for step in (8, 18, 32):
        shifted = np.zeros_like(h)
        shifted[step:, step:] = h[:-step, :-step]
        cast = np.maximum(cast, shifted - h - step * .0032)
    img *= (1 - np.clip(blur(np.clip(cast * 3, 0, 1), 2), 0, .40))[..., None]
    # soft cloud-shadow patches and haze
    img *= (.86 + .28 * noise.fbm(6, 3))[..., None]
    _mix(img, (128, 122, 92), np.clip(stretch(noise.fbm(9, 4)) - .72, 0, 1) * 1.1)

    _water(img, t)
    out = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), 'RGB')
    if size != SIZE:
        out = out.resize((size, size), Image.LANCZOS)
        fine = np.asarray(out, np.float32)
        grain = (noise.value(size // 2, size) - .5) * .30
        fine = fine * (1.0 + grain[..., None])
        out = Image.fromarray(np.clip(fine, 0, 255).astype(np.uint8), 'RGB')
    _lines(out, t, table)
    _towns(out, t, table)
    _borders(out, t, table)
    _labels(out, table)
    return out.filter(ImageFilter.UnsharpMask(1.2, 45, 2))


def _water(img, t):
    noise, sea, lakes = t['noise'], t['sea'], t['lakes']
    land = (~sea).astype(np.float32)
    shelf = .35 + 1.4 * stretch(noise.fbm(11, 3))              # shallows are broad here, narrow there
    near = np.clip(blur(land, 10) * (.6 + .5 * shelf), 0, 1)
    wide = np.clip(blur(land, 38) * shelf, 0, 1)
    swell = noise.fbm(9, 5)
    deep = np.empty_like(img)
    deep[:] = (20, 15, 40)
    deep *= (.82 + .36 * swell)[..., None]
    _mix(deep, (22, 40, 70), wide * 2.3 - .12)
    _mix(deep, (30, 88, 118), blur(land, 20) * (1.6 + 1.6 * shelf) - .22)
    _mix(deep, (70, 138, 140), near * 2.6 - .25)
    _mix(deep, (136, 156, 112), near * 3.4 - 1.35)
    deep *= (.92 + .16 * noise.fbm(70, 4))[..., None]
    img[sea] = deep[sea]
    # sand and pale scrub along the shore
    shore = blur(sea.astype(np.float32), 7) * (~sea)
    _mix(img, (170, 152, 104), shore * 3.4 * np.clip(stretch(noise.fbm(45, 4)) * 1.6 - .2, 0, 1))
    fresh = np.maximum(t['rivers'], lakes.astype(np.float32)) * (~sea)
    bank = blur(fresh, 3)
    _mix(img, (60, 66, 34), bank * 1.6 * (1 - fresh))
    ink = np.empty_like(img)
    ink[:] = (16, 22, 26)
    ink *= (.8 + .5 * noise.fbm(40, 3))[..., None]
    soft = blur(fresh, .8)
    img += np.clip(soft * 1.15, 0, 1)[..., None] * (ink - img)


def _lines(out, t, table):
    lines, noise = t['lines'], t['noise']
    size = out.width
    k, px = size / SIZE, size / WORLD
    base = np.asarray(out, np.float32).copy()

    def lay(mask, colour, alpha):
        w = (mask * alpha)[..., None]
        base[:] = base * (1 - w) + w * np.asarray(colour, np.float32)

    speck = .72 + .55 * noise.value(400, size)
    paved = line_mask(lines['roads'], 4.0 * k, size)
    lay(blur(line_mask(lines['roads'], 9 * k, size), 2.0 * k), (96, 82, 48), .45)           # cleared verge
    lay(blur(paved, .7 * k), (188, 158, 96), np.clip(.95 * speck, 0, 1))
    lay(blur(line_mask(lines['tracks'], 2.0 * k, size), .6 * k), (150, 124, 76), np.clip(.78 * speck - .05, 0, 1))
    rail = line_mask(lines['rail'], 2.0 * k, size)
    lay(blur(rail, .5 * k), (30, 26, 22), .8)
    ties = Image.new('L', (size, size), 0)
    draw = ImageDraw.Draw(ties)
    for line in lines['rail']:
        pts = _px(line, px)
        run = 0.0
        for a, b in zip(pts, pts[1:]):
            d = math.dist(a, b)
            while run < d:
                x, y = a[0] + (b[0] - a[0]) * run / d, a[1] + (b[1] - a[1]) * run / d
                nx, ny = -(b[1] - a[1]) / d * 4 * k, (b[0] - a[0]) / d * 4 * k
                draw.line([(x - nx, y - ny), (x + nx, y + ny)], fill=255, width=max(1, int(2 * k)))
                run += 9 * k
            run -= d
    lay(np.asarray(ties, np.float32) / 255, (130, 118, 94), .45)
    ferry = Image.new('L', (size, size), 0)
    draw = ImageDraw.Draw(ferry)
    for line in lines['ferries']:
        pts = _px(line, px)
        run = 0.0
        for a, b in zip(pts, pts[1:]):
            d = math.dist(a, b)
            while run < d:
                x, y = a[0] + (b[0] - a[0]) * run / d, a[1] + (b[1] - a[1]) * run / d
                draw.ellipse([x - 1.4 * k, y - 1.4 * k, x + 1.4 * k, y + 1.4 * k], fill=255)
                run += 15 * k
            run -= d
    lay(np.asarray(ferry, np.float32) / 255, (120, 152, 166), .45)
    out.paste(Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), 'RGB'))


class _Scaled:
    """Draw in 2048-picture co-ordinates on a picture of any size."""

    def __init__(self, out):
        self.d, self.k = ImageDraw.Draw(out, 'RGBA'), out.width / SIZE

    def polygon(self, pts, fill):
        self.d.polygon([(x * self.k, y * self.k) for x, y in pts], fill=fill)

    def rectangle(self, box, fill):
        self.d.rectangle([v * self.k for v in box], fill=fill)


def _towns(out, t, table):
    rng = np.random.default_rng(table.get('seed', 1) + 11)
    draw = _Scaled(out)
    wet = t['sea'] | t['lakes'] | (t['rivers'] > .5)
    roofs = [(136, 134, 128), (158, 156, 154), (112, 108, 104), (136, 100, 82), (182, 178, 168), (98, 96, 96)]
    for town in table.get('towns', []):
        cx, cy = town['at'][0] * PX, town['at'][1] * PX
        r = town.get('radius', 8) * PX
        a = rng.uniform(-.55, .55)
        ca, sa = math.cos(a), math.sin(a)

        def turn(u, v):
            return (cx + u * ca - v * sa, cy + u * sa + v * ca)

        lobes = [(k * .42 * r, rng.uniform(-.3, .3) * r, rng.uniform(.30, .55) * r) for k in (-2, -1, 1, 2)]
        lobes.append((0, 0, r * .72))                        # towns here straggle along one axis

        def inside(u, v):
            return any((u - x) ** 2 + (v - y) ** 2 < q * q for x, y, q in lobes)

        step = 5.6
        span = int(r * 1.5 / step)
        cells = [(i * step, j * step) for i in range(-span, span) for j in range(-span, span)]
        for u, v in cells:                                  # worn ground under the streets
            x, y = turn(u, v)
            if inside(u, v) and 0 <= x < SIZE and 0 <= y < SIZE and not wet[int(y), int(x)]:
                draw.polygon([turn(u - 3, v - 3), turn(u + 3, v - 3), turn(u + 3, v + 3), turn(u - 3, v + 3)],
                             fill=(112, 106, 86, 105))
        for u, v in cells:
            u += rng.uniform(-1.6, 1.6)
            v += rng.uniform(-1.6, 1.6)
            x, y = turn(u, v)
            if not inside(u, v) or not (0 <= x < SIZE and 0 <= y < SIZE) or wet[int(y), int(x)] or rng.random() < .24:
                continue
            if int(u / step) % 4 == 0 and rng.random() < .8:     # an avenue
                continue
            w, h = rng.uniform(1.0, 2.1), rng.uniform(.9, 1.9)
            colour = roofs[int(rng.integers(len(roofs)))]
            draw.polygon([turn(u - w + 1.6, v - h + 1.6), turn(u + w + 1.6, v - h + 1.6),
                          turn(u + w + 1.6, v + h + 1.6), turn(u - w + 1.6, v + h + 1.6)], fill=(24, 22, 18, 170))
            draw.polygon([turn(u - w, v - h), turn(u + w, v - h), turn(u + w, v + h), turn(u - w, v + h)],
                         fill=colour + (215,))
        for _ in range(int(r * 1.6)):                       # outlying houses
            ang, rad = rng.uniform(0, 6.283), r * rng.uniform(1.0, 2.0)
            x, y = cx + math.cos(ang) * rad, cy + math.sin(ang) * rad
            if 2 <= x < SIZE - 3 and 2 <= y < SIZE - 3 and not wet[int(y), int(x)]:
                draw.rectangle([x, y, x + 1, y + 1], fill=(160, 152, 136, 170))


def _rope(draw, pts, shadow, k):
    """The game draws frontiers as a twisted orange cord."""
    draw.line([(x + 3 * k, y + 4 * k) for x, y in pts], fill=(0, 0, 0, shadow), width=int(7 * k), joint='curve')
    draw.line(pts, fill=(52, 24, 12, 255), width=int(7 * k), joint='curve')
    run = 0.0
    for a, b in zip(pts, pts[1:]):
        d = math.dist(a, b)
        if not d:
            continue
        ux, uy = (b[0] - a[0]) / d, (b[1] - a[1]) / d
        while run < d:
            x, y = a[0] + ux * run, a[1] + uy * run
            dx, dy = (ux - uy) * 2.4 * k, (uy + ux) * 2.4 * k
            draw.line([(x - dx, y - dy), (x + dx, y + dy)], fill=(196, 112, 62, 255), width=int(2 * k))
            run += 5.0 * k
        run -= d


def _borders(out, t, table):
    draw = ImageDraw.Draw(out, 'RGBA')
    for n, border in enumerate(table.get('borders', [])):
        line = wiggle(border['points'], table.get('seed', 1) * 77 + n, .12, 3.0)
        _rope(draw, _px(line, out.width / WORLD), 110, out.width / SIZE)


def _font(size):
    for name in ('constanb.ttf', 'BOOKOSB.TTF', 'pala.ttf', 'georgiab.ttf', 'DejaVuSerif-Bold.ttf'):
        for path in (os.path.join(os.environ.get('WINDIR', 'C:/Windows'), 'Fonts', name), name):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                pass
    return ImageFont.load_default(size)


def _labels(out, table):
    k, px = out.width / SIZE, out.width / WORLD
    for label in table.get('labels', []):
        size = int(label.get('size', 16) * px * .93)
        font = _font(size)
        gap = label.get('spacing', 6) * px
        widths = [font.getlength(c) for c in label['text']]
        total = sum(widths) + gap * (len(widths) - 1)
        layer = Image.new('RGBA', (int(total + 40 * k), size * 2), (0, 0, 0, 0))
        draw = ImageDraw.Draw(layer)
        water = label.get('water')
        fill = (70, 118, 140, 200) if water else (132, 104, 58, 235)
        x = 16.0 * k
        for c, w in zip(label['text'], widths):
            if not water:
                draw.text((x + 5 * k, 16 * k), c, font=font, fill=(10, 8, 4, 190))
                draw.text((x, 10 * k), c, font=font, fill=(38, 28, 14, 255), stroke_width=int(3 * k),
                          stroke_fill=(38, 28, 14, 255))
            draw.text((x, 10 * k), c, font=font, fill=fill)
            x += w + gap
        layer = layer.rotate(label.get('angle', 3), Image.BICUBIC, expand=True)
        cx, cy = label['at'][0] * px, label['at'][1] * px
        out.paste(layer, (int(cx - layer.width / 2), int(cy - layer.height / 2)), layer)


# ------------------------------------------------------------ the other pictures
def fog(table, t):
    """FOW_Initial: clear (alpha 0) round roads and towns, black (alpha 255) elsewhere."""
    size = 256
    if table.get('fog') == 'open':
        return Image.new('RGBA', (size, size), (255, 255, 255, 0))
    seen = line_mask(t['lines']['roads'], 34 * size / WORLD, size)
    draw = Image.fromarray((seen * 255).astype(np.uint8), 'L')
    d = ImageDraw.Draw(draw)
    spots = [(p['at'], 18) for p in table.get('places', [])]
    spots += [(town['at'], town.get('radius', 8) + 20) for town in table.get('towns', [])]
    for (x, y), r in spots:
        d.ellipse([(x - r) * size / WORLD, (y - r) * size / WORLD, (x + r) * size / WORLD, (y + r) * size / WORLD],
                  fill=255)
    soft = np.asarray(draw.filter(ImageFilter.GaussianBlur(5)), np.float32) / 255
    soft = np.clip(soft * 1.4, 0, 1)
    v = (soft * 255).astype(np.uint8)
    return Image.fromarray(np.dstack((v, v, v, 255 - v)), 'RGBA')


def paper(table, t):
    """The loading screen: a creased paper political map of the same country (790 x 687)."""
    w, h = 790, 687
    noise = Noise(table.get('seed', 1) + 3)
    wood = np.empty((h, w, 3), np.float32)
    grain = np.asarray(Image.fromarray(noise.value(60, 800)[::9, :].copy(), 'F').resize((w, h), Image.BICUBIC))
    wood[:] = (52, 34, 20)
    wood *= (.7 + .7 * grain)[..., None]
    img = Image.fromarray(np.clip(wood, 0, 255).astype(np.uint8), 'RGB')
    s = 640 / WORLD
    sheet = np.empty((660, 660, 3), np.float32)
    sheet[:] = (176, 150, 118)
    sheet *= (.86 + .28 * noise.fbm(9, 5, .6, 660))[..., None]
    sea = Image.fromarray((t['sea'] * 255).astype(np.uint8), 'L').resize((640, 640), Image.BILINEAR)
    mask = np.zeros((660, 660), np.float32)
    mask[10:650, 10:650] = np.asarray(sea, np.float32) / 255
    _mix(sheet, (128, 126, 118), mask * .8)
    page = Image.fromarray(np.clip(sheet, 0, 255).astype(np.uint8), 'RGB')
    d = ImageDraw.Draw(page)

    def p(line):
        return [(10 + x * s, 10 + y * s) for x, y in line]

    ink = (70, 48, 30)
    for k in range(0, 660, 110):
        d.line([(k + 30, 0), (k + 30, 660)], fill=(150, 126, 98), width=1)
        d.line([(0, k + 30), (660, k + 30)], fill=(150, 126, 98), width=1)
    for line in t['lines']['rivers']:
        d.line(p(line), fill=(92, 92, 96), width=2, joint='curve')
    for line in t['lines']['roads']:
        d.line(p(line), fill=ink, width=2, joint='curve')
    for border in table.get('borders', []):
        d.line(p(border['points']), fill=(60, 30, 18), width=4, joint='curve')
    for town in table.get('towns', []):
        x, y = p([town['at']])[0]
        big = town.get('radius', 8) >= 12
        d.ellipse([x - (8 if big else 3), y - (8 if big else 3), x + (8 if big else 3), y + (8 if big else 3)], fill=ink)
        text = town['name']
        font = _font(19 if big else 13)
        tx = min(x + 9, 646 - font.getlength(text))
        d.text((tx, y - 14), text, font=font, fill=ink)
    d.rectangle([14, 14, 646, 646], outline=ink, width=2)
    d.rectangle([22, 22, 300, 70], fill=(184, 160, 128), outline=ink, width=1)
    d.text((32, 30), table.get('title', table['name']).upper(), font=_font(30), fill=ink)
    img.paste(Image.new('RGB', (660, 660), (8, 5, 2)), (82, 20))
    page = page.rotate(2.0, Image.BICUBIC, expand=True, fillcolor=(0, 0, 0))
    alpha = Image.new('L', (660, 660), 255).rotate(2.0, Image.BICUBIC, expand=True)
    img.paste(page, (62, 2), alpha)
    return img
