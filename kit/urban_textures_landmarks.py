"""Weathered textures for the landmark prefabs (urban_props_landmarks.py), drawn by code.

Importing this module adds them to urban_textures.  As there, the start of a name decides how the game treats the
surface.
"""
import numpy as np

import urban_textures as ut
from urban_textures import SIZE, _add, _fbm, _grain, _mix, _shade, _smooth, _solid, _tga

PAINTS = {'white': (150, 147, 134), 'red': (142, 58, 44), 'green': (72, 104, 82), 'blue': (62, 94, 128),
          'yellow': (198, 152, 52), 'orange': (184, 102, 46), 'olive': (102, 102, 68), 'brown': (118, 74, 52),
          'black': (48, 46, 44)}


def worn(colour, seams=True):
    """Old painted steel: faded, streaked by rain, rusting through."""
    y, x = np.mgrid[0:SIZE, 0:SIZE]
    seed = 700 + sorted(PAINTS).index(colour) * 9
    img = _shade(_solid(PAINTS[colour]), (_fbm(seed, 4, 5) - 0.5) * 34 + _grain(seed + 1, 4))
    img = _mix(img, (132, 78, 44), _smooth(ut._noise(seed + 2, (48, 4)), 0.66, 0.95) * 0.5)      # rust streaks
    img = _mix(img, (108, 58, 34), _smooth(_fbm(seed + 3, 7, 5), 0.6, 0.72) * 0.85)
    img = _mix(img, (58, 40, 30), _smooth(_fbm(seed + 4, 12, 4), 0.66, 0.76) * 0.7)
    if seams:
        img = np.where((((x % 128) < 3) | ((y % 128) < 2))[..., None], img * 0.72, img)
        rivet = ((x % 128 > 6) & (x % 128 < 11) & (y % 24 < 5))
        img = np.where(rivet[..., None], img * 0.62, img)
    return _tga(img)


def rust():
    img = _shade(_solid((106, 72, 50)), (_fbm(801, 6, 5) - 0.5) * 60 + _grain(802, 12))
    img = _mix(img, (66, 40, 30), _smooth(_fbm(803, 9, 4), 0.52, 0.68) * 0.8)
    img = _mix(img, (140, 96, 58), _smooth(_fbm(804, 14, 3), 0.6, 0.75) * 0.7)
    img = _mix(img, (112, 108, 100), _smooth(_fbm(805, 5, 4), 0.66, 0.78) * 0.5)
    return _tga(img)


def alum():
    y, x = np.mgrid[0:SIZE, 0:SIZE]
    img = _shade(_solid((150, 154, 152)), (_fbm(811, 5, 5) - 0.5) * 44 + _grain(812, 4))
    img = _mix(img, (96, 90, 72), _smooth(_fbm(813, 6, 5), 0.55, 0.75) * 0.7)
    img = np.where((((x % 64) < 2) | ((y % 96) < 2))[..., None], img * 0.7, img)
    return _tga(img)


def glass():
    y, x = np.mgrid[0:SIZE, 0:SIZE]
    img = _shade(_solid((46, 60, 66)), (_fbm(821, 3, 4) - 0.5) * 30 + (((x + y) % 256) < 40) * 16.0)
    img = _mix(img, (128, 118, 96), _smooth(_fbm(822, 6, 4), 0.6, 0.8) * 0.45)
    img = np.where((((x % 128) < 7) | ((y % 256) < 8))[..., None], np.array((74, 70, 62.0)), img)
    return _tga(img)


def old_stone():
    """Tomb and monument stone gone green and black."""
    img = _shade(_solid((150, 146, 130)), (_fbm(831, 5, 5) - 0.5) * 40 + _grain(832, 9))
    img = _mix(img, (78, 92, 54), _smooth(_fbm(833, 6, 5), 0.54, 0.7) * 0.75)
    img = _mix(img, (52, 50, 44), _smooth(ut._noise(834, (40, 4)), 0.64, 0.95) * 0.6)
    img = _mix(img, (176, 168, 146), _smooth(_fbm(835, 16, 2), 0.68, 0.76) * 0.6)
    return _tga(img)


def aqueduct_stone():
    """Squared blocks laid in courses, dark with rain below the joints and with a little moss in them."""
    y, x = np.mgrid[0:SIZE, 0:SIZE]
    row = y // 64
    sx = (x + (row % 2) * 48) % SIZE
    wide = SIZE // 2
    tone = np.random.default_rng(861).normal(0, 11, (16, 8))[row % 16, (sx // wide) % 8]
    img = _shade(_solid((158, 148, 124)), tone + (_fbm(862, 6, 5) - 0.5) * 40 + _grain(863, 8))
    img = _mix(img, (84, 78, 64), _smooth(_fbm(864, 4, 5), 0.52, 0.78) * 0.45)
    joint = ((y % 64) < 4) | ((sx % wide) < 4)
    img = np.where(joint[..., None], img * 0.62, img)
    low = ((y % 64) > 52) | ((y % 64) < 8)
    img = _mix(img, (88, 94, 62), _smooth(_fbm(865, 7, 4), 0.55, 0.75) * 0.5 * low)
    return _tga(img)


def niches():
    """A wall of burial niches, four across and four high in one repeat."""
    y, x = np.mgrid[0:SIZE, 0:SIZE]
    img = _shade(_solid((168, 160, 140)), (_fbm(841, 5, 4) - 0.5) * 30 + _grain(842, 6))
    rng = np.random.default_rng(843)
    for i in range(4):
        for j in range(4):
            x0, y0 = i * 64 + 6, j * 64 + 8
            tone = ((120, 116, 104), (188, 182, 168), (96, 82, 68), (60, 56, 50))[int(rng.integers(4))]
            img[y0:y0 + 48, x0:x0 + 52] = np.array(tone, float)
            img[y0 + 10:y0 + 14, x0 + 12:x0 + 40] = (50, 46, 40)
            img[y0 + 20:y0 + 23, x0 + 16:x0 + 36] = (50, 46, 40)
            if rng.random() < .5:                                        # dead flowers in a tin
                img[y0 + 36:y0 + 47, x0 + 6:x0 + 16] = ((150, 60, 50), (170, 140, 60), (90, 100, 60))[int(rng.integers(3))]
    img = _mix(img, (76, 86, 56), _smooth(_fbm(844, 6, 5), 0.57, 0.74) * 0.6)
    return _tga(img)


def chimney_brick():
    y, x = np.mgrid[0:SIZE, 0:SIZE]
    row = y // 16
    sx = (x + (row % 2) * 16) % SIZE
    tone = np.random.default_rng(851).normal(0, 14, (16, 8))[row % 16, (sx // 32) % 8]
    img = _shade(_solid((138, 80, 58)), tone + _grain(852, 8) + (_fbm(853, 5, 4) - 0.5) * 30)
    img = np.where((((y % 16) < 3) | ((sx % 32) < 3))[..., None], np.array((128, 114, 96.0)), img)
    img = _mix(img, (40, 34, 30), _smooth(_fbm(854, 4, 5), 0.52, 0.75) * 0.6)
    return _tga(img)


for _c in PAINTS:
    _add('worn_' + _c, 'wall_metal@mkl_worn_' + _c, worn, _c)
_add('rust', 'wall_metal@mkl_rust', rust)
_add('alum', 'wall_metal@mkl_alum', alum)
_add('glass', 'wall_metal@mkl_glass', glass)
_add('old_stone', 'wall_stone@mkl_oldstone', old_stone)
_add('aqueduct_stone', 'wall_stone@mkl_aqueduct', aqueduct_stone)
_add('niches', 'wall_stone@mkl_niches', niches)
_add('chimney', 'wall_stone@mkl_chimney', chimney_brick)
ut.textures.MAKERS.update(ut.MAKERS)
