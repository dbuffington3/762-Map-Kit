"""Civilian cars made from the game's own: the same cars in other paint, and two new shapes pulled from them.
Also the delivery lorry (box_truck), a model of our own read from outside the kit.

Like urban_props_game, everything is read from the player's copy when a map is built; nothing of the game is kept here.
"""
import functools
import io
import os

import numpy as np
from PIL import Image

import images
import textures
import urban_prefabs
import urban_props_game as game_props
import urban_textures
from urban_textures_art import map_sign
import vfs
import settings
import gamevehicles
from geom import Piece

# new texture name -> (the game's texture it is painted over, the new paint)
PAINTS = {
    'obj_metal@mk_car_black': ('obj_metal@car_03_2', (24, 24, 28)),
    'obj_metal@mk_car_navy': ('obj_metal@car_02_2', (28, 40, 78)),
    'obj_metal@mk_car_silver': ('obj_metal@car_01_3', (128, 134, 144)),
    'obj_metal@mk_car_green': ('obj_metal@car_01_3', (40, 66, 50)),
}


@functools.lru_cache(maxsize=None)
def _paint(name):
    """The game's picture with its paintwork in another colour.  Paint is what has the hue of the middle of the
    car's side; chrome, lamps, plates and rubber keep theirs."""
    source, colour = PAINTS[name]
    game = vfs.Game(settings.get('game', gamevehicles.DEFAULT_GAME), mods=None)
    path = next(p for p in ('media/%s.dds' % source, 'media/%s.tga' % source) if game.has(p))
    img = Image.open(io.BytesIO(images.png(images.load(game.read(path))))).convert('RGB')
    hsv = np.asarray(img.convert('HSV'), float)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    height, width = h.shape
    side = (slice(int(height * .11), int(height * .22)), slice(int(width * .08), int(width * .6)))
    body_h, body_v = np.median(h[side]), np.median(v[side])
    away = np.abs((h - body_h + 128) % 256 - 128)
    wide, pale = (34, 4) if source == 'obj_metal@car_03_2' else (14, 16)     # the saloon's green varies most
    mask = np.clip((wide - away) / 5, 0, 1) * np.clip((s - pale) / 8, 0, 1)
    new = np.array(colour, float) + ((v - body_v) * 0.55)[..., None]            # the old light and shade
    rgb = np.asarray(img, float)
    out = rgb + (np.clip(new, 0, 255) - rgb) * mask[..., None]
    buf = io.BytesIO()
    Image.fromarray(out.astype(np.uint8)).save(buf, 'TGA')
    return buf.getvalue()


for _name in PAINTS:
    textures.MAKERS[_name] = functools.partial(_paint, _name)


def _long(texture, verts):
    """A long saloon: the hood and the boot drawn out, the cabin left as it is.  The cuts are just behind the front
    wheels' arches (the front is +z) and behind the rear ones, so each wheel moves, or stays, in one piece."""
    out = verts.copy()
    z = verts[:, 2]
    out[z > 1.05, 2] += 0.55
    out[z < -1.7, 2] -= 0.35
    return out


def _offroad(texture, verts):
    """A small four-wheel drive: the body a little raised and deepened, on slightly bigger wheels."""
    out = verts.copy()
    if texture == 'weels':
        for sx in (-1, 1):
            for sz in (-1, 1):
                one = (verts[:, 0] * sx > 0) & (verts[:, 2] * sz > 0)
                if not one.any():
                    continue
                centre = (verts[one].min(0) + verts[one].max(0)) / 2
                centre[1] = verts[one][:, 1].min()
                out[one] = centre + (verts[one] - centre) * 1.12
                out[one, 0] *= 1.03
                out[one, 2] *= 1.02
        return out
    out *= (1.03, 1.1, 1.02)
    out[:, 1] += 0.1
    return out


def _car(name, source, paint, shape=None):
    def build(rng):
        p = Piece()
        every = []
        for texture, verts, uvs, faces in game_props.read(source):
            moved = shape(texture, verts) if shape else verts
            game_props._add_part(p.mesh(paint if texture.startswith('obj_metal@car') else texture, 1, 'trim'),
                                 moved, uvs, faces)
            every.append(moved)
        every = np.concatenate(every)
        lo, hi = every.min(0), every.max(0)
        p.block(float(lo[0]), float(lo[2]), float(hi[0]), float(hi[2]), 0, float(hi[1]))
        return p
    build.__name__ = name
    return build


# The delivery lorry is a model textured from a photograph, not drawn here.  It is kept outside the
# kit: mesh.npz (verts, uvs, faces in the kit's frame, metres, wheels at y = 0) and texture.tga.  CREDIT.txt beside
# them names the photograph.  MAPKIT_MODELS says where, else urban/assets/models beside the kit.
TRUCK = 'obj_metal@mk_boxtruck'


def _models():
    here = os.path.dirname(os.path.abspath(__file__))
    return os.environ.get('MAPKIT_MODELS') or os.path.join(here, '..', '..', 'urban', 'assets', 'models')


@functools.lru_cache(maxsize=None)
def _truck():
    with np.load(os.path.join(_models(), 'box_truck', 'mesh.npz')) as d:
        return d['verts'].astype(float), d['uvs'].astype(float), [tuple(map(int, f)) for f in d['faces']]


def _truck_picture():
    with open(os.path.join(_models(), 'box_truck', 'texture.tga'), 'rb') as f:
        return f.read()


textures.MAKERS[TRUCK] = _truck_picture


def box_truck(rng, firm=None):
    """A delivery lorry: cab at +z, a closed cargo box behind with a firm's board on each side.  7.4 x 2.5 x 3.75.
    Without the model's files, the game's own civilian lorry stands in."""
    rng.choice(range(5))                    # the draw the old cab colour took: what follows on a map stays as it was
    name = firm or rng.choice(urban_textures.SIGNS[16:])
    if not os.path.isfile(os.path.join(_models(), 'box_truck', 'mesh.npz')):
        print('box_truck: no model in %s, using the game\'s civilian lorry' % _models())
        return gamevehicles.vehicle(gamevehicles.MODELS['ural_civ'])(rng)
    p = Piece()
    verts, uvs, faces = _truck()
    game_props._add_part(p.mesh(TRUCK, 1, 'trim'), verts, uvs, faces)
    name = map_sign(p, name)
    for side in (1, -1):
        urban_prefabs._panel(p, (side, 0), side * 1.25, -1.58, 2.35, 3.25, 3.2, urban_textures.T('signs'),
                             urban_textures.sign_uv(name), off=0.035)
    # never drawn: a closed shell just inside the cargo box, so that no gap in the model lets sight or a bullet through
    x, y0, y1, z0, z1 = 1.18, 1.28, 3.65, -3.52, 0.40
    shell = p.mesh(urban_textures.T('iron'), 1, 'unseen')
    for k in (-1, 1):
        shell.poly([(k * x, y0, z0), (k * x, y0, z1), (k * x, y1, z1), (k * x, y1, z0)], [(0, 0)] * 4, (k, 0, 0))
    for z, k in ((z0, -1), (z1, 1)):
        shell.poly([(-x, y0, z), (x, y0, z), (x, y1, z), (-x, y1, z)], [(0, 0)] * 4, (0, 0, k))
    for y, k in ((y0, -1), (y1, 1)):
        shell.poly([(-x, y, z0), (x, y, z0), (x, y, z1), (-x, y, z1)], [(0, 0)] * 4, (0, k, 0))
    p.block(-1.3, -3.7, 1.3, 3.7, 0, 2.6)
    return p


PROPS = {f.__name__: f for f in (
    box_truck,
    _car('car_black', 'game_car_sedan', 'obj_metal@mk_car_black'),
    _car('car_navy', 'game_car_coupe', 'obj_metal@mk_car_navy'),
    _car('car_silver', 'game_car_hatch', 'obj_metal@mk_car_silver'),
    _car('car_limousine', 'game_car_sedan', 'obj_metal@mk_car_black', _long),
    _car('car_offroad', 'game_car_hatch', 'obj_metal@mk_car_green', _offroad))}
