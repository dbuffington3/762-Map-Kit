"""New-looking townspeople from the game's own: mixed heads and bodies, recoloured clothes, aged or darkened hair.

Everything is made on your machine from your own copy of the game.  The output is derived from game art: do not
commit it or pass it on.  Docs: docs/CHARACTERS.md.  Needs numpy and Pillow.

    python kit/characters.py catalogue
    python kit/characters.py make --count 24 --seed 1 --out <folder>
    python kit/characters.py make --spec people.json --out <folder>
    python kit/characters.py preview --out <folder> [--blender <blender.exe>]
    python kit/characters.py install --out <folder>          (game closed)
    python kit/characters.py remove

New files only: no file of the game is changed, and no existing character looks any different.
"""
import argparse
import io
import json
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import zipfile

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'scripts')]
import azp  # noqa: E402
import settings  # noqa: E402

PREFIX = 'mkc_'
MANIFEST = 'mapkit_characters.json'

# Who can be mixed with whom.  Heads and bodies of one sex share a skeleton (animation set 177 or 173_w).
BODIES = {
    'm': ['282_civil_01', '282_civil_02', '282_civil_03', '284_civil_01', '284_civil_02', '284_civil_03',
          '281_student_01', '281_student_02', '281_student_03', '281_student_04', '281_student_05',
          '252_vender_01', '252_vender_02', '252_vender_03', '252_vender_04', '252_vender_05', '252_vender_06',
          '252_vender_07', '251_barmen_01'],
    'f': ['259_civilian_01', '259_civilian_02', '240_bandit_women', '256_NatalyKruasson'],
}
HEADS = {
    'm': ['282_civil_%02d' % i for i in (1, 2, 3)] + ['284_civil_%02d' % i for i in (1, 2, 3)]
         + ['281_student_%02d' % i for i in range(1, 6)] + ['252_vender_%02d' % i for i in range(1, 11)]
         + ['251_barmen_%02d' % i for i in range(1, 9)] + ['260_mayor_%02d' % i for i in range(1, 8)],
    # the women recruits and a few characters: their heads on townswomen's bodies, seldom as they came
    'f': ['259_civilian_01', '259_civilian_02', '240_bandit_women', '005_Sonar', '014_Vero', '022_Plaster',
          '025_F-Aid', '027_Dessert', '030_Masha', '048_Lambert', '049_Kim', '206_TanyaTormens',
          '242_Partisan_Olvidad', '256_NatalyKruasson', '286_hope'],
}

# Muted, sun-faded colours that sit with the game's own art.
SHIRTS = {'washed blue': (84, 108, 134), 'off white': (176, 169, 150), 'mustard': (150, 119, 62),
          'brick': (131, 70, 56), 'olive': (102, 104, 66), 'faded teal': (78, 118, 112), 'sand': (158, 135, 101),
          'plum': (100, 70, 90), 'charcoal': (66, 66, 70), 'sage': (122, 136, 108), 'rose': (156, 108, 104),
          'brown': (108, 82, 60), 'ash grey': (126, 124, 120)}
TROUSERS = {'denim': (62, 76, 104), 'faded denim': (94, 110, 134), 'khaki': (128, 112, 80), 'black': (44, 42, 44),
            'dark brown': (76, 58, 44), 'grey': (96, 94, 92), 'olive drab': (80, 82, 56), 'stone': (142, 130, 108)}
TONES = {'deep': (0.66, 0.59, 0.55), 'brown': (0.80, 0.73, 0.69), 'tanned': (0.91, 0.87, 0.84),
         'fair': (1.10, 1.11, 1.13), 'ruddy': (1.05, 0.95, 0.93)}
HAIR = {'black': (30, 26, 26), 'dark brown': (60, 43, 32), 'chestnut': (94, 56, 36), 'auburn': (112, 52, 36),
        'grey': (122, 118, 114)}
BEARDS = ('stubble', 'moustache', 'full')
LIPS = {'red': ((128, 46, 50), 0.55), 'rose': ((150, 82, 80), 0.45)}

DRESSES = ('259_civilian',)                    # one colour from neck to knee
NO_DYE = ('240_bandit_women',)                 # cropped hair on dark skin: dye comes out as patches
SKIN_BONES = ('hand', 'finger')


# ---------- the game's files ----------
class Game:
    def __init__(self, root):
        self.root = root
        self.data = os.path.join(root, 'Data')
        self.monsters = os.path.join(self.data, 'Actors', 'Monsters')
        self.zip = zipfile.ZipFile(os.path.join(self.data, 'HardLife.zip'))
        self.names = {n.upper(): n for n in self.zip.namelist()}
        self.files = {f.lower(): f for f in os.listdir(self.monsters)}

    def archive(self, name):
        """{entry name: bytes} of Data/Actors/Monsters/<name>.azp"""
        f = self.files.get(name.lower() + '.azp')
        if not f:
            raise SystemExit('the game has no character "%s"' % name)
        a = azp.Azp(os.path.join(self.monsters, f))
        return {e[0]: a.read(e) for e in a.entries}

    def read(self, path):
        key = path.upper()
        return self.zip.read(self.names[key]) if key in self.names else None

    def texture(self, name):
        data = self.read('MEDIA/ACTORS/' + name)
        if data is None:
            raise SystemExit('no texture %s in the game' % name)
        return data

    def parts(self, actor):
        """(body part name, head part name, DESCR text) of a complete character."""
        entries = upper(self.archive(actor))
        descr = entries['ACTOR.ACT.DESCR'].decode('latin-1')
        refs = re.findall(r'(?i)COPYFROM\s+(Body|Head)\s+(\S+)', descr)
        body = next(p for s, p in refs if s.lower() == 'body')
        head = next(p for s, p in refs if s.lower() == 'head' and 'helmet' not in p.lower())
        return body, head, descr


def upper(entries):
    return {k.upper(): v for k, v in entries.items()}


# ---------- binary DirectX .x ----------
def x_tokens(b):
    if b[:16] != b'xof 0303bin 0032':
        raise SystemExit('unexpected mesh format %r' % b[:16])
    simple = {0x0a: '{', 0x0b: '}', 0x1f: 'template'}
    i = 16
    while i + 2 <= len(b):
        t, = struct.unpack_from('<H', b, i)
        i += 2
        if t in (1, 2):
            n, = struct.unpack_from('<I', b, i)
            yield ('name' if t == 1 else 'str', b[i + 4:i + 4 + n].decode('latin-1'))
            i += 4 + n
        elif t == 3:
            i += 4
        elif t == 5:
            i += 16
        elif t in (6, 7):
            n, = struct.unpack_from('<I', b, i)
            yield ('list', np.frombuffer(b, '<u4' if t == 6 else '<f4', n, i + 4))
            i += 4 + 4 * n
        else:
            yield (simple.get(t, '.'), None)


class Node:
    def __init__(self, kind, name=''):
        self.kind, self.name, self.data, self.kids = kind, name, [], []

    def find(self, kind):
        for k in self.kids:
            if k.kind == kind:
                yield k
            yield from k.find(kind)


def x_tree(b):
    tk = list(x_tokens(b))
    root = Node('ROOT')
    stack, i = [root], 0
    while i < len(tk):
        kind, value = tk[i]
        if kind == 'template':
            while tk[i][0] != '}':
                i += 1
        elif kind == 'name' and i + 1 < len(tk) and tk[i + 1][0] in ('{', 'name'):
            named = tk[i + 1][0] == 'name'
            node = Node(value, tk[i + 1][1] if named else '')
            stack[-1].kids.append(node)
            stack.append(node)
            i += 2 if named else 1
        elif kind == '{':                                     # {reference}
            stack[-1].kids.append(Node('REF', tk[i + 1][1]))
            i += 2
        elif kind == '}':
            stack.pop()
        elif kind in ('list', 'str'):
            stack[-1].data.append(value)
        i += 1
    return root


def meshes(data):
    """[{v, faces (triangles), uv, tex (one name per triangle), bone (dominant bone per vertex)}]"""
    out = []
    tree = x_tree(data)
    materials = {n.name: n for n in tree.find('Material')}
    for m in tree.find('Mesh'):
        v = m.data[1].reshape(-1, 3).copy()
        idx = m.data[2]
        faces, source, i = [], [], 1
        for f in range(int(idx[0])):
            c = int(idx[i])
            p = [int(j) for j in idx[i + 1:i + 1 + c]]
            for k in range(1, c - 1):
                faces.append((p[0], p[k], p[k + 1]))
                source.append(f)
            i += 1 + c
        uv = next(m.find('MeshTextureCoords')).data[1].reshape(-1, 2).copy()
        lists = next(m.find('MeshMaterialList'), None)
        used = [] if lists is None else [materials.get(k.name, k) if k.kind == 'REF' else k for k in lists.kids]
        names = [next((n.data[0] for n in mat.find('TextureFilename')), '') for mat in used]
        per = [0] * len(idx)
        if lists is not None:
            flat = [int(j) for a in lists.data for j in a]
            per = flat[2:2 + flat[1]] or per
        tex = [names[min(per[min(f, len(per) - 1)], len(names) - 1)].lower() if names else '' for f in source]
        best, weight, joints = [''] * len(v), np.zeros(len(v)), {}
        for sw in m.find('SkinWeights'):
            bone, ints = sw.data[0], sw.data[1]
            count = int(ints[0])
            floats = np.concatenate([np.atleast_1d(a) for a in sw.data[2:]])
            weights = floats[:count]
            joints[bone.lower()] = np.linalg.inv(floats[count:count + 16].reshape(4, 4))[3, :3]
            for j, w in zip(ints[1:1 + count], weights):
                if w > weight[j]:
                    best[j], weight[j] = bone.lower(), w
        out.append(dict(v=v, faces=np.array(faces), uv=uv, tex=tex, bone=best, joint=joints))
    return out


def shown_meshes(entries):
    """The meshes a character wears with nothing equipped: the DESCR lines without ARMOUR, BELT or NVG."""
    e = upper(entries)
    keep = [m.group(1).upper() for line in e['ACTOR.ACT.DESCR'].decode('latin-1').splitlines()
            for m in [re.match(r'\s*Mesh\s+"([^"]+)"', line)] if m and not re.search(r'ARMOUR|BELT|NVG|HELMET|BACKPACK', line)]
    return [mesh for k in keep if k in e for mesh in meshes(e[k])]


def retexture(entries, old, new):
    """The part's archive entries with every mesh pointing at another texture."""
    pattern = re.compile(re.escape(struct.pack('<HI', 2, len(old)) + old.encode('latin-1')), re.I)
    swap = struct.pack('<HI', 2, len(new)) + new.encode('latin-1')
    out, hits = {}, 0
    for name, data in entries.items():
        data, n = pattern.subn(lambda m: swap, data)
        out[name], hits = data, hits + n
    if not hits:
        raise SystemExit('texture %s is not named by the mesh' % old)
    return out


def main_texture(mm):
    count = {}
    for m in mm:
        for t in m['tex']:
            count[t] = count.get(t, 0) + 1
    return max(count, key=count.get)


# ---------- which pixels are what ----------
def raster(mask, uv, tri, values=None, out=None):
    h, w = mask.shape
    p = (uv[list(tri)] % 1.0001) * (w, h)
    lo = np.maximum(np.floor(p.min(0)).astype(int), 0)
    hi = np.minimum(np.ceil(p.max(0)).astype(int) + 1, (w, h))
    if (hi <= lo).any():
        return
    ys, xs = np.mgrid[lo[1]:hi[1], lo[0]:hi[0]] + 0.5
    (ax, ay), (bx, by), (cx, cy) = p
    d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    if abs(d) < 1e-9:
        return
    a = ((by - cy) * (xs - cx) + (cx - bx) * (ys - cy)) / d
    b = ((cy - ay) * (xs - cx) + (ax - cx) * (ys - cy)) / d
    inside = (a >= -0.08) & (b >= -0.08) & (a + b <= 1.08)
    mask[lo[1]:hi[1], lo[0]:hi[0]] |= inside
    if out is not None:
        weight = np.stack([a, b, 1 - a - b], -1)[inside]
        out[lo[1]:hi[1], lo[0]:hi[0]][inside] = weight @ values


def group_mask(mm, tex, size, keep):
    """Pixels of texture `tex` used by triangles whose first vertex passes keep(mesh, triangle)."""
    mask = np.zeros(size[::-1], bool)
    for m in mm:
        for tri, t in zip(m['faces'], m['tex']):
            if t == tex and keep(m, tri):
                raster(mask, m['uv'], tri)
    return mask


def bones(mm, tex, size, wanted):
    def keep(m, tri):
        hits = sum(any(w in m['bone'][i] for w in wanted) for i in tri)
        return hits >= 2
    return group_mask(mm, tex, size, keep)


def heights(mm, tex, size):
    """For each pixel of the texture, how high up the body it is drawn (not a number where unused)."""
    out = np.full(size[::-1], np.nan)
    mask = np.zeros(size[::-1], bool)
    for m in mm:
        for tri, t in zip(m['faces'], m['tex']):
            if t == tex:
                raster(mask, m['uv'], tri, m['v'][tri, 1], out)
    return out


def positions(mm, tex, size):
    """For each pixel of the texture, the point of the model it is drawn on."""
    out = np.full(size[::-1] + (3,), np.nan)
    mask = np.zeros(size[::-1], bool)
    for m in mm:
        for tri, t in zip(m['faces'], m['tex']):
            if t == tex:
                raster(mask, m['uv'], tri, m['v'][tri], out)
    return out


def whole_pieces(mm, tex, size, part, other, most=0.75):
    """A piece of the mesh that is nearly all one garment is wholly that garment: no slivers at hems."""
    part, other = part.copy(), other.copy()
    for m in mm:
        head = list(range(len(m['v'])))

        def root(i):
            while head[i] != i:
                head[i] = head[head[i]]
                i = head[i]
            return i

        for f in m['faces']:
            for i in f[1:]:
                head[root(i)] = root(f[0])
        pieces = {}
        for tri, t in zip(m['faces'], m['tex']):
            if t == tex:
                raster(pieces.setdefault(root(tri[0]), np.zeros(size[::-1], bool)), m['uv'], tri)
        for piece in pieces.values():
            a, b = (part & piece).sum(), (other & piece).sum()
            if a + b and a > most * (a + b):
                part |= other & piece
                other &= ~piece
            elif a + b and b > most * (a + b):
                other |= part & piece
                part &= ~piece
    return part, other


def joint(mm, name, fallback):
    for m in mm:
        for bone, pos in m['joint'].items():
            if bone.endswith(name):
                return float(pos[1])
    return fallback


def patches(mask, least):
    """Bare skin comes in patches: drop the skin-coloured flecks, which are cloth."""
    h, w = mask.shape
    left = mask.copy()
    out = np.zeros_like(mask)
    for start in zip(*np.nonzero(mask)):
        if not left[start]:
            continue
        left[start] = False
        todo, got = [start], []
        while todo:
            y, x = todo.pop()
            got.append((y, x))
            for j, i in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= j < h and 0 <= i < w and left[j, i]:
                    left[j, i] = False
                    todo.append((j, i))
        if len(got) >= least:
            out[tuple(np.array(got).T)] = True
    return out


def features(rgb):
    """red share, green share and brightness: skin keeps its shares in shade."""
    s = rgb.sum(-1) + 1.0
    return np.stack([rgb[..., 0] / s, rgb[..., 1] / s, s / 765.0], -1)


def like(rgb, sample, limit):
    """Pixels whose colour is close to the sample pixels'."""
    f, s = features(rgb), features(sample)
    mid = np.median(s, 0)
    spread = np.maximum(1.5 * np.median(np.abs(s - mid), 0), (0.016, 0.011, 0.14))
    return (((f - mid) / spread) ** 2).sum(-1) < limit ** 2


def soften(mask, blur=0.6):
    img = Image.fromarray((mask * 255).astype(np.uint8))
    img = img.filter(ImageFilter.MedianFilter(3)).filter(ImageFilter.GaussianBlur(blur))
    return np.asarray(img, float)[..., None] / 255


def luma(rgb):
    return rgb @ np.array([0.299, 0.587, 0.114])


def repaint(rgb, mask, colour):
    """Give the masked cloth another colour, keeping its folds and seams."""
    if mask.sum() < 40:
        return rgb
    lum = luma(rgb)
    mid = max(float(np.median(lum[mask])), 12.0)
    colour = np.array(colour, float)
    target = float(luma(colour))
    # brightening a dark cloth amplifies its noise: flatten the contrast in proportion
    gain = min(1.0, 1.6 * mid / max(target, 1.0))
    shade = np.clip(1 + (lum / mid - 1) * gain, 0.25, 1.9)
    new = np.clip(colour * shade[..., None], 0, 255)
    a = soften(mask)
    return rgb * (1 - a) + new * a


class Sheet:
    """A character part's main texture with its regions."""

    def __init__(self, game, part, other_skin=None):
        self.part = part
        self.entries = game.archive(part)
        self.meshes = shown_meshes(self.entries)
        self.tex = main_texture(self.meshes)
        self.image = Image.open(io.BytesIO(game.texture(self.tex))).convert('RGB')
        self.rgb = np.asarray(self.image, float)
        self.size = self.image.size

    def region(self, wanted):
        return bones(self.meshes, self.tex, self.size, wanted)

    def all(self):
        return group_mask(self.meshes, self.tex, self.size, lambda m, t: True)


class Body(Sheet):
    def __init__(self, game, part, dress=False):
        super().__init__(game, part)
        hands = self.region(SKIN_BONES)
        self.hands = self.rgb[hands & (self.rgb.sum(-1) > 90)]
        used = self.all()
        high = heights(self.meshes, self.tex, self.size)
        pelvis = joint(self.meshes, 'pelvis', 0.95)
        knee = joint(self.meshes, 'l calf', 0.5)
        ankle = joint(self.meshes, 'l foot', 0.1)
        arms = self.region(('upperarm', 'forearm', 'clavicle'))
        feet = self.region(('foot', 'toe'))
        skin = np.zeros(used.shape, bool)
        if len(self.hands) > 20:
            img = Image.fromarray((like(self.rgb, self.hands, 2.6) * 255).astype(np.uint8))
            opened = np.asarray(img.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))) > 127
            skin = patches(opened, self.size[0] * self.size[1] // 250)
            nearly = like(self.rgb, self.hands, 4.2) & used
            for _ in range(5):                      # shaded skin next to sure skin is skin too
                grown = skin.copy()
                grown[1:] |= skin[:-1]
                grown[:-1] |= skin[1:]
                grown[:, 1:] |= skin[:, :-1]
                grown[:, :-1] |= skin[:, 1:]
                skin = skin | (grown & nearly)
        self.skin = used & (skin | hands)
        with np.errstate(invalid='ignore'):
            shoes = feet & ~(high > ankle + 0.02)
        cloth = used & ~self.skin & ~shoes & ~self.region(SKIN_BONES)
        # collars hang on the neck: paint what there matches the shirt, leave anything else
        neck = self.region(('head', 'neck'))
        with np.errstate(invalid='ignore'):
            chest = cloth & ~neck & (high > pelvis + 0.2)
        if chest.sum() > 20:
            cloth &= ~neck | like(self.rgb, self.rgb[chest], 3.5) | (np.abs(self.rgb - np.median(self.rgb[chest], 0)).sum(-1) < 75)
        with np.errstate(invalid='ignore'):
            # the waist is where the colour changes most between just above and just below
            torso = used & ~arms & ~self.region(SKIN_BONES)

            def step(h):
                above = torso & (high >= h) & (high < h + 0.09)
                below = torso & (high < h) & (high >= h - 0.09)
                if above.sum() < 20 or below.sum() < 20:
                    return 0.0
                return float(np.abs(np.median(self.rgb[above], 0) - np.median(self.rgb[below], 0)).sum())

            def bare(h):
                band = torso & (high >= h) & (high < h + 0.03)
                return band.sum() > 10 and (self.skin & band).sum() > 0.5 * band.sum()

            # under a bare belly everything is trousers
            belly = [h for h in np.arange(pelvis, pelvis + 0.28, 0.01) if bare(h)]
            waist = belly[-1] + 0.02 if belly else max(np.arange(pelvis - 0.03, pelvis + 0.17, 0.01), key=step)
            if dress:
                self.shirt = cloth & (arms | (high > knee + 0.04))
                self.trousers = np.zeros(used.shape, bool)
                return
            self.shirt = cloth & (arms | (high >= waist))
            legs = cloth & ~arms & (high < waist) & (high > ankle - 0.01)
            # shorts stop at the knee: then whatever is below it (socks, boots) keeps its colour
            thigh = self.rgb[legs & (high > knee + 0.08)]
            if len(thigh) > 20:
                bare_shin = torso & (high < knee - 0.03) & (high > knee - 0.15)
                if bare_shin.sum() > 20 and (self.skin & bare_shin).sum() > 0.4 * bare_shin.sum():
                    legs &= high > knee - 0.02
            self.shirt, self.trousers = whole_pieces(self.meshes, self.tex, self.size, self.shirt, legs)


class Head(Sheet):
    def __init__(self, game, part, woman=False):
        self.woman = woman
        super().__init__(game, part)
        pts = np.concatenate([m['v'] for m in self.meshes])
        lo, hi = pts.min(0), pts.max(0)
        mid = (lo + hi) / 2

        def front(m, tri):                      # nose, cheeks and forehead: forward and near the middle
            p = m['v'][list(tri)].mean(0)
            return (p[2] > mid[2] + 0.2 * (hi[2] - mid[2]) and abs(p[0] - mid[0]) < 0.25 * (hi[0] - lo[0])
                    and lo[1] + 0.35 * (hi[1] - lo[1]) < p[1] < lo[1] + 0.75 * (hi[1] - lo[1]))

        face = group_mask(self.meshes, self.tex, self.size, front)
        sample = self.rgb[face]
        if len(sample) < 20:
            sample = self.rgb[self.all()]
        bright = luma(sample)
        self.face = sample[(bright > np.percentile(bright, 30)) & (bright < np.percentile(bright, 92))]
        used = self.all()
        self.skin = used & like(self.rgb, self.face, 3.5)
        skin_luma = float(np.median(luma(self.face)))

        # landmarks, from the tip of the nose
        where = positions(self.meshes, self.tex, self.size)
        line = pts[(np.abs(pts[:, 0]) < 0.008) & (pts[:, 1] > lo[1] + 0.2 * (hi[1] - lo[1]))
                   & (pts[:, 1] < lo[1] + 0.6 * (hi[1] - lo[1]))]
        nose = line[line[:, 2].argmax()]
        with np.errstate(invalid='ignore'):
            self.side = np.abs(where[..., 0])                  # the two halves of a face share their pixels
            self.up = where[..., 1] - nose[1]
            self.back = nose[2] - where[..., 2]
            features_box = (self.back < 0.08) & (self.side < 0.055) & (self.up > -0.075) & (self.up < 0.06)
            top = (self.up > 0.05) | (self.back > 0.085)
            brows = (self.back < 0.06) & (self.side < 0.055) & (self.up > 0.04) & (self.up < 0.066)
        bright = luma(self.rgb)
        dark = bright < 0.62 * skin_luma
        peak = self.rgb.max(-1)
        dull = (peak - self.rgb.min(-1) < 0.2 * peak) & (bright < 1.5 * skin_luma)      # grey hair
        with np.errstate(invalid='ignore'):
            forehead = (self.back < 0.05) & (self.side < 0.042) & (self.up < 0.085)
        zone = used & top & ~features_box & ~forehead
        if woman:                                              # fair hair too: whatever is not skin
            hair = zone & ~like(self.rgb, self.face, 2.2)
        else:
            hair = zone & (dark | dull) & ~like(self.rgb, self.face, 1.6)
        self.hair = patches(hair, 40)
        self.brows = used & brows & dark
        # on a very dark head, hair and skin are too alike to tell apart
        self.hairy = not part.lower().startswith(NO_DYE) and self.hair.sum() > 0.10 * used.sum()
        with np.errstate(invalid='ignore'):
            chin = used & (self.back < 0.07) & (self.up < -0.05) & (self.up > -0.08) & (self.side < 0.03)
        self.bearded = chin.sum() > 10 and float(np.median(luma(self.rgb)[chin])) < 0.7 * skin_luma
        self.used = used

    def where(self, side, low, high, back=0.07):
        with np.errstate(invalid='ignore'):
            return self.used & (self.side < side) & (self.up >= low) & (self.up <= high) & (self.back < back)

    def beard(self, rgb, kind, colour):
        """Painted on the skin: stubble, moustache, goatee or a full short beard."""
        colour = np.array(colour, float)
        with np.errstate(invalid='ignore'):
            lips = self.where(0.028, -0.052, -0.027)
            tash = self.where(0.033, -0.028, -0.011) & (self.up < -0.011 - 0.15 * self.side) & ~lips
            edge = -0.046 + 0.75 * np.clip(self.side - 0.022, 0, None)
            jaw = self.where(0.068, -0.088, 0.0, 0.085) & (self.up < edge) & ~lips
        layers = {'stubble': [(jaw, 0.30), (tash, 0.30)], 'moustache': [(tash, 0.62)],
                  'full': [(jaw, 0.55), (tash, 0.6)]}[kind]
        noise = np.random.RandomState(7).rand(*rgb.shape[:2])
        grain = np.asarray(Image.fromarray((noise * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.5)), float)
        grain = np.clip(1 + (grain - grain.mean()) / max(float(grain.std()), 1) * 0.28, 0.45, 1.6)[..., None]
        shade = np.clip(luma(rgb) / max(float(np.median(luma(self.face))), 1), 0.6, 1.25)[..., None]
        with np.errstate(invalid='ignore'):
            fade = np.nan_to_num(np.clip((0.068 - self.side) / 0.018, 0, 1) * np.clip((0.085 - self.back) / 0.03, 0, 1)
                                 * np.clip((edge + 0.006 - self.up) / 0.016, 0, 1))
        for mask, strength in layers:
            a = soften(mask, 1.6 if mask is jaw else 0.9) * strength
            if mask is jaw:
                a = a * fade[..., None]
            new = colour * shade * grain
            a = a * np.clip(1.6 - 0.6 * grain, 0.6, 1.1)            # sparse hairs let skin through
            if kind == 'stubble':                              # the skin shows through, greyer
                new = 0.55 * new + 0.45 * rgb * (0.80, 0.82, 0.86)
                a = a * 1.6
            rgb = rgb * (1 - a) + np.clip(new, 0, 255) * a
        return rgb

    def age(self, rgb, strength=0.17):
        """Soft broken creases on the forehead, the fold by the nose, crow's feet, bags."""
        x, y = np.nan_to_num(self.side, nan=9.0), np.nan_to_num(self.up, nan=9.0)
        noise = np.random.RandomState(5).rand(*x.shape)
        patch = np.asarray(Image.fromarray((noise * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2.0)), float)
        patch = np.clip(0.55 + (patch - patch.mean()) / max(float(patch.std()), 1) * 0.55, 0, 1)
        dark = np.zeros(x.shape)
        for height, half in ((0.081, 0.040), (0.096, 0.032)):          # creases rise and fall with the brows
            crease = height + 0.006 * np.sin(np.clip(x / half, 0, 1) * np.pi) - 0.004 * (x / half) ** 2
            end = np.clip((half - x) / 0.014, 0, 1)
            dark = np.maximum(dark, np.exp(-((y - crease) / 0.0030) ** 2) * end * patch)
        for x0, y0, x1, y1, weight in ((0.019, -0.006, 0.032, -0.036, 1.0), (0.019, 0.022, 0.043, 0.021, 0.7),
                                       (0.048, 0.035, 0.061, 0.043, 0.7), (0.048, 0.031, 0.062, 0.027, 0.7)):
            d = np.array((x1 - x0, y1 - y0))
            t = np.clip(((x - x0) * d[0] + (y - y0) * d[1]) / (d @ d), 0, 1)
            far = (x - x0 - t * d[0]) ** 2 + (y - y0 - t * d[1]) ** 2
            dark = np.maximum(dark, weight * np.exp(-far / 0.0028 ** 2) * np.sin(np.pi * (0.1 + 0.8 * t)))
        with np.errstate(invalid='ignore'):
            dark *= self.used & (self.back < 0.08) & like(self.rgb, self.face, 3.5)
        return rgb * (1 - strength * dark[..., None])

    def lips(self, rgb, kind):
        colour, strength = LIPS[kind]
        redder = features(self.rgb)[..., 0] > np.median(features(self.face)[..., 0]) + 0.025
        mask = self.where(0.024, -0.050, -0.028) & redder
        a = soften(mask) * strength
        shade = np.clip(luma(rgb) / max(float(np.median(luma(rgb)[mask])) if mask.any() else 80, 1), 0.6, 1.5)[..., None]
        return rgb * (1 - a) + np.clip(np.array(colour, float) * shade, 0, 255) * a


def mean_skin(sample):
    return np.median(sample, 0) if len(sample) else np.array((150.0, 105.0, 85.0))


def mismatch(body, head):
    """How far apart the body's hands and the head's face are (0 = the same)."""
    if len(body.hands) < 20:
        return 0.0
    a, b = mean_skin(body.hands), mean_skin(head.face)
    return float(np.abs(a / a.sum() - b / b.sum()).sum() * 4 + abs(a.sum() - b.sum()) / b.sum())


def dye(rgb, mask, colour, strength=0.8):
    """Another hair colour.  Every strand keeps its light and shade, and the hairline is feathered."""
    if mask.sum() < 20:
        return rgb
    lum = luma(rgb)
    mid = float(np.median(lum[mask]))
    target = float(luma(np.array(colour, float)))
    if target < 0.6 * mid:
        return rgb
    fine = lum - np.asarray(Image.fromarray(np.clip(lum, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)), float)
    # shift the brightness rather than replace it, so the drawing of the hair stays
    new_lum = np.clip(lum + (target - mid) + 0.6 * fine, 0.35 * lum, 225)
    new = np.array(colour, float) / max(target, 1.0) * new_lum[..., None]
    # thin towards the edge of the hair
    inner = np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3))
                       .filter(ImageFilter.GaussianBlur(2.2)), float) / 255
    a = np.clip(0.2 * soften(mask, 1.2)[..., 0] + 0.9 * inner, 0, 1) * strength
    return rgb * (1 - a[..., None]) + np.clip(new, 0, 255) * a[..., None]


def salt_and_pepper(rgb, mask, strength=0.9):
    """Greying hair: some strands turn, the rest stay as they were."""
    if mask.sum() < 20:
        return rgb
    noise = np.random.RandomState(11).rand(*mask.shape)
    img = Image.fromarray((noise * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))
    turned = np.asarray(img, float)
    turned = np.clip((turned - np.percentile(turned, 30)) / 45, 0.15, 1.0)
    lum = luma(rgb)
    mid = float(np.median(lum[mask]))
    grey = np.clip(max(mid + 38, 98) + (lum - mid) * 1.35, 30, 182)[..., None] * np.array((1.0, 0.975, 0.945))
    inner = np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3))
                       .filter(ImageFilter.GaussianBlur(2.2)), float) / 255
    a = np.clip(0.15 * soften(mask, 1.2)[..., 0] + 0.95 * inner, 0, 1) * turned * strength
    dulled = soften(mask, 1.2) * 0.7 * min(strength / 0.9, 1)        # the hairs that did not turn lose their warmth
    rgb = rgb * (1 - dulled) + lum[..., None] * dulled
    return rgb * (1 - a[..., None]) + grey * a[..., None]


def tone(rgb, mask, gain):
    a = soften(mask)
    return rgb * (1 - a) + np.clip(rgb * gain, 0, 255) * a


# ---------- textures ----------
def dxt1_level(rgb):
    h, w = rgb.shape[:2]
    pad = np.pad(rgb, ((0, -h % 4), (0, -w % 4), (0, 0)), 'edge').astype(float)
    block = pad.reshape(pad.shape[0] // 4, 4, pad.shape[1] // 4, 4, 3).swapaxes(1, 2).reshape(-1, 16, 3)
    mean = block.mean(1, keepdims=True)
    d = block - mean
    cov = d.swapaxes(1, 2) @ d
    axis = np.ones((len(block), 3))
    for _ in range(8):
        axis = np.einsum('nij,nj->ni', cov, axis)
        axis /= np.linalg.norm(axis, axis=1, keepdims=True) + 1e-9
    t = np.einsum('nij,nj->ni', d, axis)
    e0 = mean[:, 0] + axis * t.max(1)[:, None]
    e1 = mean[:, 0] + axis * t.min(1)[:, None]

    def quant(c):
        c = np.clip(c, 0, 255)
        r, g, b = (np.round(c[:, i] * m / 255).astype(np.uint32) for i, m in enumerate((31, 63, 31)))
        return r << 11 | g << 5 | b, np.stack([r * 255 / 31, g * 255 / 63, b * 255 / 31], 1)

    q0, c0 = quant(e0)
    q1, c1 = quant(e1)
    swap = q0 < q1
    q0, q1 = np.where(swap, q1, q0), np.where(swap, q0, q1)
    c0, c1 = np.where(swap[:, None], c1, c0), np.where(swap[:, None], c0, c1)
    weights = np.array([1, 0, 2 / 3, 1 / 3])[None, :, None]
    palette = weights * c0[:, None] + (1 - weights) * c1[:, None]
    index = ((block[:, :, None] - palette[:, None]) ** 2).sum(-1).argmin(-1)
    index[q0 == q1] = 0
    bits = (index.astype(np.uint32) << (2 * np.arange(16, dtype=np.uint32))).sum(1, dtype=np.uint64)
    rec = np.zeros(len(block), dtype=[('a', '<u2'), ('b', '<u2'), ('i', '<u4')])
    rec['a'], rec['b'], rec['i'] = q0, q1, bits
    return rec.tobytes()


def dds(rgb, original):
    """DXT1 with the header and mip count of the game's own file."""
    head = original[:128]
    h, w = struct.unpack_from('<II', head, 12)
    mips = max(struct.unpack_from('<I', head, 28)[0], 1)
    if head[84:88] != b'DXT1':
        raise SystemExit('only DXT1 textures can be rewritten')
    img = Image.fromarray(np.clip(rgb + 0.5, 0, 255).astype(np.uint8))
    out = b''
    for i in range(mips):
        level = img if not i else img.resize((max(1, w >> i), max(1, h >> i)), Image.LANCZOS)
        out += dxt1_level(np.asarray(level))
    return head + out


# ---------- making people ----------
def put(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data)


def portraits(game, source, name, data_dir):
    for folder in ('FACES', 'LARGEFACES'):
        for suffix in ('', '_DISABLED'):
            e6 = game.read('BMP/HUD/%s/%s%s.E6B' % (folder, source, suffix))
            if not e6:
                continue
            master = re.search(rb'MasterName\s+"([^"]+)"', e6)
            picture = game.read('BMP/HUD/%s/%s' % (folder, master.group(1).decode())) if master else None
            stem = name + suffix.title()
            if picture:
                e6 = e6.replace(master.group(1), (stem + '.tga').encode())
                put(os.path.join(data_dir, 'BMP', 'HUD', folder, stem + '.tga'), picture)
            put(os.path.join(data_dir, 'BMP', 'HUD', folder, stem + '.e6b'), e6)
    for i in range(1, 10):
        e6 = game.read('BMP/HUD/MONSTERS/%s_%02d.E6B' % (source, i))
        if e6:
            put(os.path.join(data_dir, 'BMP', 'HUD', 'MONSTERS', '%s_%02d.e6b' % (name, i)), e6)


def load(cache, game, kind, part):
    if part not in cache:
        woman = b'173_w' in upper(game.archive(part))['ANIMINFO'].lower()
        cache[part] = kind(game, part, part.lower().startswith(DRESSES) if kind is Body else woman)
    return cache[part]


def make_person(game, p, data_dir, cache):
    """p: name, body and head (characters), and any of shirt, trousers, tone, hair, beard, age, lips."""
    name = p['name']
    body_part = game.parts(p['body'])[0]
    head_part = game.parts(p['head'])[1]
    descr = game.parts(p['body'])[2]
    body = load(cache, game, Body, body_part)
    head = load(cache, game, Head, head_part)
    mon = os.path.join(data_dir, 'Actors', 'Monsters')

    def write_part(sheet, kind, rgb):
        if np.abs(rgb - sheet.rgb).max() < 3:
            return sheet.part
        tex = '%s_%s.tga' % (name, kind)
        part = '%s_%s' % (name, kind.title())
        put(os.path.join(data_dir, 'Media', 'Actors', tex), dds(rgb, game.texture(sheet.tex)))
        os.makedirs(mon, exist_ok=True)
        azp.write(os.path.join(mon, part + '.azp'), list(retexture(sheet.entries, sheet.tex, tex).items()))
        return part

    skin_body, skin_head = body.rgb, head.rgb
    # the hands take the colour of the face they now belong to
    if body_part.lower()[:12] != head_part.lower()[:12] and len(body.hands) > 20:
        gain = np.clip(mean_skin(head.face) / np.maximum(mean_skin(body.hands), 1), 0.72, 1.30)
        if np.abs(gain - 1).max() > 0.05:
            skin_body = tone(skin_body, body.skin, gain)
    if p.get('tone'):
        skin_body = tone(skin_body, body.skin, TONES[p['tone']])
        skin_head = tone(skin_head, head.skin, TONES[p['tone']])
    cloth = skin_body
    if p.get('shirt'):
        cloth = repaint(cloth, body.shirt, SHIRTS[p['shirt']])
    if p.get('trousers'):
        cloth = repaint(cloth, body.trousers, TROUSERS[p['trousers']])
    if p.get('age'):
        skin_head = head.age(skin_head, 0.10 if head.woman else 0.17)
    if p.get('beard'):
        dark = head.rgb[head.hair]
        natural = np.median(dark, 0) if len(dark) > 20 else np.array(HAIR['dark brown'])
        skin_head = head.beard(skin_head, p['beard'], np.array(HAIR.get(p.get('hair'), np.minimum(natural, (80, 62, 52)))) * (0.7 if p.get('hair') in ('auburn', 'chestnut') else 1))
    if p.get('lips'):
        skin_head = head.lips(skin_head, p['lips'])
    if p.get('hair') == 'grey' and head.hairy:
        skin_head = salt_and_pepper(skin_head, head.hair)
        skin_head = salt_and_pepper(skin_head, head.brows, 0.25)
    elif p.get('hair') and head.hairy:
        skin_head = dye(skin_head, head.hair, HAIR[p['hair']])
        skin_head = dye(skin_head, head.brows, HAIR[p['hair']], 0.55)
    new_body = write_part(body, 'body', cloth)
    new_head = write_part(head, 'head', skin_head)

    descr = re.sub(r'(?i)(COPYFROM\s+Body\s+)\S+', lambda m: m.group(1) + new_body, descr)
    descr = re.sub(r'(?i)(COPYFROM\s+Head\s+)(?!\S*helmet)\S+', lambda m: m.group(1) + new_head, descr, count=1)
    entries = game.archive(p['body'])
    for k in list(entries):
        if k.upper() == 'ACTOR.ACT.DESCR':
            entries[k] = descr.encode('latin-1')
    os.makedirs(mon, exist_ok=True)
    azp.write(os.path.join(mon, name + '.azp'), list(entries.items()))
    portraits(game, p['head'].upper(), name, data_dir)
    return dict(p, body_part=new_body, head_part=new_head, source_body=body_part, source_head=head_part,
                skin_mismatch=round(mismatch(body, head), 3))


def crowds(game, people, data_dir):
    """Settings files that pick one of the new people at random, made from the game's own civilian."""
    text = game.read('ACTORSINI/CIVILIAN.INI').decode('cp1251')
    lines = re.compile(r'(?m)^(?:Actor|OR)[ \t]+"[^"]*"[ \t]*\r?\n')
    where = lines.search(text).start()
    rest = lines.sub('', text)
    for sex, stem in (('m', 'townsmen'), ('f', 'townswomen')):
        names = [p['name'] for p in people if p['head'] in HEADS[sex]]
        if names:
            block = ''.join('%s  "%s"\r\n' % ('OR' if i else 'Actor', n) for i, n in enumerate(names))
            put(os.path.join(data_dir, 'ActorsINI', PREFIX + stem + '.ini'),
                (rest[:where] + block + rest[where:]).encode('cp1251'))


def fits(body, head):
    """Can the body's skin be tinted to this face without looking painted?"""
    if len(body.hands) < 20:
        return True
    ratio = mean_skin(head.face).sum() / max(mean_skin(body.hands).sum(), 1)
    return 0.7 < ratio < 1.4


def invent(game, count, seed, female=None):
    """`count` different people.  Every body and head comes up before any repeats."""
    rnd = random.Random(seed)
    female = count * 2 // 5 if female is None else female
    out, cache = [], {}
    for sex, n in (('m', count - female), ('f', female)):
        if not n:
            continue
        bodies = {b: load(cache, game, Body, game.parts(b)[0]) for b in BODIES[sex]}
        heads = {h: load(cache, game, Head, game.parts(h)[1]) for h in HEADS[sex]}
        body_bag, head_bag, shirts, legs = [], [], [], []
        for i in range(n):
            if not body_bag:
                body_bag = rnd.sample(BODIES[sex], len(BODIES[sex]))
            body = body_bag.pop()
            if not head_bag:
                head_bag = rnd.sample(HEADS[sex], len(HEADS[sex]))
            # the head from the waiting ones whose skin is nearest the body's
            near = [h for h in head_bag if fits(bodies[body], heads[h])]
            if near:
                head = min(near[:6], key=lambda h: mismatch(bodies[body], heads[h]))
                head_bag.remove(head)
            else:                                   # none waiting suits this body: take one that does
                head = min(HEADS[sex], key=lambda h: mismatch(bodies[body], heads[h]))
            shirts = shirts or rnd.sample(sorted(SHIRTS), len(SHIRTS))
            legs = legs or rnd.sample(sorted(TROUSERS), len(TROUSERS))
            p = dict(name='%s%s%02d' % (PREFIX, sex, i + 1), body=body, head=head, shirt=shirts.pop())
            if rnd.random() < 0.7:
                p['trousers'] = legs.pop()
            h = heads[head]
            skin = float(mean_skin(h.face).sum())
            if rnd.random() < 0.45 and skin > 250:            # very dark sheets tint unevenly
                p['tone'] = rnd.choice(sorted(t for t in TONES if (skin > 250 or t not in ('deep', 'brown')) and (skin < 300 or t != 'deep')))
            if h.hairy and rnd.random() < (0.45 if sex == 'm' else 0.8):
                p['hair'] = rnd.choice(sorted(c for c in HAIR if c != 'auburn' or skin > 250))
            if rnd.random() < (0.25 if sex == 'm' else 0.15):
                p['age'] = True
                if h.hairy:
                    p['hair'] = 'grey'
            if sex == 'm' and not h.bearded and rnd.random() < 0.55:
                p['beard'] = rnd.choice(BEARDS)
            if sex == 'f' and rnd.random() < 0.4:
                p['lips'] = rnd.choice(sorted(LIPS))
            out.append(p)
    return out


# ---------- preview ----------
def model_of(entries, textures, work, game, tag):
    """What the renderer needs for one part: triangles, texture coordinates and a PNG."""
    out = []
    for m in shown_meshes(entries):
        for tex in sorted(set(m['tex'])):
            png = os.path.join(work, '%s.png' % os.path.splitext(tex)[0])
            if not os.path.exists(png):
                data = textures.get(tex) or game.texture(tex)
                Image.open(io.BytesIO(data)).convert('RGB').save(png)
            faces = m['faces'][[t == tex for t in m['tex']]]
            out.append(dict(tag=tag, png=png, v=m['v'].tolist(), faces=faces.tolist(), uv=m['uv'].tolist()))
    return out


def preview(game, out_dir, blender):
    with open(os.path.join(out_dir, 'characters.json'), encoding='utf-8') as f:
        people = json.load(f)
    data_dir = os.path.join(out_dir, 'Data')
    work = os.path.join(out_dir, 'preview')
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    media = os.path.join(data_dir, 'Media', 'Actors')
    own = {}
    for f in os.listdir(media) if os.path.isdir(media) else []:
        with open(os.path.join(media, f), 'rb') as h:
            own[f.lower()] = h.read()

    def part(name):
        path = os.path.join(data_dir, 'Actors', 'Monsters', name + '.azp')
        if os.path.exists(path):
            a = azp.Azp(path)
            return {e[0]: a.read(e) for e in a.entries}
        return game.archive(name)

    jobs = []
    for p in people:
        variant = sum((model_of(part(p[k]), own, work, game, p[k]) for k in ('body_part', 'head_part')), [])
        source = sum((model_of(game.archive(p[k]), {}, work, game, p[k]) for k in ('source_body', 'source_head')), [])
        jobs.append(dict(name=p['name'], models=[source, variant]))
    with open(os.path.join(work, 'jobs.json'), 'w') as f:
        json.dump(jobs, f)
    exe = blender or shutil.which('blender')
    if not exe:
        raise SystemExit('Blender not found: pass --blender <blender.exe>')
    subprocess.run([exe, '--background', '--factory-startup', '--python', os.path.join(HERE, 'characters_render.py'),
                    '--', work], check=True, stdout=subprocess.DEVNULL)
    contact(work, people)


def contact(work, people, per_row=4):
    """sheet_body.jpg and sheet_face.jpg: each person as made from (left) and as made (right)."""
    from PIL import ImageDraw
    for view, w, h in (('body', 190, 400), ('face', 360, 415)):
        rows = (len(people) + per_row - 1) // per_row
        sheet = Image.new('RGB', (per_row * (2 * w + 8), rows * (h + 16)), (32, 32, 32))
        draw = ImageDraw.Draw(sheet)
        for i, p in enumerate(people):
            x, y = i % per_row * (2 * w + 8), i // per_row * (h + 16)
            draw.text((x + 4, y + 2), '%s   body %s / head %s' % (p['name'], p['body'], p['head']), fill=(255, 255, 255))
            for k in (0, 1):
                img = Image.open(os.path.join(work, '%s_%d_%s.png' % (p['name'], k, view))).convert('RGB')
                sheet.paste(img.resize((w, h), Image.LANCZOS), (x + k * w, y + 16))
        sheet.save(os.path.join(os.path.dirname(work), 'sheet_%s.jpg' % view), quality=90)


# ---------- install ----------
def remove(game):
    path = os.path.join(game.data, MANIFEST)
    if not os.path.exists(path):
        print('nothing of ours is installed')
        return
    with open(path, encoding='utf-8') as f:
        files = json.load(f)
    for rel in files:
        full = os.path.join(game.data, rel)
        if os.path.exists(full):
            os.remove(full)
    os.remove(path)
    print('removed %d files' % len(files))


def install(game, out_dir):
    source = os.path.join(out_dir, 'Data')
    files = sorted(os.path.relpath(os.path.join(base, n), source) for base, _, names in os.walk(source)
                   for n in names)
    if not files:
        raise SystemExit('run "make" first')
    path = os.path.join(game.data, MANIFEST)
    ours = []
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            ours = json.load(f)
    known = {r.lower() for r in ours}
    for rel in files:
        if not os.path.basename(rel).lower().startswith(PREFIX):
            raise SystemExit('not ours to install: %s' % rel)
        if os.path.exists(os.path.join(game.data, rel)) and rel.lower() not in known:
            raise SystemExit('the game already has %s: nothing was installed' % rel)
    with open(path, 'w', encoding='utf-8') as f:          # listed first, so a stopped copy can still be removed
        json.dump(sorted(set(ours) | set(files)), f, indent=1)
    for rel in files:
        os.makedirs(os.path.dirname(os.path.join(game.data, rel)), exist_ok=True)
        shutil.copy2(os.path.join(source, rel), os.path.join(game.data, rel))
    print('installed %d files' % len(files))


def catalogue(game):
    """Which character files the game's settings name, and what each is built from."""
    use = {}
    for key, name in game.names.items():
        if key.startswith('ACTORSINI/') and key.endswith('.INI'):
            text = game.zip.read(name).decode('cp1251', 'replace')
            for actor in re.findall(r'(?m)^\s*(?:Actor|OR)\s+"([^"]+)"', text):
                use.setdefault(actor.lower(), []).append(key[10:-4])
    out = []
    for low in sorted(game.files):
        if not low.endswith('.azp'):
            continue
        actor = game.files[low][:-4]
        try:
            body, head, _ = game.parts(actor)
        except (KeyError, StopIteration):
            continue                                     # a part, an animation set or a helmet pack
        out.append(dict(actor=actor, body=body, head=head, used_by=use.get(actor.lower(), [])))
    return out


def main():
    ap = argparse.ArgumentParser(description='variants of the game\'s characters')
    ap.add_argument('command', choices=('catalogue', 'make', 'preview', 'install', 'remove'))
    ap.add_argument('--game')
    ap.add_argument('--out', help='default: <work folder>/characters')
    ap.add_argument('--spec', help='make: a JSON list of people instead of invented ones')
    ap.add_argument('--count', type=int, default=32)
    ap.add_argument('--female', type=int, help='how many of --count are women (default two in five)')
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--blender')
    args = ap.parse_args()
    game = Game(settings.need(args.game, 'game'))
    out = os.path.abspath(args.out or os.path.join(settings.get('work', '.'), 'characters'))
    if args.command == 'catalogue':
        rows = catalogue(game)
        for r in rows:
            print('%-28s body %-28s head %-30s %d settings files'
                  % (r['actor'], r['body'], r['head'], len(r['used_by'])))
        print(len(rows), 'characters')
        os.makedirs(out, exist_ok=True)
        with open(os.path.join(out, 'catalogue.json'), 'w', encoding='utf-8') as f:
            json.dump(rows, f, indent=1)
    elif args.command == 'make':
        if os.path.normcase(out).startswith(os.path.normcase(os.path.abspath(game.root))):
            raise SystemExit('--out must be outside the game folder: use "install"')
        if args.spec:
            with open(args.spec, encoding='utf-8-sig') as f:
                people = json.load(f)
        else:
            people = invent(game, args.count, args.seed, args.female)
        for p in people:
            if not re.fullmatch(PREFIX + r'\w{1,20}', p['name']):
                raise SystemExit('names must start with %s: %s' % (PREFIX, p['name']))
        shutil.rmtree(os.path.join(out, 'Data'), ignore_errors=True)
        cache = {}
        done = [make_person(game, p, os.path.join(out, 'Data'), cache) for p in people]
        crowds(game, done, os.path.join(out, 'Data'))
        with open(os.path.join(out, 'characters.json'), 'w', encoding='utf-8') as f:
            json.dump(done, f, indent=1)
        print('made %d people in %s' % (len(done), out))
    elif args.command == 'preview':
        preview(game, out, args.blender)
        print('see', os.path.join(out, 'sheet_body.jpg'), 'and sheet_face.jpg')
    elif args.command == 'install':
        install(game, out)
    else:
        remove(game)


if __name__ == '__main__':
    main()
