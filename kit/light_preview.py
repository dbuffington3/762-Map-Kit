"""Picture of a baked level's light, seen from above: the sun map of one time sample on every upward surface,
with lamp light added.  Reads what make_map.py left in its work folder; nothing is installed.

python kit/light_preview.py <work dir> <picture.png> [--sample 10] [--size 1200]
python kit/light_preview.py <work dir> <picture.png> --night [--moon 2] [--ambient 1.2] [--window x z metres]

--night: the night as the game adds it up, on a plain mid-grey in place of the textures: the game's ambient and moon
colours (multiplied by --moon and --ambient, as kit/moonlight.py would) plus every lamp's own map in its colour.
"""
import argparse
import glob
import os
import struct

import numpy as np
from PIL import Image

PAGE = 512


def sun_page(path):
    data = open(path, 'rb').read()
    out = np.zeros(PAGE * PAGE, np.uint8)
    at = 4 if data[:4] == b'\xff\x7c\xff\x7c' else 0
    width = 4 if at else 3
    for i in range(PAGE * PAGE):
        if data[at]:
            out[i] = data[at + 1]
            at += width
        else:
            at += 1
    return out


AMBIENT = np.array((25, 30, 50)) / 255.0    # sample 14 of ini/environment/lmsettings.ini
MOON = np.array((30, 40, 60)) / 255.0
ALBEDO = 0.75                               # stands for the textures


def lamp_colours(work):
    """{number of a lamp's light map: its colour}.  The first line of Torch.ini is count + 1, the last is 2."""
    lines = [l.split() for l in open(os.path.join(work, 'src', 'Torch.ini'), encoding='cp1251')]
    lines = [w for w in lines if w[:1] in (['Omni'], ['Spot'])]
    out = {}
    for n, w in enumerate(lines):
        k = w.index('Color') + 1
        out[len(lines) + 1 - n] = np.array([float(v) / 65535 for v in w[k:k + 3]], np.float32)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('work')
    ap.add_argument('picture')
    ap.add_argument('--sample', type=int, default=10)
    ap.add_argument('--size', type=int, default=1200)
    ap.add_argument('--night', action='store_true')
    ap.add_argument('--moon', type=float, default=1.0)
    ap.add_argument('--ambient', type=float, default=1.0)
    ap.add_argument('--window', nargs=3, type=float, metavar=('X', 'Z', 'METRES'))
    a = ap.parse_args()
    data = np.load(os.path.join(a.work, 'src', 'lightmap.npz'))
    index, position, normal, pages = data['index'], data['position'], data['normal'], int(data['pages'])
    def whole(kind, sample):
        return np.concatenate([sun_page(os.path.join(a.work, 'out', '%s%2d-%2d.blend' % (kind, sample, p)))
                               for p in range(pages)])

    if a.night:
        colours = lamp_colours(a.work)
        lamp = np.zeros((PAGE * PAGE * pages, 3), np.float32)
    else:
        lamp = np.zeros(PAGE * PAGE * pages, np.float32)
    for path in glob.glob(os.path.join(glob.escape(a.work), 'out', 'l*.blend')):
        number, p = (int(v) for v in os.path.basename(path)[1:-6].split('-'))
        for x, y, v, _ in struct.iter_unpack('<HHBB', open(path, 'rb').read()):
            at = p * PAGE * PAGE + y * PAGE + x
            if a.night:
                lamp[at] += colours[number] * (v / 255.0)
            else:
                lamp[at] += v
    if a.night:
        moon = whole('moon', 14)[index] / 255.0
        value = ALBEDO * (np.minimum(AMBIENT * a.ambient, 1) + moon[:, None] * np.minimum(MOON * a.moon, 1) + lamp[index])
    else:
        value = np.clip(0.3 + 0.7 * whole('sun', a.sample)[index] / 255.0, 0, 1)[:, None] * np.array((1.0, 1.0, 1.0))
        value += (np.clip(lamp[index] / 255.0, 0, 1))[:, None] * np.array((0.9, 0.6, 0.2))
    up = normal[:, 1] > 0.5
    half = np.percentile(np.abs(position[up][:, [0, 2]]), 90)
    if a.window:                                            # part of the map, in map coordinates
        position = position - np.array((a.window[0], 0.0, a.window[1]))
        half = a.window[2] / 2
    order = np.argsort(position[up][:, 1])                  # the highest surface is what is seen
    pos, val = position[up][order], np.clip(value[up][order], 0, 1)
    scale = a.size / (2 * half)
    x = ((pos[:, 0] + half) * scale).astype(int)
    y = ((half - pos[:, 2]) * scale).astype(int)
    keep = (x >= 1) & (x < a.size - 1) & (y >= 1) & (y < a.size - 1)
    image = np.zeros((a.size, a.size, 3), np.float32)
    image[..., 2] = 0.35                                    # no sample here
    reach = max(1, int(np.ceil(scale / 4)))                 # wide enough to close the gaps between texels
    keep &= (x >= reach) & (x < a.size - reach) & (y >= reach) & (y < a.size - reach)
    for dx in range(-reach, reach + 1):
        for dy in range(-reach, reach + 1):
            image[y[keep] + dy, x[keep] + dx] = val[keep]
    have = np.zeros((a.size, a.size), bool)
    for dx in range(-reach, reach + 1):
        for dy in range(-reach, reach + 1):
            have[y[keep] + dy, x[keep] + dx] = True
    for _ in range(3):                                      # close what is left between charts
        for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
            fill = ~have & np.roll(have, step, axis)
            image[fill] = np.roll(image, step, axis)[fill]
            have |= fill
    Image.fromarray((image * 255).astype(np.uint8)).save(a.picture)


if __name__ == '__main__':
    main()
