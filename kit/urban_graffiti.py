"""Street graffiti: throw-ups, handstyle tags, pieces and stencils, with a cut-out alpha.

piece(k, text) -> 1024 x 512 RGBA PIL image (3 x 1.5 m on the wall).  All drawn here from typefaces (kit/fonts, open
licences); no writer's work is copied.  Short words make throw-ups and pieces, slogans make tags and stencils.
"""
import math
import os
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts')
W, H = 1024, 512
_FILE = {'bubble': 'Modak-Regular', 'hand': 'SedgwickAveDisplay-Regular', 'mist': 'RubikSprayPaint-Regular',
         'scrawl': 'RockSalt-Regular', 'stencil': 'Anton-Regular', 'marker': 'PermanentMarker-Regular'}
BLACK, WHITE = (18, 16, 20), (240, 240, 236)


def available():
    return all(os.path.exists(os.path.join(FONTS, f + '.ttf')) for f in _FILE.values())


def _font(name, size):
    return ImageFont.truetype(os.path.join(FONTS, _FILE[name] + '.ttf'), size)


def _letter(ch, font, angle):
    f = _font(font, 300)
    l, t, r, b = f.getbbox(ch)
    m = Image.new('L', (r - l + 60, b - t + 60), 0)
    ImageDraw.Draw(m).text((30 - l, 30 - t), ch, font=f, fill=255)
    return m.rotate(angle, Image.BICUBIC, expand=True)


def _word(text, font, box, rnd, overlap=0.0, wobble=0.0):
    """[mask of each letter, on the full canvas], fitted into box."""
    letters, x = [], 0
    for ch in text:
        if ch == ' ':
            x += 130
            continue
        m = _letter(ch, font, rnd.uniform(-wobble, wobble))
        m = m.crop(m.getbbox())
        letters.append((m, x, rnd.uniform(-wobble, wobble) * 2))
        x += int(m.width * (1 - overlap))
    total = max(px + m.width for m, px, _ in letters)
    tall = max(m.height + abs(dy) * 2 for m, _, dy in letters)
    x0, y0, x1, y1 = box
    k = min((x1 - x0) / total, (y1 - y0) / tall)
    kx = min((x1 - x0) / total, k * 1.35)
    ox, mid = x0 + (x1 - x0 - total * kx) / 2, (y0 + y1) / 2
    out = []
    for m, px, dy in letters:
        n = m.resize((max(1, int(m.width * kx)), max(1, int(m.height * k))), Image.LANCZOS)
        full = Image.new('L', (W, H), 0)
        full.paste(n, (int(ox + px * kx), int(mid - n.height / 2 + dy * k)))
        out.append(full)
    return out


def _grow(m, r):
    return m.filter(ImageFilter.GaussianBlur(r * 0.62)).point(lambda v: 255 if v > 14 else 0)


def _union(masks):
    u = Image.new('L', (W, H), 0)
    for m in masks:
        u = ImageChops.lighter(u, m)
    return u


def _paint(img, mask, colour):
    img.paste(colour + (255,), (0, 0), mask)


def _gradient(top, mid, bottom, y0, y1):
    g = Image.new('RGBA', (W, H), top + (255,))
    d = ImageDraw.Draw(g)
    for y in range(H):
        u = min(max((y - y0) / max(y1 - y0, 1), 0), 1)
        a, b, t = (top, mid, u * 2) if u < 0.5 else (mid, bottom, u * 2 - 1)
        d.line([(0, y), (W, y)], fill=tuple(int(p + (q - p) * t) for p, q in zip(a, b)) + (255,))
    return g


def _drips(img, mask, colour, rnd, n, long=80):
    """Runs of paint from the lower edge of the shape."""
    px = mask.load()
    d = ImageDraw.Draw(img)
    done = 0
    for _ in range(n * 30):
        x = rnd.randrange(8, W - 8)
        ys = [y for y in range(H - 1, 0, -3) if px[x, y] > 128]
        if not ys:
            continue
        y, w = ys[0], rnd.uniform(4, 9)
        end = min(H - 12, y + rnd.uniform(long * 0.3, long))
        d.line([(x, y - 6), (x, end)], fill=colour + (255,), width=int(w))
        d.ellipse([x - w * 0.8, end - w * 0.6, x + w * 0.8, end + w], fill=colour + (255,))
        done += 1
        if done == n:
            return


def _mist(img, mask, colour, rnd, n=900, reach=26):
    """Overspray: dots round the shape."""
    near = _grow(mask, reach)
    px, npx, d = mask.load(), near.load(), ImageDraw.Draw(img)
    hit = 0
    for _ in range(n * 25):
        x, y = rnd.randrange(W), rnd.randrange(H)
        if npx[x, y] > 128 and px[x, y] < 128:
            r = rnd.uniform(0.6, 2.2)
            d.ellipse([x - r, y - r, x + r, y + r], fill=colour + (255,))
            hit += 1
            if hit == n:
                return


def _stroke(img, pts, colour, width):
    """A can stroke through the points, smoothed, thinner towards its end."""
    path = []
    for i in range(len(pts) - 1):
        p0, p1 = pts[max(i - 1, 0)], pts[i]
        p2, p3 = pts[i + 1], pts[min(i + 2, len(pts) - 1)]
        for s in range(110):
            t = s / 110
            path.append(tuple(0.5 * (2 * p1[a] + (-p0[a] + p2[a]) * t + (2 * p0[a] - 5 * p1[a] + 4 * p2[a] - p3[a])
                                     * t * t + (-p0[a] + 3 * p1[a] - 3 * p2[a] + p3[a]) * t ** 3) for a in (0, 1)))
    d = ImageDraw.Draw(img)
    for i, (x, y) in enumerate(path):
        r = width / 2 * (1 - 0.55 * max(0, i / len(path) - 0.7) / 0.3)
        d.ellipse([x - r, y - r, x + r, y + r], fill=colour + (255,))


def _crown(img, x, y, s, colour):
    _stroke(img, [(x - s, y + s * .3), (x - s * .9, y - s * .5)], colour, 9)
    _stroke(img, [(x - s * .9, y - s * .5), (x - s * .4, y)], colour, 9)
    _stroke(img, [(x - s * .4, y), (x, y - s * .8)], colour, 9)
    _stroke(img, [(x, y - s * .8), (x + s * .4, y)], colour, 9)
    _stroke(img, [(x + s * .4, y), (x + s * .9, y - s * .5)], colour, 9)
    _stroke(img, [(x + s * .9, y - s * .5), (x + s, y + s * .3)], colour, 9)
    _stroke(img, [(x - s, y + s * .3), (x + s, y + s * .3)], colour, 9)


def _little_tags(img, rnd, colours, n):
    """The small signatures that collect round any piece."""
    d = ImageDraw.Draw(img)
    corners = rnd.sample(((20, 4), (W - 190, 4), (20, H - 92), (W - 190, H - 92)), n)      # one tag to a corner
    for cx, cy in corners:
        s = rnd.choice(('TOTO', 'KAI', 'SEK1', 'LUPE', 'RATA', '77', 'NEMO', 'ZUR', '4EVER'))
        c = rnd.choice(colours)
        x, y = cx + rnd.randrange(30), cy + rnd.randrange(12)
        d.text((x, y), s, font=_font('hand', rnd.randrange(46, 66)), fill=c + (255,))


def _throwup(img, text, rnd, fill, shade, line, halo):
    """Puffy letters, each lapping over the last, fat outline, a second line round the whole word, a drop side."""
    letters = _word(text, 'bubble', (80, 90, W - 100, H - 110), rnd, overlap=0.2, wobble=9)
    body = _union(letters)
    outer = _grow(body, 22)
    side = _union([ImageChops.offset(_grow(body, 12), d, d) for d in range(0, 30, 3)])
    _mist(img, side, line, rnd, 700)
    _paint(img, _grow(body, 34), halo)
    _paint(img, outer, line)
    _paint(img, side, shade)
    low = _gradient(fill, fill, shade, 100, H - 100)
    for m in letters:
        _paint(img, _grow(m, 11), line)
        img.paste(low, (0, 0), m)
        # the highlight: a thin bright edge along the upper left of each letter
        hi = ImageChops.subtract(m, ImageChops.offset(m, 12, 12))
        hi = ImageChops.multiply(hi, ImageChops.offset(m, -5, -5))
        _paint(img, hi.point(lambda v: 255 if v > 150 else 0), WHITE)
    _drips(img, outer, line, rnd, 5)


def _tag(img, text, rnd, colour, crown):
    words = text.split()
    half = max(1, len(words) // 2)
    lines = [' '.join(words[:half]), ' '.join(words[half:])] if len(text) > 9 and len(words) > 1 else [text]
    boxes = [(60, 110, W - 60, 380)] if len(lines) == 1 else [(60, 66, W - 110, 250), (130, 244, W - 50, 424)]
    masks = []
    for s, box in zip(lines, boxes):
        masks += _word(s, 'hand', box, rnd, overlap=0.06, wobble=5)
    m = _union(masks).rotate(rnd.uniform(3, 7), Image.BICUBIC)
    m = m.filter(ImageFilter.MaxFilter(5)).point(lambda v: 255 if v > 96 else 0)
    _mist(img, m, colour, rnd, 500, 14)
    _paint(img, m, colour)
    _stroke(img, [(90, 452), (380, 472), (720, 420), (940, 436), (850, 476)], colour, 17)
    _stroke(img, [(850, 476), (914, 470)], colour, 10)
    _stroke(img, [(850, 476), (876, 444)], colour, 10)
    if crown:
        _crown(img, 190, 62, 44, colour)
    _drips(img, m, colour, rnd, 9, 110)


def _wild(img, text, rnd, stops, cloud, spike):
    """A coloured piece: cloud behind, arrows out of it, letters filled in bands, extruded."""
    d = ImageDraw.Draw(img)
    for _ in range(46):
        x, y, r = rnd.uniform(160, W - 160), rnd.uniform(170, H - 160), rnd.uniform(50, 110)
        d.ellipse([x - r, y - r, x + r, y + r], fill=cloud + (255,))
    for sx, sy, ex, ey in ((150, 210, 30, 90), (W - 160, 300, W - 24, 420), (W - 220, 150, W - 60, 44)):
        a = math.atan2(ey - sy, ex - sx)
        tip = (ex, ey)
        back = (ex - 62 * math.cos(a), ey - 62 * math.sin(a))
        n = (-math.sin(a), math.cos(a))
        shape = [(sx + n[0] * 26, sy + n[1] * 26), (back[0] + n[0] * 14, back[1] + n[1] * 14),
                 (back[0] + n[0] * 44, back[1] + n[1] * 44), tip, (back[0] - n[0] * 44, back[1] - n[1] * 44),
                 (back[0] - n[0] * 14, back[1] - n[1] * 14), (sx - n[0] * 26, sy - n[1] * 26)]
        d.polygon(shape, fill=spike + (255,), outline=BLACK + (255,), width=11)
    letters = _word(text, 'marker', (100, 110, W - 110, H - 120), rnd, overlap=0.14, wobble=12)
    letters = [m.filter(ImageFilter.MaxFilter(17)) for m in letters]
    body = _union(letters)
    side = _union([ImageChops.offset(body, int(dd * 0.6), dd) for dd in range(0, 40, 2)])
    _paint(img, _grow(side, 14), WHITE)
    _paint(img, _grow(side, 7), BLACK)
    _paint(img, side, (60, 20, 70))
    fill = _gradient(stops[0], stops[1], stops[2], 130, H - 140)
    for m in letters:
        _paint(img, _grow(m, 9), BLACK)
        img.paste(fill, (0, 0), m)
    bands = Image.new('L', (W, H), 0)
    b = ImageDraw.Draw(bands)
    for x in range(-200, W, 150):
        b.polygon([(x, H - 90), (x + 34, H - 90), (x + 260, 90), (x + 226, 90)], fill=255)
    _paint(img, ImageChops.multiply(bands, body), WHITE)
    for _ in range(14):                                       # sparks
        x, y, r = rnd.uniform(130, W - 130), rnd.uniform(130, H - 150), rnd.uniform(5, 12)
        d.line([(x - r, y), (x + r, y)], fill=WHITE + (255,), width=4)
        d.line([(x, y - r), (x, y + r)], fill=WHITE + (255,), width=4)
    _drips(img, side, BLACK, rnd, 4, 60)


def _stencil(img, text, rnd, colour, accent):
    words = text.split()
    half = max(1, len(words) // 2)
    lines = [' '.join(words[:half]), ' '.join(words[half:])] if len(words) > 1 else [text]
    masks = []
    for i, s in enumerate(lines):
        h = 150 if len(lines) > 1 else 260
        y = 80 + i * 170 if len(lines) > 1 else 120
        masks += _word(s, 'stencil', (70, y, W - 70, y + h), rnd)
    m = _union(masks)
    bridges = ImageDraw.Draw(m)
    for x in range(150, W, 160):                               # the ties a cut stencil needs
        bridges.line([(x, 40), (x, H - 60)], fill=0, width=6)
    d = ImageDraw.Draw(img)
    d.rectangle([60, 440, W - 60, 462], fill=accent + (255,))
    _mist(img, m, colour, rnd, 1400, 30)
    _paint(img, m, colour)
    _drips(img, m, colour, rnd, 4, 60)
    _drips(img, img.getchannel('A'), accent, rnd, 5, 48)


def _heart(img, text, rnd):
    red = (206, 34, 52)
    _stroke(img, [(512, 440), (300, 300), (270, 150), (380, 96), (505, 196)], red, 24)
    _stroke(img, [(505, 196), (640, 92), (756, 150), (724, 300), (500, 450)], red, 24)
    m = _union(_word(text, 'scrawl', (190, 200, W - 190, 310), rnd))
    _paint(img, _grow(m, 6), WHITE)
    _paint(img, m, BLACK)
    _stroke(img, [(150, 420), (860, 110)], BLACK, 13)
    _stroke(img, [(790, 108), (860, 110), (834, 170)], BLACK, 13)
    _drips(img, img.getchannel('A'), red, rnd, 6, 70)


def piece(k, text):
    rnd = random.Random(900 + 31 * k)
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    style = k % 8
    short = text if len(text) <= 9 else text.split()[-1]
    if style == 0:                    # chrome throw-up
        _throwup(img, short, rnd, (206, 212, 220), (120, 128, 144), BLACK, (206, 40, 44))
    elif style == 1:                  # a slogan in a crowned handstyle
        _tag(img, text, rnd, BLACK, True)
    elif style == 2:
        _wild(img, short, rnd, ((255, 232, 60), (250, 110, 30), (190, 20, 60)), (40, 170, 200), (250, 200, 30))
    elif style == 3:
        _stencil(img, text, rnd, BLACK, (190, 30, 30))
    elif style == 4:                  # red handstyle
        _tag(img, text, rnd, (176, 26, 30), False)
    elif style == 5:
        _throwup(img, short, rnd, (255, 110, 180), (150, 30, 120), BLACK, WHITE)
    elif style == 6:
        _heart(img, text, rnd)
    else:
        _wild(img, short, rnd, ((150, 250, 90), (20, 180, 170), (30, 60, 170)), (110, 40, 130), (240, 60, 140))
    if style not in (1, 4):
        _little_tags(img, rnd, (BLACK, WHITE, (30, 60, 150), (176, 26, 30)), 3 if style != 3 else 2)
    return img
