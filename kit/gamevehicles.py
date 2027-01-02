"""Vehicles and the helicopter from the player's own copy of the game, as pieces a layout can place.

The game ships them as text DirectX meshes in Data\\HardLife.zip (ACTORS\\DESTRUCTIBLES).  They are read at build
time and nothing of them is kept in the kit: a layout names a model, the built level (on your machine) holds it.
"""
import functools
import os
import re
import zipfile

import numpy as np

from geom import Piece

DEFAULT_GAME = r'C:\Program Files (x86)\Steam\steamapps\common\7.62 Hard Life'
_cache = {}


def _archive():
    import settings
    game = settings.get('game', DEFAULT_GAME)
    path = os.path.join(game, 'Data', 'HardLife.zip')
    if not os.path.isfile(path):
        raise SystemExit('game vehicles need the game: no %s (save it with: python kit/settings.py --game <folder>)' % path)
    if path not in _cache:
        _cache[path] = zipfile.ZipFile(path)
    return _cache[path]


def _block(text, name, start=0):
    """The text between the braces of the next `name ... {`, and where it ends."""
    found = re.compile(r'\b%s\b[^{};"]*\{' % name).search(text, start)
    if not found:
        return None, start
    depth, at = 1, found.end()
    for brace in re.finditer(r'[{}]', text[found.end():]):
        depth += 1 if brace[0] == '{' else -1
        if not depth:
            at = found.end() + brace.start()
            break
    return text[found.end():at], at


_NUMBER = r'-?\d+(?:\.\d*)?(?:[eE]-?\d+)?'


def read(name):
    """[(texture, vertices Nx3, uvs Nx2, faces)] of one model, one entry per texture."""
    text = _archive().read('ACTORS/DESTRUCTIBLES/%s.ACT' % name).decode('latin-1')
    whole = text                                          # materials are declared before the mesh
    text = re.sub(r'template\s+\w+\s*\{[^}]*\}', '', text)
    mesh, _ = _block(text, 'Mesh')
    numbers = iter(re.finditer(_NUMBER, mesh))
    take = lambda: float(next(numbers)[0])
    verts = np.array([[take(), take(), take()] for _ in range(int(take()))])
    faces = [[int(take()) for _ in range(int(take()))] for _ in range(int(take()))]

    coords, _ = _block(mesh, 'MeshTextureCoords')
    values = [float(v) for v in re.findall(_NUMBER, coords)]
    uvs = np.array(values[1:1 + 2 * int(values[0])]).reshape(-1, 2)

    listed, _ = _block(mesh, 'MeshMaterialList')
    head = re.match(r'\s*(\d+)\s*;\s*(\d+)\s*;([\d\s,]*)[;,]*', listed)
    count, per_face = int(head[1]), [int(v) for v in re.findall(r'\d+', head[3])]
    rest, textures, at = listed[head.end():], [], 0
    named = {m[1]: m.end() for m in re.finditer(r'\bMaterial\s+([\w.-]+)\s*\{', text)}
    for found in re.finditer(r'\bMaterial\b[^{}]*\{|\{\s*([\w.-]+)\s*\}', rest):
        if found.start() < at:
            continue
        if found[1]:                                      # a reference to a material declared earlier
            body = text[named[found[1]]:named[found[1]] + 600].split('Material ')[0]
        else:
            body, at = _block(rest, 'Material', found.start())
        texture = re.search(r'TextureFilename[^{]*\{\s*"([^"]*)"', body or '')
        textures.append(os.path.splitext(texture[1])[0].lower() if texture else '')
    textures += [''] * (count - len(textures))
    per_face += per_face[-1:] * (len(faces) - len(per_face))

    out = {}
    for face, material in zip(faces, per_face):
        out.setdefault(textures[material], []).extend((face[0], face[k], face[k + 1]) for k in range(1, len(face) - 1))
    return [(texture, verts, uvs, tris) for texture, tris in out.items()]


# layout asset name: model in the game
MODELS = {'ural': 'URAL_0', 'ural_tent': 'URAL_TENT_0', 'ural_open': 'URAL_OPEN_0', 'willys': 'WILLYS_0',
          'ford': 'FORD_0', 'uaz': 'UAZ_469_0', 'btr': 'BTR_0', 'btr40': 'BTR40_0', 'hilux': 'HILUX_0',
          'hummer': 'HUMMER_0', 'huey': 'UH-1', 'chevi': 'CHEVI_0', 'benz': 'BENZ_0', 'gaz': 'GAZ_0',
          'police': 'POLICECAR_0', 'ural_civ': 'URAL_CIV_0', 'unimog': 'UNIMOG_0'}


@functools.lru_cache(maxsize=None)
def placed(model):
    """The model's parts turned and moved as the kit places it: front +z, standing on y = 0, centred."""
    parts = read(model)
    every = np.concatenate([v[np.unique(np.array(t))] for _, v, _, t in parts])
    lo, hi = every.min(0), every.max(0)
    if hi[0] - lo[0] > hi[2] - lo[2]:                   # most are drawn facing +x; the kit's front is +z
        parts = [(t, np.column_stack((-v[:, 2], v[:, 1], v[:, 0])), uv, f) for t, v, uv, f in parts]
        every = np.column_stack((-every[:, 2], every[:, 1], every[:, 0]))
        lo, hi = every.min(0), every.max(0)
    shift = np.array(((lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2))
    return [(t, v - shift, uv, f) for t, v, uv, f in parts], every - shift


@functools.lru_cache(maxsize=None)
def _bodywork(model):
    """Which triangles take an owner's paint (found once: it takes some seconds)."""
    import vehicle_paint
    import vehicles
    key = next(k for k, m in MODELS.items() if m == model)
    return vehicle_paint.bodywork(key, placed(model)[0], vehicles.PAINTWORK)


def vehicle(model):
    """A layout asset function for the game's model `model` (e.g. 'URAL_0').  paint: (tag, (r, g, b)) puts an
    owner's colour on its bodywork only (vehicles.py, vehicle_paint.py)."""
    def build(rng, paint=None):
        parts, body = placed(model)
        p = Piece()
        for n, (texture, verts, uvs, tris) in enumerate(parts):
            worn = {'mirror_rnd': 'mirror', '': 'obj_metal@barrel_001j'}.get(texture, texture)
            shares = [(worn, tris)]
            if paint:
                import vehicles
                painted = _bodywork(model)[n]
                shares = [(worn, [t for t, yes in zip(tris, painted) if not yes]),
                          (vehicles.painted(worn, *paint), [t for t, yes in zip(tris, painted) if yes])]
            for name, share in shares:
                if not share:
                    continue
                mesh, index = p.mesh(name), {}
                for tri in share:
                    for v in tri:
                        if v not in index:
                            index[v] = len(mesh.verts)
                            mesh.verts.append(tuple(map(float, verts[v])))
                            mesh.uvs.append(tuple(map(float, uvs[v])))
                    mesh.faces.append(tuple(index[v] for v in tri))
        # what a walker meets: the box round everything at body height, not the rotor disc or an aerial
        low = body[(body[:, 1] > 0.2) & (body[:, 1] < 1.8)]
        p.block(low[:, 0].min(), low[:, 2].min(), low[:, 0].max(), low[:, 2].max(), 0,
                min(np.ptp(body[:, 1]), 2.6))
        return p
    build.__name__ = model
    return build
