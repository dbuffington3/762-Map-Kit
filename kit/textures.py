"""The kit's own wall textures, for large flat faces where the game's pictures visibly repeat.

They have only fine grain and straight ribs, nothing the eye can pick out again.  The game takes a surface's
material from its texture's name, so keep "metal" or "stone" in it.
"""
import numpy as np

import images

SIZE = 256                                  # one repeat covers 2.5 m of wall
CONCRETE, SHEET = 'wall_stone@mk_concrete', 'wall_metal@mk_sheet'


def _rgba(shade, tint):
    px = np.empty((SIZE, SIZE, 4), np.uint8)
    for k in range(3):
        px[..., k] = np.clip(shade * tint[k], 0, 255)
    px[..., 3] = 255
    return images.tga_write((SIZE, SIZE, px.tobytes()))


def concrete():
    grain = np.random.default_rng(1).normal(0.0, 4.0, (SIZE, SIZE))
    return _rgba(158.0 + grain, (1.0, 0.99, 0.96))


def sheet():
    """Galvanised corrugated sheet: eight upright ribs to a repeat."""
    ribs = np.sin(np.arange(SIZE) * (2 * np.pi * 8 / SIZE))
    grain = np.random.default_rng(2).normal(0.0, 3.0, (SIZE, SIZE))
    return _rgba(140.0 + 34.0 * ribs[None, :] + grain, (0.96, 0.99, 1.02))


LAWN = 'ground_mk_lawn'


def lawn(size=512):
    """Grass like the rough of a golf course: deep green, thick and tufted.  The game's mown grass is far too
    bright."""
    import io
    import random
    from PIL import Image, ImageDraw
    rng = random.Random(3)
    img = Image.new('RGB', (size, size), (30, 48, 24))
    draw = ImageDraw.Draw(img)
    colours = ((24, 42, 20), (38, 62, 28), (50, 78, 34), (64, 94, 40), (80, 108, 48), (96, 112, 56))

    def blade(x, y, dx, dy, colour):
        for u in (-size, 0, size):                              # so that it repeats without a seam
            for v in (-size, 0, size):
                if -20 < x + u < size + 20 and -20 < y + v < size + 20:
                    draw.line((x + u, y + v, x + u + dx, y + v + dy), fill=colour, width=2)

    for _ in range(2600):                                       # clumps, the later ones lying over the earlier
        x, y = rng.uniform(0, size), rng.uniform(0, size)
        tone = rng.choices(range(5), (18, 28, 30, 18, 6))[0]
        for _ in range(16):
            u, v = x + rng.gauss(0, 4), y + rng.gauss(0, 4)
            blade(u, v, rng.uniform(-8, 8), rng.uniform(-15, 4), colours[min(5, tone + rng.choice((0, 0, 1)))])
    out = io.BytesIO()
    img.save(out, 'TGA')
    return out.getvalue()


MAKERS = {CONCRETE: concrete, SHEET: sheet, LAWN: lawn}
