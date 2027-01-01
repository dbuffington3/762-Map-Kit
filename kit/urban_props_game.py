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
import geom
import maps
import settings
import urban_textures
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
    # parked cars (their window glass comes with them)
    'game_car_sedan': ('Artrigo', 'EO106car_03_2SHARED', True),
    'game_car_hatch': ('Artrigo', 'EO337car_01_3SHARED', True),
    'game_car_hatch_red': ('Artrigo', 'EO441car_01_1SHARED', True),
    'game_car_hatch_blue': ('Artrigo', 'EO1007car_01_2SHARED', True),
    'game_car_coupe': ('Artrigo', 'EO338car_02_2SHARED', True),
    'game_police_car': ('Kampesino', 'EO111Police_Car_01SHARED', True),
    'game_jeep': ('Artrigo', 'EO1009gaz-69SHARED', True),
    'game_bus': ('FakirovAmbush', 'EO846Object03', True),       # 12.9 x 3.5 x 4 m, lies along x
    # containers, barrels, boxes
    'game_barrel': ('Artrigo', 'EO1423i_barrel_001SHARED', True),
    'game_wood_barrel': ('CiudadDeOro', 'EO780s_wood_barrel_03SHARED', True),
    'game_box': ('Artrigo', 'EO1427i_box_001SHARED', True),
    'game_box_small': ('Artrigo', 'EO1327i_box_005SHARED', False),
    'game_crate_open': ('Artrigo', 'EO1325yashik03', False),
    'game_weapon_crate': ('CiudadDeOro', 'EO489m_outobjects_weaponcrate_002SHARED', True),
    'game_ammo_box': ('Artrigo', 'EO9amunnitiou_crate_2', False),
    'game_cargo_crate': ('Artrigo', 'EO152Object02', True),
    'game_sandbags': ('CoCaplant', 'EO504Cylinder02', True),
    'game_cargo_bin': ('Artrigo', 'EO1453Box02', True),
    'game_container': ('CiudadDeOro', 'EO290Box01', True),
    'game_container_rust': ('CiudadDeOro', 'EO32Box01', True),
    'game_wagon': ('Artrigo', 'EO228Box1231', True),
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
    """(geometry bytes, {record name: (prefix, mesh)}) of one shipped level.  A breakable prop's mesh carries
    its later (broken) frames under 'frames'."""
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
        records[record] = (prefix, dict(own[0], frames=own[1:]))
    return data, records


def _transform(prefix):
    """The turn (3x3, unit rows) and position a breakable prop was placed with, or None."""
    found = re.search(r'Transforms \d+ ((?:-?[\d.e+-]+ ){16})', prefix)
    if not found:
        return None
    m = np.array(found[1].split(), float).reshape(4, 4)
    return m[:3, :3] / np.linalg.norm(m[:3, :3], axis=1)[:, None], m[3, :3]


def _number(record):
    found = re.match(r'EO(\d+)', record)
    return found and found[1]


def _split(data, mesh, wreck=None):
    """[(texture, faces)] of one level mesh, one per material.  Breakable props carry their wrecked skin as a
    second set of faces in the same mesh ("..._broken"): left out, so the thing stands whole."""
    faces = gamemodels.triangles(data, mesh)
    names = [n.replace('\\', '/').split('/')[-1].rsplit('.', 1)[0].lower() for n in gamemodels._materials(data, mesh)]
    if len(names) < 2:
        return [(names[0] if names else mesh['textures'][0].lower().rsplit('.', 1)[0], faces)]
    of_face = np.frombuffer(data, '<u4', len(faces), mesh['ao'])
    out = [(t, [f for f, k in zip(faces, of_face) if k == i]) for i, t in enumerate(names)]
    if wreck:                                   # the last frame: what is left of either set
        return [(t, f) for t, f in out if f]
    whole = [(t, f) for t, f in out if f and not t.endswith('broken')]
    return whole or [(t, f) for t, f in out if f]


@functools.lru_cache(maxsize=None)
def read(name, wreck=False):
    """[(texture, vertices Nx3, uvs Nx2, faces)] in the prop's own directions, feet at y = 0, centred."""
    level, what, _ = MODELS[name]
    data, records = _level(level)
    if isinstance(what, int):
        wanted = [(prefix, mesh) for record, (prefix, mesh) in records.items()
                  if re.match(r'EO%d(\D|$)' % what, record) and not re.search(r'\b(DOOR|DESTRUCTIBLE|DO)\b', prefix)]
    else:
        wanted = [records[what]] if what in records else []
        # the panes of a car are a second object of the same number
        wanted += [value for record, value in records.items()
                   if wanted and _number(record) == _number(what) and 'glass' in record.lower() and not wreck]
    parts, first = [], None
    for prefix, mesh in wanted:
        if wreck and mesh['frames']:
            mesh = mesh['frames'][-1]                   # what is left standing after it burns
        verts = np.array(gamemodels.vertices(data, mesh), float)
        placed = _transform(prefix)
        if placed:
            turn, at = placed
            first = first or (turn, at)
            verts = (verts - first[1]) @ np.linalg.inv(first[0])
        offset = gamemodels._uv_offset(data, mesh)
        if offset is None:
            uvs = np.zeros((mesh['nv'], 2))
        else:
            raw = np.frombuffer(data, np.uint8, mesh['nv'] * mesh['stride'], mesh['vo']).reshape(mesh['nv'], -1)
            uvs = raw[:, offset:offset + 8].copy().view('<f4').astype(float)
        for texture, faces in _split(data, mesh, wreck):
            if wreck:                               # what is gone from the wreck is shrunk to nothing
                faces = [f for f in faces
                         if np.linalg.norm(np.cross(verts[f[1]] - verts[f[0]], verts[f[2]] - verts[f[0]])) > 1e-4]
                if not faces:
                    continue
            used = sorted({int(i) for f in faces for i in f})
            index = {v: k for k, v in enumerate(used)}
            parts.append((texture, verts[used], uvs[used], [tuple(index[int(i)] for i in f) for f in faces]))
    if not parts:
        raise SystemExit('%s: nothing found for %s in %s (a different game version?)' % (name, what, level))
    every = np.concatenate([v for _, v, _, _ in parts])
    lo, hi = every.min(0), every.max(0)
    shift = np.array(((lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2))
    return [(t, v - shift, uv, f) for t, v, uv, f in parts]


def size(name):
    every = np.concatenate([v for _, v, _, _ in read(name)])
    return every.max(0) - every.min(0)


def _glass(name, texture, verts, uvs, face):
    """Is this face of a game lamp the glass the light comes out of?"""
    p = verts[list(face)]
    if name == 'game_lamp':                     # the panes of the lantern: a patch of the post's picture
        u, v = uvs[list(face)].mean(0)
        return 3.7 < p[:, 1].mean() < 4.45 and 0.34 < u < 0.74 and 0.2 < v < 0.5
    if name == 'game_lamp_arm' and texture.endswith('streetlamp_001a') and p[:, 0].min() > 0.18 and p[:, 1].max() < 5.3:
        n = np.cross(p[1] - p[0], p[2] - p[0])  # the bulb, and the inside of the shade over it
        bulb = p[:, 0].min() > 0.4 and p[:, 0].max() < 0.54 and p[:, 1].max() < 5.18
        return bulb or n[1] < -0.5 * np.linalg.norm(n)
    return False


def _lamp_parts(name, lit, wreck=False):
    """read(), with a lamp's glass taken out as parts of its own: (texture, verts, uvs, faces, kind)."""
    for texture, verts, uvs, faces in read(name, wreck):
        if name in POSTS and not wreck:
            glass = [f for f in faces if _glass(name, texture, verts, uvs, f)]
            if glass and (lit or name == 'game_lamp'):      # an unlit hanging bulb is left as the game drew it
                faces = [f for f in faces if f not in glass]
                yield (urban_textures.T('lamp_lit' if lit else 'lamp_off'), verts, uvs, glass,
                       'glow' if lit else 'trim')
        yield texture, verts, uvs, faces, 'trim'


def prop(name):
    """A layout asset function for one of MODELS."""
    def build(rng, lit=True):                   # lit: a lamp's glass glows and gives light; False: a dead one
        p = Piece()
        for texture, verts, uvs, faces, kind in _lamp_parts(name, lit):
            _add_part(p.mesh(texture, 1, kind), verts, uvs, faces)
        if MODELS[name][2]:
            every = np.concatenate([v for _, v, _, _ in read(name)])
            body = every[every[:, 1] < 1.8]
            (x0, z0), (x1, z1) = body[:, (0, 2)].min(0), body[:, (0, 2)].max(0)
            if name in POSTS:
                x = -0.38 if name == 'game_lamp_arm' else 0.0       # the arm's pole is off the middle
                x0, z0, x1, z1 = x - 0.18, -0.18, x + 0.18, 0.18
            p.block(float(x0), float(z0), float(x1), float(z1), 0, min(float(every[:, 1].max()), 2.6))
        return p
    build.__name__ = name
    build.__doc__ = "The game's own model (level %s), read from your copy." % MODELS[name][0]
    return build


def _add_part(mesh, verts, uvs, faces):
    """Add the given faces, with only the corners they use."""
    used = sorted({int(i) for f in faces for i in f})
    index = {v: len(mesh.verts) + k for k, v in enumerate(used)}
    mesh.verts += [tuple(map(float, verts[i])) for i in used]
    mesh.uvs += [tuple(map(float, uvs[i])) for i in used]
    mesh.faces += [tuple(index[int(i)] for i in f) for f in faces]


def stamp(p, name, x=0.0, y=0.0, z=0.0, yaw=0.0, scale=(1.0, 1.0, 1.0), wreck=False, level=1, lit=True):
    """Put a game model into the piece p: yaw in radians, scale (x, y, z) before turning.  wreck: the burnt-out
    skin of a breakable car.  Draws only; the caller blocks what it must."""
    sx, sy, sz = scale
    for texture, verts, uvs, faces, kind in _lamp_parts(name, lit, wreck):
        moved = [(a + x, float(v[1]) * sy + y, b + z) for v in verts
                 for a, b in [geom.turn(float(v[0]) * sx, float(v[2]) * sz, yaw)]]
        _add_part(p.mesh(texture, level, kind), moved, uvs, faces)


PROPS = {name: prop(name) for name in MODELS}
