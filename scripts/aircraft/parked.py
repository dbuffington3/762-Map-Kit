"""A parked aircraft from an image-to-3D model (see each models/<name>/CREDIT.txt): turned nose to +x, set to true
size on its wheels, repainted by position, and written as the kit's mesh.npz and texture.tga.

python parked.py cessna|mig23 in.npz in.png <out models folder>
"""
import sys

import numpy as np
from PIL import Image

from common import noise, texel_positions, write_model, load

what = sys.argv[1]
P, F, UV, pic = load(sys.argv[2], sys.argv[3])
OUT = sys.argv[4]

# name: (quarter turns about the upright to bring the nose to +x, length, span, height on the wheels)
SPEC = {'cessna': (1, 8.3, 11.0, 2.7), 'mig23': (2, 16.7, 13.9, 4.9)}
turns, length, span, height = SPEC[what]
if turns is None:
    turns = 0
for _ in range(turns % 4):
    P = P[:, [1, 0, 2]] * (-1, 1, 1)
lo, hi = P.min(0), P.max(0)
P = (P - (lo + hi) / 2) * (np.array((length, span, height)) / (hi - lo))
P[:, 2] -= P[:, 2].min()

W = H = 2048
mask, pos, nor = texel_positions(P, UV, F, W, H)
a = np.array(pic.resize((W, H), Image.LANCZOS))
p, n, c = pos[mask].astype(float), nor[mask].astype(float), a[mask].astype(float)
lum = c @ (0.299, 0.587, 0.114)
x, y, z = p[:, 0], np.abs(p[:, 1]), p[:, 2]
grain = noise(p, 1.1, 2) * 0.6 + noise(p, 0.25, 3) * 0.4


def seams(step_x, step_y):
    return (np.abs(x / step_x % 1 - 0.5) > 0.5 - 0.014 / step_x) | (np.abs((y + z) / step_y % 1 - 0.5) > 0.5 - 0.012 / step_y)


if what == 'cessna':
    dark = lum < 45
    wing = (z > 0.66 * height) & (y > 0.75)
    white = np.array((218, 218, 212.0))
    blue = np.array((36, 66, 128.0))
    out = white * (0.90 + 0.16 * grain)[:, None]
    out[dark & ~wing] = c[dark & ~wing]                                  # glass, tyres, the airscrew
    body = (y < 0.75) & ~dark
    # cheat line, tail top, wing tips
    out[body & (np.abs(z - (1.22 - 0.02 * x)) < 0.09) & (x > -3.2)] = blue
    out[body & (np.abs(z - (1.02 - 0.02 * x)) < 0.035) & (x > -3.2)] = (150, 40, 36)
    out[(x < -2.8) & (z > 2.25) & ~dark] = blue
    out[wing & (y > span / 2 - 0.45)] = blue
    out[(x > 3.35) & (z > 0.9) & ~dark] = blue
    keep = (z < 0.65) & (lum < 110)                                      # wheels and legs
    out[keep] = c[keep]
    m = seams(0.9, 0.75) & ~dark
    out[m] *= 0.8
else:
    dark = lum < 55
    red = (c[:, 0] > c[:, 1] * 1.5) & (c[:, 0] > 70)
    metal = np.stack([lum * 0.72 + 38, lum * 0.74 + 42, lum * 0.74 + 46], 1)
    px = np.floor(x / 1.2)
    tone = noise(np.stack([px * 3.7, np.floor((y + z) / 0.8) * 5.1, px * 0], 1), 1.0, 11)
    out = metal * (0.86 + 0.26 * tone)[:, None] * (0.88 + 0.22 * grain)[:, None]
    out[dark] = c[dark]
    out[red] = c[red]
    m = seams(1.2, 0.8) & ~dark & ~red
    out[m] *= 0.66
# dirt low down and on the belly
under = (n[:, 2] < -0.4) & (z > 0.5)
out[under] *= 0.86
a[mask] = np.clip(out, 0, 255).astype('uint8')
write_model(OUT, P, F, UV, Image.fromarray(a))
