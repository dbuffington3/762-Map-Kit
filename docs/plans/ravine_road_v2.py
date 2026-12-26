"""Tactical plan of Ravine Road, version 2 (a design drawing, not a build input).  Needs Pillow."""
import math, os, random
from PIL import Image, ImageDraw, ImageFont

S, M = 7, 40                                    # pixels per metre, margin
W = 200 * S + 2 * M
img = Image.new('RGB', (W + 470, W), (245, 242, 232))
d = ImageDraw.Draw(img, 'RGBA')
def P(x, z): return (M + (x + 100) * S, M + (100 - z) * S)          # north up
def font(n, b=False): return ImageFont.truetype('arialbd.ttf' if b else 'arial.ttf', n)
def poly(pts, fill, outline=None): d.polygon([P(*p) for p in pts], fill=fill, outline=outline)
def line(pts, fill, w): d.line([P(*p) for p in pts], fill=fill, width=int(w * S) if w else 2, joint='curve')
def disc(x, z, r, fill, outline=None):
    a, b = P(x - r, z + r), P(x + r, z - r); d.ellipse([a, b], fill=fill, outline=outline)
def box(x, z, w, h, fill, outline=(40, 30, 20)): d.rectangle([P(x - w / 2, z + h / 2), P(x + w / 2, z - h / 2)], fill=fill, outline=outline, width=2)
def dashed(a, b, col):
    n = int(math.dist(a, b) / 3)
    for k in range(0, n, 2):
        line([(a[0] + (b[0] - a[0]) * t / n, a[1] + (b[1] - a[1]) * t / n) for t in (k, k + 1)], col, 0.5)
def tag(x, z, n):
    disc(x, z, 3.2, (255, 255, 255), (0, 0, 0))
    d.text(P(x, z), str(n), font=font(24, True), fill=(0, 0, 0), anchor='mm')

poly([(-100, -100), (100, -100), (100, 100), (-100, 100)], (196, 208, 160))
# ravine: impassable walls (dark), floor (tan)
north = [(-100, 22), (-70, 17), (-45, 20), (-15, 13), (12, 14), (40, 21), (70, 16), (100, 20)]
south = [(x, z - 24 + (2 if k % 2 else -2)) for k, (x, z) in enumerate(north)]
poly(north + south[::-1], (92, 70, 52))
poly([(x, z - 6) for x, z in north] + [(x, z + 6) for x, z in south][::-1], (206, 180, 130))
line([(x, z - 12) for x, z in north], (120, 170, 200, 200), 2.0)
# crossings
def ramp(pts): line(pts, (206, 180, 130), 5); line(pts, (90, 60, 30), 0)
ramp([(-57, -18), (-62, -9), (-55, -2), (-55, 8)]); ramp([(-55, 8), (-50, 17), (-58, 27)])       # ford
ramp([(68, -19), (62, -8), (64, 0)]); ramp([(64, 0), (54, 8), (60, 14), (52, 26)])              # gully
line([(64, -2), (20, 0), (-20, -2), (-55, 2)], (120, 90, 50, 120), 0)
road = [(8, -100), (4, -62), (-3, -30), (0, 0), (3, 32), (-4, 62), (0, 100)]
line(road, (120, 105, 80), 15)      # shoulders and ditches
line(road, (182, 160, 122), 9)      # carriageway, two cars wide
for off in (-2.6, -1.0, 1.0, 2.6): line([(x + off, z) for x, z in road], (140, 118, 86), 0)
# cliffs closing the map's sides north of the ravine
poly([(-100, 62), (-82, 55), (-74, 70), (-80, 100), (-100, 100)], (92, 70, 52))
poly([(100, 40), (78, 46), (72, 66), (84, 100), (100, 100)], (92, 70, 52))
# buildings both sides of the road
for x, z, w, h in [(-24, 40, 11, 8), (-38, 52, 8, 10), (-20, 62, 9, 8), (-42, 72, 12, 9),
                   (22, 44, 10, 9), (37, 56, 9, 9), (20, 66, 11, 8), (-28, -52, 9, 7)]:
    box(x, z, w, h, (168, 122, 92))
    d.line([P(x - w / 2, z), P(x + w / 2, z)], fill=(90, 60, 45), width=2)
for x, z, w, h in [(-13, 50, 1, 14), (14, 54, 1, 12), (-31, 33, 14, 1), (30, 35, 12, 1), (-16, -38, 10, 1), (20, -58, 1, 12)]:
    box(x, z, w, h, (110, 100, 90))
# wrecks on the road and verge
for x, z, w, h in [(-1.8, -50, 2.4, 6), (2.5, -27, 6, 2.6), (1.5, 31, 2.4, 6.5), (-3, 55, 2.4, 6)]:
    box(x, z, w, h, (105, 70, 55))
rng = random.Random(4)
def rocks(x, z, n, spread, r=1.6):
    for _ in range(n):
        disc(x + rng.uniform(-spread, spread), z + rng.uniform(-spread / 2, spread / 2), rng.uniform(0.7, r), (128, 128, 128), (60, 60, 60))
for x, z, n in [(-18, -24, 6), (16, -22, 5), (-45, -30, 7), (45, -34, 8), (-70, -45, 6), (68, -52, 6), (-12, -70, 4), (30, -74, 5),
                (-35, 0, 5), (30, 1, 6), (-80, -2, 4), (-30, 26, 4), (34, 29, 5), (64, 36, 8), (-66, 40, 5)]:
    rocks(x, z, n, 7)
for a, b in [((-36, -42), (-27, -39)), ((34, -46), (41, -52)), ((-52, -62), (-44, -66)), ((10, -44), (17, -41)), ((-68, 30), (-60, 33))]:
    line([a, b], (101, 67, 33), 1.2)
for _ in range(230):                              # trees, thinned: edges of the map only
    x, z = rng.uniform(-98, 98), rng.uniform(-98, 98)
    if abs(x) > 52 and not -24 < z < 28 and abs(x) < 99:
        disc(x, z, rng.uniform(1.0, 2.2), (70, 120, 60, 210))
# rock ledge for a sniper
poly([(30, 76), (50, 72), (56, 84), (40, 90), (28, 86)], (150, 140, 125), (60, 50, 40))
# long sight lines
red = (200, 30, 30, 200)
dashed((38, 77), (2, -4), red); dashed((-2, 97), (3, 36), red); dashed((-66, 1), (-6, -1), red)
# squad entries, enemy groups, exit
for x, z in [(10, -90), (-60, -82), (62, -84)]:
    poly([(x, z + 5), (x - 4.5, z - 3), (x + 4.5, z - 3)], (30, 90, 220), (0, 0, 90))
for x, z, n in [(-22, 23, 2), (16, 23, 3), (-30, 62, 3), (27, 54, 3), (40, 82, 1), (-46, 30, 2), (56, -36, 2)]:
    for k in range(n): disc(x + 3.4 * k, z, 1.6, (215, 40, 40), (90, 0, 0))
box(0, 96, 22, 5, (250, 220, 60)); d.text(P(0, 96), 'EXIT', font=font(22, True), fill=(0, 0, 0), anchor='mm')
for x, z, n in [(-6, 9, 1), (-55, 3, 2), (60, 3, 3), (-6, -40, 4), (-32, 57, 5), (30, 60, 6), (46, 81, 7), (-78, 64, 8)]:
    tag(x, z, n)
# scale, north, legend
line([(-94, -95), (-74, -95)], (0, 0, 0), 0.8); d.text(P(-84, -92), '20 m', font=font(22), fill=(0, 0, 0), anchor='mm')
X, y = W + 10, 50
def text(s, size=20, b=False, gap=28):
    global y
    d.text((X, y), s, font=font(size, b), fill=(20, 20, 20)); y += gap
text('Ravine Road, version 2', 30, True, 42)
text('200 x 200 m, north is up', 20, False, 40)
for t, a, b in [('1  Causeway', 'Fast and open. Wreck at each end', 'gives the only cover.'),
                ('2  Ford', 'Down the west ramps. Covered,', 'but seen from both rims.'),
                ('3  Gully', 'Narrow flank on the east side.', 'One man wide, easy to hold.'),
                ('4  Road', 'About 9 m, two cars side by side,', 'ruts, shoulders, ditches.'),
                ('5  West houses', 'Take these to flank the east', 'side across the road.'),
                ('6  East houses', 'Cover the causeway head.', ''),
                ('7  Sniper ledge', 'Owns one long lane down to the', 'causeway.'),
                ('8  Cliffs', 'Dark brown cannot be climbed.', '')]:
    text(t, 22, True); text(a); text(b, gap=40)
for col, s in [((30, 90, 220), 'Squad arrives (one of three)'), ((215, 40, 40), 'Enemy (dot = one man)'),
               ((128, 128, 128), 'Rocks'), ((101, 67, 33), 'Fallen trunk'), ((105, 70, 55), 'Wrecked vehicle'),
               ((110, 100, 90), 'Low wall'), ((70, 120, 60), 'Trees'), ((200, 30, 30), 'Long sight line')]:
    d.rectangle([X, y + 2, X + 22, y + 22], fill=col); d.text((X + 34, y), s, font=font(20), fill=(20, 20, 20)); y += 32
y += 16
text('Not proven yet:', 20, True)
text('leaving by the exit on a kit map.')
img.save(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ravine_road_v2.png'))
print(img.size)
