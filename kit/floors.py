"""One surface only on the ground: paving and road strips are cut away where a floor, or a strip lying on top of
them, covers the same place at the same height.  Two such faces flicker through each other in the game.

python kit/floors.py <layout.json> ...     check (builds the pieces only; exit 1 when a map fails)

build.py calls one_layer() on the placed pieces.  Only 'road' faces are ever cut: they are drawn, never walked
into, so walking points and physics do not change.
"""
import json
import math
import os
import random
import sys

GAP = 0.008         # closer in height than this, two faces flicker
INDOORS = 0.35      # paving this close above or below a building's floor is cut out from under its roof
CELL = 4.0
BIG = 0.01          # m2: overlaps smaller than this are ignored by the check


def _area(poly):
    return 0.5 * sum(a[0] * b[2] - b[0] * a[2] for a, b in zip(poly, poly[1:] + poly[:1]))


def _split(poly, a, b, sign):
    """(inside, outside) of the line a-b.  Points are (x, y, z, u, v)."""
    def side(p):
        return sign * ((b[0] - a[0]) * (p[2] - a[2]) - (b[2] - a[2]) * (p[0] - a[0]))
    d = [side(p) for p in poly]
    if all(v >= -1e-7 for v in d):
        return poly, []
    if all(v <= 1e-7 for v in d):
        return [], poly
    inside, outside = [], []
    for k, p in enumerate(poly):
        q, dp, dq = poly[(k + 1) % len(poly)], d[k], d[(k + 1) % len(poly)]
        if dp >= 0:
            inside.append(p)
        if dp <= 0:
            outside.append(p)
        if dp * dq < 0:
            t = dp / (dp - dq)
            cross = tuple(i + (j - i) * t for i, j in zip(p, q))
            inside.append(cross)
            outside.append(cross)
    return inside, outside


def subtract(poly, cutter):
    """(convex pieces of poly outside the convex cutter, area covered)."""
    sign = 1 if _area(cutter) > 0 else -1
    rest, pieces = poly, []
    for a, b in zip(cutter, cutter[1:] + cutter[:1]):
        rest, out = _split(rest, a, b, sign)
        if len(out) > 2 and abs(_area(out)) > 1e-4:
            pieces.append(out)
        if len(rest) < 3:
            return [poly], 0.0
    covered = abs(_area(rest))
    return (pieces, covered) if covered > 1e-4 else ([poly], 0.0)


def inside(poly, cutter):
    """The part of poly inside the convex cutter, or None."""
    sign = 1 if _area(cutter) > 0 else -1
    for a, b in zip(cutter, cutter[1:] + cutter[:1]):
        poly = _split(poly, a, b, sign)[0]
        if len(poly) < 3:
            return None
    return poly if abs(_area(poly)) > 1e-6 else None


class _Grid:
    def __init__(self):
        self.cells, self.items = {}, []

    def _keys(self, poly):
        xs, zs = [p[0] for p in poly], [p[2] for p in poly]
        return [(i, j) for i in range(int(min(xs) // CELL), int(max(xs) // CELL) + 1)
                for j in range(int(min(zs) // CELL), int(max(zs) // CELL) + 1)]

    def add(self, poly, tag):
        for key in self._keys(poly):
            self.cells.setdefault(key, []).append(len(self.items))
        self.items.append((poly, tag))

    def near(self, poly):
        found = {k for key in self._keys(poly) for k in self.cells.get(key, ())}
        return [self.items[k] for k in sorted(found)]


def _flat_faces(pieces):
    """(piece number, mesh key, face, polygon) for every level face looking up at ground-floor height."""
    for n, piece in enumerate(pieces):
        low = None
        for key, mesh in piece.meshes.items():
            texture, level, kind = key
            if kind not in ('road', 'solid'):
                continue
            for f, face in enumerate(mesh.faces):
                pts = [mesh.verts[i] for i in face]
                if max(p[1] for p in pts) - min(p[1] for p in pts) > 0.004:
                    continue
                poly = [tuple(mesh.verts[i]) + tuple(mesh.uvs[i]) for i in face]
                up = (pts[1][2] - pts[0][2]) * (pts[2][0] - pts[0][0]) - (pts[1][0] - pts[0][0]) * (pts[2][2] - pts[0][2])
                if up <= 1e-9:
                    continue
                if kind == 'solid':                     # floors and yard slabs, not roofs or crate tops
                    if low is None:
                        low = min((v[1] for m in piece.meshes.values() for v in m.verts), default=0.0)
                    if pts[0][1] - low > 0.35:
                        continue
                yield n, key, f, poly


def _layers(pieces):
    """The ground faces, what wins first: floors, then strips from the highest down, the later of two alike."""
    faces = list(_flat_faces(pieces))
    floors = [c for c in faces if c[1][2] == 'solid']
    strips = sorted((c for c in faces if c[1][2] == 'road'), key=lambda c: (-round(c[3][0][1], 4), -c[0]))
    return floors, strips


def one_layer(pieces):
    """Cut the covered parts out of the road faces of `pieces` (in place).  -> square metres cut away."""
    floors, strips = _layers(pieces)
    grid = _Grid()
    inside = {n for n, key, f, poly in floors if pieces[n].building}
    for n, key, f, poly in floors:
        grid.add(poly, n)
    changed, cut = {}, 0.0
    for n, key, f, poly in strips:
        left = [poly]
        for other, owner in grid.near(poly):
            # indoors the floor is the only surface, however thick the paving over it: the game takes the first thing
            # under a fighter's feet, and lifts the roof only when that belongs to the building (kit/roof_check.py)
            indoors = owner in inside
            if abs(other[0][1] - poly[0][1]) >= (INDOORS if indoors else GAP):
                continue
            after = []
            for part in left:
                out, covered = subtract(part, other)
                cut += covered
                after += out
            left = after
        for part in left:
            grid.add(part, n)
        if len(left) != 1 or left[0] is not poly:
            changed.setdefault((n, key), {})[f] = left
    for (n, key), faces in changed.items():
        mesh = pieces[n].meshes[key]
        old_verts, old_uvs, old_faces = mesh.verts, mesh.uvs, mesh.faces
        mesh.verts, mesh.uvs, mesh.faces = [], [], []
        for f, face in enumerate(old_faces):
            for part in faces.get(f, [[tuple(old_verts[i]) + tuple(old_uvs[i]) for i in face]]):
                base = len(mesh.verts)
                mesh.verts += [tuple(p[:3]) for p in part]
                mesh.uvs += [tuple(p[3:]) for p in part]
                mesh.faces += [(base, base + k, base + k + 1) for k in range(1, len(part) - 1)]
        if not mesh.faces:
            del pieces[n].meshes[key]
    return cut


def overlaps(pieces):
    """{(texture, texture): m2} of ground faces with different textures lying in each other."""
    floors, strips = _layers(pieces)
    grid, found = _Grid(), {}
    for n, key, f, poly in floors + strips:
        for other, texture in grid.near(poly):
            if texture != key[0] and abs(other[0][1] - poly[0][1]) < GAP:
                covered = subtract(poly, other)[1]
                if covered > BIG:
                    pair = tuple(sorted((key[0], texture)))
                    found[pair] = found.get(pair, 0.0) + covered
        grid.add(poly, key[0])
    return found


def pieces_of(path, joined=True):
    """The pieces of a layout as build.py places them (no clutter, no walking grid)."""
    import build
    with open(path, encoding='utf-8') as f:
        layout = json.load(f)
    build.urban_prefabs.mitre(layout.get('place', []))
    import tiers
    import walled_edge
    import open_sea
    import stairs_fit
    import vehicles
    import road_rules
    import grounds
    tiers.apply(layout)
    walled_edge.close_in(layout)
    for step in (open_sea, stairs_fit, vehicles, road_rules, grounds):
        step.apply(layout)
    half, seed = layout.get('size', 96) / 2.0, layout.get('seed', 1)
    ground = build.land.Terrain(half, seed, [tuple(h) for h in layout.get('hills', [])], layout.get('peak', 46.0),
                                layout.get('channels', []), layout.get('plateaus', []), layout.get('relief', []),
                                layout.get('roads', []), layout.get('rough', 1.0))
    if layout.get('sheer') or not ground.level():
        ground.use_drawn(1.0)
    if joined:
        build.road_joins.apply(layout)
    placed = build.place_all(layout, ground, random.Random(seed))
    surfaces = [build.road_surface(ground, r, k) for k, r in
                enumerate(layout.get('roads', []) + layout.get('paving', [])) if r.get('surface')]
    return placed + surfaces


def check(path, fixed=True):
    """(name, overlaps as the pieces are, overlaps after one_layer as build.py does it)."""
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        pieces = pieces_of(path)
    before = overlaps(pieces)
    after = before
    if fixed:
        one_layer(pieces)
        after = overlaps(pieces)
    return os.path.splitext(os.path.basename(path))[0], before, after


def main(paths):
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path[:0] = [here, os.path.join(here, '..', 'scripts')]
    failed = 0
    print('%-28s %14s %14s' % ('map', 'laid m2', 'as built m2'))
    for path in paths:
        with open(path, encoding='utf-8') as f:
            if 'place' not in json.load(f):
                continue
        try:
            name, before, after = check(path)
        except Exception as e:                  # a layout that does not build at all
            print('%-28s ERROR %s' % (os.path.basename(path), repr(e)[:90]), flush=True)
            failed += 1
            continue
        failed += bool(after)
        print('%-28s %14.1f %14.1f %s' % (name, sum(before.values()), sum(after.values()),
                                          'FAIL %s' % sorted(after, key=after.get)[-2:] if after else 'ok'), flush=True)
    print('%d map(s) fail' % failed)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
