"""Shop signs with real typefaces, their own colours and a drawn logo, one design per trade.

picture(name, seed) -> 1024 x 256 PIL image.  The trade is taken from the words of the name (PANADERIA, CANTINA ...),
so a world's own shop names get the design of their business.  Fonts: kit/fonts (open licences, see the files there).
All art is drawn here; no real brand is copied.
"""
import math
import os
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts')
W, H, S = 1024, 256, 2                           # drawn S times larger, then reduced: clean edges

_FILE = {'lobster': 'Lobster-Regular', 'bebas': 'BebasNeue-Regular', 'anton': 'Anton-Regular',
         'alfa': 'AlfaSlabOne-Regular', 'pacifico': 'Pacifico-Regular', 'rye': 'Rye-Regular',
         'bangers': 'Bangers-Regular', 'abril': 'AbrilFatface-Regular', 'monoton': 'Monoton-Regular',
         'marker': 'PermanentMarker-Regular', 'sanchez': 'Sanchez-Regular'}


def available():
    return all(os.path.exists(os.path.join(FONTS, f + '.ttf')) for f in _FILE.values())


class Board:
    def __init__(self, colour):
        self.img = Image.new('RGB', (W * S, H * S), colour)
        self.d = ImageDraw.Draw(self.img)
        self.main, self.face = None, None          # the shop's own name, and another typeface for it

    # shapes, in sign pixels
    def p(self, pts, fill, outline=None, width=0):
        self.d.polygon([(x * S, y * S) for x, y in pts], fill=fill, outline=outline, width=int(width * S))

    def e(self, x, y, rx, ry, fill=None, outline=None, width=1):
        self.d.ellipse([(x - rx) * S, (y - ry) * S, (x + rx) * S, (y + ry) * S], fill=fill, outline=outline,
                       width=int(width * S))

    def r(self, x0, y0, x1, y1, fill=None, rad=0, outline=None, width=1):
        self.d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], rad * S, fill=fill, outline=outline,
                                 width=int(width * S))

    def l(self, pts, fill, width):
        self.d.line([(x * S, y * S) for x, y in pts], fill=fill, width=int(width * S), joint='curve')

    def rays(self, x, y, colour, n=18, reach=1200):
        for i in range(n):
            a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 0.5) / n
            self.p([(x, y), (x + reach * math.cos(a), y + reach * math.sin(a)),
                    (x + reach * math.cos(b), y + reach * math.sin(b))], colour)

    def text(self, s, font, box, fill, outline=None, ow=0, shadow=None, depth=0, align=0.5, arch=0, gradient=None,
             tilt=0):
        """`s` as large as fits in box; long words are narrowed before being made smaller."""
        if self.face and s == self.main:
            font = self.face
        x0, y0, x1, y1 = [v * S for v in box]
        f = ImageFont.truetype(os.path.join(FONTS, _FILE[font] + '.ttf'), 300)
        l, t, r, b = f.getbbox(s)
        pad = int(ow * 300 / max((y1 - y0) / S, 1)) + 8
        mask = Image.new('L', (r - l + 2 * pad, b - t + 2 * pad), 0)
        ImageDraw.Draw(mask).text((pad - l, pad - t), s, font=f, fill=255)
        mask = mask.crop(mask.getbbox())
        bh, bw = y1 - y0 - abs(arch) * S, x1 - x0
        k = bh / mask.height
        wk = min(k, bw / mask.width)
        k = min(k, wk / 0.72)
        mask = mask.resize((max(1, int(mask.width * wk)), max(1, int(mask.height * k))), Image.LANCZOS)
        if arch:                                   # the baseline bent upwards, column by column
            bent = Image.new('L', (mask.width, mask.height + int(abs(arch) * S)), 0)
            for i in range(mask.width):
                u = 2 * i / max(mask.width - 1, 1) - 1
                dy = int(arch * S * u * u) if arch > 0 else int(-arch * S * (1 - u * u))
                bent.paste(mask.crop((i, 0, i + 1, mask.height)), (i, dy))
            mask = bent
        if tilt:
            mask = mask.rotate(tilt, Image.BICUBIC, expand=True)
        full = Image.new('L', self.img.size, 0)
        px = int(x0 + (bw - mask.width) * align)
        py = int(y0 + (y1 - y0 - mask.height) / 2)
        full.paste(mask, (px, py))
        fat = full
        if outline:
            fat = full.filter(ImageFilter.GaussianBlur(ow * S * 0.6)).point(lambda v: 255 if v > 18 else int(v * 14))
        if shadow:
            for d in range(depth, 0, -1):
                self.img.paste(shadow, (0, 0), ImageChops.offset(fat, d * S, d * S))
        if outline:
            self.img.paste(outline, (0, 0), fat)
        if gradient:
            face = Image.new('RGB', self.img.size, fill)
            fd = ImageDraw.Draw(face)
            for y in range(py, py + mask.height):
                u = (y - py) / max(mask.height - 1, 1)
                fd.line([(0, y), (face.width, y)], fill=tuple(int(a + (c - a) * u) for a, c in zip(fill, gradient)))
            self.img.paste(face, (0, 0), full)
        else:
            self.img.paste(fill, (0, 0), full)

    def done(self):
        return self.img.resize((W, H), Image.LANCZOS)


# --- the little pictures, centred on (x, y), about 2r tall -------------------------------------------------------
INK = (30, 20, 16)


def loaf(b, x, y, r):
    b.e(x, y + r * .15, r * 1.25, r * .7, (196, 128, 52), INK, 4)
    b.e(x - r * .1, y, r * .95, r * .45, (226, 164, 78))
    for i in (-.55, 0, .55):
        b.l([(x + r * (i - .18), y - r * .3), (x + r * (i + .12), y + r * .12)], (250, 214, 140), r * .13)
    for side in (-1, 1):                           # two ears of wheat
        sx = x + side * r * 1.25
        b.l([(sx, y + r), (sx + side * r * .25, y - r * .8)], (150, 110, 40), 4)
        for j in range(5):
            yy = y - r * .8 + j * r * .22
            for s2 in (-1, 1):
                b.e(sx + side * r * .25 * (1 - j * .22) + s2 * r * .11, yy, r * .07, r * .14, (222, 176, 66))


def cross(b, x, y, r, colour=(20, 150, 80)):
    b.e(x, y, r * 1.1, r * 1.1, (250, 250, 245))
    b.r(x - r * .3, y - r * .85, x + r * .3, y + r * .85, colour, 8)
    b.r(x - r * .85, y - r * .3, x + r * .85, y + r * .3, colour, 8)


def parrot(b, x, y, r):
    b.p([(x - r * .2, y + r * .4), (x - r, y + r * 1.15), (x - r * .55, y + r * 1.2), (x + r * .15, y + r * .65)],
        (30, 90, 200))
    b.e(x, y + r * .15, r * .55, r * .72, (30, 160, 70), INK, 4)
    b.e(x - r * .12, y + r * .25, r * .28, r * .5, (250, 200, 30))
    b.e(x + r * .18, y - r * .6, r * .45, r * .42, (220, 40, 35), INK, 4)
    b.e(x + r * .3, y - r * .66, r * .14, r * .14, (255, 255, 255))
    b.e(x + r * .33, y - r * .66, r * .07, r * .07, INK)
    b.p([(x + r * .5, y - r * .82), (x + r * 1.3, y - r * .66), (x + r * 1.42, y - r * .26), (x + r * .55, y - r * .36)],
        (245, 180, 40), INK, 3)
    b.l([(x - r * .8, y + r * .86), (x + r * .9, y + r * .86)], (120, 74, 34), r * .14)


def tools(b, x, y, r):
    b.e(x, y, r * 1.1, r * 1.1, (240, 190, 30), INK, 5)
    b.l([(x - r * .6, y + r * .6), (x + r * .45, y - r * .45)], INK, r * .24)          # spanner
    b.e(x + r * .5, y - r * .5, r * .3, r * .3, INK)
    b.p([(x + r * .5, y - r * .5), (x + r * .66, y - r * .9), (x + r * .9, y - r * .66)], (240, 190, 30))
    b.l([(x + r * .6, y + r * .6), (x - r * .35, y - r * .35)], (150, 82, 36), r * .2)  # hammer
    b.p([(x - r * .72, y - r * .32), (x - r * .32, y - r * .72), (x - r * .12, y - r * .52),
         (x - r * .52, y - r * .12)], (90, 96, 104), INK, 3)


def star(b, x, y, r, colour=(255, 208, 40)):
    pts = [(x + (r if i % 2 == 0 else r * .42) * math.cos(-math.pi / 2 + i * math.pi / 5),
            y + (r if i % 2 == 0 else r * .42) * math.sin(-math.pi / 2 + i * math.pi / 5)) for i in range(10)]
    b.p(pts, colour, INK, 4)


def palm(b, x, y, r):
    b.e(x, y, r * 1.1, r * 1.1, (255, 214, 90))
    b.e(x + r * .45, y - r * .2, r * .34, r * .34, (240, 100, 40))
    b.e(x, y + r * .85, r * .95, r * .22, (30, 130, 160))
    b.l([(x - r * .25, y + r * .8), (x - r * .1, y + r * .1), (x + r * .05, y - r * .4)], (110, 70, 30), r * .14)
    for a in (-170, -125, -70, -20, 20):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        tip = (x + r * .05 + c * r * .8, y - r * .4 + s * r * .6 + r * .2)
        b.p([(x + r * .05, y - r * .42), (x + r * .05 + c * r * .45 - s * r * .14, y - r * .4 + s * r * .3 - r * .12),
             tip, (x + r * .05 + c * r * .35, y - r * .35 + s * r * .2 + r * .1)], (30, 120, 56))


def drop(b, x, y, r):
    b.e(x, y, r * 1.1, r * 1.1, (250, 246, 232), (200, 30, 30), 9)
    b.p([(x, y - r * .8), (x + r * .48, y + r * .1), (x - r * .48, y + r * .1)], INK)
    b.e(x, y + r * .26, r * .5, r * .5, INK)
    b.e(x - r * .18, y + r * .3, r * .1, r * .2, (240, 240, 240))


def columns(b, x, y, r, colour=(214, 178, 96)):
    b.p([(x - r * 1.15, y - r * .4), (x, y - r), (x + r * 1.15, y - r * .4)], colour)
    b.r(x - r * 1.05, y - r * .34, x + r * 1.05, y - r * .2, colour)
    for i in (-.75, -.25, .25, .75):
        b.r(x + r * i - r * .12, y - r * .12, x + r * i + r * .12, y + r * .7, colour, 3)
    b.r(x - r * 1.1, y + r * .76, x + r * 1.1, y + r * .9, colour)


def cup(b, x, y, r):
    b.e(x + r * .1, y + r * .72, r * 1.05, r * .2, (250, 244, 228), INK, 3)
    b.e(x + r * .72, y + r * .15, r * .34, r * .3, None, (250, 244, 228), 9)
    b.p([(x - r * .7, y - r * .2), (x + r * .7, y - r * .2), (x + r * .45, y + r * .68), (x - r * .45, y + r * .68)],
        (250, 244, 228), INK, 4)
    b.e(x, y - r * .2, r * .7, r * .18, (90, 48, 24), INK, 3)
    for i in (-.35, .05, .45):
        b.l([(x + r * i, y - r * .45), (x + r * (i - .14), y - r * .68), (x + r * (i + .1), y - r * .95)],
            (250, 244, 228), 5)


def rooster(b, x, y, r):
    for k, c in enumerate(((20, 80, 90), (30, 30, 70), (20, 110, 80))):              # tail
        b.l([(x - r * .25, y + r * .15), (x - r * (.75 + .1 * k), y - r * (.75 - .25 * k)),
             (x - r * (1.15 + .05 * k), y - r * (.2 - .3 * k))], c, r * .18)
    for i in (-.1, .2):
        b.l([(x + r * i, y + r * .6), (x + r * i, y + r * 1.05), (x + r * (i + .2), y + r * 1.08)], (240, 170, 30), 6)
    b.e(x, y + r * .22, r * .65, r * .5, (190, 80, 28), INK, 4)
    b.e(x - r * .1, y + r * .22, r * .38, r * .25, (120, 44, 20))
    b.p([(x + r * .2, y + r * .05), (x + r * .34, y - r * .62), (x + r * .66, y - r * .56), (x + r * .62, y + r * .2)],
        (236, 140, 36))
    for i in (.32, .48, .62):
        b.e(x + r * i, y - r * .88, r * .11, r * .14, (214, 32, 30))
    b.e(x + r * .48, y - r * .65, r * .24, r * .22, (236, 140, 36), INK, 3)
    b.e(x + r * .53, y - r * .7, r * .05, r * .05, INK)
    b.p([(x + r * .68, y - r * .72), (x + r * 1.0, y - r * .6), (x + r * .68, y - r * .52)], (250, 196, 40), INK, 3)
    b.e(x + r * .66, y - r * .34, r * .09, r * .17, (214, 32, 30))


def anchor(b, x, y, r, colour=(250, 244, 228)):
    b.e(x, y, r * 1.1, r * 1.1, None, colour, 7)
    b.e(x, y - r * .68, r * .16, r * .16, None, colour, 7)
    b.l([(x, y - r * .52), (x, y + r * .75)], colour, r * .15)
    b.l([(x - r * .38, y - r * .32), (x + r * .38, y - r * .32)], colour, r * .13)
    b.d.arc([(x - r * .65) * S, (y - r * .45) * S, (x + r * .65) * S, (y + r * .78) * S], 20, 160, fill=colour,
            width=int(r * .16 * S))
    for s in (-1, 1):
        b.p([(x + s * r * .78, y + r * .08), (x + s * r * .72, y + r * .48), (x + s * r * .4, y + r * .3)], colour)


def gear(b, x, y, r, colour=(236, 236, 230), hole=(30, 30, 34)):
    for i in range(10):
        a = 2 * math.pi * i / 10
        b.l([(x, y), (x + r * 1.1 * math.cos(a), y + r * 1.1 * math.sin(a))], colour, r * .28)
    b.e(x, y, r * .86, r * .86, colour)
    b.e(x, y, r * .55, r * .55, hole)
    b.l([(x - r * .34, y + r * .34), (x + r * .3, y - r * .3)], (240, 150, 30), r * .18)
    b.e(x + r * .3, y - r * .3, r * .2, r * .2, (240, 150, 30))
    b.p([(x + r * .3, y - r * .3), (x + r * .34, y - r * .62), (x + r * .62, y - r * .34)], hole)


def cow(b, x, y, r):
    for s in (-1, 1):
        b.l([(x + s * r * .4, y - r * .55), (x + s * r * .8, y - r * .7), (x + s * r * .78, y - r * 1.02)],
            (222, 204, 160), r * .14)
        b.e(x + s * r * .82, y - r * .28, r * .34, r * .18, (120, 62, 34), INK, 3)
    b.p([(x - r * .58, y - r * .65), (x + r * .58, y - r * .65), (x + r * .38, y + r * .5), (x - r * .38, y + r * .5)],
        (160, 82, 42), INK, 4)
    b.p([(x - r * .12, y - r * .65), (x + r * .12, y - r * .65), (x + r * .06, y + r * .3), (x - r * .06, y + r * .3)],
        (250, 244, 232))
    b.e(x, y + r * .62, r * .46, r * .34, (232, 168, 148), INK, 4)
    for s in (-1, 1):
        b.e(x + s * r * .28, y - r * .22, r * .09, r * .11, INK)
        b.e(x + s * r * .18, y + r * .62, r * .07, r * .1, INK)


def bottle(b, x, y, r):
    b.p([(x - r * .72, y - r * .2), (x - r * .72, y + r), (x - r * .2, y + r), (x - r * .2, y - r * .2),
         (x - r * .34, y - r * .55), (x - r * .34, y - r), (x - r * .58, y - r), (x - r * .58, y - r * .55)],
        (110, 62, 20), INK, 4)
    b.r(x - r * .68, y + r * .15, x - r * .24, y + r * .62, (250, 236, 190), 6)
    b.r(x + r * .02, y - r * .28, x + r * .78, y + r, (246, 176, 30), 10, INK, 4)    # a full glass
    for i, (dx, dy) in enumerate(((.12, -.34), (.38, -.46), (.66, -.36), (.52, -.3))):
        b.e(x + r * dx, y + r * dy, r * .2, r * .17, (255, 250, 236))
    b.e(x + r * .86, y + r * .3, r * .22, r * .32, None, (250, 236, 190), 7)


def crest(b, x, y, r):
    gold = (222, 184, 82)
    b.p([(x - r * .85, y - r), (x + r * .85, y - r), (x + r * .8, y + r * .25), (x, y + r * 1.1),
         (x - r * .8, y + r * .25)], gold, INK, 4)
    b.p([(x - r * .62, y - r * .78), (x, y - r * .78), (x, y + r * .8), (x - r * .58, y + r * .18)], (30, 70, 150))
    b.p([(x + r * .62, y - r * .78), (x, y - r * .78), (x, y + r * .8), (x + r * .58, y + r * .18)], (170, 36, 36))
    star(b, x, y - r * .1, r * .42, (255, 232, 150))


def reel(b, x, y, r):
    b.e(x, y, r * 1.1, r * 1.1, (210, 214, 220), INK, 5)
    for i in range(6):
        a = 2 * math.pi * i / 6
        b.e(x + r * .62 * math.cos(a), y + r * .62 * math.sin(a), r * .28, r * .28, (40, 20, 50))
    b.e(x, y, r * .2, r * .2, (200, 40, 40), INK, 3)
    b.l([(x, y + r * 1.08), (x + r * .9, y + r * 1.0), (x + r * 1.5, y + r * .6)], (30, 30, 30), r * .18)


def scissors(b, x, y, r):
    for i in range(-3, 4):                          # the barber's pole
        b.p([(x - r * 1.15, y + i * r * .32), (x - r * .8, y + i * r * .32 - r * .2), (x - r * .8, y + i * r * .32),
             (x - r * 1.15, y + i * r * .32 + r * .2)], ((200, 30, 40), (30, 60, 160))[i % 2])
    for s in (-1, 1):
        b.l([(x - r * .15 * s + r * .2, y + r * .55), (x + r * .55 * s + r * .2, y - r * .9)], (214, 218, 226), r * .16)
        b.e(x - r * .3 * s + r * .2, y + r * .72, r * .26, r * .26, None, (214, 218, 226), 9)
    b.e(x + r * .2, y + r * .02, r * .09, r * .09, INK)


def shoe(b, x, y, r):
    b.p([(x - r, y - r * .5), (x - r * .35, y - r * .5), (x - r * .1, y + r * .05), (x + r * .75, y + r * .2),
         (x + r * 1.15, y + r * .55), (x - r, y + r * .55)], (130, 70, 30), INK, 5)
    b.r(x - r * 1.05, y + r * .55, x + r * 1.18, y + r * .75, INK, 6)
    for i in range(3):
        b.l([(x - r * .38 + i * r * .2, y - r * .22 + i * r * .15), (x - r * .1 + i * r * .2, y - r * .4 + i * r * .15)],
            (250, 236, 200), 6)


def icecream(b, x, y, r):
    b.p([(x - r * .55, y + r * .05), (x + r * .55, y + r * .05), (x, y + r * 1.15)], (214, 160, 80), INK, 4)
    for dx, dy, c in ((-.34, -.15, (255, 140, 170)), (.34, -.15, (150, 220, 190)), (0, -.55, (255, 236, 190))):
        b.e(x + r * dx, y + r * dy, r * .42, r * .38, c, INK, 4)
    b.e(x + r * .08, y - r * .96, r * .14, r * .14, (210, 30, 40), INK, 3)


def record(b, x, y, r):
    b.e(x, y, r * 1.1, r * 1.1, (22, 20, 24), (230, 230, 230), 4)
    for k in (.85, .68):
        b.e(x, y, r * k, r * k, None, (80, 76, 90), 3)
    b.e(x, y, r * .42, r * .42, (240, 90, 40))
    b.e(x, y, r * .08, r * .08, (240, 230, 210))
    b.l([(x + r * 1.3, y - r), (x + r * .75, y - r * .2), (x + r * .55, y + r * .1)], (200, 204, 214), r * .1)


def candle(b, x, y, r):
    for dx, top in ((-0.42, 0.05), (0.0, -0.35), (0.42, 0.2)):
        cx = x + dx * r
        b.r(cx - r * 0.15, y + top * r, cx + r * 0.15, y + r * 0.8, (250, 240, 214), 6, (120, 80, 40), 3)
        b.e(cx, y + top * r - r * 0.22, r * 0.11, r * 0.22, (255, 170, 40))
        b.e(cx, y + top * r - r * 0.17, r * 0.05, r * 0.11, (255, 236, 140))
    b.r(x - r * 0.72, y + r * 0.8, x + r * 0.72, y + r * 0.92, (176, 128, 60), 4)


def _trader(icon, ground, ink, edge, font, line):
    """A plain good design for the smaller trades: picture, kicker, name, a line of what they do."""
    def draw(b, k, m):
        b.rays(146, 128, tuple(min(255, c + 16) for c in ground))
        b.r(10, 10, 1014, 246, None, 20, edge, 7)
        icon(b, 146, 128, 80)
        b.text(k, 'bebas', (290, 24, 990, 74), ink)
        b.text(m, font, (282, 74, 994, 192), edge, (255, 250, 236), 5, INK, 5)
        b.text(line, 'sanchez', (300, 204, 980, 232), ink)
    return draw


def pesca(b, x, y, r):
    b.e(x, y, r * .95, r * .5, (90, 170, 200), INK, 4)
    b.p([(x + r * .8, y), (x + r * 1.3, y - r * .5), (x + r * 1.3, y + r * .5)], (90, 170, 200), INK, 4)
    b.e(x - r * .5, y - r * .1, r * .11, r * .11, (255, 255, 255))
    b.e(x - r * .52, y - r * .1, r * .05, r * .05, INK)
    b.d.arc([(x - r * .35) * S, (y - r * .35) * S, (x + r * .1) * S, (y + r * .35) * S], -60, 60, fill=INK, width=8)


peluqueria = _trader(scissors, (30, 44, 74), (240, 236, 220), (200, 40, 50), 'abril', 'CORTE Y AFEITADA')
zapateria = _trader(shoe, (226, 190, 130), (66, 36, 20), (110, 50, 20), 'alfa', 'CALZADO Y REMIENDOS')
heladeria = _trader(icecream, (150, 214, 222), (40, 60, 90), (214, 60, 120), 'pacifico', 'PALETAS Y BATIDOS')
discos = _trader(record, (240, 176, 40), (30, 20, 40), (110, 30, 110), 'bangers', 'RADIOS - PILAS - CASETES')
cereria = _trader(candle, (96, 28, 34), (252, 232, 190), (150, 100, 40), 'abril', 'VELAS - CIRIOS - PARAFINA')
pescaderia = _trader(pesca, (20, 70, 100), (230, 244, 250), (20, 140, 170), 'lobster', 'PESCADO FRESCO DEL DIA')


# --- one design per trade: (board, kicker, main) -----------------------------------------------------------------
CREAM = (250, 238, 206)


def panaderia(b, k, m):
    b.rays(152, 128, (238, 196, 112))
    b.r(8, 8, 1016, 248, None, 18, (122, 58, 26), 10)
    loaf(b, 152, 126, 82)
    b.text(k, 'sanchez', (300, 22, 990, 68), (122, 58, 26))
    b.text(m, 'lobster', (290, 68, 996, 192), (150, 40, 24), (255, 246, 224), 5, (110, 66, 30), 6)
    b.text('PAN CALIENTE  -  DESDE LAS 6', 'bebas', (300, 200, 990, 236), (122, 58, 26))


def farmacia(b, k, m):
    b.r(0, 0, 1024, 256, (238, 244, 238))
    b.r(0, 196, 1024, 256, (20, 130, 74))
    cross(b, 118, 100, 74)
    cross(b, 906, 100, 74)
    b.text(k, 'bebas', (240, 18, 784, 74), (20, 130, 74))
    b.text(m, 'abril', (224, 76, 800, 182), (22, 56, 74))
    b.text('DROGUERIA  -  INYECCIONES  -  TURNO 24 H', 'bebas', (60, 208, 964, 244), (240, 250, 240))


def bar(b, k, m):
    b.r(12, 12, 1012, 244, None, 30, (255, 190, 40), 8)
    b.r(28, 28, 996, 228, None, 20, (40, 200, 190), 4)
    parrot(b, 150, 124, 84)
    b.text(k, 'bebas', (292, 34, 450, 100), (80, 236, 220), (10, 60, 70), 4)
    b.text(m, 'pacifico', (290, 66, 980, 204), (255, 92, 120), (110, 12, 50), 6, (0, 0, 0), 7, tilt=2)
    b.text('CERVEZA BIEN FRIA - BILLAR', 'bebas', (480, 44, 976, 80), CREAM)


def ferreteria(b, k, m):
    for x in range(-260, 1300, 90):
        b.p([(x, 196), (x + 45, 196), (x + 105, 256), (x + 60, 256)], INK)
    b.r(0, 0, 1024, 14, (180, 30, 24))
    tools(b, 120, 106, 78)
    b.text(k, 'anton', (236, 24, 996, 82), INK)
    b.text(m, 'alfa', (232, 88, 998, 186), (180, 30, 24), (255, 244, 200), 5, INK, 5)


def tienda(b, k, m):
    for i in range(16):                             # striped awning
        c = (206, 44, 40) if i % 2 == 0 else (250, 244, 232)
        b.r(i * 64, 0, i * 64 + 64, 44, c)
        b.e(i * 64 + 32, 44, 32, 20, c)
    star(b, 116, 158, 82)
    star(b, 922, 158, 46)
    b.text(k, 'bangers', (220, 68, 520, 116), (255, 214, 60), INK, 3, align=0.0)
    b.text(m, 'alfa', (216, 108, 862, 206), CREAM, (20, 50, 120), 6, (10, 20, 50), 6)
    b.text('VIVERES  -  ABARROTES  -  REFRESCOS', 'bebas', (220, 214, 860, 246), CREAM)


def hotel(b, k, m):
    b.r(10, 10, 1014, 246, None, 4, (214, 178, 96), 5)
    b.r(22, 22, 1002, 234, None, 4, (214, 178, 96), 2)
    palm(b, 140, 126, 80)
    for i in range(3):
        star(b, 560 + i * 62, 46, 20)
    b.text(k, 'bebas', (268, 30, 500, 76), (214, 178, 96), align=0.0)
    b.text(m, 'abril', (264, 74, 986, 184), (255, 240, 200), shadow=(10, 20, 40), depth=5, gradient=(224, 176, 80))
    b.text('CUARTOS LIMPIOS  -  AGUA CALIENTE', 'sanchez', (280, 194, 960, 222), (240, 226, 190))


def gasolina(b, k, m):
    b.r(0, 0, 1024, 256, (246, 240, 224))
    b.p([(0, 0), (330, 0), (250, 256), (0, 256)], (206, 30, 36))
    b.p([(330, 0), (362, 0), (282, 256), (250, 256)], (248, 176, 30))
    drop(b, 138, 128, 86)
    b.text(m, 'anton', (364, 34, 996, 166), (206, 30, 36), tilt=3, shadow=(248, 176, 30), depth=7)
    b.text(k, 'bebas', (330, 180, 996, 238), (30, 40, 90))


def banco(b, k, m):
    for y in range(0, 256, 3):
        b.l([(0, y), (1024, y)], (34, 62, 56) if y % 9 else (40, 72, 66), 2)
    b.r(12, 12, 1012, 244, None, 0, (214, 178, 96), 3)
    columns(b, 148, 122, 84)
    b.text(k, 'sanchez', (284, 40, 980, 92), (214, 178, 96))
    b.text(m, 'abril', (280, 96, 984, 176), (244, 232, 196), shadow=(0, 0, 0), depth=4)
    b.l([(330, 192), (934, 192)], (214, 178, 96), 3)
    b.text('CREDITO  Y  AHORRO', 'bebas', (330, 202, 934, 232), (214, 178, 96))


def cafe(b, k, m):
    b.e(860, 128, 140, 140, (246, 214, 160))
    b.r(8, 8, 1016, 248, None, 26, (100, 52, 28), 8)
    cup(b, 866, 136, 86)
    b.text(k, 'rye', (48, 24, 330, 90), (170, 44, 30), align=0.0)
    b.text(m, 'lobster', (40, 94, 740, 198), (100, 52, 28), CREAM, 4, (206, 150, 80), 6)
    b.text('TINTO  -  JUGOS  -  DESAYUNOS', 'sanchez', (60, 204, 720, 234), (100, 52, 28))


def cantina(b, k, m):
    rnd = random.Random(k)
    for x in range(0, 1025, 86):
        b.l([(x, 0), (x + rnd.randint(-4, 4), 256)], (86, 44, 20), 4)
    rooster(b, 172, 132, 86)
    b.text(k, 'rye', (320, 20, 970, 84), (255, 196, 50), INK, 4, arch=14)
    b.text(m, 'rye', (300, 84, 994, 196), CREAM, (170, 30, 24), 7, INK, 8)
    b.text('MUSICA LOS SABADOS  -  RON Y CERVEZA', 'sanchez', (310, 208, 980, 236), (255, 196, 50))


def colmado(b, k, m):
    for y in (206, 224, 242):
        b.l([(x, y + 8 * math.sin(x / 34)) for x in range(0, 1040, 12)], (240, 232, 200), 7)
    anchor(b, 122, 108, 78)
    b.text(k, 'bebas', (240, 20, 990, 70), (255, 214, 90))
    b.text(m, 'alfa', (232, 74, 992, 184), CREAM, (14, 40, 66), 5, (8, 24, 40), 7, arch=-12)


def taller(b, k, m):
    gear(b, 126, 126, 90)
    b.r(246, 30, 252, 226, (240, 150, 30))
    b.text(k, 'bebas', (280, 22, 700, 82), (240, 150, 30), align=0.0)
    b.text(m, 'bangers', (274, 78, 996, 184), (244, 244, 236), INK, 4, (240, 150, 30), 8)
    b.text('MOTORES  -  FRENOS  -  SOLDADURA  -  CAUCHOS', 'bebas', (280, 196, 990, 232), (200, 204, 208))


def carniceria(b, k, m):
    for x in range(0, 1024, 48):
        b.r(x, 200, x + 24, 256, (190, 36, 40))
        b.r(x + 24, 200, x + 48, 256, (250, 246, 236))
    cow(b, 132, 100, 84)
    b.text(k, 'sanchez', (264, 16, 990, 66), (60, 30, 24))
    b.text(m, 'lobster', (258, 62, 996, 190), (190, 36, 40), (255, 255, 250), 5, (90, 20, 20), 5)


def cerveza(b, k, m):
    b.rays(880, 128, (26, 112, 66))
    b.p([(20, 226), (130, 110), (185, 160), (260, 80), (380, 226)], (20, 70, 52))
    b.p([(232, 112), (260, 80), (296, 122), (272, 112), (258, 126)], (240, 248, 250))
    bottle(b, 868, 134, 92)
    b.text(k, 'bebas', (60, 16, 700, 70), (255, 214, 60))
    b.text(m, 'pacifico', (54, 78, 752, 204), CREAM, (170, 30, 30), 7, (10, 40, 26), 8, tilt=4)
    b.text('BIEN FRIA', 'bangers', (430, 200, 740, 244), (255, 214, 60), INK, 3)


def municipio(b, k, m):
    b.r(0, 0, 1024, 256, (206, 196, 172))
    for i, c in enumerate(((150, 40, 40), (222, 184, 82), (30, 70, 150))):
        b.r(0, 214 + i * 14, 1024, 228 + i * 14, c)
    crest(b, 118, 106, 80)
    crest(b, 906, 106, 80)
    b.text(k, 'sanchez', (230, 36, 794, 88), (60, 48, 36))
    b.text(m, 'abril', (218, 98, 806, 188), (30, 44, 84), shadow=(160, 148, 124), depth=4)


def cine(b, k, m):
    for x in range(26, 1024, 44):                    # bulbs round the marquee
        for y in (22, 234):
            b.e(x, y, 13, 13, (120, 80, 20))
            b.e(x, y, 8, 8, (255, 234, 140))
    reel(b, 130, 124, 74)
    b.text(k, 'monoton', (256, 46, 520, 122), (255, 90, 160), align=0.0)
    b.text(m, 'bebas', (520, 40, 990, 216), (255, 228, 90), (170, 20, 40), 7, (0, 0, 0), 8)
    b.text('FUNCION 7 Y 9 PM', 'bebas', (264, 150, 510, 196), CREAM)


def other(b, k, m):
    b.r(10, 10, 1014, 246, None, 14, CREAM, 6)
    star(b, 130, 128, 74)
    if k:
        b.text(k, 'bebas', (240, 30, 970, 84), (255, 214, 90))
    b.text(m, 'alfa', (236, 84, 980, 214), CREAM, INK, 4, INK, 5)


TRADES = {   # word of the name: (design, board colour)
    'PANADERIA': (panaderia, (246, 214, 138)), 'FARMACIA': (farmacia, (238, 244, 238)),
    'BAR': (bar, (26, 22, 52)), 'FERRETERIA': (ferreteria, (244, 188, 28)), 'TIENDA': (tienda, (32, 92, 170)),
    'HOTEL': (hotel, (24, 40, 80)), 'GASOLINA': (gasolina, (246, 240, 224)), 'BANCO': (banco, (34, 62, 56)),
    'CAFE': (cafe, (238, 196, 134)), 'CANTINA': (cantina, (122, 66, 30)), 'COLMADO': (colmado, (22, 96, 130)),
    'TALLER': (taller, (40, 40, 46)), 'CARNICERIA': (carniceria, (244, 228, 196)),
    'CERVEZA': (cerveza, (18, 92, 54)), 'MUNICIPIO': (municipio, (206, 196, 172)),
    'PALACIO': (municipio, (206, 196, 172)), 'CINE': (cine, (58, 20, 66)),
    'PELUQUERIA': (peluqueria, (30, 44, 74)), 'ZAPATERIA': (zapateria, (226, 190, 130)),
    'HELADERIA': (heladeria, (150, 214, 222)), 'DISCOS': (discos, (240, 176, 40)),
    'PESCADERIA': (pescaderia, (20, 70, 100)), 'CERERIA': (cereria, (96, 28, 34)), 'ABASTO': (colmado, (32, 100, 90)), 'RADIOS': (discos, (240, 176, 40)),
}
# other typefaces a shop may have had its name painted in
FACES = (None, None, 'alfa', 'abril', 'rye', 'lobster', 'anton', 'bangers', 'pacifico')


def recoloured(img, turn):
    """The same design in another paint: the colours moved round the wheel."""
    h, s, v = img.convert('HSV').split()
    h = h.point(lambda x: (x + 85 * turn + 40 * (turn // 3)) % 256)
    s = s.point(lambda x: int(x * 0.6))                                 # house paint, not neon
    v = v.point(lambda x: int(x * 0.92))
    return Image.merge('HSV', (h, s, v)).convert('RGB')


def picture(name, seed):
    words = name.split()
    trade = next((w for w in words if w in TRADES), None)
    if trade is None:
        design, colour = other, ((126, 34, 30), (30, 56, 80), (40, 74, 56))[seed % 3]
        kicker, main = '', name
    else:
        design, colour = TRADES[trade]
        i = words.index(trade)
        rest = words[:i] + words[i + 1:]
        kicker, main = trade, ' '.join(rest) or trade
        if i > 0:                                    # "ACME GASOLINA": the firm's name is the big word
            kicker, main = trade, ' '.join(rest)
    board = Board(colour)
    board.main, board.face = main, FACES[sum(main.encode('utf-8')) % len(FACES)]
    design(board, kicker, main)
    return board.done()
