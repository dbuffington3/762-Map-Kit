"""Before and after pictures of "grounds": true (kit/grounds.py), drawn offline.  Nothing is installed.

python kit/grounds_preview.py <game dir> <work dir> <out dir> <map:x:z:radius:eyex:eyez:aimx:aimz> ... [--blender <exe>]

x, z, radius: the piece of the map seen from above.  eye and aim: where a man stands and what they look at.
<out dir>/grounds_<map>_<before|after>.png (from above) and ..._eye.png.  The ground is painted as the game paints
it: the layout's three textures mixed by the ground-blend picture.  The work dir holds textures decoded from your
copy of the game: keep it out of any repository.
"""
import io
import json
import os
import pickle
import random
import subprocess
import sys

import numpy as np
from PIL import Image

import tier_preview as tp

TILE = 5.0                      # metres one ground texture covers, as build.py sets it


def built(name, after):
    import build
    import clutter
    import geom
    import grounds
    import open_sea
    import road_rules
    import stairs_fit
    import tiers
    import vehicles
    import walled_edge
    with open(os.path.join(tp.HERE, '..', 'layouts', name + '.json'), encoding='utf-8') as f:
        layout = json.load(f)
    layout['grounds'] = after
    for step in (tiers, walled_edge.close_in, open_sea, stairs_fit, vehicles, road_rules, grounds):
        getattr(step, 'apply', step)(layout)            # the same steps, in the same order, as build.build
    seed = layout.get('seed', 1)
    build.land.SKIRT = 6.0 if layout.get('backdrop') else 110.0
    ground = build.land.Terrain(layout.get('size', 96) / 2.0, seed, [tuple(h) for h in layout.get('hills', [])],
                                layout.get('peak', 46.0), layout.get('channels', []), layout.get('plateaus', []),
                                layout.get('relief', []), layout.get('roads', []), layout.get('rough', 1.0))
    if layout.get('sheer') or not ground.level():
        ground.use_drawn(1.0)
    build.lamp_posts.darken(layout)
    placed = build.place_all(layout, ground, random.Random(seed))
    placed += build.lamp_posts.add(layout, ground, placed)[0]
    placed += clutter.add(layout, ground, placed)
    floor = geom.Piece()
    textures = dict(build.TEXTURES, **layout.get('textures', {}))
    for _, _, mesh, far in build.land.ground_meshes(ground, textures):
        if not far:
            m = floor.mesh('GROUND', 1, 'road')
            base = len(m.verts)
            m.verts += mesh.verts
            m.uvs += mesh.uvs
            m.faces += [tuple(i + base for i in f) for f in mesh.faces]
    surfaces = [build.road_surface(ground, r, k) for k, r in
                enumerate(layout.get('roads', []) + layout.get('paving', [])) if r.get('surface')]
    half = ground.half
    blend = build.blend_map(layout, placed, half, ground) if layout.get('blend', True) else None
    return ground, placed + surfaces + [floor], blend, layout.get('blend_textures', build.BLEND), half


def painted(blend, layers, half, centre, reach, size=2048):
    """The ground of the square centre +- reach: lerp(lerp(layer0, layer1, red), layer2, alpha)."""
    wide, high, data = blend
    kmap = np.frombuffer(data, np.uint8).reshape(high, wide, 4).astype(np.float32) / 255.0
    step = (np.arange(size) + 0.5) / size * 2 * reach - reach
    x, z = centre[0] + step, centre[1] + step

    def look(a):                                        # bilinear, in the blend picture's own pixels
        f = np.clip((a + half) / (2 * half) * wide - 0.5, 0, wide - 1.001)
        return f.astype(int), (f - f.astype(int)).astype(np.float32)
    (i, u), (j, v) = look(x), look(z)
    top = kmap[j][:, i] * (1 - u)[None, :, None] + kmap[j][:, i + 1] * u[None, :, None]
    low = kmap[j + 1][:, i] * (1 - u)[None, :, None] + kmap[j + 1][:, i + 1] * u[None, :, None]
    mix = top * (1 - v)[:, None, None] + low * v[:, None, None]

    def tiled(tex):
        t = np.asarray(tex.convert('RGB'), np.float32)
        th, tw = t.shape[:2]
        return t[((z / TILE % 1.0) * th).astype(int)][:, ((x / TILE % 1.0) * tw).astype(int)]
    colour = tiled(layers[0])
    for k, part in ((1, mix[..., :1]), (2, mix[..., 3:])):
        colour = colour * (1 - part) + tiled(layers[k]) * part
    return Image.fromarray(np.clip(colour, 0, 255).astype(np.uint8))        # row 0 is the least z


def main():
    import images
    import textures as own
    import vfs
    args = sys.argv[1:]
    blender = tp.BLENDER
    if '--blender' in args:
        at = args.index('--blender')
        blender = args[at + 1]
        del args[at:at + 2]
    game_dir, work, out, jobs = args[0], os.path.abspath(args[1]), os.path.abspath(args[2]), args[3:]
    os.makedirs(os.path.join(work, 'textures'), exist_ok=True)
    os.makedirs(out, exist_ok=True)
    game = vfs.Game(game_dir, mods=None)

    def data_of(texture):
        if texture in own.MAKERS:
            return own.MAKERS[texture]()
        found = next((p for p in ('media/%s.dds' % texture, 'media/%s.tga' % texture) if game.has(p)), None)
        return game.read(found) if found else None

    def picture(texture):
        return Image.open(io.BytesIO(images.png(images.load(data_of(texture)))))

    shots, pictures = [], {}
    for job in jobs:
        name, *numbers = job.split(':')
        x, z, radius, ex, ez, ax, az = (float(n) for n in numbers)
        for after in (False, True):
            label = '%s_%s' % (name[3:] if name.startswith('mk_') else name, 'after' if after else 'before')
            ground, pieces, blend, layers, half = built(name, after)
            reach = radius * 1.6
            flat = 'ground_seen_' + label
            path = os.path.join(work, 'textures', flat + '.png')
            painted(blend, [picture(t) for t in layers], half, (x, z), reach).save(path)
            pictures[flat] = path
            meshes = [tp.plain(p, (x, z), reach) for p in pieces]
            for m in meshes:                            # the ground takes the painted picture, laid by position
                if ('GROUND', 1, 'road') in m:
                    verts, _, faces = m.pop(('GROUND', 1, 'road'))
                    # the renderer flips v, so that the picture's first row (least z) is v = 1
                    uvs = [((v[0] + reach) / (2 * reach), (v[2] + reach) / (2 * reach)) for v in verts]
                    m[(flat, 1, 'road')] = (verts, uvs, faces)
            floor = float(ground.height(x, z))
            shots.append({'label': label, 'radius': radius, 'floor': floor, 'meshes': meshes,
                          'eye': (ex - x, ez - z, float(ground.height(ex, ez)) + 1.8),
                          'aim': (ax - x, az - z, float(ground.height(ax, az)) + 0.9)})
    for texture in {k[0] for s in shots for m in s['meshes'] for k in m} - set(pictures):
        data = data_of(texture)
        if data is None:
            print('MISSING TEXTURE', texture)
            continue
        pictures[texture] = os.path.join(work, 'textures', texture.replace('@', '-') + '.png')
        with open(pictures[texture], 'wb') as f:
            f.write(images.png(images.load(data)))
    scene = os.path.join(work, 'grounds.pickle')
    with open(scene, 'wb') as f:
        pickle.dump((shots, pictures), f)
    subprocess.run([blender, '--background', '--factory-startup', '--threads', '4', '--python', os.path.abspath(tp.__file__), '--',
                    scene, out], check=True)


if __name__ == '__main__':
    main()
