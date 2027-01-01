"""Which vehicles stand in a town, and in whose colour.  Changes a layout's `place` list before it is built.

A town that is not a military place has no business being full of army lorries: there they become delivery lorries
(box_truck) and the jeeps become civilian cars, one jeep being left for the guard.  The military vehicles
that remain are painted in the colour of whoever holds the town: the bodywork only (vehicle_paint.py picks it
triangle by triangle), never the wheels, glass, lamps, insides, chassis or canvas.

Who holds what is read from a data file in the shape of the population data (MAPKIT_OWNERS, else
urban/world/population.json beside the kit, if there is one):
    {"factions": {key: {"colour": [r, g, b]}}, "maps": {layout name: {"type": ..., "faction": key}}}
A layout can say it itself with "owner": key or [r, g, b], and "military": true or false.
"""
import functools
import io
import json
import os
import random

import numpy as np
from PIL import Image

import images
import settings
import textures
import vfs
import gamevehicles

MILITARY = ('ural', 'ural_tent', 'ural_open', 'unimog', 'willys', 'gaz', 'uaz', 'btr', 'btr40', 'hummer')
LORRIES = ('ural', 'ural_tent', 'ural_open', 'unimog', 'ural_civ')
CARS = ('car_black', 'car_navy', 'car_silver', 'chevi', 'ford', 'hilux', 'car_offroad')
ARMY_PLACES = ('outpost', 'official')       # map types where army vehicles belong
# textures that carry paintwork (glass, wheels, insides and canvas have their own, and keep them)
PAINTWORK = ('ural', 'ural2', 'ural_body_yelc', 'ural_ext_yel', 'uni_body', 'uni_ext', 'willis_body',
             'uaz_grbody', 'uaz_ext', 'obj_metal@humvee', 'obj_metal@car_gaz69', 'btr40_body', 'obj_metal@btr-70bs')


def owners():
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.environ.get('MAPKIT_OWNERS') or os.path.join(here, '..', '..', 'urban', 'world', 'population.json')
    if not os.path.isfile(path):
        return {}
    with open(path, encoding='utf-8') as f:
        return json.load(f)


@functools.lru_cache(maxsize=None)
def _picture(source, rgb):
    """The game's picture in `rgb` paint, keeping its light, shade, wear and markings."""
    game = vfs.Game(settings.get('game', gamevehicles.DEFAULT_GAME), mods=None)
    path = next(p for p in ('media/%s.dds' % source, 'media/%s.tga' % source) if game.has(p))
    img = Image.open(io.BytesIO(images.png(images.load(game.read(path))))).convert('RGBA')
    alpha = img.getchannel('A')
    pixels = np.asarray(img.convert('RGB'), float)
    hsv = np.asarray(img.convert('RGB').convert('HSV'), float)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    # only bodywork is drawn with this picture, so all of it is paint (camouflage patches too) except what is
    # plainly something else painted into it: bright metal, glass and lamp lenses, red and amber lenses
    bright = np.clip((v - 140) / 25, 0, 1) * np.clip((45 - s) / 15, 0, 1)
    lens = np.clip((s - 130) / 30, 0, 1) * np.clip((v - 90) / 30, 0, 1) * ((h < 22) | (h > 240))
    mask = (1 - bright) * (1 - lens)
    middle = max(float(np.median(v[(v > 20) & (mask > 0.5)])), 1.0)
    # the light and shade, dirt and markings stay as differences of brightness in the new colour
    new = np.clip(np.array(rgb, float) * np.minimum(v / middle, 2.2)[..., None], 0, 255)
    out = pixels + (new - pixels) * mask[..., None]
    done = Image.fromarray(out.astype(np.uint8))
    done.putalpha(alpha)
    buf = io.BytesIO()
    done.save(buf, 'TGA')
    return buf.getvalue()


def painted(texture, tag, rgb):
    """The texture name to use for `texture` in an owner's paint."""
    if texture not in PAINTWORK:
        return texture
    front, _, stem = texture.rpartition('@')
    name = '%smk_%s_%s' % (front + '@' if front else '', stem, tag)
    textures.MAKERS[name] = functools.partial(_picture, texture, tuple(rgb))
    return name


def apply(layout):
    """Returns (swapped, painted)."""
    data = owners()
    entry = data.get('maps', {}).get(layout.get('name'), {})
    faction = layout.get('owner') or entry.get('faction')
    military = layout.get('military')
    if military is None:
        military = entry.get('type') in ARMY_PLACES or not entry and layout.get('military_by_default', True)
    items = layout.get('place', [])
    rng = random.Random(str(layout.get('name')) + ' vehicles')
    swapped = 0
    if not military:
        kept = False
        for k, item in enumerate(items):
            asset = item['asset']
            if asset in LORRIES:
                items[k] = dict(item, asset='box_truck', options={})
            elif asset in MILITARY:
                if faction and not kept:            # one stays for the guard
                    kept = True
                    continue
                items[k] = dict(item, asset=rng.choice(CARS), options={})
            else:
                continue
            swapped += 1
    colour = faction if isinstance(faction, list) else data.get('factions', {}).get(faction, {}).get('colour')
    count = 0
    if colour:
        tag = faction if isinstance(faction, str) else 'own%02x%02x%02x' % tuple(colour)
        for k, item in enumerate(items):
            if item['asset'] in MILITARY:
                items[k] = dict(item, options=dict(item.get('options', {}), paint=(tag, colour)))
                count += 1
    return swapped, count
