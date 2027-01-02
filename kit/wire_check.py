"""Every overhead wire run ends on a pole or on a wall, and passes through no house.

python kit/wire_check.py <layout.json> ...     one line a fault; ends "N map(s) fail", exit 1 when N is not 0

Looks at what the build will place (after tiers, edge walls, vehicles and road_rules, which can move or drop a
pole).  Wires are a `utility_pole` with a "span" (they run that far towards its +x) and a `festoon` (a string of
bulbs, "length" along x).  A run ends well on another pole, on a wall, or, for a festoon, on anything tall and solid.
"""
import functools
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import urban_prefabs                      # noqa: F401,E402  (registers the prefabs)
import urban_props_scene                  # noqa: F401,E402
import assets                             # noqa: E402
import open_sea                           # noqa: E402
import road_rules                         # noqa: E402
import stairs_fit                         # noqa: E402
import tiers                              # noqa: E402
import vehicles                           # noqa: E402
import walled_edge                        # noqa: E402

STEM = -0.38            # where the pole stands in its model
WIRE_LOW = 6.8          # lowest point of a sagging wire of a pole of the usual height


def turned(item, x, z):
    """The item's local (x, z) on the map."""
    a = math.radians(item.get('yaw', 0))
    return (item['at'][0] + math.cos(a) * x + math.sin(a) * z, item['at'][1] - math.sin(a) * x + math.cos(a) * z)


def as_built(path):
    with open(path, encoding='utf-8') as f:
        layout = json.load(f)
    for step in (tiers.apply, walled_edge.close_in, open_sea.apply, stairs_fit.apply, vehicles.apply,
                 road_rules.apply):
        step(layout)
    return layout


@functools.lru_cache(maxsize=4096)
def _piece(name, options):
    return assets.ASSETS[name](random.Random(0), **json.loads(options))


def check(layout):
    """Returns the faults, one string each."""
    items = layout.get('place', [])
    poles = [i for i in items if i['asset'] == 'utility_pole']
    festoons = [i for i in items if i['asset'] == 'festoon']
    if not poles and not festoons:
        return []
    stems = [turned(p, STEM, 0.0) for p in poles]
    houses, solids = [], []                     # (item, x0, z0, x1, z1, top) in the item's own axes
    for item in items:
        if item['asset'] in ('utility_pole', 'festoon', 'city_ground', 'paving'):
            continue
        piece = _piece(item['asset'], json.dumps(item.get('options', {}), sort_keys=True))
        if piece.building:
            top = max((v[1] for m in piece.meshes.values() for v in m.verts), default=0.0)
            houses.append((item,) + tuple(piece.footprint) + (top,))
        solids += [(item, s.cx - s.reach(), s.cz - s.reach(), s.cx + s.reach(), s.cz + s.reach(), s.y1)
                   for s in piece.solids]

    def local(item, x, z):
        a = math.radians(item.get('yaw', 0))
        dx, dz = x - item['at'][0], z - item['at'][1]
        return math.cos(a) * dx - math.sin(a) * dz, math.sin(a) * dx + math.cos(a) * dz

    def within(boxes, p, high, by):
        for item, x0, z0, x1, z1, top in boxes:
            u, v = local(item, *p)
            if top >= high and x0 - by < u < x1 + by and z0 - by < v < z1 + by:
                return item
        return None

    faults = []

    def run(item, what, a, b, high, ends):
        for end in ends:
            pole = any(math.dist(end, s) < 0.6 for s in stems)
            wall = within(houses, end, high, 0.35) or (what == 'festoon' and within(solids, end, 2.0, 0.6))
            if not pole and not wall:
                faults.append('%s at (%g, %g): wire ends in the air at (%.1f, %.1f)'
                              % (what, item['at'][0], item['at'][1], *end))
        steps = int(math.dist(a, b) * 4) + 1
        for k in range(steps + 1):
            p = (a[0] + (b[0] - a[0]) * k / steps, a[1] + (b[1] - a[1]) * k / steps)
            through = within(houses, p, high + 0.2, -0.35)
            if through:
                faults.append('%s at (%g, %g): wire runs through the %s at (%g, %g)'
                              % (what, item['at'][0], item['at'][1], through['asset'], *through['at']))
                return

    for item, stem in zip(poles, stems):
        o = item.get('options', {})
        if o.get('span'):
            end = turned(item, STEM + o['span'], 0.0)
            run(item, 'utility_pole', stem, end, WIRE_LOW + o.get('height', 8.0) - 8.0, [end])
        elif within(houses, stem, 2.0, -0.1):
            faults.append('utility_pole at (%g, %g): stands inside a house' % tuple(item['at']))
    for item in festoons:
        o = item.get('options', {})
        a, b = (turned(item, s * o.get('length', 10.0) / 2, 0.0) for s in (-1, 1))
        run(item, 'festoon', a, b, o.get('high', 4.3) - o.get('sag', 0.55), [a, b])
    return faults


def main(paths):
    failed = 0
    for path in paths:
        faults = check(as_built(path))
        failed += bool(faults)
        name = os.path.basename(path)
        for line in faults:
            print('%s: %s' % (name, line))
        print('%s: %d wire faults' % (name, len(faults)))
    print('%d map(s) fail' % failed)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
