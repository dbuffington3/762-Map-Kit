"""Uniforms: dress the game's own soldier and civilian models for factions described in a JSON file.

    python characters_uniforms.py make   [--factions file.json] [--out folder]
    python characters_uniforms.py sheet  [--out folder] [--blender blender.exe] [--to sheet.jpg]
    python characters.py install --out <folder>      (and "remove")

Camouflage is computed from the point of the model each texture pixel is drawn on, so it has no seams and
keeps one size over the whole body.  Folds and stitching come from the game's own texture, so everything made
here holds game art: it is for your own machine, never for a repository.  See docs/CHARACTERS.md.
"""
import argparse
import io
import json
import os
import re
import shutil
import subprocess

import numpy as np
from PIL import Image, ImageDraw

import characters as c
import azp
import settings

PREFIX = c.PREFIX + 'u'
HERE = c.HERE


def rgb(text):
    return np.array([int(text[i:i + 2], 16) for i in (1, 3, 5)], float)


# ---------- camouflage: a colour for every point in space ----------
def cells(q, seed, period):
    """A repeatable random number for each lattice point, wrapping every `period` points."""
    q = np.mod(q, period).astype(np.int64)
    h = (q[..., 0] * 73856093) ^ (q[..., 1] * 19349663) ^ (q[..., 2] * 83492791) ^ (seed * 2654435761)
    h = (h ^ (h >> 13)) * 1274126177 & 0x7fffffff
    return ((h ^ (h >> 16)) & 0xffff) / 65535.0


def noise(q, seed, period):
    base = np.floor(q).astype(np.int64)
    f = q - base
    f = f * f * (3 - 2 * f)
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[..., 0] if dx else 1 - f[..., 0]) * (f[..., 1] if dy else 1 - f[..., 1]) \
                    * (f[..., 2] if dz else 1 - f[..., 2])
                out = out + w * cells(base + (dx, dy, dz), seed, period)
    return out


def voronoi(q, seed, period):
    """For each point: distance to the nearest random site, and that site's own random number."""
    base = np.floor(q).astype(np.int64)
    best = np.full(q.shape[:-1], 9.0)
    value = np.zeros(q.shape[:-1])
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                k = base + (dx, dy, dz)
                site = k + np.stack([cells(k, seed + i, period) for i in (1, 2, 3)], -1)
                d = np.sqrt(((q - site) ** 2).sum(-1))
                near = d < best
                best = np.where(near, d, best)
                value = np.where(near, cells(k, seed + 7, period), value)
    return best, value


REPEAT = 0.64                                   # metres after which every pattern comes round again


def camo(points, spec):
    """spec: style, colours (the first is the ground), size in metres, seed.  points: (..., 3)."""
    style = spec['style']
    colours = [rgb(x) for x in spec['colours']]
    seed = spec.get('seed', 1)
    size = spec.get('size', 0.08)
    p = np.nan_to_num(points)

    def lattice(sx, sy, sz):                    # whole numbers of cells to the repeat, so the swatch tiles
        n = np.array([max(1, int(round(REPEAT / s))) for s in (sx, sy, sz)])
        return p * (n / REPEAT), n

    def warp(q, n, seed, amount=0.7):
        w = np.stack([noise(q * 2, seed + 11 + i, n * 2) for i in range(3)], -1)
        return q + amount * (w - 0.5)

    out = np.zeros(p.shape) + colours[0]

    def lay(mask, colour):
        out[mask] = colour

    if style in ('blotch', 'digital'):
        if style == 'digital':
            dot = spec.get('dot', 0.022)
            p = (np.floor(p / dot) + 0.5) * dot
        for i, colour in enumerate(colours[1:]):
            q, n = lattice(size, size, size)
            q = warp(q, n, seed + i * 5)
            v = 0.72 * noise(q, seed + i * 5, n) + 0.28 * noise(q * 2, seed + i * 5 + 1, n * 2)
            lay(v > 0.585 + 0.02 * i, colour)
    elif style == 'tiger':                      # flat ragged bars round the body
        for i, colour in enumerate(colours[1:]):
            q, n = lattice(size * 2.4, size * 0.62, size * 2.4)
            q = warp(q, n, seed + i * 5, 1.1)
            v = 0.75 * noise(q, seed + i * 5, n) + 0.25 * noise(q * 2, seed + i * 5 + 1, n * 2)
            lay(v > 0.57 + 0.025 * i, colour)
    elif style == 'brush':                      # long slanting strokes, sun bleached
        for i, colour in enumerate(colours[1:]):
            skew = p.copy()
            skew[..., 1] = p[..., 1] - (0.75 if i % 2 else -0.75) * np.abs(p[..., 0])
            keep, p = p, skew
            q, n = lattice(size * 0.75, size * 2.6, size * 0.75)
            p = keep
            q = warp(q, n, seed + i * 5, 0.9)
            lay(noise(q, seed + i * 5, n) > 0.60, colour)
    elif style == 'splinter':                   # hard straight-edged shards
        q, n = lattice(size * 1.5, size * 0.9, size * 1.5)
        _, v = voronoi(q, seed, n)
        for i, colour in enumerate(colours[1:]):
            lay((v >= i / len(colours) + 1 / len(colours)) & (v < (i + 2) / len(colours)), colour)
    elif style == 'spots':                      # clusters of round dots
        for i, colour in enumerate(colours[1:]):
            q, n = lattice(size * 0.55, size * 0.55, size * 0.55)
            d, v = voronoi(q, seed + i * 9, n)
            qb, nb = lattice(size * 2.2, size * 2.2, size * 2.2)
            lay((d < 0.62) & (noise(qb, seed + i * 9 + 3, nb) > 0.46) & (v > 0.15), colour)
    elif style == 'sweep':                      # big slanting waves
        x = np.abs(p[..., 0]) * 0.9 + p[..., 2] * 0.5 + p[..., 1]
        q, n = lattice(size * 2, size * 2, size * 2)
        x = x + size * 1.8 * (noise(q, seed, n) - 0.5)
        band = np.mod(x / (size * 2.6), 1.0)
        for i, colour in enumerate(colours[1:]):
            lay((band > (i + 1) / len(colours) - 0.04) & (band < (i + 1.75) / len(colours)), colour)
    elif style == 'stripe':                     # pinstripe
        lay(np.mod(np.abs(p[..., 0]) + 0.35 * p[..., 2], size) < size * spec.get('width', 0.22), colours[1])
    elif style != 'solid':
        raise SystemExit('no such camouflage style: %s' % style)
    return out


def swatch(spec, side=256):
    ys, xs = np.mgrid[0:side, 0:side] + 0.5
    pts = np.stack([xs / side * REPEAT, ys / side * REPEAT, np.zeros(xs.shape)], -1)
    return np.clip(camo(pts, spec), 0, 255).astype(np.uint8)


# ---------- the model under a texture ----------
class Canvas:
    """One texture of one part, knowing where on the model each of its pixels is."""

    def __init__(self, game, entries, tex, meshes=None):
        self.meshes = meshes or [m for k, v in c.upper(entries).items()
                                 if re.match(r'ACTOR\.ACT(\.\d+)?$', k) for m in c.meshes(v)]
        self.tex = tex
        self.original = game.texture(tex)
        image = Image.open(io.BytesIO(self.original)).convert('RGB')
        self.size = image.size
        self.base = np.asarray(image, float)
        self.out = self.base.copy()
        self.at = c.positions(self.meshes, tex, self.size)
        self.used = ~np.isnan(self.at[..., 0])
        self.x, self.y, self.z = (np.nan_to_num(self.at[..., i], nan=-9.0) for i in range(3))
        self.lum = c.luma(self.base)

    def pieces(self, test):
        """Pixels of the separate pieces of the mesh (collar, knee pad) whose points pass test(points)."""
        mask = np.zeros(self.size[::-1], bool)
        for m in self.meshes:
            head = list(range(len(m['v'])))

            def root(i):
                while head[i] != i:
                    head[i] = head[head[i]]
                    i = head[i]
                return i

            for f in m['faces']:
                for i in f[1:]:
                    head[root(i)] = root(f[0])
            found = {}
            for tri, t in zip(m['faces'], m['tex']):
                found.setdefault(root(tri[0]), []).append((tri, t))
            for faces in found.values():
                if test(m['v'][sorted({i for tri, _ in faces for i in tri})]):
                    for tri, t in faces:
                        if t == self.tex:
                            c.raster(mask, m['uv'], tri)
        return mask

    def bones(self, *wanted):
        return c.bones(self.meshes, self.tex, self.size, wanted)

    def shade(self, zone, strength=0.85):
        """The folds and seams of the game's own cloth, as a factor round 1."""
        if zone.sum() < 8:
            return np.ones(self.lum.shape)
        return np.clip(self.lum / max(float(np.median(self.lum[zone])), 12), 0.45, 1.5) ** strength

    def paint(self, zone, what, camos, shade=None, gain=1.0):
        """what: "#rrggbb" or the name of a camouflage."""
        if what in (None, 'keep') or not zone.any():
            return
        colour = rgb(what) if what.startswith('#') else camo(self.at, camos[what])
        factor = (self.shade(zone) if shade is None else shade) * gain
        self.out[zone] = np.clip(colour * factor[..., None], 0, 255)[zone]

    def mul(self, zone, k):
        self.out[zone] = np.clip(self.out[zone] * k, 0, 255)

    def bleed(self, rounds=3):
        """Carry paint past the edges of the used areas, or the small mip levels show the old colours."""
        done = self.used.copy()
        for _ in range(rounds):
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                take = np.roll(done, (dy, dx), (0, 1)) & ~done
                self.out[take] = np.roll(self.out, (dy, dx), (0, 1))[take]
                done |= take


def joint3(meshes, name, fallback):
    for m in meshes:
        for bone, pos in m['joint'].items():
            if bone.lower().endswith(name):
                return np.array(pos, float)
    return np.array(fallback, float)


def paint_body(cv, skin, role, camos):
    """Trousers, shirt, boots, then everything worn over them."""
    mm = cv.meshes
    x, y, z = cv.x, cv.y, cv.z
    ax = np.abs(x)
    pelvis = joint3(mm, 'pelvis', (0, 0.9, 0))[1]
    neck = joint3(mm, 'neck', (0, 1.43, 0))[1]
    ankle = joint3(mm, 'l foot', (0, 0.11, 0))[1]
    waist = pelvis + role.get('waist', 0.09)
    arms = cv.bones('upperarm', 'forearm') & cv.used
    hands = cv.bones('hand', 'finger')
    free = cv.used & ~hands
    collar = cv.pieces(lambda p: p[:, 1].min() > neck - 0.03 and np.abs(p[:, 0]).max() < 0.16)
    boots = free & ~arms & (y < ankle + role.get('boot_height', 0.2))
    legs = free & ~arms & (y < waist) & ~boots
    torso = free & ~arms & (y >= waist)
    bare = skin if role.get('sleeves') != 'long' else skin & ~arms
    top = (torso | arms & free) & ~bare
    top_shade = cv.shade(torso & ~skin)
    leg_shade = np.minimum(cv.shade(legs & ~skin), 1.2)
    if role.get('closed'):                      # a uniform buttons up: no open neckline
        open_neck = torso & skin & (y < neck - 0.045)
        top |= open_neck
    cv.paint(top, role.get('top'), camos, shade=top_shade)
    cv.paint(legs & ~skin, role.get('legs'), camos, shade=leg_shade)
    if role.get('boots') not in (None, 'keep'):
        cv.paint(boots, role['boots'], camos, shade=cv.shade(boots, 0.6))
        cv.mul(boots & (np.abs(y - (ankle + role.get('boot_height', 0.2) - 0.012)) < 0.012), 1.5)

    def band(zone, what, shade=None, edge=True):
        cv.paint(zone, what, camos, shade=top_shade if shade is None else shade)
        if edge:                                # a dark rim where one thing lies on another
            grown = zone.copy()
            grown[1:] |= zone[:-1]
            grown[:-1] |= zone[1:]
            grown[:, 1:] |= zone[:, :-1]
            grown[:, :-1] |= zone[:, 1:]
            cv.mul(grown & ~zone & cv.used & torso, 0.55)

    vest = role.get('vest')
    if vest:
        kind = vest.get('kind', 'carrier')
        high = neck - (0.15 if kind == 'carrier' else 0.11)
        body = torso & (ax < 0.19) & (y > waist + 0.03) & (y < high)
        straps = torso & (ax > 0.055) & (ax < 0.135) & (y >= high) & (y < neck + 0.01)
        zone = body | straps
        if kind == 'waistcoat':
            zone &= ~((z > 0) & (ax < (y - (neck - 0.30)) * 0.36))
        if kind == 'hivis':
            zone &= ~((z > 0) & (ax < 0.022))
        band(zone, vest['paint'])
        front = zone & (z > 0)
        if kind == 'carrier':
            for centre in (-0.095, 0.0, 0.095):
                pouch = front & (np.abs(x - centre) < 0.04) & (y > waist + 0.045) & (y < waist + 0.175)
                band(pouch, vest.get('pouch', vest['paint']))
                cv.mul(pouch, 0.82)
                cv.mul(pouch & (y > waist + 0.14), 1.45)
            cv.mul(zone & (ax < 0.135) & (np.abs(np.mod(y - waist, 0.05) - 0.025) < 0.006) & (y > waist + 0.2), 0.7)
        if kind == 'hivis':
            for h in (0.075, 0.17):
                cv.paint(zone & (np.abs(y - (waist + h)) < 0.022), '#c9cbc4', camos, shade=top_shade)
        if kind == 'waistcoat':
            for h in (0.07, 0.13, 0.19):
                cv.paint(zone & (z > 0) & (ax < 0.016) & (np.abs(y - (waist + h)) < 0.012), '#b08d3e', camos)
    if role.get('belt'):
        zone = free & ~arms & ~hands & (np.abs(y - waist) < role.get('belt_width', 0.026))
        band(zone, role['belt'])
        cv.paint(zone & (z > 0) & (ax < 0.035), role.get('buckle', '#8a7a4a'), camos, shade=np.ones(y.shape))
    if role.get('cross_belt'):                  # one strap from the shoulder to the opposite hip
        line = torso & (np.abs(x - (y - (waist + neck) / 2) * 0.62) < 0.022) & (y < neck)
        band(line, role['cross_belt'])
    round_neck = collar if collar.any() else cv.used & ~arms & ~skin & (ax < 0.11) & (y > neck - 0.045) & (y < neck + 0.02)
    if role.get('collar'):
        cv.paint(round_neck & ~skin, role['collar'], camos, shade=np.clip(top_shade, 0.8, 1.2))
    if role.get('neckcloth'):                   # tied round the neck, with a small knot and two ends below
        knot = cv.used & ~arms & (z > 0) & (y <= neck - 0.02) & (y > neck - 0.13)
        knot &= ax < 0.045 * (1 - (neck - 0.02 - y) / 0.115)
        folds = 0.75 + 0.45 * noise(np.nan_to_num(cv.at) * (90, 40, 90), 5, 997)
        cv.paint(round_neck & ~skin | knot, role['neckcloth'], camos, shade=folds)
        cv.mul(knot & (y > neck - 0.05), 0.7)
    if role.get('chain'):                       # thin, and broken into links
        v = torso & (z > 0) & (y < neck - 0.03) & (np.abs(y - (neck - 0.16 + ax * 1.7)) < 0.008) & (ax < 0.07)
        cv.paint(v, role['chain'], camos, shade=0.55 + 0.75 * noise(np.nan_to_num(cv.at) * 120, 9, 997))
    if role.get('braces'):
        cv.paint(torso & (np.abs(ax - 0.085) < 0.018), role['braces'], camos, shade=top_shade)
    if role.get('knees'):
        knee = joint3(mm, 'l calf', (0.1, 0.52, 0))[1]
        pads = cv.pieces(lambda p: np.abs(p[:, 1] - knee).max() < 0.17 and p[:, 2].mean() > 0)
        if pads.any():                          # (the game draws the elbow patches from the same pixels)
            cv.paint(pads, role['knees'], camos, shade=np.clip(cv.shade(pads, 0.7), 0.65, 1.35))
    if role.get('armband'):
        a = joint3(mm, 'l upperarm', (-0.18, 1.36, 0))
        b = joint3(mm, 'l forearm', (-0.45, 1.17, 0))
        axis = b - a
        rel = np.nan_to_num(cv.at) - a
        t = (rel @ axis) / (axis @ axis)
        mine = arms & (x * a[0] > 0)
        zone = mine & (t > 0.30) & (t < 0.62)
        band(zone, role['armband'], edge=False)
        cv.mul(mine & ((np.abs(t - 0.30) < 0.03) | (np.abs(t - 0.62) < 0.03)), 0.5)
        if role.get('coin'):                    # half a coin, seen from the front and the side
            along = (t - 0.46) * np.linalg.norm(axis)
            off = rel[..., 1] - t * axis[1]
            out = np.hypot(along, off) < 0.038
            cv.paint(zone & out & (along <= 0.004), role['coin'], camos, shade=np.ones(y.shape))
    cv.bleed()


# ---------- badges ----------
def badge(symbol, ground, mark, rim='#c8c8b8'):
    img = Image.new('RGB', (164, 164), tuple(int(v) for v in rgb(ground) * 0.5))
    d = ImageDraw.Draw(img)
    shield = [(14, 8), (150, 8), (150, 100), (82, 156), (14, 100)]
    d.polygon(shield, fill=ground, outline=rim)
    d.line(shield + shield[:1], fill=rim, width=9)
    if symbol == 'star':
        a = np.arange(10) * np.pi / 5 - np.pi / 2
        r = np.where(np.arange(10) % 2, 22, 54)
        d.polygon([(82 + rr * np.cos(t), 78 + rr * np.sin(t)) for t, rr in zip(a, r)], fill=mark)
    elif symbol == 'cat':
        d.polygon([(40, 30), (64, 58), (100, 58), (124, 30), (122, 92), (82, 126), (42, 92)], fill=mark)
        for x in (60, 92):
            d.polygon([(x, 74), (x + 14, 80), (x, 86)], fill=ground)
    elif symbol == 'cross':
        d.rectangle((66, 26, 98, 126), fill=mark)
        d.rectangle((34, 56, 130, 88), fill=mark)
    elif symbol == 'hill':
        d.polygon([(22, 112), (64, 40), (86, 76), (104, 54), (142, 112)], fill=mark)
    elif symbol == 'anchor':
        d.ellipse((66, 24, 98, 52), outline=mark, width=10)
        d.rectangle((76, 46, 88, 122), fill=mark)
        d.rectangle((50, 62, 114, 74), fill=mark)
        d.arc((36, 56, 128, 130), 20, 160, fill=mark, width=13)
    elif symbol == 'hook':
        d.rectangle((86, 22, 102, 92), fill=mark)
        d.arc((44, 52, 102, 128), 0, 190, fill=mark, width=16)
        d.ellipse((76, 16, 112, 40), outline=mark, width=8)
    elif symbol == 'halfcoin':
        d.pieslice((30, 24, 134, 128), 90, 270, fill=mark)
        d.line([(82, 24), (74, 48), (90, 70), (74, 96), (82, 128)], fill=ground, width=8)
    return np.asarray(img, float)


def epaulet(ground, mark, rank):
    """rank 0 plain, 1-3 bars, 4-6 one to three stars."""
    img = Image.new('RGB', (82, 164), ground)
    d = ImageDraw.Draw(img)
    d.rectangle((3, 3, 78, 160), outline=tuple(int(v) for v in rgb(ground) * 0.6), width=4)
    for i in range(min(rank, 3)):
        if rank <= 3:
            d.rectangle((10, 132 - i * 30, 72, 150 - i * 30), fill=mark)
    for i in range(max(rank - 3, 0)):
        y = 132 - i * 42
        a = np.arange(10) * np.pi / 5 - np.pi / 2
        r = np.where(np.arange(10) % 2, 9, 21)
        d.polygon([(41 + rr * np.cos(t), y + rr * np.sin(t)) for t, rr in zip(a, r)], fill=mark)
    return np.asarray(img, float)


def resize(array, size):
    return np.asarray(Image.fromarray(array.astype(np.uint8)).resize(size, Image.LANCZOS), float)


# ---------- hats ----------
# Head parts of the game's that carry a hat of their own (the DESCR line marked HELMET 0).
HATS = {'peaked': '234_policeman_M_Head', 'field': '247_solder_p_01_Head', 'boonie': '237_speznaz_01_Head',
        'beret': '238_guardsman01_Head', 'hard': '237_speznaz_01_Head'}


def meshes_of(entries, flags):
    """(DESCR line, entry name) for every mesh, keeping those with no flag or one of `flags`."""
    e = c.upper(entries)
    out = []
    for line in e['ACTOR.ACT.DESCR'].decode('latin-1').splitlines():
        m = re.match(r'\s*Mesh\s+"([^"]+)"(.*)', line)
        if not m or m.group(1).upper() not in e:
            continue
        flag = re.search(r'(ARMOUR|BELT|NVG|HELMET|BACKPACK|STRIPE|EPAULET)\s+(\d)', m.group(2))
        if not flag or '%s %s' % flag.groups() in flags or flag.group(1) in flags:
            out.append((line, m.group(1).upper()))
    return out


def textures_of(entries, names):
    e = c.upper(entries)
    return sorted({t for k in names for m in c.meshes(e[k]) for t in m['tex']})


def reshape(entries, change):
    """Move the points of a mesh in place: change(points) -> points.  The faces and weights stay."""
    for name, data in entries.items():
        if not data.startswith(b'xof '):
            continue
        for m in c.meshes(data):
            v = np.asarray(m['v'], np.float32)
            new = np.asarray(change(v), np.float32)
            swap = {old.tobytes(): now.tobytes() for old, now in zip(v, new)}
            found = set()

            def move(match):
                found.add(match.group(0))
                return swap[match.group(0)]

            data = re.sub(b'|'.join(re.escape(k) for k in swap), move, data)
            if len(found) != len(swap):
                raise SystemExit('the hat could not be shaped: %s' % name)
        entries[name] = data


def shape(kind, v):
    lo, hi = v.min(0), v.max(0)
    mid = (lo + hi) / 2
    h = (v[:, 1] - lo[1]) / max(hi[1] - lo[1], 1e-6)
    flat = v[:, [0, 2]] - mid[[0, 2]]
    new = v.copy()
    if kind == 'hard':                          # brim drawn in, crown a smooth taller dome
        reach = np.linalg.norm(flat / ((hi - lo)[[0, 2]] / 2), axis=1)
        flat = flat * np.where(reach > 0.8, 0.8 / np.maximum(reach, 1e-6), 1.0)[:, None] * 1.08
        new[:, 1] += (hi[1] - lo[1]) * 0.22 * np.clip(h - 0.35, 0, 1) * (1.2 - np.minimum(reach, 1))
    else:                                       # a little roomier, so another head's hair stays inside
        flat = flat * 1.11
        new[:, 1] += 0.011
    new[:, [0, 2]] = mid[[0, 2]] + flat
    return new


def hat_entries(game, kind, paint, camos, stem, data_dir):
    """The hat mesh (all its detail levels), pointing at a newly painted texture."""
    donor = c.upper(game.archive(HATS[kind]))
    line, key = next((ln, k) for ln, k in meshes_of(donor, ('HELMET 0',)) if 'HELMET 0' in ln)
    own = {k: v for k, v in donor.items() if k == key or k.startswith(key + '.LOD') or k == key + '.HI'}
    for tex in textures_of(donor, [key]):
        cv = Canvas(game, donor, tex, c.meshes(donor[key]))
        low, top = float(cv.y[cv.used].min()), float(cv.y[cv.used].max())
        zone = cv.used.copy()
        if kind == 'peaked':
            zone = cv.used & (cv.lum < 105)                  # leave the metal badge alone
        cv.paint(zone, paint['paint'], camos, shade=np.clip(cv.shade(zone, 0.7), 0.7, 1.35),
                 gain=paint.get('gain', 1.0))
        if paint.get('band'):
            h = top - low
            cv.paint(zone & (cv.y > low + 0.30 * h) & (cv.y < low + 0.52 * h), paint['band'], camos,
                     shade=np.ones(cv.y.shape))
        cv.bleed()
        name = '%s_h.tga' % stem
        c.put(os.path.join(data_dir, 'Media', 'Actors', name), c.dds(cv.out, cv.original))
        own = c.retexture(own, tex, name)
    if kind in ('hard', 'boonie', 'field'):
        reshape(own, lambda v: shape(kind, v))
    return key, line, own


# ---------- making one soldier ----------
def make(game, role, camos, data_dir, cache):
    name = role['name']
    mon = os.path.join(data_dir, 'Actors', 'Monsters')
    media = os.path.join(data_dir, 'Media', 'Actors')
    base = role['base']
    body_part, _, descr = game.parts(base)
    entries = c.upper(game.archive(body_part))
    out = dict(entries)

    def swap(tex, array, suffix, original):
        nonlocal out
        new = '%s_%s.tga' % (name, suffix)
        c.put(os.path.join(media, new), c.dds(array, original))
        out = c.retexture(out, tex, new)

    plain = [k for ln, k in meshes_of(entries, ())]
    main = c.main_texture([m for k in plain for m in c.meshes(entries[k])])
    skin = c.load(cache, game, c.Body, body_part).skin
    cv = Canvas(game, entries, main)
    head_src = c.load(cache, game, c.Head, game.parts(role['head'])[1])
    body_src = cache[body_part]
    if len(body_src.hands) > 20:                # hands and forearms to the colour of the face
        gain = np.clip(c.mean_skin(head_src.face) / np.maximum(c.mean_skin(body_src.hands), 1), 0.6, 1.3)
        cv.out = c.tone(cv.out, skin, gain)
    paint_body(cv, skin, role, camos)
    swap(main, cv.out, 'b', cv.original)

    # the optional pieces: armour, belt, backpack, shoulder patch and rank
    gear = {'ARMOUR 1': ('ar1', role.get('armour')), 'ARMOUR 2': ('ar2', role.get('armour')),
            'BELT 1': ('be1', role.get('belt_item', role.get('belt'))),
            'BELT 2': ('be2', role.get('belt_item', role.get('belt'))),
            'BACKPACK 1': ('pk', role.get('pack'))}
    seen = {main}
    for flag, (suffix, what) in gear.items():
        keys = [k for ln, k in meshes_of(entries, (flag,)) if flag in ln]
        if not keys or not what:
            continue
        for tex in textures_of(entries, keys):
            if tex in seen:
                continue
            seen.add(tex)
            item = Canvas(game, entries, tex, [m for k in keys for m in c.meshes(entries[k])])
            item.paint(item.used, what, camos, shade=np.clip(item.shade(item.used, 0.8), 0.6, 1.5))
            item.bleed()
            swap(tex, item.out, suffix, item.original)
    for flag, kind in (('STRIPE', 'patch'), ('EPAULET', 'rank')):
        keys = [k for ln, k in meshes_of(entries, (flag,)) if flag in ln]
        spec = role.get(kind)
        for i, tex in enumerate(textures_of(entries, keys) if keys and spec else []):
            original = game.texture(tex)
            size = Image.open(io.BytesIO(original)).size
            art = badge(*spec) if kind == 'patch' else epaulet(*spec)
            swap(tex, resize(art, size), '%s%d' % (kind[0], i), original)

    hat = role.get('hat')
    if hat:
        key, line, extra = hat_entries(game, hat['kind'], hat, camos, name, data_dir)
        number = 20
        new_key = 'ACTOR.ACT.%d' % number
        for k, v in extra.items():
            out[new_key + k[len(key):]] = v
        text = out['ACTOR.ACT.DESCR'].decode('latin-1')
        line = line.replace(re.search(r'"([^"]+)"', line).group(1), 'actor.act.%d' % number)
        text = re.sub(r'(?i)MeshNum\s+(\d+)', lambda m: 'MeshNum %d' % (int(m.group(1)) + 1), text).rstrip() \
            + '\r\n' + line + '\r\n'
        out['ACTOR.ACT.DESCR'] = text.encode('latin-1')

    os.makedirs(mon, exist_ok=True)
    body_new, head_new = name + '_Body', game.parts(role['head'])[1]
    azp.write(os.path.join(mon, body_new + '.azp'), list(out.items()))

    # a head with its own hat would wear two
    head_entries = c.upper(game.archive(head_new))
    if any('HELMET 0' in ln for ln, k in meshes_of(head_entries, ('HELMET 0',))):
        text = head_entries['ACTOR.ACT.DESCR'].decode('latin-1')
        lines = [ln for ln in text.splitlines() if 'HELMET 0' not in ln]
        text = '\r\n'.join(lines) + '\r\n'
        text = re.sub(r'(?i)MeshNum\s+(\d+)', lambda m: 'MeshNum %d' % (int(m.group(1)) - 1), text)
        head_entries['ACTOR.ACT.DESCR'] = text.encode('latin-1')
        head_new = name + '_Head'
        azp.write(os.path.join(mon, head_new + '.azp'), list(head_entries.items()))

    descr = re.sub(r'(?i)(COPYFROM\s+Body\s+)\S+', lambda m: m.group(1) + body_new, descr)
    descr = re.sub(r'(?i)(COPYFROM\s+Head\s+)(?!\S*helmet)\S+', lambda m: m.group(1) + head_new, descr, count=1)
    actor = c.upper(game.archive(base))
    actor['ACTOR.ACT.DESCR'] = descr.encode('latin-1')
    azp.write(os.path.join(mon, name + '.azp'), list(actor.items()))
    c.portraits(game, role['head'].upper(), name, data_dir)      # filed by character, not by head part
    return dict(role, body_part=body_new, head_part=head_new)


def lists(game, people, data_dir):
    """One settings file per faction, picking at random among its people (not those marked "listed": false)."""
    text = game.read('ACTORSINI/CIVILIAN.INI').decode('cp1251')
    lines = re.compile(r'(?m)^(?:Actor|OR)[ \t]+"[^"]*"[ \t]*\r?\n')
    where = lines.search(text).start()
    rest = lines.sub('', text)
    groups = {}
    for p in people:
        if p.get('listed', True):
            groups.setdefault(p['faction'], []).append(p['name'])
    for faction, names in groups.items():
        block = ''.join('%s  "%s"\r\n' % ('OR' if i else 'Actor', n) for i, n in enumerate(names))
        c.put(os.path.join(data_dir, 'ActorsINI', '%s_%s.ini' % (PREFIX, faction)),
              (rest[:where] + block + rest[where:]).encode('cp1251'))


def roles(spec):
    """Each role is the faction's common dress with its own differences laid over it."""
    out = []
    for key, faction in spec['factions'].items():
        for i, role in enumerate(faction['roles']):
            full = dict(faction.get('common', {}), **role)
            full.update(faction=key, faction_title=faction.get('title', key), name='%s_%s%d' % (PREFIX, key, i))
            if len(full['name']) > 20 + len(c.PREFIX):
                raise SystemExit('faction key too long: %s' % key)
            out.append(full)
    return out


# ---------- the sheet ----------
def part_entries(game, data_dir, name):
    path = os.path.join(data_dir, 'Actors', 'Monsters', name + '.azp')
    if os.path.exists(path):
        a = azp.Azp(path)
        return c.upper({e[0]: a.read(e) for e in a.entries})
    return c.upper(game.archive(name))


def models(game, data_dir, person, own, work, flags):
    out = []
    for key in ('head_part', 'body_part'):
        entries = part_entries(game, data_dir, person[key])
        for line, k in meshes_of(entries, flags):
            for m in c.meshes(entries[k]):
                for tex in sorted(set(m['tex'])):
                    png = os.path.join(work, os.path.splitext(tex)[0] + '.png')
                    if not os.path.exists(png):
                        Image.open(io.BytesIO(own.get(tex.lower()) or game.texture(tex))).convert('RGB').save(png)
                    out.append(dict(png=png, v=m['v'].tolist(), uv=m['uv'].tolist(),
                                    faces=m['faces'][[t == tex for t in m['tex']]].tolist()))
    return out


def sheet(game, spec, out_dir, blender, target):
    with open(os.path.join(out_dir, 'uniforms.json'), encoding='utf-8') as f:
        people = json.load(f)
    data_dir = os.path.join(out_dir, 'Data')
    work = os.path.join(out_dir, 'preview')
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    media = os.path.join(data_dir, 'Media', 'Actors')
    own = {}
    for f in os.listdir(media):
        with open(os.path.join(media, f), 'rb') as h:
            own[f.lower()] = h.read()
    reference = [dict(name='game_' + a, id=a, title=a, faction='_game', faction_title='The game\'s own',
                      body_part=game.parts(a)[0], head_part=game.parts(a)[1]) for a in spec.get('reference', [])]
    people = reference + people
    jobs = []
    for p in people:
        flags = ('HELMET 0', 'STRIPE', 'EPAULET') + (('ARMOUR 1', 'BELT', 'BACKPACK') if p.get('heavy') else ())
        jobs.append(dict(name=p['name'], models=[models(game, data_dir, p, own, work, flags)]))
    with open(os.path.join(work, 'jobs.json'), 'w') as f:
        json.dump(jobs, f)
    exe = blender or shutil.which('blender')
    if not exe:
        raise SystemExit('Blender not found: pass --blender <blender.exe>')
    subprocess.run([exe, '--background', '--factory-startup', '--python', os.path.join(HERE, 'characters_render.py'),
                    '--', work], check=True, stdout=subprocess.DEVNULL)
    groups = {}
    for p in people:
        groups.setdefault(p['faction'], []).append(p)
    w, h, side, top = 232, 488, 150, 22
    most = max(len(g) for g in groups.values())
    image = Image.new('RGB', (side + 8 + most * w + 210, len(groups) * (h + top)), (40, 40, 42))
    draw = ImageDraw.Draw(image)
    for row, (key, group) in enumerate(groups.items()):
        y = row * (h + top)
        draw.rectangle((0, y, image.width, y + 2), fill=(150, 150, 150))
        draw.text((8, y + 7), group[0]['faction_title'], fill=(255, 255, 255))
        name = spec['factions'].get(key, {}).get('camo')
        if name:
            image.paste(Image.fromarray(swatch(spec['camos'][name], side)), (8, y + 30))
            draw.text((8, y + 34 + side), name, fill=(200, 200, 200))
        for i, p in enumerate(group):
            x = side + 16 + i * w
            body = Image.open(os.path.join(work, p['name'] + '_0_body.png')).convert('RGB')
            image.paste(body.resize((w, h), Image.LANCZOS), (x, y + top))
            draw.text((x + 4, y + 7), p.get('title', p['id']) + ('  (armoured)' if p.get('heavy') else ''),
                      fill=(255, 235, 170))
        face = Image.open(os.path.join(work, group[0]['name'] + '_0_face.png')).convert('RGB')
        image.paste(face.resize((200, 231), Image.LANCZOS), (side + 8 + most * w + 4, y + top))
    os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
    image.save(target, quality=90)
    print('see', target)


def main():
    ap = argparse.ArgumentParser(description='faction uniforms on the game\'s models')
    ap.add_argument('command', choices=('make', 'sheet'))
    ap.add_argument('--game')
    ap.add_argument('--factions', default=os.path.join(HERE, 'uniforms_example.json'))
    ap.add_argument('--out', help='default: <work folder>/uniforms')
    ap.add_argument('--blender')
    ap.add_argument('--to', help='sheet: the picture to write (default <out>/uniforms.jpg)')
    args = ap.parse_args()
    game = c.Game(settings.need(args.game, 'game'))
    out = os.path.abspath(args.out or os.path.join(settings.get('work', '.'), 'uniforms'))
    with open(args.factions, encoding='utf-8-sig') as f:
        spec = json.load(f)
    if args.command == 'make':
        if os.path.normcase(out).startswith(os.path.normcase(os.path.abspath(game.root))):
            raise SystemExit('--out must be outside the game folder: use "characters.py install"')
        data_dir = os.path.join(out, 'Data')
        shutil.rmtree(data_dir, ignore_errors=True)
        cache = {}
        done = [make(game, r, spec['camos'], data_dir, cache) for r in roles(spec)]
        lists(game, done, data_dir)
        with open(os.path.join(out, 'uniforms.json'), 'w', encoding='utf-8') as f:
            json.dump(done, f, indent=1)
        os.makedirs(os.path.join(out, 'camo'), exist_ok=True)
        for name, camo_spec in spec['camos'].items():
            Image.fromarray(swatch(camo_spec)).save(os.path.join(out, 'camo', name + '.png'))
        print('made %d uniforms in %s' % (len(done), out))
    else:
        sheet(game, spec, out, args.blender, args.to or os.path.join(out, 'uniforms.jpg'))


if __name__ == '__main__':
    main()
