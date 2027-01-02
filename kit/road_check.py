"""What stands in the road?  Lists, for each layout, everything solid inside a road's driving lanes.

    python kit/road_check.py layouts/mk_villas.json ...   [--all]

A road is a `roads` entry at least 5 m wide, or a `paving` piece with a road surface.  The outer 1.2 m on each side
is left out: cars park there.  Barricades and the like count too; a road block wanted by the story is for the reader
to recognise.  --all prints every position, not only the counts.
"""
import collections
import json
import math
import random
import sys

import build                                                           # first: it sets the path
import terrain as land
import lamps as lamp_posts
import tiers

KERB = 1.2                  # parking strip left at each side
LOW = 0.3                   # lower than this a walker or car goes over it


def lanes(layout):
    """[(a, b, half width of the driving lanes)]"""
    out = []
    for road in layout.get('roads', []):
        w = road.get('width', 3.0)
        if w >= 5.0 and 'sidewalk' not in road.get('surface', ''):
            out += [(a, b, w / 2 - KERB) for a, b in zip(road['points'], road['points'][1:])]
    return out


def inside(solid, a, b, half):
    """A point of the solid's footprint that lies in the lane a-b, or None."""
    c, s = math.cos(solid.yaw), math.sin(solid.yaw)
    nx, nz = max(2, int(solid.hx / 0.3) + 1), max(2, int(solid.hz / 0.3) + 1)
    for i in range(-nx, nx + 1):
        for k in range(-nz, nz + 1):
            u, v = solid.hx * i / nx, solid.hz * k / nz
            x, z = solid.cx + c * u + s * v, solid.cz - s * u + c * v
            if build._to_segment((x, z), a, b) < half:
                return x, z
    return None


def check(path):
    with open(path, encoding='utf-8') as f:
        layout = json.load(f)
    tiers.apply(layout)
    if '--raw' not in sys.argv:
        import road_rules
        print('%s: %d moved, %d left out' % ((layout['name'],) + road_rules.apply(layout)))
    half = layout.get('size', 96) / 2.0
    seed = layout.get('seed', 1)
    ground = land.Terrain(half, seed, [tuple(h) for h in layout.get('hills', [])], layout.get('peak', 46.0),
                          layout.get('channels', []), layout.get('plateaus', []),
                          layout.get('relief', []), layout.get('roads', []), layout.get('rough', 1.0))
    if layout.get('sheer') or not ground.level():
        ground.use_drawn(1.0)
    lamp_posts.darken(layout)
    placed = build.place_all(layout, ground, random.Random(seed))
    names = [i['asset'] for i in layout.get('place', [])]
    posts, _ = lamp_posts.add(layout, ground, placed)
    names += ['(rows/scatter)'] * (len(placed) - len(names)) + ['(street lamp)'] * len(posts)
    placed += posts
    if layout.get('clutter'):
        import clutter
        more = clutter.add(layout, ground, placed)
        names += ['(clutter)'] * len(more)
        placed += more
    found = []
    roads = lanes(layout)
    for name, piece in zip(names, placed):
        for solid in piece.solids:
            if solid.y1 - ground.height(solid.cx, solid.cz) < LOW or solid.y0 - ground.height(solid.cx, solid.cz) > 2.5:
                continue
            at = next((p for p in (inside(solid, *r) for r in roads) if p), None)
            if at:
                found.append((name, round(at[0], 1), round(at[1], 1)))
                break
    return layout['name'], len(roads), found


if __name__ == '__main__':
    for path in (p for p in sys.argv[1:] if not p.startswith('--')):
        try:
            name, roads, found = check(path)
        except Exception as error:                                     # one bad layout must not stop the sweep
            print('%s: could not check (%s: %s)' % (path, type(error).__name__, error))
            continue
        if found:
            print('%s: %d in the road: %s' % (name, len(found),
                                             dict(collections.Counter(f[0] for f in found).most_common())))
            if '--all' in sys.argv:
                for f in found:
                    print('   ', *f)
