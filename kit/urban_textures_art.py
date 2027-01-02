"""Printed and painted things for urban maps: shop signs, posters, graffiti, painted adverts, wall damage and dirt,
crates and dumpsters.

urban_textures imports this module, which registers its textures there.  Everything here is invented; put a world's
own names in kit/urban_names.py (ignored by git): SIGNS, POSTERS, GRAFFITI, ADS, BILLS.  docs/ART-DIRECTION.md
explains them.

Atlases (many pictures on one texture): cell_uv(key, n) gives the rectangle of picture n, CELLS[key] its
(columns, rows, width in metres, height in metres).  Those marked "cut" have hard transparent holes, "blend" soft
ones: they need the drawn record to carry Transparent (and ONEBIT for "cut").
"""
import numpy as np

import urban_textures as ut
import sys

import urban_textures_paint as pt
from urban_textures import _add, _age, _mix, _rect, _solid, _streaks, _tga, _rising_damp, _timber
from urban_textures_paint import mask01, spec

# --- the words --------------------------------------------------------------------------------------------------
SIGNS = ['PANADERIA LA ESQUINA', 'FARMACIA CENTRAL', 'BAR EL LORO', 'FERRETERIA DEL PUEBLO',
         'TIENDA LA ESTRELLA', 'HOTEL MIRADOR', 'GASOLINA DEL SUR', 'BANCO DEL LITORAL',
         'CAFE LA PLAZA', 'CANTINA EL GALLO', 'COLMADO EL MUELLE', 'TALLER MECANICO',
         'CARNICERIA EL NOVILLO', 'CERVEZA CUMBRE', 'PALACIO MUNICIPAL', 'CINE REX']
POSTERS = (('VOTA', 'HOY'), ('CINE', 'HOY'), ('GRAN', 'FIESTA'), ('CERVEZA', 'CUMBRE'),
           ('PAZ Y', 'ORDEN'), ('LOTERIA', 'SABADO'), ('CIRCO', 'ROMANI'), ('BAILE', 'DOMINGO'))
GRAFFITI = ('PAZ Y PAN', 'EL PUEBLO VIVE', 'NO BOTAR BASURA', 'LIBERTAD', 'TOTO 77', 'BASTA YA', 'LUZ + MARIO',
            'AQUI NO SE RINDE NADIE')
ADS = (('BEBA', 'COLA SOL'), ('CERVEZA', 'CUMBRE'), ('LLANTAS', 'TORO'), ('CIGARRILLOS', 'FARO'),
       ('CAFE', 'MONTANA'), ('JABON', 'LA PALOMA'), ('PINTURAS', 'ARCOIRIS'), ('RADIO', 'LITORAL'))
BILLS = ('SE BUSCA', 'GALLERA', 'FERIA', 'SE VENDE', 'REMATE', 'MAGO ZAFIRO', 'BOXEO', 'ELECCIONES')
try:                                        # your own names: kit/urban_names.py, ignored by git
    import urban_names as _mine
    SIGNS = list(getattr(_mine, 'SIGNS', SIGNS))
    POSTERS = getattr(_mine, 'POSTERS', POSTERS)
    GRAFFITI = getattr(_mine, 'GRAFFITI', GRAFFITI)
    ADS = getattr(_mine, 'ADS', ADS)
    BILLS = getattr(_mine, 'BILLS', BILLS)
except ImportError:
    pass

CELLS = {
    'signs': (4, 32, 3.2, 0.8), 'posters': (4, 2, 0.7, 1.4),
    'graffiti': (2, 4, 3.0, 1.5), 'wall_ads': (2, 4, 3.0, 1.5), 'bills': (2, 2, 2.0, 2.0),
    'patches': (2, 2, 2.0, 2.0), 'grime': (2, 2, 3.0, 3.0), 'ground_stains': (2, 2, 2.5, 2.5),
}


def cell_uv(key, n):
    """(u0, v0, u1, v1) of picture n in an atlas: v0 is its top."""
    cols, rows = CELLS[key][:2]
    n %= cols * rows
    col, row = n % cols, n // cols
    return col / cols, row / rows, (col + 1) / cols, (row + 1) / rows


# the sheet holds 128: the first sixteen are the ones above, the rest are drawn from the pool of invented businesses
import urban_sign_names
MORE_SIGNS = tuple(getattr(sys.modules.get('urban_names'), 'MORE_SIGNS', ()))     # your own beyond the sixteen
SIGNS = list(SIGNS[:16]) + list(MORE_SIGNS)
SIGNS += urban_sign_names.extras(SIGNS, 128 - len(SIGNS))


def sign_uv(name):
    """(u0, v0, u1, v1) of one sign in the atlas: v0 is its top."""
    if name not in SIGNS:                           # a layout may name a sign this copy of the kit does not paint
        name = SIGNS[sum(name.encode('utf-8')) % len(SIGNS)]
    return cell_uv('signs', SIGNS.index(name))


# --- a story's own names stay out of the public layouts ---------------------------------------------------------
MAP = None                          # the layout being built (urban_build.py)
# {(layout name, sign the layout asks for): sign painted}, from your own urban_names.py
ALIASES = getattr(sys.modules.get('urban_names'), 'ALIASES', {})

# --- one sign, one place -----------------------------------------------------------------------------------------
_used = {}                                   # sign -> how many pieces of this map carry it
_KEPT = (6,)                                 # the fuel company: a station and its pumps may both carry it
_OWN = (6, 7, 14)                            # fuel, bank, town hall: never handed to another house


def reset_signs():
    """Call before the pieces of a new map are made."""
    _used.clear()


def map_sign(piece, name):
    """The sign `piece` should show when it asks for `name`: that one if no other piece of the map has it yet,
    else the one used least.  The same piece asking twice (front and side) gets the same answer."""
    try:
        from urban_names import RESERVED      # a story's own names: never swapped, never handed to another house
    except ImportError:
        RESERVED = ()
    if name in RESERVED:
        return name
    name = ALIASES.get((MAP, name), name)
    if name in RESERVED:
        return name
    memo = piece.__dict__.setdefault('signs_given', {})
    if name not in memo:
        given = name
        if _used.get(name) and name not in [SIGNS[i] for i in _KEPT]:
            pool = [s for i, s in enumerate(SIGNS) if i not in _OWN and s not in RESERVED]
            least = min(_used.get(s, 0) for s in pool)
            free = [s for s in pool if _used.get(s, 0) == least]
            given = free[sum(_used.values()) * 7 % len(free)]
        _used[given] = _used.get(given, 0) + 1
        memo[name] = given
    return memo[name]


# --- signs ------------------------------------------------------------------------------------------------------
W, H = 512, 128
_TRADES = {            # first word -> (picture, the smaller line)
    'PANADERIA': ('loaf', 'PAN FRESCO TODOS LOS DIAS'), 'FARMACIA': ('cross', 'DROGUERIA - PERFUMERIA'),
    'BAR': ('bird', 'CERVEZA FRIA - BILLAR'), 'FERRETERIA': ('spanner', 'PINTURAS - CLAVOS - CEMENTO'),
    'TIENDA': ('star', 'VIVERES Y ABARROTES'), 'HOTEL': ('tower', 'CUARTOS LIMPIOS - AGUA CALIENTE'),
    'GASOLINA': ('drop', 'ACEITES Y LUBRICANTES'), 'BANCO': ('columns', 'CREDITO Y AHORRO'),
    'CAFE': ('cup', 'CAFE - JUGOS - DESAYUNOS'), 'CANTINA': ('rooster', 'ABIERTO HASTA TARDE'),
    'COLMADO': ('anchor', 'ARROZ - AZUCAR - RON'), 'TALLER': ('spanner', 'SOLDADURA - FRENOS - MOTORES'),
    'CARNICERIA': ('cow', 'RES Y CERDO DEL DIA'), 'CERVEZA': ('bottle', 'LA QUE REFRESCA'),
    'MUNICIPIO': ('crest', 'CASA DE GOBIERNO'), 'PALACIO': ('crest', 'CASA DE GOBIERNO'),
    'CINE': ('reel', 'FUNCION DIARIA 7 Y 9 PM'),
}


def _icon(name, s=96):
    """A small emblem as a mask, s x s."""
    k = s / 96.0

    def P(*v):
        return pt.poly(s, s, [(v[i] * k, v[i + 1] * k) for i in range(0, len(v), 2)])

    def E(x, y, rx, ry, a=0.0):
        return pt.ellipse(s, s, x * k, y * k, rx * k, ry * k, a)

    def L(w, *v):
        return pt.line(s, s, [(v[i] * k, v[i + 1] * k) for i in range(0, len(v), 2)], w * k)

    def R(x0, y0, x1, y1, r=0):
        return pt.rect(s, s, x0 * k, y0 * k, x1 * k, y1 * k, r * k)

    def U(*m):
        return np.maximum.reduce(m)
    if name == 'loaf':
        m = U(E(48, 56, 42, 24), R(10, 56, 86, 74, 8))
        return m * (1 - U(L(5, 30, 40, 40, 56), L(5, 48, 36, 58, 52), L(5, 66, 42, 74, 54)))
    if name == 'cross':
        return U(R(36, 8, 60, 88, 4), R(8, 36, 88, 60, 4))
    if name == 'bird':
        m = U(E(46, 46, 22, 28, 0.5), E(60, 24, 14, 14), P(32, 60, 14, 92, 30, 90, 46, 70), L(7, 8, 78, 88, 62))
        return U(m * (1 - E(63, 21, 3.5, 3.5)), P(70, 18, 90, 26, 74, 38, 72, 30))
    if name == 'spanner':
        m = U(L(14, 26, 72, 66, 32), E(72, 26, 20, 20), E(22, 76, 16, 16))
        return m * (1 - U(P(70, 26, 86, -2, 100, 12), E(22, 76, 6, 6)))
    if name == 'star':
        pts = []
        for i in range(10):
            a, r = -np.pi / 2 + i * np.pi / 5, 44 if i % 2 == 0 else 18
            pts += [48 + r * np.cos(a), 50 + r * np.sin(a)]
        return P(*pts)
    if name == 'tower':
        m = U(P(36, 90, 42, 32, 54, 32, 60, 90), R(36, 20, 60, 32), P(34, 20, 48, 6, 62, 20),
              L(3, 30, 22, 6, 14), L(3, 66, 22, 90, 14), L(3, 30, 28, 8, 34), L(3, 66, 28, 88, 34))
        return m * (1 - R(44, 44, 52, 54))
    if name == 'drop':
        m = U(E(48, 62, 26, 26), P(48, 4, 72, 52, 24, 52))
        return m * (1 - E(39, 64, 6, 12, 0.3))
    if name == 'columns':
        return U(P(4, 30, 48, 6, 92, 30), R(8, 32, 88, 40), *[R(x, 42, x + 10, 76) for x in (14, 34, 52, 72)],
                 R(8, 78, 88, 84), R(2, 86, 94, 92))
    if name == 'cup':
        return U(P(20, 40, 68, 40, 62, 76, 26, 76), E(70, 52, 14, 14) * (1 - E(70, 52, 7, 7)), E(44, 82, 36, 6),
                 L(4, 34, 30, 40, 22, 34, 12), L(4, 50, 30, 56, 20, 50, 8))
    if name == 'rooster':
        m = U(E(46, 58, 24, 18, -0.3), P(56, 50, 62, 22, 74, 24, 70, 58), E(68, 22, 10, 10), P(76, 20, 90, 24, 76, 30),
              P(30, 52, 4, 20, 20, 30, 16, 6, 32, 28, 34, 10, 46, 46), L(4, 42, 74, 38, 90, 28, 92),
              L(4, 54, 74, 58, 90, 68, 92), E(64, 9, 4, 6), E(71, 9, 4, 7), E(77, 12, 4, 5))
        return m * (1 - E(70, 20, 2.5, 2.5))
    if name == 'anchor':
        return U(E(48, 14, 9, 9) * (1 - E(48, 14, 4, 4)), L(8, 48, 22, 48, 84), L(7, 30, 34, 66, 34),
                 L(8, 14, 58, 22, 76, 48, 86, 74, 76, 82, 58), P(8, 62, 16, 46, 26, 64), P(70, 64, 80, 46, 88, 62))
    if name == 'cow':
        m = U(E(48, 52, 22, 28), E(48, 76, 16, 14), E(22, 42, 14, 7, 0.4), E(74, 42, 14, 7, -0.4),
              L(7, 30, 28, 16, 18, 18, 6), L(7, 66, 28, 80, 18, 78, 6))
        return m * (1 - U(E(38, 46, 4, 4), E(58, 46, 4, 4), E(42, 78, 3, 4), E(54, 78, 3, 4)))
    if name == 'bottle':
        m = U(R(34, 36, 62, 92, 6), P(34, 40, 42, 24, 54, 24, 62, 40), R(42, 6, 54, 28), R(40, 4, 56, 10))
        return m * (1 - R(38, 54, 58, 70))
    if name == 'crest':
        m = P(14, 12, 82, 12, 80, 52, 48, 90, 16, 52)
        return m * (1 - U(P(22, 20, 74, 20, 72, 50, 48, 78, 24, 50) * (1 - _icon('star', s) * R(20, 20, 76, 80))))
    if name == 'reel':
        m = E(48, 48, 42, 42) * (1 - U(E(48, 48, 8, 8), *[E(48 + 25 * np.cos(a), 48 + 25 * np.sin(a), 11, 11)
                                                          for a in np.arange(6) * np.pi / 3]))
        return U(m, L(6, 48, 90, 90, 84))
    return E(48, 48, 40, 40)


def _split(name):
    words = name.split()
    for i, w in enumerate(words):
        if w in _TRADES:
            rest = ' '.join(words[:i] + words[i + 1:])
            while rest.startswith(('DE ', 'DEL ')) and i == 0 and w in ('MUNICIPIO', 'BANCO'):
                return w + ' ' + rest.split()[0], rest.split(' ', 1)[1], _TRADES[w]
            return w, rest or w, _TRADES[w]
    return '', name, ('star', 'DESDE 1952')


def _lettering(img, mask, ink, shadow=None, outline=None, depth=4):
    """Sign-painter's letters: an outline and a drop shadow make them stand off the board."""
    if shadow is not None:
        for d in range(depth, 0, -1):
            pt.put(img, np.roll(mask, (d, d), (0, 1)), shadow, 0.95)
    if outline is not None:
        pt.put(img, pt.grow(mask, 2.5), outline)
    face = _solid(ink, img.shape[1], img.shape[0])
    ys = np.nonzero(mask.max(1) > 0.5)[0]
    if len(ys):                                                # lighter at the top: brushed in two tones
        t = np.clip((np.arange(img.shape[0]) - ys[0]) / max(ys[-1] - ys[0], 1), 0, 1)[:, None, None]
        face = face + (0.5 - t) * 44
    pt.put(img, mask, face)


def _flourish(img, x, y, sx, sy, colour):
    w, h = img.shape[1], img.shape[0]
    pts = [(x + sx * dx, y + sy * dy) for dx, dy in ((34, 0), (10, 0), (0, 10), (0, 30))]
    pt.put(img, pt.line(w, h, pts, 3.5), colour)
    pt.put(img, pt.line(w, h, pt.arc(x + sx * 13, y + sy * 13, 8, 8, 0, 300, 20), 2.5), colour)
    pt.put(img, pt.ellipse(w, h, x + sx * 36, y, 3, 3), colour)


def _sign_picture(name, k):
    """One sign, 512 x 128.  Six ways of making a sign, taken in turn."""
    kicker, main, (icon, sub) = _split(name)
    seed = 3000 + k * 17
    style = k % 6
    t = lambda s, style_, box, **kw: pt.text(W, H, s, style_, box, **kw)
    img = _solid((120, 110, 96), W, H)
    if style == 0:                      # carved and gilded wooden board
        wood = _timber(seed, (96, 58, 34), 32, 0.35)
        img = np.tile(wood, (1, 2, 1))[:H, :W].copy()
        gold, dark = (206, 166, 84), (40, 22, 12)
        _rect(img, 6, 6, W - 6, 10, gold)
        _rect(img, 6, H - 10, W - 6, H - 6, gold)
        _rect(img, 6, 6, 10, H - 6, gold)
        _rect(img, W - 10, 6, W - 6, H - 6, gold)
        for x, sx in ((18, 1), (W - 18, -1)):
            for y, sy in ((18, 1), (H - 18, -1)):
                _flourish(img, x, y, sx, sy, gold)
        _lettering(img, t(kicker, 'serif', (150, 14, 362, 36)), (228, 206, 154), dark, depth=2)
        _lettering(img, t(main, 'poster', (62, 40, 450, 96), arch=7), (230, 188, 90), dark, depth=5)
        _lettering(img, t(sub, 'serif', (100, 102, 412, 115)), (218, 200, 160), dark, depth=1)
    elif style == 1:                    # enamelled iron plate
        ground = ((40, 66, 108), (44, 92, 72), (132, 40, 36))[(k // 6) % 3]
        img = _solid((60, 54, 48), W, H)
        pt.put(img, pt.rect(W, H, 3, 3, W - 3, H - 3, 22), ground)
        cream = (222, 214, 188)
        pt.put(img, pt.rect(W, H, 11, 11, W - 11, H - 11, 16), cream)
        pt.put(img, pt.rect(W, H, 16, 16, W - 16, H - 16, 12), ground)
        ic = _icon(icon, 84)
        pt.put(img, pt.ellipse(W, H, 70, 64, 45, 45), cream)
        pt.put(img, ic, ground, at=(28, 22))
        _lettering(img, t(kicker, 'block', (128, 20, 486, 46)), cream)
        _lettering(img, t(main, 'condensed', (128, 50, 486, 92)), cream, (10, 16, 24), depth=3)
        _lettering(img, t(sub, 'block', (140, 98, 474, 111)), (206, 172, 96))
        for x, y in ((28, 14), (W - 28, 14), (28, H - 14), (W - 28, H - 14)):
            pt.put(img, pt.ellipse(W, H, x + 2, y + 2, 5, 5), (10, 10, 10), 0.6)
            pt.put(img, pt.ellipse(W, H, x, y, 5, 5), (150, 144, 128))
            pt.put(img, pt.ellipse(W, H, x, y + 9, 4, 8), (116, 66, 34), 0.6)
        img = _mix(img, (104, 58, 32), mask01(spec(seed + 1, W, H, 5, 90, 1.0), 2.0, 0.25) * 0.95)
    elif style == 2:                    # painted straight on the render
        paint = ((188, 170, 128), (168, 150, 116), (150, 160, 146))[(k // 6) % 3]
        img = _age(_solid(paint, W, H), seed, 10.0, 5.0)
        red, blue = (140, 44, 32), (36, 58, 92)
        _lettering(img, t(main, 'slab', (24, 30, 488, 98), arch=13), red, (60, 40, 30), (214, 196, 150), depth=4)
        _lettering(img, t(kicker, 'script', (14, 6, 186, 40)), blue)
        _lettering(img, t(sub, 'serif', (60, 104, 452, 120)), blue)
        pt.put(img, pt.line(W, H, pt.arc(256, 20, 300, 88, 58, 122, 30), 4), blue)
        pt.put(img, _icon(icon, 46), blue, at=(448, 6))
        _rect(img, 0, 0, W, 3, (96, 80, 60))
        _rect(img, 0, H - 3, W, H, (96, 80, 60))
    elif style == 3:                    # two colours, emblem in a block at the left
        a = ((168, 122, 40), (58, 96, 82), (146, 60, 40))[(k // 6) % 3]
        b = (214, 202, 168)
        img = _solid(b, W, H)
        _rect(img, 0, 0, 128, H, a)
        pt.put(img, pt.poly(W, H, [(128, 0), (156, 0), (128, H)]), a)
        pt.put(img, _icon(icon, 92), b, at=(18, 18))
        _lettering(img, t(kicker, 'condensed', (164, 8, 498, 38), align=0.0), (44, 34, 26))
        _lettering(img, t(main, 'round', (160, 42, 500, 96)), a, (44, 34, 26), depth=3)
        _rect(img, 164, 100, 498, 103, (44, 34, 26))
        _lettering(img, t(sub, 'condensed', (164, 107, 498, 121)), (44, 34, 26))
    elif style == 4:                    # a brand script with a ribbon
        ground = ((126, 34, 30), (30, 56, 80), (40, 74, 56))[(k // 6) % 3]
        img = _solid(ground, W, H)
        pt.put(img, pt.ellipse(W, H, 256, 60, 232, 74), np.array(ground) * 1.18)
        cream = (228, 214, 178)
        _rect(img, 8, 8, W - 8, 11, cream)
        _rect(img, 8, H - 11, W - 8, H - 8, cream)
        _lettering(img, t(main, 'script', (50, 30, 462, 94), arch=6), cream, (24, 14, 10), depth=5)
        _lettering(img, t(kicker, 'serif', (30, 16, 200, 36), align=0.0), (214, 170, 90))
        pt.put(img, pt.poly(W, H, [(96, 96), (416, 96), (404, 108), (416, 116), (96, 116), (108, 108)]), cream)
        _lettering(img, t(sub, 'condensed', (118, 99, 394, 114)), ground)
        pt.put(img, _icon(icon, 44), (214, 170, 90), at=(440, 20))
    else:                               # old gold on dark paint, scalloped
        ground = ((34, 58, 48), (56, 38, 30), (38, 44, 60))[(k // 6) % 3]
        img = _solid(ground, W, H)
        gold = (200, 164, 90)
        for x in range(16, W, 32):
            pt.put(img, pt.ellipse(W, H, x, 0, 17, 14), (206, 192, 156))
            pt.put(img, pt.ellipse(W, H, x, H, 17, 14), (206, 192, 156))
        _lettering(img, t(main, 'old', (90, 40, 422, 90)), gold, (10, 8, 6), depth=4)
        _lettering(img, t(kicker, 'serif', (120, 18, 392, 36)), (222, 208, 170))
        _lettering(img, t(sub, 'serif', (110, 96, 402, 110)), (222, 208, 170))
        for x in (16, 440):
            pt.put(img, _icon(icon, 56), gold, at=(x, 36))
    # weather: sun-faded, rain-streaked, flaking, dirty at the edges
    img = img * 0.86 + 16
    img = _age(img, seed + 2, 9.0, 4.0)
    img = _streaks(img, seed + 3, 0.28, colour=(70, 56, 40))
    chips = spec(seed + 4, W, H, 6, 130, 1.0)
    img = _mix(img, (138, 126, 102), mask01(chips, 2.1, 0.2) * 0.9)
    yy, xx = np.mgrid[0:H, 0:W]
    near = np.clip(1 - np.minimum(np.minimum(xx, W - xx), np.minimum(yy, H - yy)) / 22.0, 0, 1)
    img = _mix(img, (60, 48, 34), near * (0.35 + 0.25 * mask01(chips, 0.0, 1.0)))
    return img


# How dirty the town is: 0 well kept, 1 an ordinary worn city, 2 slum or war damage.  urban_build sets it from the
# layout's "dirt", so signs and graffiti age with the streets round them.
DIRT = 1
# set by urban_build to a battle map's name: that map then gets its own shop names (urban_sign_names)
VARY = None


def _battered(img, k, hard):
    """A sign that has hung for years: colour bleached, paint peeled to the board, rust bleeding from the fixings,
    filth along the foot, and (in the worst places) holes.  hard: 0.5 ordinary, 1.0 wrecked."""
    h, w = img.shape[:2]
    seed = 3300 + k * 23
    grey = img.mean(axis=2, keepdims=True)
    img = img + (grey - img) * (0.25 + 0.3 * hard)              # sun takes the colour first
    img = img * (0.97 - 0.14 * hard) + 22
    img = _age(img, seed, 9.0 + 8.0 * hard, 5.0)
    peel = spec(seed + 1, w, h, 13, 45, 1.0)                    # flakes down to the old board
    img = _mix(img, (132, 112, 88), mask01(peel, 2.5 - 1.3 * hard, 0.15))
    img = _mix(img, (78, 62, 46), mask01(peel, 3.1 - 1.4 * hard, 0.15))
    img = _streaks(img, seed + 2, 0.3 + 0.35 * hard, colour=(112, 62, 28))
    img = _streaks(img, seed + 3, 0.2 + 0.3 * hard, colour=(34, 30, 22))
    yy, xx = np.mgrid[0:h, 0:w]
    near = np.clip(1 - np.minimum(np.minimum(xx, w - xx), np.minimum(yy, h - yy)) / 23.0, 0, 1)
    img = _mix(img, (52, 40, 28), near * (0.55 + 0.3 * hard))
    img = _mix(img, (80, 66, 46), np.clip((yy / h - 0.55) * 2.2, 0, 1) * mask01(peel, -0.6, 1.0) * (0.3 + 0.3 * hard))
    rng = np.random.default_rng(seed + 4)
    for x in (13, w - 13):                                      # rust round the nails
        for y in (11, h - 11):
            r = np.hypot(xx - x, (yy - y) * 0.7)
            img = _mix(img, (116, 60, 26), np.clip(1 - r / (8 + 13 * hard), 0, 1))
            img = _mix(img, (30, 22, 16), (r < 3) * 0.9)
    if hard > 0.8:
        for _ in range(int(rng.integers(3, 8))):                # shot at
            x, y = rng.integers(30, w - 30), rng.integers(15, h - 15)
            r = np.hypot(xx - x, yy - y)
            img = _mix(img, (168, 156, 134), (r < 7) * 0.8)
            img = _mix(img, (16, 12, 10), (r < 3) * 1.0)
    return np.clip(img, 0, 255)


def _weathered(img, k):
    """Sun, rain and flaking paint, lightly: the sign must still read across the street."""
    if DIRT >= 1:
        return _battered(img, k, 1.0 if DIRT >= 2 else 0.5)
    h, w = img.shape[:2]
    img = img * 0.9 + 14
    img = _age(img, 3000 + k * 17, 7.0, 3.0)
    img = _streaks(img, 3001 + k * 17, 0.18, colour=(70, 56, 40))
    chips = spec(3002 + k * 17, w, h, 4, 45, 1.0)
    img = _mix(img, (138, 126, 102), mask01(chips, 2.5, 0.2) * 0.85)
    yy, xx = np.mgrid[0:h, 0:w]
    near = np.clip(1 - np.minimum(np.minimum(xx, w - xx), np.minimum(yy, h - yy)) / 15.0, 0, 1)
    return _mix(img, (60, 48, 34), near * 0.4)


def signs():
    """2048 x 4096, 128 signs of 512 x 128 (3.2 x 0.8 m).  Not for tiling: use sign_uv(name).
    Drawn by urban_signs (real typefaces) when Pillow and kit/fonts are there, else by the plain painter above."""
    try:
        import urban_signs
        fancy = urban_signs.available()
    except ImportError:
        fancy = False
    sw, sh = (urban_signs.W, urban_signs.H) if fancy else (W, H)
    if fancy:
        sw, sh = sw // 2, sh // 2                  # 512 x 128 in the game: 160 pixels a metre, and a quarter the memory
    cols, rows = CELLS['signs'][:2]
    img = _solid((120, 110, 96), cols * sw, rows * sh)
    names = SIGNS[:16]
    if fancy and VARY:
        names = urban_sign_names.for_map(names, VARY, SIGNS[16:])
    names = names + [n for n in SIGNS[16:]]
    trades = {}                                       # how many of each trade are painted so far
    for k, name in enumerate(names):
        row, col = k // cols, k % cols
        trade = next((w for w in name.split() if w in _TRADES or (fancy and w in urban_signs.TRADES)), name)
        nth = trades[trade] = trades.get(trade, -1) + 1
        # the trade's printed design first, then by turns a hand-painted board and the design in other colours
        if fancy and (nth % 2 == 0 or trade not in _TRADES):
            one = urban_signs.picture(name, k).resize((sw, sh), 1)
            if nth:
                one = urban_signs.recoloured(one, nth // 2)
            one = _weathered(np.asarray(one, float), k)
        else:
            one = _sign_picture(name, k)
            if one.shape[:2] != (sh, sw):
                one = one[:sh, :sw]
            if fancy:                                 # worn and dirtied like the printed ones
                one = _weathered(one, k)
        img[row * sh:(row + 1) * sh, col * sw:(col + 1) * sw] = one
    return _tga(img)


# --- posters ----------------------------------------------------------------------------------------------------
def _print_lines(img, x0, y0, x1, n, colour, seed):
    """Small type too fine to read."""
    rng = np.random.default_rng(seed)
    for i in range(n):
        x = x0
        while x < x1 - 6:
            w = int(rng.integers(5, 22))
            _rect(img, x, y0 + i * 9, min(x + w, x1), y0 + i * 9 + 4, colour, 0.75)
            x += w + 4


def _art(img, kind, ink, second, paper, seed):
    """The picture in the middle of a 256 x 512 poster, painted in two inks."""
    w, h = img.shape[1], img.shape[0]
    E = lambda *a, **k: pt.ellipse(w, h, *a, **k)
    P = lambda pts: pt.poly(w, h, pts)
    cx, cy = w / 2, h * 0.47
    rays = np.arctan2(*(np.mgrid[0:h, 0:w] - np.array((cy, cx))[:, None, None]))
    if kind == 'face':                   # a candidate: shoulders, collar, head, hair, moustache
        pt.put(img, E(cx, cy, 96, 110), second, 0.85)
        pt.put(img, P([(cx - 92, cy + 128), (cx - 66, cy + 58), (cx + 66, cy + 58), (cx + 92, cy + 128)]), ink)
        pt.put(img, P([(cx - 24, cy + 52), (cx, cy + 108), (cx + 24, cy + 52)]), paper)
        pt.put(img, P([(cx - 8, cy + 62), (cx + 8, cy + 62), (cx + 5, cy + 116), (cx - 5, cy + 116)]), second)
        pt.put(img, E(cx, cy - 4, 46, 60), (170, 128, 96))
        pt.put(img, E(cx + 16, cy + 2, 28, 52), (128, 88, 66), 0.6)
        pt.put(img, E(cx, cy - 46, 50, 30) * (1 - E(cx + 6, cy - 22, 44, 28)), (38, 28, 22))
        for s in (-1, 1):
            pt.put(img, E(cx + s * 17, cy - 12, 8, 3.5), (40, 26, 20))
            pt.put(img, pt.line(w, h, [(cx + s * 8, cy - 22), (cx + s * 28, cy - 22)], 4), (48, 34, 24))
        pt.put(img, pt.line(w, h, [(cx + 2, cy - 8), (cx - 6, cy + 14), (cx + 3, cy + 16)], 3), (108, 72, 52))
        pt.put(img, E(cx, cy + 26, 24, 7), (44, 30, 22))
        pt.put(img, E(cx, cy + 37, 11, 3), (110, 58, 48))
    elif kind == 'sun':
        d = np.hypot(*(np.mgrid[0:h, 0:w] - np.array((cy, cx))[:, None, None]))
        fan = ((rays * 9 / np.pi).astype(int) % 2 == 0) * (d < 116)
        pt.put(img, fan.astype(float), second)
        pt.put(img, E(cx, cy, 56, 56), ink)
        pt.put(img, _icon('star', 72), paper, at=(cx - 36, cy - 38))
    elif kind == 'bottle':
        pt.put(img, E(cx, cy, 98, 118), second)
        ic = _icon('bottle', 236)
        pt.put(img, np.roll(ic, (6, 8), (0, 1))[:236], (20, 14, 10), 0.4, at=(cx - 118, cy - 118))
        pt.put(img, ic, ink, at=(cx - 118, cy - 118))
        pt.put(img, E(cx, cy + 22, 26, 18), paper)
        pt.put(img, _icon('star', 30), second, at=(cx - 15, cy + 7))
    elif kind == 'bull':
        pt.put(img, E(cx, cy, 100, 100), second)
        head = _icon('cow', 210)
        pt.put(img, head, ink, at=(cx - 105, cy - 108))
    elif kind == 'tent':
        for i in range(8):
            x0, x1 = cx - 104 + i * 26, cx - 104 + (i + 1) * 26
            pt.put(img, P([(cx, cy - 96), (x1, cy - 10), (x0, cy - 10)]), ink if i % 2 else second)
            pt.put(img, P([(x0, cy - 10), (x1, cy - 10), (x1, cy + 96), (x0, cy + 96)]), second if i % 2 else ink)
        pt.put(img, P([(cx - 30, cy + 96), (cx, cy + 24), (cx + 30, cy + 96)]), (36, 24, 18))
        pt.put(img, P([(cx, cy - 130), (cx + 34, cy - 118), (cx, cy - 106)]), ink)
        pt.put(img, pt.line(w, h, [(cx, cy - 130), (cx, cy - 94)], 4), ink)
    elif kind == 'dance':
        pt.put(img, E(cx, cy, 102, 116), second)
        for s, c in ((-1, ink), (1, (36, 24, 18))):
            x = cx + s * 36
            pt.put(img, E(x, cy - 68, 17, 19), c)
            body = [(x - 14, cy - 46), (x + 14, cy - 46), (x + 8, cy + 6)]
            body += [(x + 52, cy + 96), (x - 52, cy + 96)] if s < 0 else [(x + 24, cy + 96), (x + 6, cy + 96),
                                                                          (x, cy + 40), (x - 16, cy + 96),
                                                                          (x - 30, cy + 96)]
            body.append((x - 8, cy + 6))
            pt.put(img, P(body), c)
        pt.put(img, pt.line(w, h, [(cx - 36, cy - 36), (cx, cy - 84), (cx + 36, cy - 36)], 9), ink)
    else:                                # 'ticket': a wheel of numbers
        pt.put(img, E(cx, cy, 104, 104), ink)
        for i in range(12):
            a = i * np.pi / 6
            pt.put(img, E(cx + 74 * np.cos(a), cy + 74 * np.sin(a), 20, 20), second if i % 2 else paper)
            pt.put(img, pt.text(w, h, str((i * 7) % 89 + 10), 'block',
                                (cx + 74 * np.cos(a) - 13, cy + 74 * np.sin(a) - 10,
                                 cx + 74 * np.cos(a) + 13, cy + 74 * np.sin(a) + 10)), (36, 24, 18))
        pt.put(img, E(cx, cy, 40, 40), paper)
        pt.put(img, _icon('star', 62), second, at=(cx - 31, cy - 32))


def _poster(k, head, foot):
    """256 x 512."""
    words = (head + ' ' + foot).upper()
    kind = next((v for key, v in (('VOTA', 'face'), ('PAZ', 'face'), ('CINE', 'sun'), ('CERVEZA', 'bottle'),
                                  ('LOTERIA', 'ticket'), ('CIRCO', 'tent'), ('BAILE', 'dance'),
                                  ('FIESTA', 'dance'), ('GALL', 'bull'), ('TORO', 'bull')) if key in words),
                ('sun', 'face', 'bull', 'bottle')[k % 4])
    paper, ink, second = (((206, 188, 144), (116, 34, 28), (178, 128, 52)),
                          ((150, 48, 36), (44, 24, 20), (204, 168, 100)),
                          ((48, 70, 100), (214, 196, 150), (150, 66, 44)),
                          ((196, 158, 78), (50, 32, 24), (140, 50, 36)))[(k * 3 + k // 4) % 4]
    light = sum(paper) > 420
    letter = ink if light else (226, 212, 176)
    img = _age(_solid(paper, 256, 512), 4000 + k, 8.0, 6.0)
    for inset, thick in ((8, 4), (16, 2)):
        for x0, y0, x1, y1 in ((inset, inset, 256 - inset, inset + thick), (inset, 512 - inset - thick, 256 - inset, 512 - inset),
                               (inset, inset, inset + thick, 512 - inset), (256 - inset - thick, inset, 256 - inset, 512 - inset)):
            _rect(img, x0, y0, x1, y1, letter)
    _lettering(img, pt.text(256, 512, head, 'poster', (26, 30, 230, 96)), letter, (30, 20, 14) if not light else None,
               depth=3)
    _art(img, kind, ink, second, paper if light else (214, 200, 164), k)
    _lettering(img, pt.text(256, 512, foot, 'block' if k % 2 else 'condensed', (26, 374, 230, 442)), letter)
    _print_lines(img, 34, 454, 222, 4, letter, 4100 + k)
    return img


def posters():
    """Eight bills, four across and two down, 1024 x 1024 (each 0.7 x 1.4 m)."""
    img = _solid((150, 140, 120), 1024, 1024)
    for k, (a, b) in enumerate(POSTERS[:8]):
        x, y = (k % 4) * 256, (k // 4) * 512
        img[y:y + 512, x:x + 256] = _poster(k, a, b)
    img = _age(img, 401, 9.0, 4.0)
    img = _streaks(img, 402, 0.22)
    img = _mix(img, (146, 134, 110), mask01(spec(403, 1024, 1024, 8, 200, 1.1), 2.0, 0.15) * 0.95)     # torn
    img = img * 0.82 + 6
    return _tga(img)


# --- graffiti, adverts, bills, damage: atlases with holes -----------------------------------------------------------
def _atlas(cells, cw, ch, cols, fill):
    img = np.zeros((ch * cells // cols, cw * cols, 3))
    alpha = np.zeros(img.shape[:2])
    img[:] = fill
    for k in range(cells):
        yield_at = (slice((k // cols) * ch, (k // cols + 1) * ch), slice((k % cols) * cw, (k % cols + 1) * cw))
        yield k, img, alpha, yield_at


def _ragged(mask, seed, amount):
    h, w = mask.shape
    return pt.warp(mask, spec(seed, w, h, 20, 120, 0.6) * amount, spec(seed + 1, w, h, 20, 120, 0.6) * amount)


def _spray(img, alpha, mask, colour, seed, halo=True, drips=10):
    """Paint from a can or a wet brush: ragged edge, a mist of dots round it, runs below."""
    h, w = alpha.shape
    rng = np.random.default_rng(seed)
    m = _ragged(mask, seed, 1.6) > 0.45
    wear = spec(seed + 2, w, h, 6, 200, 0.8)
    m = m & (wear > -1.5)                                                   # where the wall did not take it
    if halo:
        near = pt.grow(mask, 5) > 0.3
        m = m | (near & (rng.random((h, w)) < 0.11))
    ys, xs = np.nonzero(mask > 0.6)
    if len(xs):
        for i in rng.integers(0, len(xs), drips):
            x, y = int(xs[i]), int(ys[i])
            m |= pt.line(w, h, [(x, y), (x + rng.uniform(-1, 1), y + rng.uniform(10, 46))],
                         rng.uniform(1.8, 3.2)) > 0.5
    c = np.array(colour, float) + wear[..., None] * 9 + spec(seed + 3, w, h, 30, 200, 0.2)[..., None] * 6
    img[m] = c[m]
    alpha[m] = 255


_SPRAY_COLOURS = ((126, 34, 28), (34, 32, 34), (38, 58, 100), (188, 184, 168), (44, 92, 62), (30, 28, 26),
                  (132, 40, 96), (150, 44, 30))


def _graffito(k, text):
    w, h = 512, 256
    img = np.zeros((h, w, 3))
    alpha = np.zeros((h, w))
    seed = 5000 + 31 * k
    colour = _SPRAY_COLOURS[k % len(_SPRAY_COLOURS)]
    T = lambda s, style, box, **kw: pt.text(w, h, s, style, box, **kw)
    words = text.split()
    half_ = max(1, len(words) // 2)
    top, bottom = ' '.join(words[:half_]), ' '.join(words[half_:])
    style = k % 8
    if style == 0:                       # a slogan in a brush, two lines
        img[:] = colour
        _spray(img, alpha, pt.grow(T(top, 'block', (24, 30, 488, 120)), 1), colour, seed)
        _spray(img, alpha, pt.grow(T(bottom, 'block', (40, 134, 470, 214)), 1), colour, seed + 1)
    elif style == 1:                     # painted over: a patch of the wrong colour, and new words on it
        _spray(img, alpha, T(text, 'block', (16, 60, 496, 180)), (40, 34, 32), seed, drips=4)
        cover = _ragged(pt.rect(w, h, 60, 76, 330, 170), seed + 4, 6) > 0.5
        img[cover] = np.array((150, 138, 112.0)) + spec(seed + 5, w, h, 8, 120, 0.8)[cover][:, None] * 9
        alpha[cover] = 255
        _spray(img, alpha, T('VIVE', 'hand', (110, 96, 440, 222)), (130, 36, 28), seed + 6, drips=16)
    elif style == 2:                     # a stencil, square and even
        for s, box in ((top or text, (40, 34, 472, 110)), (bottom, (40, 128, 472, 200))):
            if s:
                _spray(img, alpha, T(s, 'stencil', box), (34, 32, 34), seed + len(s), halo=True, drips=2)
        _spray(img, alpha, pt.rect(w, h, 40, 212, 472, 220), (34, 32, 34), seed + 9, drips=6)
    elif style == 3:                     # big outlined letters
        m = T(text, 'round', (30, 50, 480, 200))
        _spray(img, alpha, pt.grow(m, 9), (26, 24, 28), seed, halo=True, drips=8)
        _spray(img, alpha, m, (188, 176, 70) if k % 16 < 8 else (90, 150, 170), seed + 1, halo=False, drips=0)
        _spray(img, alpha, np.clip(m - np.roll(m, (7, 7), (0, 1)), 0, 1), (232, 228, 214), seed + 2, halo=False, drips=0)
    elif style == 4:                     # a quick tag with a flourish
        _spray(img, alpha, T(text, 'script', (60, 50, 450, 170), arch=14), colour, seed, drips=14)
        _spray(img, alpha, pt.line(w, h, [(40, 196), (180, 208), (330, 176), (470, 186), (420, 222)], 8), colour, seed + 1)
        _spray(img, alpha, pt.line(w, h, [(412, 40), (436, 18), (440, 50), (468, 30), (456, 66)], 6), colour, seed + 2)
    elif style == 5:                     # a clenched-jaw face under a slogan
        _spray(img, alpha, T(text, 'hand', (160, 70, 500, 190)), (34, 32, 34), seed, drips=6)
        face = np.maximum.reduce([pt.line(w, h, pt.arc(84, 120, 56, 70, 0, 360, 40), 9),
                                  pt.ellipse(w, h, 62, 106, 9, 7), pt.ellipse(w, h, 106, 106, 9, 7),
                                  pt.line(w, h, [(58, 158), (84, 146), (112, 158)], 9),
                                  pt.line(w, h, [(44, 84), (74, 92)], 8), pt.line(w, h, [(96, 92), (124, 84)], 8),
                                  pt.line(w, h, [(28, 66), (140, 66)], 16), pt.line(w, h, [(52, 58), (64, 26), (108, 26), (120, 58)], 14)])
        _spray(img, alpha, face, (34, 32, 34), seed + 1, drips=10)
    elif style == 6:                     # a heart and two names
        heart = pt.line(w, h, [(256, 214), (120, 110), (130, 50), (196, 32), (256, 86), (316, 32), (382, 50),
                               (392, 110), (256, 214)], 9)
        _spray(img, alpha, heart, (132, 40, 36), seed, drips=8)
        _spray(img, alpha, T(text, 'hand', (150, 80, 362, 140)), (188, 184, 168), seed + 1, halo=False, drips=3)
        _spray(img, alpha, pt.line(w, h, [(150, 196), (362, 196)], 6), (188, 184, 168), seed + 2)
    else:                                # a long line of small brush letters, underlined twice
        _spray(img, alpha, T(top, 'condensed', (16, 40, 496, 118)), (138, 36, 28), seed, drips=8)
        _spray(img, alpha, T(bottom or text, 'condensed', (16, 126, 496, 204)), (138, 36, 28), seed + 1, drips=14)
        _spray(img, alpha, pt.line(w, h, [(30, 222), (480, 214)], 7), (138, 36, 28), seed + 2)
    return img, alpha


def _fill_holes(img, alpha):
    """Give the invisible pixels the average paint colour, so that no dark fringe appears when filtered."""
    on = alpha > 127
    if on.any():
        img[~on] = img[on].mean(0)
    return img


def graffiti():
    """Eight pieces of spray paint and brush, two across and four down (each 3 x 1.5 m).  Cut.
    Drawn by urban_graffiti (real typefaces) when Pillow and kit/fonts are there, else by the plain painter below."""
    try:
        import urban_graffiti
        fancy = urban_graffiti.available()
    except ImportError:
        fancy = False
    if fancy:
        img, alpha = np.zeros((1024, 1024, 3)), np.zeros((1024, 1024))
        for k in range(8):
            one = np.asarray(urban_graffiti.piece(k, GRAFFITI[k % len(GRAFFITI)]).resize((512, 256), 1), float)
            wear = spec(5100 + k, 512, 256, 6, 100, 0.8)
            flake = spec(5300 + k, 512, 256, 11, 55, 1.0)
            m = (one[..., 3] > 127) & (wear > (-2.4, -1.7, -1.1)[DIRT]) & (flake < (3.5, 2.1, 1.3)[DIRT])
            paint = one[..., :3] + wear[..., None] * 8
            if DIRT:                                                  # old paint: chalky, streaked, dirty
                grey = paint.mean(axis=2, keepdims=True)
                paint = paint + (grey - paint) * 0.18 * DIRT
                paint = paint * (1 - 0.05 * DIRT) + 12 * DIRT
                paint = _streaks(paint, 5400 + k, 0.22 * DIRT, colour=(92, 76, 54))
            y, x = (k // 2) * 256, (k % 2) * 512
            img[y:y + 256, x:x + 512] = _fill_holes(paint, m * 255)
            alpha[y:y + 256, x:x + 512] = m * 255
        return _tga(img, alpha)
    img = np.zeros((1024, 1024, 3))
    alpha = np.zeros((1024, 1024))
    for k in range(8):
        a, m = _graffito(k, GRAFFITI[k % len(GRAFFITI)])
        y, x = (k // 2) * 256, (k % 2) * 512
        img[y:y + 256, x:x + 512], alpha[y:y + 256, x:x + 512] = _fill_holes(a, m), m
    return _tga(img, alpha)


def _advert(k, lead, brand):
    w, h = 512, 256
    seed = 6000 + 29 * k
    ground, ink, accent = (((146, 44, 34), (226, 212, 176), (206, 160, 60)),
                           ((196, 156, 66), (44, 30, 22), (140, 44, 32)),
                           ((40, 66, 100), (224, 214, 186), (190, 90, 50)),
                           ((202, 188, 150), (130, 38, 30), (44, 62, 92)),
                           ((46, 84, 62), (220, 204, 156), (178, 60, 40)))[k % 5]
    img = _age(_solid(ground, w, h), seed, 9.0, 6.0)
    for x0, y0, x1, y1 in ((14, 14, w - 14, 20), (14, h - 20, w - 14, h - 14), (14, 14, 20, h - 14), (w - 20, 14, w - 14, h - 14)):
        _rect(img, x0, y0, x1, y1, ink)
    icon = ('bottle', 'bottle', 'star', 'star', 'cup', 'bird', 'drop', 'tower')[k % 8]
    left = k % 2 == 0
    pt.put(img, pt.ellipse(w, h, 90 if left else w - 90, 128, 68, 68), accent)
    pt.put(img, _icon(icon, 112), ink, at=((34 if left else w - 146), 72))
    box = (170, 30, 488, 0) if left else (24, 30, 342, 0)
    _lettering(img, pt.text(w, h, lead, 'slab', (box[0], 36, box[2], 90)), ink)
    _lettering(img, pt.text(w, h, brand, 'script' if k % 3 == 0 else 'poster', (box[0], 100, box[2], 196), arch=8),
               ink if k % 3 else (232, 220, 186), (20, 14, 10), depth=5)
    _print_lines(img, box[0] + 20, 210, box[2] - 20, 2, ink, seed + 1)
    img = img * 0.82 + 24
    img = _streaks(img, seed + 2, 0.35, colour=(96, 84, 64))
    img = _rising_damp(img, seed + 3, 0.22, 0.5)
    # the render has flaked and taken the paint with it
    yy, xx = np.mgrid[0:h, 0:w]
    edge = np.minimum(np.minimum(xx, w - xx), np.minimum(yy, h - yy))
    loss = spec(seed + 4, w, h, 3, 180, 1.2) + np.clip(1.0 - edge / 40.0, 0, 1) * 1.9
    alpha = np.where((loss < 1.75) & (edge > 3), 255.0, 0.0)
    alpha[(spec(seed + 5, w, h, 60, 250, 0.1) > 2.2)] = 0
    return img, alpha


def wall_ads():
    """Eight faded adverts painted on walls, two across and four down (each 3 x 1.5 m).  Cut."""
    img = np.zeros((1024, 1024, 3))
    alpha = np.zeros((1024, 1024))
    for k in range(8):
        a, m = _advert(k, *ADS[k % len(ADS)])
        y, x = (k // 2) * 256, (k % 2) * 512
        img[y:y + 256, x:x + 512], alpha[y:y + 256, x:x + 512] = _fill_holes(a, m), m
    return _tga(img, alpha)


def bills():
    """Four clusters of pasted, torn and overlapping bills (each 2 x 2 m).  Cut."""
    img = np.zeros((1024, 1024, 3))
    alpha = np.zeros((1024, 1024))
    for k in range(4):
        rng = np.random.default_rng(7000 + k)
        cell = np.zeros((512, 512, 3))
        cut = np.zeros((512, 512))
        sheets = []
        for row in range(2):
            for col in range(3):
                sheets.append((8 + col * 162 + int(rng.integers(-6, 18)), 24 + row * 150 + int(rng.integers(-18, 30))))
        rng.shuffle(sheets)
        for n, (x, y) in enumerate(sheets[:4 + k % 3]):
            head = BILLS[(k * 3 + n) % len(BILLS)]
            if (k + n) % 2:
                a, b = POSTERS[(k + n) % len(POSTERS)]
                sheet = pt.half(_poster((k + n) % len(POSTERS), a, b))
            else:
                paper = ((204, 190, 150), (190, 160, 96), (176, 170, 156), (184, 130, 104))[int(rng.integers(4))]
                sheet = _age(_solid(paper, 128, 256), 7100 + 10 * k + n, 7.0, 7.0)
                _lettering(sheet, pt.text(128, 256, head, 'poster', (8, 14, 120, 66)), (40, 26, 20))
                _print_lines(sheet, 14, 84, 114, 6, (50, 40, 30), 7200 + n)
                pt.put(sheet, _icon(('star', 'cross', 'rooster', 'reel')[n % 4], 76), (110, 36, 28), at=(26, 148))
            grow_ = 1.32 + 0.12 * (n % 3)
            sheet = np.stack([pt.resize(sheet[..., c], int(128 * grow_), int(256 * grow_)) for c in range(3)], -1)
            sh, sw = sheet.shape[:2]
            sw, sh = min(sw, 512 - x - 4), min(sh, 512 - y - 4)
            paste = np.zeros((512, 512))
            paste[y:y + sh, x:x + sw] = 1
            paste = _ragged(paste, 7300 + 10 * k + n, 1.2)
            tear = spec(7400 + 10 * k + n, 512, 512, 4, 120, 1.3)
            yy = np.arange(512)[:, None]
            paste = (paste > 0.5) & (tear + (yy - y) / sh * 1.3 < 2.6)
            under = np.roll(paste, (5, 5), (0, 1)) & (cut > 0)
            cell[under] *= 0.6
            full = np.zeros((512, 512, 3))
            full[y:y + sh, x:x + sw] = sheet[:sh, :sw]
            full = pt.warp(full, spec(7300 + 10 * k + n, 512, 512, 20, 120, 0.6) * 1.2,
                           spec(7301 + 10 * k + n, 512, 512, 20, 120, 0.6) * 1.2)
            cell[paste] = full[paste]
            cut[paste] = 255
        on = cut > 0
        cell = _streaks(_age(cell, 7500 + k, 9.0, 4.0), 7600 + k, 0.22)
        cell = cell * 0.8 + 10
        y, x = (k // 2) * 512, (k % 2) * 512
        img[y:y + 512, x:x + 512] = _fill_holes(cell, cut)
        alpha[y:y + 512, x:x + 512] = np.where(on, 255, 0)
    return _tga(img, alpha)


def patches():
    """Four places where the render has fallen and the brick shows (each 2 x 2 m).  Cut."""
    img = np.zeros((1024, 1024, 3))
    alpha = np.zeros((1024, 1024))
    colours, joint, _ = ut.BRICKS['red']
    bricks = _age(ut._courses(8001, 64, 32, 6, colours, joint, 512, 512)[0], 8002, 9.0, 5.0)
    for k in range(4):
        yy, xx = (np.mgrid[0:512, 0:512] - 256) / 256.0
        sx, sy = ((1.3, 1.0), (1.0, 1.6), (1.7, 1.1), (1.1, 1.1))[k]
        n = spec(8010 + k, 512, 512, 4, 130, 1.4)
        d = np.hypot(xx * sx, yy * sy) + n * 0.17
        hole = d < 0.74
        inner = d < 0.56
        cell = _age(_solid((142, 130, 106), 512, 512), 8020 + k, 10.0, 12.0)
        cell[inner] = bricks[inner]
        cell = ut._shade(cell, -pt.relief(inner.astype(float), 40.0))
        cell = ut._shade(cell, pt.relief(pt.blur((~hole).astype(float), 1.5), 60.0))
        rim = hole & ~(d < 0.68)
        cell = _mix(cell, (176, 164, 134), rim * 0.55)
        cell = _rising_damp(cell, 8030 + k, 0.3, 0.4)
        y, x = (k // 2) * 512, (k % 2) * 512
        img[y:y + 512, x:x + 512] = _fill_holes(cell, np.where(hole, 255, 0))
        alpha[y:y + 512, x:x + 512] = np.where(hole, 255, 0)
    return _tga(img, alpha)


def grime():
    """Soft dirt to lay over walls, 3 x 3 m each.  0 and 1: run-off, hang from the top of a wall.  2: the dirty
    foot of a wall, bottom edge on the ground.  3: bullet holes and cracks.  Blend."""
    img = np.zeros((1024, 1024, 3))
    alpha = np.zeros((1024, 1024))
    yy, xx = np.mgrid[0:512, 0:512] / 511.0
    side = np.clip(np.minimum(xx, 1 - xx) / 0.16, 0, 1)
    for k in range(4):
        cell = _solid((58, 50, 38), 512, 512)
        if k < 2:
            n = spec(9000 + k, 512, 512, 4, 110, 0.8, (1.0, 10.0))
            reach = np.clip(1 - yy / (0.55 + 0.3 * k + spec(9010 + k, 512, 512, 3, 20, 1.2, (1.0, 30.0)) * 0.18), 0, 1)
            a = mask01(n, 0.3, 1.8) * reach * 0.82 + np.clip(1 - yy / 0.06, 0, 1) * 0.5
            a *= side
        elif k == 2:
            n = spec(9002, 512, 512, 4, 130, 1.2)
            a = np.clip((yy - 0.66 + n * 0.09) / 0.34, 0, 1) ** 1.3 * 0.85 * side
            cell = _age(cell, 9003, 10.0, 10.0)
        else:
            a = np.zeros((512, 512))
            rng = np.random.default_rng(9004)
            for _ in range(26):
                x, y = 70 + rng.normal(186, 90) % 370, 70 + rng.normal(186, 80) % 370
                r = rng.uniform(3, 8)
                halo = pt.ellipse(512, 512, x, y, r * 2.4, r * 2.2)
                core = pt.ellipse(512, 512, x, y, r, r * 0.9)
                cell = _mix(cell, (182, 168, 138), halo * (1 - core))
                cell = _mix(cell, (30, 24, 18), core)
                a = np.maximum(a, np.maximum(halo * 0.75, core))
                for _ in range(2):
                    t = rng.uniform(0, 6.28)
                    a = np.maximum(a, pt.line(512, 512, [(x, y), (x + r * 4 * np.cos(t), y + r * 4 * np.sin(t))], 1.6) * 0.8)
        y, x = (k // 2) * 512, (k % 2) * 512
        img[y:y + 512, x:x + 512] = cell
        alpha[y:y + 512, x:x + 512] = np.clip(a, 0, 1) * 255
    return _tga(img, alpha)


def ground_stains():
    """To lay just above paving, 2.5 x 2.5 m each.  0, 1: oil and wet; 2: litter; 3: blown sand and grit.  Blend,
    except that the litter's alpha is hard."""
    img = np.zeros((1024, 1024, 3))
    alpha = np.zeros((1024, 1024))
    yy, xx = (np.mgrid[0:512, 0:512] - 256) / 256.0
    fall = np.clip(1.25 - np.hypot(xx, yy) * 1.35, 0, 1)
    for k in range(4):
        n = spec(9100 + k, 512, 512, 3, 130, 1.4)
        if k < 2:
            cell = _solid((30, 27, 22), 512, 512)
            a = mask01(n + fall * 3.2, 2.9 + k * 0.3, 0.7) * (0.72 - 0.2 * k)
        elif k == 3:
            cell = _age(_solid((140, 120, 88), 512, 512), 9110, 12.0, 18.0)
            a = np.clip((n * 0.35 + fall * 1.1 - 0.25), 0, 1) * 0.75
        else:
            cell = _solid((150, 140, 116), 512, 512)
            a = np.zeros((512, 512))
            rng = np.random.default_rng(9120)
            tones = ((172, 164, 142), (156, 128, 76), (118, 52, 40), (62, 86, 62), (60, 72, 96), (104, 84, 56))
            for _ in range(130):
                x, y = 256 + rng.normal(0, 92), 256 + rng.normal(0, 92)
                t = rng.uniform(0, 3.14)
                sx, sy = rng.uniform(3, 13), rng.uniform(2, 8)
                quad = [(x + dx * np.cos(t) - dy * np.sin(t), y + dx * np.sin(t) + dy * np.cos(t))
                        for dx, dy in ((-sx, -sy), (sx, -sy * 0.6), (sx * 0.7, sy), (-sx * 0.8, sy * 0.9))]
                m = pt.poly(512, 512, quad)
                cell = _mix(cell, (26, 22, 16), np.roll(m, (3, 3), (0, 1)))
                a = np.maximum(a, np.roll(m, (3, 3), (0, 1)) * 0.45)
                cell = _mix(cell, tones[int(rng.integers(len(tones)))], m)
                a = np.maximum(a, m)
        y, x = (k // 2) * 512, (k % 2) * 512
        img[y:y + 512, x:x + 512] = cell
        alpha[y:y + 512, x:x + 512] = np.clip(a, 0, 1) * 255
    return _tga(img, alpha)


# --- crates and bins: one repeat is one whole face --------------------------------------------------------------
def crate(kind='plain'):
    """One side of a wooden crate: boards, a frame and a brace, nails.  Map each face 0..1.  'stencil' adds
    the shipping marks, 'lid' has no brace."""
    boards = _timber(9200, (116, 90, 58), 32, 0.7)
    frame = _timber(9201, (94, 72, 46), 32, 0.55)
    img = np.transpose(boards, (1, 0, 2)).copy() if kind != 'lid' else boards.copy()
    for x in range(0, 256, 32):                                      # gaps between boards
        if kind != 'lid':
            _rect(img, x, 0, x + 2, 256, (30, 22, 14), 0.8)

    def plank(mask, source, shade=0.0):
        nonlocal img
        img = _mix(img, (18, 12, 8), np.roll(mask, (6, 5), (0, 1)) * 0.55)
        img = _mix(img, source + shade, mask)
        img = _mix(img, (206, 184, 140), np.clip(mask - np.roll(mask, (2, 2), (0, 1)), 0, 1) * 0.5)
    if kind != 'lid':
        brace = pt.poly(256, 256, [(8, 222), (222, 8), (248, 34), (34, 248)])
        plank(brace, frame, 6.0)
    upright = np.transpose(frame, (1, 0, 2))
    for x0 in (0, 224):
        plank(pt.rect(256, 256, x0, 0, x0 + 32, 256), upright, 2.0)
    for y0 in (0, 224):
        plank(pt.rect(256, 256, 0, y0, 256, y0 + 32), frame, -2.0)
    for x in (10, 22, 234, 246):
        for y in (12, 22, 234, 244):
            pt.put(img, pt.ellipse(256, 256, x, y + 1.5, 3, 3), (20, 14, 10), 0.7)
            pt.put(img, pt.ellipse(256, 256, x, y, 2.6, 2.6), (86, 72, 58))
    if kind == 'stencil':
        mark = np.maximum.reduce([pt.text(256, 256, 'PUERTO', 'stencil', (44, 48, 212, 92)),
                                  pt.text(256, 256, 'No 4417', 'stencil', (56, 150, 200, 182)),
                                  pt.text(256, 256, 'FRAGIL', 'stencil', (70, 190, 186, 214)),
                                  pt.line(256, 256, [(52, 138), (52, 104), (40, 118), (52, 104), (64, 118)], 6)])
        pt.put(img, mark * mask01(spec(9202, 256, 256, 10, 100, 0.6), -0.8, 1.4), (32, 24, 18), 0.82)
    img = _age(img, 9203, 9.0, 4.0)
    img = _mix(img, (54, 42, 28), mask01(spec(9204, 256, 256, 3, 60, 1.3), 0.9, 1.3) * 0.4)
    img = _rising_damp(img, 9205, 0.18, 0.45)
    return _tga(img)


def dumpster_side(colour='green'):
    """The long side of a steel refuse container, 256 x 128 for about 2 x 1.1 m.  Map each long side 0..1."""
    base = {'green': (58, 82, 60), 'blue': (52, 72, 98), 'rust': (104, 66, 46)}[colour]
    w, h = 256, 128
    img = _age(_solid(base, w, h), 9300, 9.0, 5.0)
    for x in range(24, w, 68):                                        # pressed ribs
        _rect(img, x, 16, x + 5, h - 10, (200, 196, 170), 0.16)
        _rect(img, x + 5, 16, x + 13, h - 10, (14, 16, 10), 0.32)
    _rect(img, 0, 0, w, 10, np.array(base) * 1.35)
    _rect(img, 0, 10, w, 15, (14, 12, 8), 0.6)
    _rect(img, 0, h - 9, w, h, (24, 20, 14), 0.75)
    pt.put(img, pt.text(w, h, 'ASEO URBANO', 'stencil', (40, 34, 216, 60)), (196, 188, 160), 0.7)
    pt.put(img, pt.text(w, h, 'No 27', 'stencil', (94, 68, 162, 84)), (196, 188, 160), 0.6)
    tag = pt.line(w, h, [(150, 108), (160, 78), (170, 100), (184, 72), (190, 102), (214, 86), (208, 104), (236, 94)], 4)
    pt.put(img, tag, (30, 28, 30), 0.8)
    chips = spec(9301, w, h, 4, 70, 0.9)
    img = _mix(img, (110, 66, 40), mask01(chips, 1.2, 0.3) * 0.85)
    img = _streaks(img, 9302, 0.65, colour=(100, 62, 36))
    img = _streaks(img, 9303, 0.5, colour=(38, 34, 22))
    img = _rising_damp(img, 9304, 0.35, 0.6)
    return _tga(img)


# --- names ------------------------------------------------------------------------------------------------------
_add('signs', 'wall_wood@mku_signs', signs)
_add('posters', 'wall_wood@mkp_posters', posters)
_add('graffiti', 'wall_stone@mku_dc_graffiti', graffiti)
_add('wall_ads', 'wall_stone@mku_dc_ads', wall_ads)
_add('bills', 'wall_wood@mku_dc_bills', bills)
_add('patches', 'wall_stone@mku_dc_patches', patches)
_add('grime', 'wall_stone@mku_dc_grime', grime)
_add('ground_stains', 'ground_mku_dc_stains', ground_stains)
_add('crate', 'obj_wood@mku_crate', crate, 'plain')
_add('crate_stencil', 'obj_wood@mku_crate_stencil', crate, 'stencil')
_add('crate_lid', 'obj_wood@mku_crate_lid', crate, 'lid')
for _k in ('green', 'blue', 'rust'):
    _add('dumpster_' + _k, 'wall_metal@mku_dumpster_' + _k, dumpster_side, _k)
ut.textures.MAKERS.update(ut.MAKERS)
