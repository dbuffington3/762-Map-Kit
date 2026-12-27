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


MAKERS = {CONCRETE: concrete, SHEET: sheet}
