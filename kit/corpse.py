"""A body under a sheet: one of the game's own civilians laid on their back, and a cloth draped over the mesh.

The body and its textures are read from your copy of the game at build time; nothing of them is kept in the kit."""
import io
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import characters
import gamevehicles
import images
import settings
import textures

ACTOR = '284_civil_01'
CELL = 0.035                                          # sheet grid
HEAD_END, FOOT_END, HALF = -1.12, 0.67, 0.72          # the sheet: a rectangle from past the head to the ankles
# bunched ridges: (x, z, heading in degrees, length, width, height)
RIDGES = ((-0.55, 0.48, 62, 0.46, 0.045, 0.075), (-0.38, 0.55, 98, 0.34, 0.035, 0.05), (0.18, 0.50, 40, 0.55, 0.05, 0.085),
          (0.36, 0.57, 75, 0.30, 0.035, 0.045), (-0.20, -0.52, -55, 0.50, 0.05, 0.08), (0.05, -0.58, -96, 0.30, 0.035, 0.05),
          (0.44, -0.46, -28, 0.46, 0.045, 0.065), (-0.88, -0.45, -130, 0.45, 0.045, 0.06), (-0.93, 0.36, 140, 0.38, 0.04, 0.05),
          (0.50, 0.20, 12, 0.34, 0.04, 0.04))
FALL = 1.5                                            # how steeply cloth drops away from what holds it up
_cache = {}


def _game():
    return characters.Game(settings.get('game', gamevehicles.DEFAULT_GAME))


def _picture(name):
    img = Image.open(io.BytesIO(images.png(images.load(_game().texture(name))))).convert('RGBA')
    buf = io.BytesIO()
    img.save(buf, 'TGA')
    return buf.getvalue()


def _cloth():
    """One old white cotton sheet, stretched once over the whole picture: a stitched hem round it, creases where it
    lay folded, a little dirt, and blood soaked through over the chest."""
    rng = np.random.default_rng(7)
    size = 512

    def noise(cells, depth):
        a = Image.fromarray((rng.random((cells, cells)) * 255).astype(np.uint8)).resize((size, size), Image.BICUBIC)
        return (np.asarray(a, float) / 255 - 0.5) * depth
    tone = 184 + noise(6, 18) + noise(24, 10) + noise(256, 10)
    for k in (size // 3, 2 * size // 3):               # the creases of a folded sheet
        for axis in (0, 1):
            line = [slice(None), slice(None)]
            line[axis] = slice(k - 1, k + 2)
            tone[tuple(line)] -= 9
    edge = np.minimum(np.arange(size), np.arange(size)[::-1])
    edge = np.minimum(edge[:, None], edge[None, :])
    tone[edge < 11] -= 14
    tone[(edge >= 11) & (edge < 13)] -= 38             # the stitching
    rgb = np.clip(np.stack([tone, tone * 0.985, tone * 0.945], -1), 0, 255).astype(np.uint8)
    img = Image.fromarray(rgb)

    def blot(colour, centres, rough, soft):
        mask = Image.new('L', img.size, 0)
        draw = ImageDraw.Draw(mask)
        for x, z, r, strength in centres:
            px, py = (x - HEAD_END) / (FOOT_END - HEAD_END) * size, (z + HALF) / (2 * HALF) * size
            rx, ry = r / (FOOT_END - HEAD_END) * size, r / (2 * HALF) * size
            turn = np.linspace(0, 2 * math.pi, 40, endpoint=False)
            wave = 1 + rough * (rng.random(40) - 0.5)
            draw.polygon([(px + math.cos(a) * rx * w, py + math.sin(a) * ry * w) for a, w in zip(turn, wave)],
                         fill=strength)
        img.paste(colour, (0, 0), mask.filter(ImageFilter.GaussianBlur(soft)))

    blot((128, 112, 88), [(rng.uniform(-0.9, 0.5), rng.uniform(-0.6, 0.6), rng.uniform(0.03, 0.08), 70)
                          for _ in range(6)], 0.5, 8)
    face = (-0.70, 0.03)                               # the wound is under the chin
    blot((142, 66, 48), [(face[0], face[1], 0.14, 215), (face[0] + 0.07, face[1] + 0.07, 0.085, 200)], 0.55, 4)
    blot((112, 16, 12), [(face[0], face[1], 0.10, 255), (face[0] + 0.06, face[1] + 0.06, 0.055, 245)], 0.6, 2)
    blot((66, 8, 8), [(face[0] + 0.02, face[1] + 0.01, 0.05, 240)], 0.6, 4)
    blot((112, 16, 12), [(face[0] + rng.uniform(-0.2, 0.25), face[1] + rng.uniform(-0.2, 0.24),
                          rng.uniform(0.008, 0.018), 230) for _ in range(8)], 0.5, 1)
    # creases and gathers, lit on one flank and shadowed on the other, over cloth and blood alike
    gx, gz = np.meshgrid(np.linspace(HEAD_END, FOOT_END, size), np.linspace(-HALF, HALF, size))
    wob = noise(9, 0.11)
    light = np.zeros((size, size))
    folds = [(x, z, turn, long, wide * 0.7, high / 0.085) for x, z, turn, long, wide, high in RIDGES]
    for _ in range(34):                                # smaller wrinkles, most of them running in from the edges
        side = 1 if rng.random() < 0.5 else -1
        folds.append((rng.uniform(HEAD_END + 0.1, FOOT_END - 0.1), side * rng.uniform(0.3, HALF),
                      side * rng.uniform(45, 135), rng.uniform(0.14, 0.42), rng.uniform(0.008, 0.02),
                      rng.uniform(0.25, 0.65)))
    for x, z, turn, long, wide, strong in folds:
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        along, across = (gx - x) * c + (gz - z) * s, (gz - z) * c - (gx - x) * s
        across = across + wob * 0.45 + 0.015 * np.sin(along * 19 + x * 9)
        swell = np.clip(1 - (2 * along / long) ** 2, 0, 1)
        light += strong * swell * (np.exp(-((across + wide) / wide) ** 2) - 1.35 * np.exp(-((across - wide) / wide) ** 2))
    shade = 1 + np.clip(light * 0.2, -0.3, 0.16)
    img = Image.fromarray(np.clip(np.asarray(img, float) * shade[..., None], 0, 255).astype(np.uint8))
    buf = io.BytesIO()
    img.save(buf, 'TGA')
    return buf.getvalue()


textures.MAKERS['mk_shroud'] = _cloth


def body():
    """[(verts Nx3, uvs, triangles, per-triangle texture, per-vertex bone)], lying along x with the head at -x,
    face up, the back on y = 0."""
    if ACTOR in _cache:
        return _cache[ACTOR]
    game = _game()
    names = game.parts(ACTOR)[:2]
    meshes = [m for part in names for m in characters.shown_meshes(game.archive(part))]
    feet = np.concatenate([m['v'][m['v'][:, 1] < 0.06] for m in meshes if (m['v'][:, 1] < 0.06).any()])
    front = 1.0 if feet[:, 2].max() + 0.05 > -(feet[:, 2].min() + 0.05) else -1.0      # toes point forward
    joints = {}
    for m in meshes:
        joints.update(m['joint'])
    posed = []
    for m in meshes:
        v = m['v'].copy()
        # arms from the modelling pose down to the sides
        for side, sign, turn in (('l', -1, 36.0), ('r', 1, 34.0)):     # both arms in, under the sheet
            at = joints.get('bip01 %s upperarm' % side)
            if at is None:
                continue
            arm = np.array([any(b.startswith('bip01 %s %s' % (side, k)) for k in ('upperarm', 'forearm', 'hand', 'finger'))
                            or b == side + 'hand' for b in m['bone']])
            a = math.radians(turn) * -sign
            x, y = v[arm, 0] - at[0], v[arm, 1] - at[1]
            v[arm, 0] = at[0] + x * math.cos(a) - y * math.sin(a)
            v[arm, 1] = at[1] + x * math.sin(a) + y * math.cos(a)
        posed.append(np.column_stack((0.9 - v[:, 1], v[:, 2] * front, -v[:, 0] * front)))
    low = min(p[:, 1].min() for p in posed)
    out = []
    for m, p in zip(meshes, posed):
        p[:, 1] -= low - 0.005
        out.append((p, m['uv'], m['faces'], m['tex'], m['bone']))
    _cache[ACTOR] = out
    return out


def sheet(parts, rng):
    """(vertices, uvs, quads) of a cloth over the body, from the head to just short of the ankles; only the shoes
    are left bare."""
    x0, z0 = HEAD_END, -HALF
    nx, nz = int(round((FOOT_END - HEAD_END) / CELL)) + 1, int(round(2 * HALF / CELL)) + 1
    top = np.zeros((nx, nz))
    steps = [(i / 8.0, j / 8.0) for i in range(9) for j in range(9 - i)]
    for verts, _, faces, _, _ in parts:
        for tri in faces:
            a, b, c = verts[tri]
            for u, v in steps:
                p = a + (b - a) * u + (c - a) * v
                i, j = int(round((p[0] - x0) / CELL)), int(round((p[2] - z0) / CELL))
                if 0 <= i < nx and 0 <= j < nz:
                    top[i, j] = max(top[i, j], p[1])
    xs, zs = np.linspace(HEAD_END, FOOT_END, nx), np.linspace(-HALF, HALF, nz)
    held = [(xs[i], zs[j], top[i, j]) for i, j in zip(*np.nonzero(top > 0.01))]
    hx, hz, hy = (np.array(k) for k in zip(*held))
    h, away = np.zeros((nx, nz)), np.zeros((nx, nz))
    for i in range(nx):
        for j in range(nz):
            d = np.hypot(hx - xs[i], hz - zs[j])
            h[i, j] = max(0.0, float((hy - FALL * np.maximum(d - CELL * 0.6, 0)).max()))
            away[i, j] = d.min()
    for _ in range(8):                                 # cloth bridges hollows and rounds edges
        pad = np.pad(h, 1, mode='edge')
        soft = (pad[:-2, 1:-1] + pad[2:, 1:-1] + pad[1:-1, :-2] + pad[1:-1, 2:] + 4 * pad[1:-1, 1:-1]) / 8
        h = np.maximum(soft, top + 0.012 * (top > 0.01))
    phase = [rng.uniform(0, 6.3) for _ in range(4)]
    verts, uvs = [], []
    for i in range(nx):
        for j in range(nz):
            x, z = xs[i], zs[j]
            fold = math.sin(x * 11 + z * 6 + phase[0]) * math.sin(z * 13 - x * 4 + phase[1]) * 0.008
            fold += math.sin(math.atan2(z, x + 0.001) * 15 + x * 6 + phase[2]) * 0.009 * min(away[i, j] / 0.15, 1)
            y = max(0.008 + abs(fold) * 0.3, h[i, j] + 0.012 + fold * (0.4 if top[i, j] > 0.01 else 1.0))
            u, v = i / (nx - 1.0), j / (nz - 1.0)
            for rx, rz, heading, long, wide, high in RIDGES:
                c, s = math.cos(math.radians(heading)), math.sin(math.radians(heading))
                along, across = (x - rx) * c + (z - rz) * s, (z - rz) * c - (x - rx) * s
                across += 0.025 * math.sin(along * 17 + rx * 9)                  # ridges wander
                if abs(along) < long / 2 and abs(across) < wide * 2.5:
                    swell = math.cos(math.pi * along / long) ** 0.7
                    y += 0.3 * high * swell * (math.exp(-(across / wide) ** 2) - 0.25 * math.exp(-((across - wide * 1.6) / wide) ** 2))
            y = max(y, 0.006)
            # the outline: rippled, and drawn in where a ridge has gathered the cloth
            wx = x + math.copysign((abs(u - 0.5) * 2) ** 5, u - 0.5) * (
                0.030 * math.sin(z * 8 + phase[3]) + 0.018 * math.sin(z * 21 + phase[1]) - 0.035 * math.exp(-((z - 0.2 * math.copysign(1, x)) / 0.13) ** 2))
            wz = z + math.copysign((abs(v - 0.5) * 2) ** 5, v - 0.5) * (
                0.038 * math.sin(x * 7 + phase[0] + (z > 0) * 2) + 0.022 * math.sin(x * 19 + phase[2])
                - sum(0.09 * math.exp(-((x - rx - (z - rz) * 0.2) / 0.085) ** 2) for rx, rz, *_ in RIDGES if rz * z > 0 and abs(rz) > 0.4))
            verts.append((wx, max(y, top[i, j] + 0.01), wz))
            uvs.append((u, v))
    quads = []
    for i in range(nx - 1):
        for j in range(nz - 1):
            a = i * nz + j
            quads.append((a, a + 1, a + nz + 1, a + nz))
    return verts, uvs, quads
