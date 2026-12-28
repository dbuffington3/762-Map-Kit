"""Put the kit's assets beside the game's own and measure both: same camera, same light, same scale.

    blender --background --factory-startup --python kit/urban_compare.py -- <out dir> [--only class,class]
            [--before <pieces.pkl>]
    python kit/urban_compare.py --dump <pieces.pkl>      save this kit's pieces, to show later as "before"

For every class in CLASSES <out dir> gets model_<class>.jpg (before if given, ours, the game's; labelled) and the folder
gets model_metrics.md / .json:

    tris       triangles of one piece
    texels/m   texture pixels per metre of surface, the area-weighted median
    light      mean brightness of the textures as mapped, 0-255
    sat        mean colour saturation, 0-1
    wear       spread of brightness across the surfaces (grime, rust, lettering)

and a mark out of 10 for detail, texel density, colour and wear: 10 within a quarter of the game's figure (detail:
no less than half as many triangles), falling to 1 at four times off.  Silhouette is for your eyes: the sheets are
what to judge it from.  The pictures show the game's art: keep <out dir> out of any repository.
"""
import json
import math
import os
import pickle
import random
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'scripts')]

# class -> (our asset names, the game's nearest)
CLASSES = {
    'cars': (['burnt_car'], ['game_car_sedan']),
    'pickup': (['pickup'], ['hilux']),
    'lorry': (['truck'], ['ural_tent']),
    'bus': (['bus'], ['ural_tent']),
    'rail': (['wagon'], ['game_wagon']),
    'car_stack': (['car_stack'], ['game_car_coupe']),
    'crates': (['crates'], ['game_weapon_crate']),
    'crate_cover': (['crate_row'], ['game_weapon_crate']),
    'racking': (['rack'], ['game_box']),
    'drums': (['drums'], ['game_barrel']),
    'tyres': (['tyres'], ['willys']),
    'containers': (['container'], ['game_container']),
    'sandbags': (['sandbags'], ['game_sandbags']),
    'dumpster': (['skip', 'dumpster'], ['game_cargo_bin']),
    'bins': (['bin_cluster'], ['game_trash_can']),
    'rubbish': (['bin_bags', 'rubbish'], ['game_crate_open']),
    'pallets': (['pallets', 'pallet_lean'], ['game_plank_table']),
    'street_furniture': (['bench', 'street_lamp', 'utility_pole'], ['game_bench', 'game_lamp']),
    'carts': (['street_cart', 'produce_cart'], ['game_hand_cart_a']),
    'market': (['market_stall', 'stall_slope'], ['game_fruit_cart_a']),
    'kiosk': (['kiosk', 'bus_shelter'], ['game_fruit_cart_a']),
    'walls': (['compound_wall'], ['game_sandbags']),
    'services': (['wall_pipes', 'meter_bank', 'ac_unit'], ['game_lamp_arm']),
}


def pieces(names):
    """{name: [(texture, verts, uvs, faces, kind)]} of this kit's assets, seed 3."""
    import urban_prefabs      # noqa: F401  (registers everything)
    import assets
    out = {}
    for name in names:
        if name not in assets.ASSETS:
            continue
        piece = assets.ASSETS[name](random.Random(3))
        out[name] = [(texture, np.array(m.verts, float), np.array(m.uvs, float), list(m.faces), kind)
                     for (texture, _, kind), m in piece.meshes.items() if kind != 'inner' and m.faces]
    return out


def _picture(texture, cache={}):
    """The texture as (h, w, 3) floats, ours or the game's; None if neither has it."""
    if texture not in cache:
        import images
        import urban_textures
        data = None
        if texture in urban_textures.MAKERS:
            data = urban_textures.MAKERS[texture]()
        else:
            import settings
            import vfs
            import gamevehicles
            if 'game' not in cache:
                cache['game'] = vfs.Game(settings.get('game', gamevehicles.DEFAULT_GAME), mods=None)
            for path in ('media/%s.dds' % texture, 'media/%s.tga' % texture):
                if cache['game'].has(path):
                    data = cache['game'].read(path)
                    break
        if data is None:
            cache[texture] = None
        else:
            w, h, px = images.load(data)
            cache[texture] = np.frombuffer(bytes(px), np.uint8).reshape(h, w, 4)[..., :3].astype(float)
    return cache[texture]


def measure(parts):
    """The figures of one piece (see the module's text)."""
    density, area_of, colours, weights = [], [], [], []
    tris = sum(len(p[3]) for p in parts)
    spread = np.random.default_rng(0).random((24, 2))
    flip = spread.sum(1) > 1
    spread[flip] = 1 - spread[flip]
    for texture, verts, uvs, faces, _ in parts:
        image = _picture(texture)
        if image is None:
            continue
        h, w = image.shape[:2]
        for f in faces:
            a, b, c = (verts[i] for i in f)
            area = np.linalg.norm(np.cross(b - a, c - a)) / 2
            if area < 1e-5:
                continue
            ta, tb, tc = (uvs[i] for i in f)
            d, e = tb - ta, tc - ta
            texels = abs(d[0] * e[1] - d[1] * e[0]) / 2 * w * h
            density.append(math.sqrt(texels / area))
            area_of.append(area)
            at = ta + spread[:, :1] * d + spread[:, 1:] * e
            colours.append(image[(np.floor(at[:, 1] * h).astype(int)) % h, (np.floor(at[:, 0] * w).astype(int)) % w])
            weights.append(np.full(len(spread), area / len(spread)))
    if not density:
        raise ValueError('nothing to measure: %s' % [(p[0], len(p[3]), _picture(p[0]) is None) for p in parts])
    order = np.argsort(density)
    middle = np.cumsum(np.array(area_of)[order])
    texel = np.array(density)[order][np.searchsorted(middle, middle[-1] / 2)]
    colours, weights = np.concatenate(colours), np.concatenate(weights)
    light = colours @ (0.299, 0.587, 0.114)
    top = colours.max(1)
    sat = (top - colours.min(1)) / np.maximum(top, 1)
    mean = float(np.average(light, weights=weights))
    return {'tris': tris, 'texels/m': round(float(texel), 1), 'light': round(mean, 1),
            'sat': round(float(np.average(sat, weights=weights)), 3),
            'wear': round(float(math.sqrt(np.average((light - mean) ** 2, weights=weights))), 1)}


def marks(ours, game):
    def ratio(a, b):
        off = abs(math.log2(max(a, 1e-3) / max(b, 1e-3)))
        return int(round(max(1.0, min(10.0, 10 - (off - math.log2(1.25)) * 9 / (2 - math.log2(1.25))))))

    return {'detail': 10 if ours['tris'] >= game['tris'] / 2 else ratio(ours['tris'], game['tris'] / 2),
            'texels': ratio(ours['texels/m'], game['texels/m']),
            'colour': max(1, int(round(10 - max(0, abs(ours['light'] - game['light']) - 15) / 8
                                       - max(0, abs(ours['sat'] - game['sat']) - 0.08) * 20))),
            'wear': ratio(ours['wear'] + 4, game['wear'] + 4)}


def width(parts):
    every = np.concatenate([p[1] for p in parts])
    return every.min(0), every.max(0)


def render(path, rows):
    """rows: [(label, parts)], stood side by side along x and photographed from the front and above."""
    import bpy
    from mathutils import Vector
    import urban_preview_shot as shot
    scene = shot.stage(1500, 620, 16)
    scene.cycles.transparent_max_bounces = 64
    gap, x, items = 1.2, 0.0, []
    for label, parts in rows:
        lo, hi = width(parts)
        # long things along z are turned to show their sides
        items.append((label, parts, x - lo[0], x, x + hi[0] - lo[0]))
        x += hi[0] - lo[0] + gap
    size = max(1.0, x / 14)
    for label, parts, shift, x0, x1 in items:
        for texture, verts, uvs, faces, kind in parts:
            shot.mesh(texture, verts + (shift, 0, 0), uvs, faces, kind)
        font = bpy.data.curves.new(label, 'FONT')
        font.body, font.size, font.align_x = label, 0.32 * size, 'CENTER'
        text = bpy.data.objects.new(label, font)
        text.location = ((x0 + x1) / 2, max(width(p)[1][2] for _, p, *_ in items) + 0.6 * size, 0.02)
        text.rotation_euler = (0, 0, math.pi)
        text.data.materials.append(shot.plain('ink', (0.0, 0.0, 0.0)))
        scene.collection.objects.link(text)
    bpy.context.view_layer.update()
    points = [ob.matrix_world @ Vector(c) for ob in scene.collection.all_objects
              if ob.type in ('MESH', 'FONT') and (ob.type == 'FONT' or ob.data.materials[0].name != 'earth')
              for c in ob.bound_box]
    t, p = math.radians(18), math.radians(26)
    towards = Vector((math.sin(t) * math.cos(p), math.cos(t) * math.cos(p), math.sin(p)))
    camera = scene.camera
    camera.rotation_euler = (-towards).to_track_quat('-Z', 'Y').to_euler()
    matrix = camera.rotation_euler.to_matrix()
    right, up = matrix.col[0], matrix.col[1]
    xs, ys = [q.dot(right) for q in points], [q.dot(up) for q in points]
    depth = sum((q.dot(towards) for q in points), 0.0) / len(points)
    camera.location = right * ((max(xs) + min(xs)) / 2) + up * ((max(ys) + min(ys)) / 2) + towards * (depth + 250)
    camera.data.clip_end = 1000
    camera.data.ortho_scale = 1.04 * max(max(xs) - min(xs), (max(ys) - min(ys)) * 1500 / 620, 3.0)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def main():
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    only = before = None
    if '--only' in args:
        at = args.index('--only')
        only = args[at + 1].split(',')
        del args[at:at + 2]
    if '--before' in args:
        at = args.index('--before')
        with open(args[at + 1], 'rb') as f:
            before = pickle.load(f)
        del args[at:at + 2]
    wanted = sorted({n for ours, game in CLASSES.values() for n in ours + game})
    if args[0] == '--dump':
        with open(args[1], 'wb') as f:
            pickle.dump(pieces(wanted), f)
        return
    out = os.path.abspath(args[0])
    os.makedirs(out, exist_ok=True)
    have = pieces(wanted)
    try:
        import bpy                                         # noqa: F401
        drawing = True
    except ImportError:
        drawing = False
    if drawing:
        _load_shot(out)
    table = {}
    for name, (ours, game) in CLASSES.items():
        if only and name not in only:
            continue
        ref = measure(have[game[0]])
        table[name] = {'game': dict(ref, name=game[0]), 'ours': {}}
        rows = []
        for n in ours:
            if n not in have:
                continue
            figures = measure(have[n])
            table[name]['ours'][n] = dict(figures, marks=marks(figures, ref))
            if before and n in before:
                figures = measure(before[n])
                table[name].setdefault('before', {})[n] = dict(figures, marks=marks(figures, ref))
                rows.append(('before: ' + n, before[n]))
            rows.append((n, have[n]))
        rows += [('GAME: ' + n, have[n]) for n in game]
        if drawing:
            render(os.path.join(out, 'model_%s.jpg' % name), rows)
            print('rendered', name, flush=True)
    with open(os.path.join(out, 'model_metrics.json'), 'w') as f:
        json.dump(table, f, indent=1)
    lines = ['| class | piece | tris | texels/m | light | sat | wear | detail | texels | colour | wear |',
             '|---|---|---|---|---|---|---|---|---|---|---|']
    for name, row in table.items():
        g = row['game']
        lines.append('| %s | game %s | %d | %s | %s | %s | %s | | | | |' % (name, g['name'], g['tris'], g['texels/m'],
                                                                     g['light'], g['sat'], g['wear']))
        for when, key in (('before ', 'before'), ('', 'ours')):
            for n, m in row.get(key, {}).items():
                k = m['marks']
                lines.append('| %s | %s%s | %d | %s | %s | %s | %s | %d | %d | %d | %d |' % (
                    name, when, n, m['tris'], m['texels/m'], m['light'], m['sat'], m['wear'], k['detail'], k['texels'],
                    k['colour'], k['wear']))
    with open(os.path.join(out, 'model_metrics.md'), 'w') as f:
        f.write('\n'.join(lines) + '\n')


def _load_shot(out):
    """The camera, light and textures of urban_preview.py as a module, with a way to add one mesh."""
    import types
    import settings
    import gamevehicles
    with open(os.path.join(HERE, 'urban_preview.py'), encoding='utf-8') as f:
        source = f.read().split('# ------------------------------------------------------------------------------------------- textures')[0]
    with open(os.path.join(HERE, 'urban_preview_props.py'), encoding='utf-8') as f:
        other = f.read()
    source += other[other.index('def one_sided'):other.index('def add_culled')]
    source += '''
def mesh(texture, verts, uvs, faces, kind):
    data = bpy.data.meshes.new(texture)
    moved = [np.array(v, float) for v in verts]
    for f in faces:
        n = np.cross(verts[f[1]] - verts[f[0]], verts[f[2]] - verts[f[0]])
        n /= np.linalg.norm(n) or 1.0
        for i in f:
            moved[i] = verts[i] + 0.002 * n
    data.from_pydata([(v[0], v[2], v[1]) for v in moved], [], [list(f)[::-1] for f in faces])
    layer = data.uv_layers.new()
    for face in data.polygons:
        for loop in face.loop_indices:
            u, v = uvs[data.loops[loop].vertex_index]
            layer.data[loop].uv = (u, 1.0 - v)
    mat = material(texture, kind in ('leaf', 'decal', 'blend'))
    one_sided(mat)
    data.materials.append(mat)
    bpy.context.collection.objects.link(bpy.data.objects.new(texture, data))
'''
    module = types.ModuleType('urban_preview_shot')
    module.__file__ = os.path.join(HERE, 'urban_preview.py')
    keep = sys.argv
    sys.argv = ['x', '--', settings.get('game', gamevehicles.DEFAULT_GAME), os.path.join(out, 'work')]
    exec(compile(source, 'urban_preview_shot', 'exec'), module.__dict__)
    sys.argv = keep
    sys.modules['urban_preview_shot'] = module


if __name__ == '__main__':
    main()
