"""Bake the sun, moon and lamp light maps of a level, in the game's own file formats.

blender --background --factory-startup --python bake.py -- <src dir> <out dir>

Needs <src>\\lightmap.npz from lightmap.py. Writes "sun%2d-%2d.blend" and "moon%2d-%2d.blend"
(time sample, page) and "l%3d-%2d.blend" (light number, page), which pack_level.py then packs.
The engine numbers the lamps backwards: the first Torch.ini line is count + 1, the last is 2.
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
GLASS = re.compile(r'mku_lamp_(lit|bulb)', re.I)      # lamp glass: bright only while its lamp is on
POSTS = re.compile(r'streetlamp|bark_005a|mku_lamp', re.I)   # textures of the game's lamp posts and arms
OWN = 0.35          # a lamp's own lantern and post: what stands this close to its upright never shades its light
POST_REACH = 1.2    # and, for a lamp hung on an arm, its pole this far off


# Towards the sun, per time sample: fitted to the shipped Forest Camp ground maps (error about 0.025).
SUN = {5: (-0.52, 0.0, 0.854), 6: (-0.344, 0.312, 0.885), 7: (-0.149, 0.590, 0.793), 8: (0.527, 0.835, -0.148),
       9: (0.586, 0.719, -0.372), 10: (0.610, 0.551, -0.570), 11: (0.589, 0.341, -0.733), 12: (0.546, 0.112, -0.830)}


def occluders(src):
    """(the tree of everything that casts a shadow, and for each of its faces: is it part of a lamp post?)"""
    verts, faces, post = [], [], []
    for r in xmesh.records(src, 'PhysicsGeom'):
        if SKIP.search(r['words']) or ' GRADIENT ' in r['line'] or ' WINDOW' in r['words']:     # an overlay must not shade what it lies on
            continue
        v, f, _, texture = xmesh.read_mesh(r['path'])
        if SKIP.search(texture) or SKIP.search(r['name']):
            continue
        faces.extend((f + len(verts)).tolist())
        verts.extend(v.tolist())
        post.extend([bool(POSTS.search(texture))] * len(f))
    return BVHTree.FromPolygons(verts, faces, all_triangles=True), post


def visible(tree, position, normal, direction):
    """Boolean per texel: nothing between it and a light infinitely far in `direction`."""
    out = np.zeros(len(position), bool)
    d = Vector(direction)
    start = position + normal * 0.04 + direction * 0.02
    cast = tree.ray_cast
    for i, p in enumerate(start.tolist()):
        out[i] = cast(p, d, 400.0)[0] is None
    return out


def soft(tree, position, normal, direction):
    """Share of the sun's disc each texel sees, a little wider than the real one, so shadow edges are not steps."""
    across = np.cross(direction, (0.0, 0.0, 1.0))
    across /= np.linalg.norm(across)
    up = np.cross(across, direction)
    seen = np.zeros(len(position))
    for a, b in ((0, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
        d = direction + (across * a + up * b) * 0.012
        seen += visible(tree, position, normal, d / np.linalg.norm(d))
    return seen / 5


def shaded(tree, post, start, direction, reach, light):
    """Is something between `start` and a lamp at `light`?  The lamp's own head and post do not count (they
    still throw sun and moon shadows)."""
    d = Vector(direction)
    p = Vector(start)
    while reach > 0:
        hit, _, face, gone = tree.ray_cast(p, d, reach)
        if hit is None:
            return False
        off = math.hypot(hit.x - light[0], hit.z - light[2])
        if not (off < OWN or post[face] and off < POST_REACH):
            return True
        p = hit + d * 0.01
        reach -= gone + 0.01
    return False


def glass(src, position):
    """Which texels are the glass of a lantern, and which of a festoon bulb."""
    found = []
    for kind in ('lit', 'bulb'):
        verts, faces = [], []
        for r in xmesh.records(src, 'PhysicsGeom'):
            v, f, _, texture = xmesh.read_mesh(r['path'])
            hit = GLASS.search(texture)
            if hit and hit.group(1).lower() == kind:
                faces.extend((f + len(verts)).tolist())
                verts.extend(v.tolist())
        mask = np.zeros(len(position), bool)
        if faces:
            tree = BVHTree.FromPolygons(verts, faces, all_triangles=True)
            for i, p in enumerate(position.tolist()):
                mask[i] = tree.find_nearest(p, 0.03)[0] is not None
        found.append(mask)
    return found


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
    """[(at, range, intensity, cone)] in Torch.ini order; cone: None, or a Spot's (axis, Phi, Theta)."""
    out = []
    for line in open(os.path.join(src, 'Torch.ini'), encoding='cp1251'):
        words = line.split()
        if words[:1] not in (['Omni'], ['Spot']):
            continue

        def after(key, count=1):
            i = words.index(key) + 1
            return [float(w) for w in words[i:i + count]]

        cone = None
        if words[0] == 'Spot':
            axis = np.array(after('Direction', 3))
            cone = (axis / np.linalg.norm(axis), after('Phi')[0], after('Theta')[0])
        out.append((np.array([float(w) for w in words[1:4]]), after('Range')[0], after('Intensity')[0], cone))
    return out


def beam(towards, cone):
    """Share of a Spot's light going to each texel.  Phi and Theta are measured from the axis, as fitted to the
    ground under the shipped Sagrada and Artrigo street posts."""
    axis, phi, theta = cone
    angle = np.arccos(np.clip(-(towards @ axis), -1.0, 1.0))
    return np.clip((phi - angle) / (phi - theta), 0.0, 1.0)


def main(src, out):
    t = time.time()
    data = np.load(os.path.join(src, 'lightmap.npz'))
    index, position, normal, pages = data['index'], data['position'], data['normal'], int(data['pages'])
    tree, post = occluders(src)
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
            see = soft(tree, position[want], normal[want], towards)
            strength[want] = np.clip(facing[want] * see * 255, 0, 255).astype(np.uint8)
        save('sun%2d-%%2d.blend' % sample, strength, True)
        print('sun %2d: %6d texels lit, %.0f s' % (sample, (strength > 0).sum(), time.time() - t), flush=True)

    # one moon, high and to the other side: the same picture for every sample
    towards = np.array((-0.5, 0.72, -0.48))         # a full moon, low enough to throw shadows that read
    towards /= np.linalg.norm(towards)
    told = os.path.join(src, os.pardir, 'moon.txt')
    bright = float(open(told).read()) if os.path.exists(told) else 170
    facing = normal @ towards
    want = np.nonzero(facing > 0.02)[0]
    see = soft(tree, position[want], normal[want], towards)
    moon = np.zeros(len(index), np.uint8)
    moon[want] = np.clip(facing[want] * see * bright, 0, 255).astype(np.uint8)
    for sample in range(SAMPLES):
        save('moon%2d-%%2d.blend' % sample, moon, False)

    every = lamps(src)
    lantern, bulb = glass(src, position)
    nearest = np.zeros(len(index), int)                  # which lamp each festoon bulb belongs to
    close = np.full(len(index), 9.0)
    for n, (at, _, _, _) in enumerate(every):
        d = np.linalg.norm(position - at, axis=1)
        nearest[d < close], close = n, np.minimum(close, d)
    for n, (at, reach, power, cone) in enumerate(every):
        away = at - position
        distance = np.linalg.norm(away, axis=1)
        towards = away / np.maximum(distance, 1e-6)[:, None]
        facing = (towards * normal).sum(axis=1)
        share = None if cone is None else beam(towards, cone)
        want = np.nonzero((distance < reach) & (facing > 0) & (True if share is None else share > 0))[0]
        value = np.zeros(len(index), np.uint8)
        start = position + normal * 0.04
        for i in want:
            if not shaded(tree, post, start[i], towards[i], max(distance[i] - 0.15, 0.01), at):
                if share is None:
                    level = (1 - distance[i] / reach) ** 0.8 * (0.35 + 0.65 * facing[i])
                else:                       # the shipped posts' own falloff
                    level = (1 - distance[i] / reach) * facing[i] * share[i]
                value[i] = min(255, int(255 * power * level))
        value[lantern & (distance < 0.6)] = 255
        value[bulb & (nearest == n) & (close < 9.0)] = 255
        for p in range(pages):
            here = np.nonzero((page == p) & (value > 0))[0]
            here = here[np.argsort(pixel[here])]
            with open(os.path.join(out, 'l%3d-%2d.blend' % (len(every) + 1 - n, p)), 'wb') as f:
                for i in here:
                    y, x = divmod(int(pixel[i]), PAGE)
                    f.write(struct.pack('<HHBB', x, y, value[i], 0))
    print('baked %d pages, %d lamps in %.0f s' % (pages, len(lamps(src)), time.time() - t))


if __name__ == '__main__':
    main(*sys.argv[sys.argv.index('--') + 1:])
