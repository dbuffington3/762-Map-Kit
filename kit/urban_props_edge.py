"""The edge of a town map without rows of dummy houses: a high wall (compound_wall), and behind it one flat picture
of the city, its sky cut away, with shop boards painted on the fronts.  See walled_edge.py."""
import functools
import io
import random

from PIL import Image, ImageDraw

import images
import textures
import texture_cache
import urban_prefabs
import urban_textures
import clutter_models
from geom import Piece

PX = 2048 / 48.0                 # pixels a metre of the picture
HIGH = 24.0                      # its height in metres; the bottom DOWN of them are below ground
DOWN = 4.0
VARIANTS = 3


def _tga(img):
    buf = io.BytesIO()
    img.save(buf, 'TGA')
    return buf.getvalue()


@functools.lru_cache(maxsize=None)
def _city(n):
    rng = random.Random(11 + n)
    w, h = 2048, int(HIGH * PX)
    city = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(city)
    colours = ('cream', 'white', 'ochre', 'rose', 'terracotta')
    fronts = {c: Image.open(io.BytesIO(images.png(images.load(texture_cache.paint(urban_textures.T(
        'facade_wide_windows_' + c)))))).convert('RGBA').resize((int(6 * PX),) * 2) for c in colours}
    foot = h - int(DOWN * PX)
    for haze, tall in ((0.40, (12, 16)), (0.14, (8, 12))):      # a far line, hazier, and a near one
        x = 0
        while x < w:
            wide = int(rng.uniform(5, 11) * PX)
            x1 = min(w, x + wide)
            tex, top = fronts[rng.choice(colours)], foot - int(rng.uniform(*tall) * PX)
            body = Image.new('RGBA', (x1 - x, h - top))
            for yy in range(body.height - tex.height, -tex.height, -tex.height):
                for xx in range(0, body.width, tex.width):
                    body.paste(tex, (xx, yy))
            body = Image.blend(body, Image.new('RGBA', body.size, (168, 176, 190, 255)), haze)
            body.putalpha(255)
            city.paste(body, (x, top))
            if rng.random() < 0.5:
                d.polygon([(x - 6, top), (x + 30, top - 40), (x1 - 30, top - 40), (x1 + 6, top)], fill=(140, 84, 66, 255))
            else:
                d.rectangle([x, top - 12, x1, top], fill=(190, 178, 160, 255))
            x = x1
    import urban_signs                                          # boards high enough to show over the wall
    if urban_signs.available():
        import urban_textures_art as art
        x = 60
        while x < w - 320:
            wide = int(rng.uniform(4.2, 5.4) * PX)
            name = rng.choice(art.SIGNS[16:])
            board = urban_signs.picture(name, rng.randrange(1000)).convert('RGBA').resize((wide, wide // 4))
            board = Image.blend(board, Image.new('RGBA', board.size, (150, 150, 150, 255)), 0.18)
            city.alpha_composite(board, (x, foot - int(rng.uniform(6.8, 8.6) * PX)))
            x += wide + int(rng.uniform(3.0, 7.0) * PX)
    city = city.resize((2048, 1024), Image.LANCZOS)
    city.putalpha(city.getchannel('A').point(lambda v: 255 if v > 127 else 0))
    return _tga(city)


for _n in range(VARIANTS):
    textures.MAKERS['wall_stone@mk_city%d' % _n] = functools.partial(_city, _n)


def city_backdrop(rng, width=48.0, n=0):
    """The picture, facing +z.  It is the town's wall: nobody walks, sees or shoots through it."""
    p = Piece()
    p.block(-width / 2, -0.2, width / 2, 0.2, -DOWN, HIGH - DOWN)
    clutter_models.box(p, 'wall_stone@mk_roofs', 0.0, -0.15, width, 0.2, HIGH - DOWN, side=(0, 0, width, 1),
                       kind='unseen')
    urban_prefabs._panel(p, (0, 1), 0.0, 0.0, -DOWN, HIGH - DOWN, width, 'wall_stone@mk_city%d' % (n % VARIANTS),
                         off=0.0, kind='decal')
    return p


@functools.lru_cache(maxsize=None)
def _roofs():
    """64 x 64 m of town seen from above, for the ground beyond the backdrop."""
    rng = random.Random(5)
    px = 16                                                      # pixels a metre
    img = Image.new('RGBA', (64 * px,) * 2, (118, 112, 102, 255))     # the streets
    d = ImageDraw.Draw(img)
    for j in range(4):
        for i in range(4):
            x0, z0 = i * 16 * px + 24, j * 16 * px + 24
            x1, z1 = x0 + 13 * px, z0 + 13 * px
            d.rectangle([x0, z0, x1, z1], fill=(104, 118, 76, 255))        # yards
            x = x0
            while x < x1 - 40:
                w = min(rng.randrange(70, 130), x1 - x)
                z = z0
                while z < z1 - 40:
                    h = min(rng.randrange(70, 120), z1 - z)
                    base = rng.choice(((150, 86, 66), (164, 98, 72), (134, 80, 66), (140, 134, 124), (176, 168, 152)))
                    d.rectangle([x + 5, z + 5, x + w - 5, z + h - 5], fill=base + (255,))
                    dark = tuple(int(c * 0.78) for c in base) + (255,)
                    d.rectangle([x + 5, z + h // 2, x + w - 5, z + h - 5], fill=dark)      # the far slope
                    x_, z_ = x + rng.randrange(10, max(11, w - 20)), z + rng.randrange(8, max(9, h // 2 - 10))
                    d.rectangle([x_, z_, x_ + 9, z_ + 9], fill=(70, 62, 58, 255))        # a chimney
                    z += h
                x += w
    img = Image.blend(img, Image.new('RGBA', img.size, (168, 176, 190, 255)), 0.16)
    return _tga(img)


textures.MAKERS['wall_stone@mk_roofs'] = _roofs


def city_ground(rng, width=100.0, deep=100.0):
    """A flat piece of painted town, a little below the ground, stopping nothing."""
    p = Piece()
    m = p.mesh('wall_stone@mk_roofs', 1, 'decal')
    x0, x1, z0, z1 = -width / 2, width / 2, -deep / 2, deep / 2
    corners = [(x0, -0.4, z0), (x1, -0.4, z0), (x1, -0.4, z1), (x0, -0.4, z1)]
    m.poly(corners, [(x / 64.0, z / 64.0) for x, _, z in corners], (0, 1, 0))
    return p


def wall_sign(rng, name=None, width=3.2):
    """A shop board hung on a wall that faces +z at z = 0."""
    p = Piece()
    urban_prefabs._sign(p, (0, 1), 0.0, 0.0, 2.3, name or rng.choice(urban_textures.SIGNS), width)
    return p


def city_sea(rng, width=100.0, deep=100.0):
    """A flat piece of open water out to the horizon, stopping nothing."""
    p = Piece()
    m = p.mesh(urban_textures.T('water'), 1, 'decal')
    x0, x1, z0, z1 = -width / 2, width / 2, -deep / 2, deep / 2
    corners = [(x0, 0.0, z0), (x1, 0.0, z0), (x1, 0.0, z1), (x0, 0.0, z1)]
    m.poly(corners, [(x / 4.0, z / 4.0) for x, _, z in corners], (0, 1, 0))
    return p


PROPS = {f.__name__: f for f in (city_backdrop, city_ground, city_sea, wall_sign)}
