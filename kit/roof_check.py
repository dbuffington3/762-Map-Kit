"""Does the roof lift when a fighter walks in?  Finds every building you can go into whose roof would stay on.

python kit/roof_check.py <layout.json> ... [--jobs 4]        exit 1 when a map fails

How the game decides (read from HLA.exe, docs/MAP-BUILD-INSTRUCTIONS.md "Roofs that lift"): it drops a ray from
0.5 m above the selected fighter's feet onto the solid geometry.  The FIRST surface it meets says where he is: if its
record is `comp N level L`, every record of building N with a higher level is hidden.  If it is anything else (paving,
a road, the terrain, a loose prop) he counts as outdoors and nothing is hidden.  The number on a walking point, and how
many storeys there are, play no part.  So two things keep a roof on:
  floor   the surface underfoot does not belong to the building (something lies over its floor, or it has none);
  cover   something overhead is not a higher level of that same building (a loose deck, sheet or prop across it).

The level's own records are checked, clutter included; nothing is compiled and nothing is installed.
"""
import argparse
import concurrent.futures
import contextlib
import io
import json
import math
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(HERE, '..', 'scripts'), HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

RAY = 0.5           # the game's ray starts this far above the feet
STEP = 0.5          # spacing of the spots tried
INSET = 0.6         # not in the thickness of the outer walls or a doorway
HEAD = 2.0          # what hangs lower than this over the floor is furniture or a lintel
CELL = 2.0
BAD_FLOOR = 0.02    # share of a building's floor that may fail
BAD_COVER = 0.10    # a beam or a cable across a room is no roof


class _Captured(Exception):
    pass


def capture(path):
    """(placed pieces, solid records) of a layout, exactly as build.py makes them."""
    import build
    kept, real = {}, build.records

    def records(placed, *rest):
        kept['placed'] = placed
        kept['records'] = real(placed, *rest)[0]
        raise _Captured
    build.records = records
    try:
        with tempfile.TemporaryDirectory() as work, contextlib.redirect_stdout(io.StringIO()):
            try:
                build.build(path, work)
            except _Captured:
                pass
    finally:
        build.records = real
    return kept['placed'], [r for r in kept['records'] if not r['leaf']]


def _faces(records, boxes):
    """{cell: [(a, b, c, record)]} of every face that is not upright, near a building."""
    near = set()
    for x0, z0, x1, z1 in boxes:
        near |= {(i, j) for i in range(int(x0 // CELL) - 1, int(x1 // CELL) + 2)
                 for j in range(int(z0 // CELL) - 1, int(z1 // CELL) + 2)}
    cells = {}
    for r in records:
        if r['far']:
            continue
        v = r['shape'].verts
        for face in r['shape'].faces:
            a, b, c = (v[i] for i in face)
            if abs((b[0] - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (b[2] - a[2])) < 1e-6:
                continue
            xs, zs = (a[0], b[0], c[0]), (a[2], b[2], c[2])
            for i in range(int(min(xs) // CELL), int(max(xs) // CELL) + 1):
                for j in range(int(min(zs) // CELL), int(max(zs) // CELL) + 1):
                    if (i, j) in near:
                        cells.setdefault((i, j), []).append((a, b, c, r))
    return cells


def column(cells, x, z):
    """[(height, record)] of every face crossing the upright line at x, z, lowest first."""
    out = []
    for a, b, c, r in cells.get((int(x // CELL), int(z // CELL)), ()):
        d = (b[0] - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (b[2] - a[2])
        u = ((x - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (z - a[2])) / d
        v = ((b[0] - a[0]) * (z - a[2]) - (x - a[0]) * (b[2] - a[2])) / d
        if u >= 0 and v >= 0 and u + v <= 1:
            out.append((a[1] + u * (b[1] - a[1]) + v * (c[1] - a[1]), r))
    return sorted(out, key=lambda o: o[0])


def _outline(p):
    """Is (x, z) inside the outline of the building's own ground storey, by INSET?  Its footprint is a box along the
    axes, and a house set at an angle does not fill it."""
    dots = sorted({(round(float(v[0]), 2), round(float(v[2]), 2)) for (t, level, kind), m in p.meshes.items()
                   if level == 1 for v in m.verts})
    hull = []
    for part in (dots, dots[::-1]):                 # the two halves of the convex outline, anticlockwise
        half = []
        for c in part:
            while len(half) > 1 and ((half[-1][0] - half[-2][0]) * (c[1] - half[-2][1])
                                     - (half[-1][1] - half[-2][1]) * (c[0] - half[-2][0])) <= 0:
                half.pop()
            half.append(c)
        hull += half[:-1]
    edges = list(zip(hull, hull[1:] + hull[:1]))
    return lambda x, z: all(((bx - ax) * (z - az) - (bz - az) * (x - ax)) > INSET * math.hypot(bx - ax, bz - az)
                            for (ax, az), (bx, bz) in edges)


def check(path):
    return examine(path, *capture(path))


def examine(path, placed, records):
    """(map name, [{building, asset, at, storeys, floor, cover, under, over}], number of buildings looked at)."""
    with open(path, encoding='utf-8') as f:
        layout = json.load(f)
    houses = [p for p in placed if p.building]
    cells = _faces(records, [p.footprint for p in houses])
    items = layout.get('place', [])
    found, looked = [], 0
    for n, p in enumerate(houses, 1):
        x0, z0, x1, z1 = p.footprint
        base = min((v[1] for (t, level, kind), m in p.meshes.items() if level == 1 for v in m.verts), default=None)
        if base is None or not (p.doors or any(k[2] == 'inner' for k in p.meshes)):
            continue                                    # nobody gets in
        inside = _outline(p)
        spots = bad_floor = bad_cover = 0
        under, over = {}, {}
        for i in range(int((x1 - x0) / STEP) + 1):
            for j in range(int((z1 - z0) / STEP) + 1):
                x, z = x0 + (i + 0.37) * STEP, z0 + (j + 0.41) * STEP
                if not (x0 + INSET < x < x1 - INSET and z0 + INSET < z < z1 - INSET and inside(x, z)):
                    continue
                line = column(cells, x, z)
                stand = [(y, r) for y, r in line if y <= base + RAY]
                if not stand or any(s.y0 < base + 1.0 < s.y1 and s.near(x, z, 0.0) for s in p.solids):
                    continue                            # inside a wall or a piece of furniture: nobody stands there
                feet, ground = stand[-1]
                above = [(y, r) for y, r in line if y > feet + HEAD]
                if not above:
                    continue                            # open to the sky: a patio, a ruin
                spots += 1
                if not ground['group'] or ground['group'][0] != n:
                    bad_floor += 1
                    under[ground['texture']] = under.get(ground['texture'], 0) + 1
                loose = [r for y, r in above if not r['group'] or r['group'][0] != n or r['group'][1] < 2]
                if loose:
                    bad_cover += 1
                    g = loose[0]['group']
                    what = '%s, %s' % (loose[0]['texture'], 'loose' if not g else 'its own level 1' if g[0] == n
                                       else 'building %d' % g[0])
                    over[what] = over.get(what, 0) + 1
        if not spots:
            continue
        looked += 1
        floor, cover = bad_floor / spots, bad_cover / spots
        if floor > BAD_FLOOR or cover > BAD_COVER:
            cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
            item = min(items, key=lambda o: math.dist(o['at'], (cx, cz))) if items else {}
            options = item.get('options', {})
            found.append({'building': n, 'asset': item.get('asset', '?'), 'at': (round(cx, 1), round(cz, 1)),
                          'storeys': options.get('storeys', options.get('floors')),
                          'floor': floor if floor > BAD_FLOOR else 0, 'cover': cover if cover > BAD_COVER else 0,
                          'under': max(under, key=under.get, default=''), 'over': max(over, key=over.get, default='')})
    return layout['name'], found, looked


def _try(path):
    try:
        with open(path, encoding='utf-8') as f:
            if 'place' not in json.load(f):
                return path, None, 0
        return check(path)
    except Exception as e:                              # a layout that does not build at all
        return os.path.basename(path), repr(e)[:160], 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('layouts', nargs='+')
    ap.add_argument('--jobs', type=int, default=4)
    args = ap.parse_args()
    failed = 0
    with concurrent.futures.ProcessPoolExecutor(args.jobs) as pool:
        for name, found, looked in pool.map(_try, args.layouts):
            if found is None:
                continue
            failed += bool(found)
            if isinstance(found, str):
                print('%-26s ERROR %s' % (name, found), flush=True)
                continue
            print('%-26s %3d buildings to go into, roof stays on %d' % (name, looked, len(found)), flush=True)
            for f in found:
                why = []
                if f['floor']:
                    why.append('%d%% of the floor is not its own (%s)' % (round(100 * f['floor']), f['under']))
                if f['cover']:
                    why.append('%d%% has something overhead that will not lift (%s)' % (round(100 * f['cover']), f['over']))
                print('    %-16s at %s%s: %s' % (f['asset'], f['at'], ', %s storeys' % f['storeys'] if f['storeys'] else '',
                                                 '; '.join(why)), flush=True)
    print('%d map(s) fail' % failed)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
