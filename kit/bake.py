"""Bake the sun, moon and lamp light maps of a level, in the game's own file formats.

blender --background --factory-startup --python bake.py -- <src dir> <out dir>

Needs <src>\\lightmap.npz from lightmap.py. Writes "sun%2d-%2d.blend" and "moon%2d-%2d.blend"
(time sample, page) and "l%3d-%2d.blend" (lamp number + 2, page), which pack_level.py then packs.
A sun file starts 0x7cff7cff; a moon file has no header. Then per pixel one byte: 0 (no direct light) or 1 followed by the
strength, (sun only) a shade flag, and the number of objects whose destruction would change it (0).
A lamp file is a list of lit pixels: u16 x, u16 y, u8 strength, u8 objects.
"""
import math
import os
import re
import struct
import sys
import time

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xmesh

PAGE = 512
SAMPLES = 16                        # times of day
SKIP = re.compile(r'leaves|leaf|grass@|cambox|LEVELCAMPHYS', re.I)


# Towards the sun, per time sample: fitted to the shipped Forest Camp ground maps (error about 0.025).
SUN = {5: (-0.52, 0.0, 0.854), 6: (-0.344, 0.312, 0.885), 7: (-0.149, 0.590, 0.793), 8: (0.527, 0.835, -0.148),
       9: (0.586, 0.719, -0.372), 10: (0.610, 0.551, -0.570), 11: (0.589, 0.341, -0.733), 12: (0.546, 0.112, -0.830)}


def occluders(src):
    verts, faces = [], []
    for r in xmesh.records(src, 'PhysicsGeom'):
        if SKIP.search(r['words']) or ' GRADIENT ' in r['line'] or ' WINDOW' in r['words']:     # an overlay must not shade what it lies on
            continue
        v, f, _, texture = xmesh.read_mesh(r['path'])
        if SKIP.search(texture) or SKIP.search(r['name']):
            continue
        faces.extend((f + len(verts)).tolist())
        verts.extend(v.tolist())
    return BVHTree.FromPolygons(verts, faces, all_triangles=True)


def visible(tree, position, normal, direction):
    """Boolean per texel: nothing between it and a light infinitely far in `direction`."""
    out = np.zeros(len(position), bool)
    d = Vector(direction)
    start = position + normal * 0.04 + direction * 0.02
    cast = tree.ray_cast
    for i, p in enumerate(start.tolist()):
        out[i] = cast(p, d, 400.0)[0] is None
    return out


def page_file(path, strength, sun):
    """strength: PAGE*PAGE bytes, 0 = unlit."""
    lit = strength > 0
    width = np.where(lit, 4 if sun else 3, 1)
    head = b'\xff\x7c\xff\x7c' if sun else b''        # a moon file starts straight at the first pixel
    at = np.concatenate(([0], np.cumsum(width)[:-1]))
    out = np.zeros(int(width.sum()), np.uint8)
    out[at[lit]] = 1
    out[at[lit] + 1] = strength[lit]
    with open(path, 'wb') as f:
        f.write(head + out.tobytes())


def lamps(src):
    out = []
    for line in open(os.path.join(src, 'Torch.ini'), encoding='cp1251'):
        found = re.match(r'\s*Omni\s+(\S+)\s+(\S+)\s+(\S+)\s+Range\s+(\S+).*Intensity\s+(\S+)', line)
        if found:
            x, y, z, reach, strength = map(float, found.groups())
            out.append((np.array((x, y, z)), reach, strength))
    return out


def main(src, out):
    t = time.time()
    data = np.load(os.path.join(src, 'lightmap.npz'))
    index, position, normal, pages = data['index'], data['position'], data['normal'], int(data['pages'])
    tree = occluders(src)
    page, pixel = np.divmod(index, PAGE * PAGE)

    def save(name, values, flag_byte):
        for p in range(pages):
            whole = np.zeros(PAGE * PAGE, np.uint8)
            whole[pixel[page == p]] = values[page == p]
            page_file(os.path.join(out, name % p), whole, flag_byte)

    for sample in range(SAMPLES):
        towards = np.array(SUN.get(sample, (0.0, -1.0, 0.0)))
        towards = towards / np.linalg.norm(towards)
        if sample == 5:
            towards = np.array((towards[0], 0.06, towards[2])) / np.linalg.norm((towards[0], 0.06, towards[2]))
        strength = np.zeros(len(index), np.uint8)
        if towards[1] > 0.02:
            facing = normal @ towards
            want = np.nonzero(facing > 0.02)[0]
            see = visible(tree, position[want], normal[want], towards)
            strength[want[see]] = np.clip(facing[want[see]] * 255, 1, 255).astype(np.uint8)
        save('sun%2d-%%2d.blend' % sample, strength, True)
        print('sun %2d: %6d texels lit, %.0f s' % (sample, (strength > 0).sum(), time.time() - t), flush=True)

    # one moon, high and to the other side: the same picture for every sample
    towards = np.array((-0.35, 0.85, -0.4))
    towards /= np.linalg.norm(towards)
    facing = normal @ towards
    want = np.nonzero(facing > 0.02)[0]
    see = visible(tree, position[want], normal[want], towards)
    moon = np.zeros(len(index), np.uint8)
    moon[want[see]] = np.clip(facing[want[see]] * 170, 1, 255).astype(np.uint8)
    for sample in range(SAMPLES):
        save('moon%2d-%%2d.blend' % sample, moon, False)

    for n, (at, reach, power) in enumerate(lamps(src)):
        away = at - position
        distance = np.linalg.norm(away, axis=1)
        towards = away / np.maximum(distance, 1e-6)[:, None]
        facing = (towards * normal).sum(axis=1)
        want = np.nonzero((distance < reach) & (facing > 0))[0]
        value = np.zeros(len(index), np.uint8)
        start = position + normal * 0.04
        for i in want:
            direction = Vector(towards[i])
            if tree.ray_cast(Vector(start[i]), direction, max(distance[i] - 0.15, 0.01))[0] is None:
                value[i] = min(255, int(255 * min(1.0, power) * (1 - distance[i] / reach) ** 0.8 * (0.35 + 0.65 * facing[i])))
        for p in range(pages):
            here = np.nonzero((page == p) & (value > 0))[0]
            here = here[np.argsort(pixel[here])]
            with open(os.path.join(out, 'l%3d-%2d.blend' % (n + 2, p)), 'wb') as f:
                for i in here:
                    y, x = divmod(int(pixel[i]), PAGE)
                    f.write(struct.pack('<HHBB', x, y, value[i], 0))
    print('baked %d pages, %d lamps in %.0f s' % (pages, len(lamps(src)), time.time() - t))


if __name__ == '__main__':
    main(*sys.argv[sys.argv.index('--') + 1:])
