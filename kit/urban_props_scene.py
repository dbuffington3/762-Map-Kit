"""Props for story scenes and a cheap border building: a body under a weighted sheet, an empty open rifle case,
a solid block that closes the view at the edge of a map."""
import functools
import io
import math

import numpy as np
from PIL import Image

import assets
import textures
import urban_prefabs as u
from geom import Piece
from urban_textures import T


def sheeted_body(rng):
    """A man on his back under a sheet, shoes and one hand showing.  Lies along x, head at -x."""
    import corpse
    p = Piece()
    parts = corpse.body()
    for verts, uvs, faces, texs, _ in parts:
        for tri, tex in zip(faces, texs):
            name = 'mk_corpse_' + tex.rsplit('.', 1)[0]
            textures.MAKERS[name] = functools.partial(corpse._picture, tex)
            m = p.mesh(name, 1, 'trim')
            base = len(m.verts)
            m.verts += [tuple(map(float, verts[i])) for i in tri]
            m.uvs += [tuple(map(float, uvs[i])) for i in tri]
            m.faces.append((base, base + 1, base + 2))
    verts, uvs, quads = corpse.sheet(parts, rng)
    cloth = p.mesh('mk_shroud', 1, 'trim')
    for q in quads:
        cloth.poly([verts[i] for i in q], [uvs[i] for i in q], (0, 1, 0))
    for x in (corpse.HEAD_END + 0.09, corpse.FOOT_END - 0.08):     # a river stone on each corner
        for z in (-corpse.HALF + 0.09, corpse.HALF - 0.09):
            _stone(p, rng, x + rng.uniform(-0.02, 0.02), z + rng.uniform(-0.02, 0.02), rng.uniform(0.055, 0.075))
    p.block(-1.0, -0.3, 1.0, 0.3, 0.0, 0.4)
    return p


def _stone(p, rng, x, z, r):
    """A lumpy, flattish stone: a rough dome of eight sides."""
    m = p.mesh(T('concrete_stained'), 1, 'trim')
    rings = []
    for wide, high in ((0.85, 0.0), (1.0, 0.35), (0.72, 0.68)):
        ring = []
        for k in range(8):
            a, w = k * math.pi / 4, r * wide * rng.uniform(0.72, 1.22)
            ring.append((x + math.cos(a) * w, r * high * rng.uniform(0.8, 1.2), z + math.sin(a) * w * 0.82))
        rings.append(ring)
    crown = (x + r * 0.12, r * 0.85, z - r * 0.08)
    for k in range(8):
        n = (k + 1) % 8
        out = (math.cos((k + 0.5) * math.pi / 4), 0.6, math.sin((k + 0.5) * math.pi / 4))
        for low, up in zip(rings, rings[1:]):
            q = [low[k], low[n], up[n], up[k]]
            m.poly(q, [(v[0] * 2, v[2] * 2) for v in q], out)
        q = [rings[-1][k], rings[-1][n], crown]
        m.poly(q, [(v[0] * 2, v[2] * 2) for v in q], (out[0] * 0.3, 1, out[2] * 0.3))


PITCH = 0.072                                           # egg-crate foam: from one peak to the next


def _foam_picture():
    """Charcoal foam, light on the peaks and dark in the hollows; one picture is two peaks each way."""
    size = 128
    u = np.linspace(0, 4 * math.pi, size, endpoint=False)
    high = np.cos(u)[None, :] * np.cos(u)[:, None]
    tone = 66 + 30 * high + (np.random.default_rng(3).random((size, size)) - 0.5) * 16
    buf = io.BytesIO()
    Image.fromarray(np.clip(np.dstack([tone] * 3), 0, 255).astype(np.uint8)).save(buf, 'TGA')
    return buf.getvalue()


def _shell_picture():
    """Black moulded plastic, a little scuffed."""
    rng = np.random.default_rng(5)
    tone = 36 + (rng.random((128, 128)) - 0.5) * 9
    for _ in range(40):
        x, y, n = rng.integers(0, 110), rng.integers(0, 128), rng.integers(4, 18)
        tone[y, x:x + n] += rng.uniform(8, 24)
    buf = io.BytesIO()
    Image.fromarray(np.clip(np.dstack([tone] * 3), 0, 255).astype(np.uint8)).save(buf, 'TGA')
    return buf.getvalue()


textures.MAKERS['mk_casefoam'] = _foam_picture
textures.MAKERS['mk_caseshell'] = _shell_picture


def _foam(p, at, normal, wide, deep, amp=0.022):
    """A sheet of egg-crate foam: at(a, b, up) gives the point a along, b across, up off the surface."""
    m = p.mesh('mk_casefoam', 1, 'trim')
    na, nb = int(round(wide / (PITCH / 4))), int(round(deep / (PITCH / 4)))
    grid = []
    for i in range(na + 1):
        a = -wide / 2 + wide * i / na
        col = []
        for j in range(nb + 1):
            b = -deep / 2 + deep * j / nb
            up = amp * (1 + math.cos(2 * math.pi * a / PITCH) * math.cos(2 * math.pi * b / PITCH)) / 2
            col.append((at(a, b, up), (a / (2 * PITCH), b / (2 * PITCH))))
        grid.append(col)
    for i in range(na):
        for j in range(nb):
            q = [grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]]
            m.poly([v for v, _ in q], [uv for _, uv in q], normal)


def rifle_case(rng):
    """A long black hard case lying open and empty, egg-crate foam in the base and in the lid."""
    p = Piece()
    shell = 'mk_caseshell'
    w, d, high, wall = 0.66, 0.22, 0.11, 0.035           # half length, half depth, base height, wall

    def slab(corners):                                    # a box from its eight corners (bottom four, top four)
        m = p.mesh(shell, 1, 'trim')
        mid = [sum(c[k] for c in corners) / 8 for k in range(3)]
        for f in ((0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (3, 0, 4, 7)):
            q = [corners[i] for i in f]
            out = tuple(sum(v[k] for v in q) / 4 - mid[k] for k in range(3))
            m.poly(q, [(v[0] + v[2], v[1] + v[2]) for v in q], out)

    def box(x0, y0, z0, x1, y1, z1):
        slab([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1),
              (x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)])

    box(-w, 0.0, -d, w, 0.035, d)                                        # floor of the base
    box(-w, 0.0, -d, w, high, -d + wall)                                 # its four walls
    box(-w, 0.0, d - wall, w, high, d)
    box(-w, 0.0, -d + wall, -w + wall, high, d - wall)
    box(w - wall, 0.0, -d + wall, w, high, d - wall)
    _foam(p, lambda a, b, up: (a, 0.05 + up, b), (0, 1, 0), 2 * (w - wall), 2 * (d - wall))

    tilt = math.radians(14)                              # the lid stands just past upright, hinged at the back
    up_y, up_z = math.cos(tilt), -math.sin(tilt)         # up the lid
    in_y, in_z = math.sin(tilt), math.cos(tilt)          # out of its inside face

    def lid(x, s, t):                                    # x along, s up the lid, t towards its inside
        return (x, high + s * up_y + t * in_y, -d + s * up_z + t * in_z)

    def lid_box(x0, s0, t0, x1, s1, t1):
        slab([lid(x0, s0, t0), lid(x1, s0, t0), lid(x1, s0, t1), lid(x0, s0, t1),
              lid(x0, s1, t0), lid(x1, s1, t0), lid(x1, s1, t1), lid(x0, s1, t1)])

    tall = 2 * d
    lid_box(-w, 0.0, -0.035, w, tall, -0.012)                            # the lid's back
    for x0, s0, x1, s1 in ((-w, 0.0, w, wall), (-w, tall - wall, w, tall),
                           (-w, wall, -w + wall, tall - wall), (w - wall, wall, w, tall - wall)):
        lid_box(x0, s0, -0.012, x1, s1, 0.03)                            # its rim
    _foam(p, lambda a, b, up: lid(a, d + b, -0.006 + up), (0, in_y, in_z), 2 * (w - wall), tall - 2 * wall)
    for x in (-0.45, -0.15, 0.15, 0.45):                                 # moulded ribs on the lid's back
        lid_box(x - 0.03, 0.04, -0.05, x + 0.03, tall - 0.04, -0.035)
    for x in (-0.42, 0.34):                                              # the latches, hanging open
        box(x, 0.02, d, x + 0.09, 0.08, d + 0.016)
    box(-0.13, 0.055, d, -0.10, 0.085, d + 0.05)                         # the handle
    box(0.10, 0.055, d, 0.13, 0.085, d + 0.05)
    box(-0.13, 0.055, d + 0.035, 0.13, 0.085, d + 0.05)
    return p


def border_block(rng, w=12.0, d=8.0, storeys=3, colour=None):
    """A solid building that only closes the view: four painted walls and a flat lid, down to -3 m so that it
    stands on uneven ground."""
    colour = u._pick(rng, colour, u.COLOURS)
    p = Piece()
    x0, z0, x1, z1 = -w / 2, -d / 2, w / 2, d / 2
    u._facade(p, (x0, z0, x1, z1), 0.0, storeys, 'windows', colour, level=1)
    u._box(p, x0, z0, x1, z1, -3.0, 0.0, T('concrete_stained'), kind='trim', lid=False)
    u._flat(p, x0, z0, x1, z1, storeys * u.STOREY, T('tar'), 1)
    p.block(x0, z0, x1, z1, 0.0, storeys * u.STOREY)
    return p


def border_wall(rng, length=8.0, high=4.5):
    """A plain solid concrete wall along x that closes a gap in the edge of a map, down to -3 m."""
    p = Piece()
    h = length / 2
    u._box(p, -h, -0.25, h, 0.25, -3.0, high, T('concrete_stained'), solid=False)
    p.block(-h, -0.25, h, 0.25, -3.0, high)
    return p


for _f in (sheeted_body, rifle_case, border_block, border_wall):
    assets.ASSETS[_f.__name__] = _f
