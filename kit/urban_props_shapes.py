"""Shapes for the props: turned profiles, extruded outlines, beams, bent tubes, foliage.

Everything goes into a geom.Piece.  kind 'trim' (the default here) is drawn and stops bullets but never makes
turn points; 'solid' is for the faces that are meant to be cover with corners to lean round.  The game draws only
the side of a face that looks at the camera: closed shapes need nothing more, thin things use sheet().
"""
import math

import numpy as np

import assets
import urban_textures
from geom import Piece

T = urban_textures.T
HALF, FULL = 1.05, 2.1          # cover: crouch behind the first, stand behind the second (a fighter stands 1.8)


def poly(p, tex, pts, facing, uvs=None, kind='trim', level=1, scale=1.5):
    if uvs is None:
        k = int(np.argmax(np.abs(np.asarray(facing, float))))
        a, b = ((2, 1), (0, 2), (0, 1))[k]
        uvs = [(v[a] / scale, -v[b] / scale if b == 1 else v[b] / scale) for v in pts]
    p.mesh(tex, level, kind).poly(list(pts), list(uvs), facing)


def sheet(p, tex, pts, uvs=None, kind='trim', level=1, scale=1.5):
    """A thin sheet seen from both sides."""
    a, b, c = (np.array(pts[k], float) for k in (0, 1, 2))
    n = np.cross(b - a, c - a)
    poly(p, tex, pts, n, uvs, kind, level, scale)
    poly(p, tex, pts, -n, uvs, kind, level, scale)


def regular(sides, r, cx=0.0, cz=0.0, phase=None):
    """The corners of a regular polygon, flat side towards +z unless `phase` says otherwise."""
    phase = math.pi / sides if phase is None else phase
    return [(cx + r * math.sin(math.tau * i / sides + phase), cz + r * math.cos(math.tau * i / sides + phase))
            for i in range(sides)]


def rect(x0, z0, x1, z1):
    return [(x0, z0), (x0, z1), (x1, z1), (x1, z0)]


def _outward(outline):
    """Edge normals of a simple polygon on the ground, pointing out."""
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1]))
    s = 1.0 if area > 0 else -1.0
    return [(s * (b[1] - a[1]), 0.0, -s * (b[0] - a[0])) for a, b in zip(outline, outline[1:] + outline[:1])]


def prism(p, tex, outline, y0, y1, top=None, kind='trim', level=1, scale=1.5, lid=True, bottom=False):
    """An upright solid over a convex outline [(x, z)]."""
    u = 0.0
    for (a, b), n in zip(zip(outline, outline[1:] + outline[:1]), _outward(outline)):
        w = math.dist(a, b)
        if w < 1e-4:
            continue
        uv = [(u / scale, -y0 / scale), ((u + w) / scale, -y0 / scale), ((u + w) / scale, -y1 / scale),
              (u / scale, -y1 / scale)]
        poly(p, tex, [(a[0], y0, a[1]), (b[0], y0, b[1]), (b[0], y1, b[1]), (a[0], y1, a[1])], n, uv, kind, level)
        u += w
    for y, up, wanted in ((y1, 1, lid), (y0, -1, bottom)):
        if wanted:
            poly(p, top or tex, [(x, y, z) for x, z in outline], (0, up, 0), None, kind, level, scale)


def box(p, tex, x0, z0, x1, z1, y0, y1, kind='trim', level=1, top=None, bottom=False, lid=True, scale=1.5):
    prism(p, tex, rect(x0, z0, x1, z1), y0, y1, top, kind, level, scale, lid, bottom)


def flat(p, tex, outline, y, kind='road', scale=2.0):
    """Paving or water: one flat face, the texture laid by map direction."""
    poly(p, tex, [(x, y, z) for x, z in outline], (0, 1, 0), [(x / scale, z / scale) for x, z in outline], kind)


def band(p, tex, outer, inner, y, kind='road', scale=2.0):
    """The flat strip between two outlines with the same number of corners."""
    n = len(outer)
    for i in range(n):
        j = (i + 1) % n
        flat(p, tex, [outer[i], outer[j], inner[j], inner[i]], y, kind, scale)


def lathe(p, tex, profile, cx=0.0, cz=0.0, sides=10, kind='trim', level=1, scale=1.2, cap=True, top=None,
          phase=None, squash=1.0):
    """A turned shape: profile [(radius, height)] from the bottom up, spun about the upright at (cx, cz)."""
    phase = math.pi / sides if phase is None else phase
    turns = [(math.sin(math.tau * i / sides + phase), math.cos(math.tau * i / sides + phase) * squash)
             for i in range(sides + 1)]
    big = max(r for r, _ in profile)
    around = math.tau * big / sides / scale
    v = 0.0
    for (r0, y0), (r1, y1) in zip(profile, profile[1:]):
        step = math.hypot(r1 - r0, y1 - y0)
        if step < 1e-5:
            continue
        rise, out = (y1 - y0) / step, -(r1 - r0) / step
        for i in range(sides):
            (s0, c0), (s1, c1) = turns[i], turns[i + 1]
            pts = [(cx + r0 * s0, y0, cz + r0 * c0), (cx + r0 * s1, y0, cz + r0 * c1),
                   (cx + r1 * s1, y1, cz + r1 * c1), (cx + r1 * s0, y1, cz + r1 * c0)]
            uv = [(i * around, -v / scale), ((i + 1) * around, -v / scale), ((i + 1) * around, -(v + step) / scale),
                  (i * around, -(v + step) / scale)]
            if r1 < 1e-4:
                pts, uv = pts[:3], uv[:3]
            elif r0 < 1e-4:
                pts, uv = [pts[0], pts[2], pts[3]], [uv[0], uv[2], uv[3]]
            mid = ((s0 + s1) / 2, (c0 + c1) / 2)
            poly(p, tex, pts, (mid[0] * rise, out, mid[1] * rise), uv, kind, level)
        v += step
    r, y = profile[-1]
    if cap and r > 1e-4:
        poly(p, top or tex, [(cx + r * s, y, cz + r * c) for s, c in turns[:sides]], (0, 1, 0), None, kind, level, scale)


def tube(p, tex, path, radii, sides=5, kind='trim', level=1, cap=True, scale=(1.0, 1.0)):
    """A bent, tapering bar along `path` (geom.Piece.tube, kept out of the turn point finder)."""
    t = Piece()
    if not isinstance(radii, (list, tuple)):
        radii = [radii] * len(path)
    t.tube(path, radii, tex, sides, level, scale, cap)
    mine, other = p.mesh(tex, level, kind), t.meshes[tex, level, 'solid']
    base = len(mine.verts)
    mine.verts += other.verts
    mine.uvs += other.uvs
    mine.faces += [tuple(i + base for i in f) for f in other.faces]


def arc(cx, cy, cz, r, a0, a1, n, plane='xy'):
    """Points of an arc, for tube paths.  plane 'xy', 'zy' or 'xz'; angles in degrees."""
    out = []
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        u, v = r * math.cos(a), r * math.sin(a)
        out.append({'xy': (cx + u, cy + v, cz), 'zy': (cx, cy + v, cz + u), 'xz': (cx + u, cy, cz + v)}[plane])
    return out


def ball(p, tex, centre, r, sides=7, rings=4, squash=1.0, kind='trim'):
    cx, cy, cz = centre
    prof = [(r * math.sin(math.pi * k / rings), cy - r * squash * math.cos(math.pi * k / rings))
            for k in range(rings + 1)]
    lathe(p, tex, prof, cx, cz, sides, kind, cap=False)


def heap(p, tex, x0, z0, x1, z1, y, high, rng, n=3, scale=0.7):
    """A lumpy mound over a rectangle: fruit, goods."""
    pts = {}
    for i in range(n + 1):
        for j in range(n + 1):
            edge = i in (0, n) or j in (0, n)
            h = 0.0 if edge else high * rng.uniform(0.6, 1.0)
            pts[i, j] = (x0 + (x1 - x0) * i / n, y + h, z0 + (z1 - z0) * j / n)
    for i in range(n):
        for j in range(n):
            for tri in ([(i, j), (i + 1, j), (i + 1, j + 1)], [(i, j), (i + 1, j + 1), (i, j + 1)]):
                v = [pts[k] for k in tri]
                poly(p, tex, v, (0, 1, 0), [(a[0] / scale, a[2] / scale) for a in v])


def octagon_solid(p, cx, cz, apothem, y1, y0=0.0):
    """Stop walkers at an octagonal thing: four turned boxes make the eight-sided outline."""
    side = apothem * math.tan(math.pi / 8)
    for k in range(4):
        p.block(cx - apothem, cz - side, cx + apothem, cz + side, y0, y1, yaw=k * math.pi / 4)


def join(p, other):
    """Add another (already placed) piece into p."""
    for key, mesh in other.meshes.items():
        m = p.mesh(*key)
        base = len(m.verts)
        m.verts += mesh.verts
        m.uvs += mesh.uvs
        m.faces += [tuple(i + base for i in f) for f in mesh.faces]
    for name in ('solids', 'decks', 'doors', 'leaves', 'panes'):
        if hasattr(other, name):
            getattr(p, name).extend(getattr(other, name))


def put(p, other, x=0.0, z=0.0, yaw=0.0, y=0.0):
    """Stand `other` inside p; yaw in degrees."""
    join(p, other.place(x, y, z, math.radians(yaw)))


# --- foliage ------------------------------------------------------------------------------------------------
def spray(p, rng, centre, size, tex, tilt=0.55):
    assets._spray(p, rng, centre, size, tex, tilt)


def crown(p, rng, centre, rx, ry, rz, tex, count, size, tilt=0.6):
    """A full head of leaves: cards spread through an ellipsoid, denser at its skin."""
    cx, cy, cz = centre
    golden = math.pi * (3 - math.sqrt(5))
    for i in range(count):
        v = 1 - 2 * (i + 0.5) / count
        h = math.sqrt(max(0.0, 1 - v * v))
        a = i * golden + rng.uniform(-0.3, 0.3)
        k = rng.uniform(0.55, 1.0)
        spray(p, rng, (cx + rx * k * h * math.cos(a), cy + ry * k * v, cz + rz * k * h * math.sin(a)),
              size * rng.uniform(0.8, 1.15), tex, tilt)


def pick(rng, value, among):
    return value if value is not None else rng.choice(list(among))


def triangles(p):
    return sum(len(m.faces) for (_, _, kind), m in p.meshes.items() if kind != 'inner')
