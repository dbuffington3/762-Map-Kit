"""Props from the player's own copy of the game: benches, chairs, tables, carts, bins, statues, lamps.

The game's maps carry these as objects inside their level geometry (Data/Media.pack).  They are read when a map is
built and nothing of them is kept in the kit: a layout names one, the built level on your machine holds it.  Game
content, so local use only.
"""
import functools
import os
import re

import numpy as np

import azp
import gamemodels
import gamevehicles
import maps
import settings
from geom import Piece

# layout asset name: (level, record name or object number, stops walking?)
MODELS = {
    'game_bench': ('CiudadDeOro', 'EO55benchSHARED', True),
    'game_chair': ('Artrigo', 'EO1415chairSHARED', True),
    'game_stool': ('Artrigo', 'EO238stul2SHARED', True),
    'game_table': ('Artrigo', 'EO238table2SHARED', True),
    'game_plank_table': ('CoCaplant', 'EO1907s_table_01SHARED', True),
    'game_trash_can': ('Artrigo', 'EO139trash_can_01SHARED', True),
    'game_fruit_cart_a': ('Artrigo', 'EO943s_fruitcart_001SHARED', True),
    'game_fruit_cart_b': ('Artrigo', 'EO946s_fruitcart_002SHARED', True),
    'game_hand_cart_a': ('Artrigo', 'EO944s_cart_001SHARED', True),
    'game_hand_cart_b': ('Artrigo', 'EO945s_cart_002SHARED', True),
    'game_statue_monument': ('Artrigo', 1562, True),
    'game_statue_tall': ('Kampesino', 1170, True),
    'game_lamp': ('Artrigo', 103, True),
    'game_lamp_arm': ('Artrigo', 107, True),
    'game_basket': ('Olvidad', 477, False),
    'game_pot': ('CoCaplant', 2004, False),
    'game_bell': ('Olvidad', 1077, False),
}
POSTS = ('game_lamp', 'game_lamp_arm')          # only the post stops anyone, not the reach of the arm


def _media():
    game = settings.get('game', gamevehicles.DEFAULT_GAME)
    path = os.path.join(game, 'Data', 'Media.pack')
    if not os.path.isdir(path):
        raise SystemExit('game props need the game: no %s (save it with: python kit/settings.py --game <folder>)' % path)
    return path


@functools.lru_cache(maxsize=None)
def _level(name):
    """(geometry bytes, {record name: (prefix, mesh)}) of one shipped level."""
    base = os.path.join(_media(), name)
    a = azp.Azp(base + '.azp')
    text = a.read(next(e for e in a.entries if e[0].upper() == 'INDEX.S3P')).decode('cp1251', 'replace')
    with open(base + '_geom.mesh', 'rb') as f:
        data = f.read()
    meshes, records = maps.meshes(data), {}
    for line in text.splitlines():
        found = gamemodels._RECORD.match(line)
        if not found:
            continue
        prefix, files, _, record = found.groups()
        own = [next(meshes) for _ in files.split()]         # the first frame is the unbroken one
        records[record] = (prefix, own[0])
    return data, records


def _transform(prefix):
    """The turn (3x3, unit rows) and position a breakable prop was placed with, or None."""
    found = re.search(r'Transforms \d+ ((?:-?[\d.e+-]+ ){16})', prefix)
    if not found:
        return None
    m = np.array(found[1].split(), float).reshape(4, 4)
    return m[:3, :3] / np.linalg.norm(m[:3, :3], axis=1)[:, None], m[3, :3]


@functools.lru_cache(maxsize=None)
def read(name):
    """[(texture, vertices Nx3, uvs Nx2, faces)] in the prop's own directions, feet at y = 0, centred."""
    level, what, _ = MODELS[name]
    data, records = _level(level)
    if isinstance(what, int):
        wanted = [(prefix, mesh) for record, (prefix, mesh) in records.items()
                  if re.match(r'EO%d(\D|$)' % what, record) and not re.search(r'\b(DOOR|DESTRUCTIBLE|DO)\b', prefix)]
    else:
        wanted = [records[what]] if what in records else []
    parts = []
    for prefix, mesh in wanted:
        verts = np.array(gamemodels.vertices(data, mesh), float)
        placed = _transform(prefix)
        if placed:
            turn, at = placed
            verts = (verts - at) @ np.linalg.inv(turn)
        offset = gamemodels._uv_offset(data, mesh)
        if offset is None:
            uvs = np.zeros((mesh['nv'], 2))
        else:
            raw = np.frombuffer(data, np.uint8, mesh['nv'] * mesh['stride'], mesh['vo']).reshape(mesh['nv'], -1)
            uvs = raw[:, offset:offset + 8].copy().view('<f4').astype(float)
        texture = mesh['textures'][0].replace('\\', '/').split('/')[-1].rsplit('.', 1)[0].lower()
        parts.append((texture, verts, uvs, gamemodels.triangles(data, mesh)))
    if not parts:
        raise SystemExit('%s: nothing found for %s in %s (a different game version?)' % (name, what, level))
    every = np.concatenate([v for _, v, _, _ in parts])
    lo, hi = every.min(0), every.max(0)
    shift = np.array(((lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2))
    return [(t, v - shift, uv, f) for t, v, uv, f in parts]


def size(name):
    every = np.concatenate([v for _, v, _, _ in read(name)])
    return every.max(0) - every.min(0)


def prop(name):
    """A layout asset function for one of MODELS."""
    def build(rng):
        p = Piece()
        for texture, verts, uvs, faces in read(name):
            mesh = p.mesh(texture, 1, 'trim')
            base = len(mesh.verts)
            mesh.verts += [tuple(map(float, v)) for v in verts]
            mesh.uvs += [tuple(map(float, t)) for t in uvs]
            mesh.faces += [tuple(int(i) + base for i in f) for f in faces]
        if MODELS[name][2]:
            every = np.concatenate([v for _, v, _, _ in read(name)])
            body = every[every[:, 1] < 1.8]
            (x0, z0), (x1, z1) = body[:, (0, 2)].min(0), body[:, (0, 2)].max(0)
            if name in POSTS:
                x0, z0, x1, z1 = -0.18, -0.18, 0.18, 0.18
            p.block(float(x0), float(z0), float(x1), float(z1), 0, min(float(every[:, 1].max()), 2.6))
        return p
    build.__name__ = name
    build.__doc__ = "The game's own model (level %s), read from your copy." % MODELS[name][0]
    return build


PROPS = {name: prop(name) for name in MODELS}
