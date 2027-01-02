"""Keep the roads clear.  Changes a layout's `place` list before it is built (the file itself is not touched).

On a `roads` entry: a parked car goes to the kerb and lines up with the road; anything else solid moves off the
road, or is left out if there is no room; wall pieces that reach into it are left out (the wall round the whole map
stays).  Road blocks stay where they are: barricades and the like by name, or any item with "roadblock": true.
A layout with "road_rules": false is left alone.
"""
import math
import random

import assets
import vehicles

BLOCKS = ('barricade', 'sandbag', 'hedgehog', 'wire_coil', 'checkpoint', 'boom_gate', 'roadblock')
FLAT = ('paving', 'city_ground', 'city_backdrop', 'terrain_', 'garden_border', 'manhole', 'rubbish')
WALLS = ('wall', 'fence', 'railing')
SPANS = ('roof_link',)                        # a footbridge crosses the road overhead: its posts do not move it
RUNS = ('aqueduct_pier', 'arch_fill')        # one piece pushed aside breaks the whole run: move the road instead
# by exact name: a prefix would take bus_shelter for a bus and game_cargo_bin for a car
CARS = frozenset(vehicles.MILITARY + vehicles.CARS + vehicles.LORRIES
                 + ('box_truck', 'benz', 'pickup', 'truck', 'burnt_car', 'fit_bus', 'bus', 'jeep', 'police'))
CAR_PREFIXES = ('car_', 'game_car_')
PARK = 0.25                                 # between a parked car and the edge of the road
EDGE = 2.0                                  # walls this close to the map's edge are the town's boundary


def _segments(layout):
    """The roads vehicles use.  Sidewalks, paved walks and the very wide `roads` that are really ground are not."""
    return [(a, b, road.get('width', 3.0)) for road in layout.get('roads', [])
            if 3.0 <= road.get('width', 3.0) <= 20.0
            and not any(k in (road.get('surface') or '') for k in ('sidewalk', 'pavers', 'grass'))
            for a, b in zip(road['points'], road['points'][1:]) if math.dist(a, b) > 0.1]


def _near(p, a, b):
    """(distance to the segment, the nearest point on it)"""
    dx, dz = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / (dx * dx + dz * dz)))
    q = (a[0] + dx * t, a[1] + dz * t)
    return math.dist(p, q), q


def _boxes(item):
    """The item's solid boxes about its own middle: [(cx, cz, hx, hz, yaw)]; [] if nothing there blocks."""
    piece = assets.ASSETS[item['asset']](random.Random(0), **item.get('options', {}))
    return [(s.cx, s.cz, s.hx, s.hz, s.yaw) for s in piece.solids if s.y1 > 0.3 and s.y0 < 2.5]


def _long_axis(boxes):
    """0 if the item is long along its own z (most vehicles), a quarter turn if along x (the bus)."""
    x0, z0, x1, z1 = _box(list(_points(boxes, 0.0, 0.0, 0.0)))
    return math.pi / 2 if x1 - x0 > z1 - z0 else 0.0


def _points(boxes, x, z, yaw, step=0.4):
    """Points over the boxes of an item standing at (x, z) turned by yaw."""
    c, s = math.cos(yaw), math.sin(yaw)
    for cx, cz, hx, hz, own in boxes:
        oc, os_ = math.cos(own), math.sin(own)
        nx, nz = max(1, int(hx / step) + 1), max(1, int(hz / step) + 1)
        for i in range(-nx, nx + 1):
            for k in range(-nz, nz + 1):
                u, v = hx * i / nx, hz * k / nz
                lx, lz = cx + oc * u + os_ * v, cz - os_ * u + oc * v
                yield x + c * lx + s * lz, z - s * lx + c * lz


def _box(points):
    xs, zs = zip(*points)
    return min(xs), min(zs), max(xs), max(zs)


def _meets(a, b, gap=0.15):
    return a[0] - gap < b[2] and b[0] < a[2] + gap and a[1] - gap < b[3] and b[1] < a[3] + gap


def apply(layout, report=None):
    """Returns (moved, left out).  `report`, a list, gets (asset, what was done, where it was)."""
    roads = _segments(layout)
    if not roads or layout.get('road_rules') is False:
        return 0, 0
    half = layout.get('size', 96) / 2.0
    items = layout.get('place', [])
    info = []
    for item in items:
        name = item['asset']
        solid = not (name.startswith(FLAT) or 'y' in item)
        boxes = _boxes(item) if solid else []
        yaw = math.radians(item.get('yaw', 0))
        box = _box(list(_points(boxes, item['at'][0], item['at'][1], yaw))) if boxes else None
        info.append((item, name, boxes, box))

    walked = any('sidewalk' in (r.get('surface') or '') for r in layout.get('roads', []))

    def is_car(name):
        return name in CARS or name.startswith(CAR_PREFIXES)

    def margin(name):                           # a shed stands behind the sidewalk, not on it
        return 2.0 if walked and name.startswith('shed') else 0.0

    def intrudes(name, boxes, x, z, yaw):
        if is_car(name):                # parked: along the road, its middle by the kerb, and not in a crossing
            on = [(a, b, w, _near((x, z), a, b)[0]) for a, b, w in roads]
            on = [r for r in on if r[3] < r[2] / 2 + 0.5]
            if not on:
                return False
            if any(d < w / 2 - 1.35 for a, b, w, d in on):
                return True
            along = yaw + _long_axis(boxes)
            return any(abs(math.sin(along - math.atan2(b[0] - a[0], b[1] - a[1]))) > 0.2 for a, b, w, d in on)
        return any(_near(p, a, b)[0] < w / 2 + margin(name)
                   for p in _points(boxes, x, z, yaw) for a, b, w in roads)

    taken = [box for item, name, boxes, box in info
             if box and not intrudes(name, boxes, item['at'][0], item['at'][1], math.radians(item.get('yaw', 0)))]
    keep, moved, out = [], 0, 0
    for item, name, boxes, box in info:
        x, z = item['at']
        yaw = math.radians(item.get('yaw', 0))
        if (not boxes or item.get('roadblock') or name in RUNS or name in SPANS or any(k in name for k in BLOCKS)
                or not intrudes(name, boxes, x, z, yaw)):
            keep.append(item)
            continue
        wall = any(k in name for k in WALLS) and not is_car(name)
        if wall:
            if max(abs(x), abs(z)) > half - EDGE:
                keep.append(item)
                continue
            out += 1
            if report is not None:
                report.append((name, 'left out', (x, z)))
            continue
        # the nearest road: along it for up to 24 m, on its own side first
        a, b, w = min(roads, key=lambda r: _near((x, z), r[0], r[1])[0] - r[2] / 2)
        length = math.dist(a, b)
        dx, dz = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        nx, nz = -dz, dx
        _, q = _near((x, z), a, b)
        side = 1 if (x - q[0]) * nx + (z - q[1]) * nz >= 0 else -1
        turned = math.atan2(dx, dz) - _long_axis(boxes) + (0 if side < 0 else math.pi) if is_car(name) else yaw
        def _place(turned, kerb):
            local = list(_points(boxes, 0.0, 0.0, turned))
            across = max(abs(px * nx + pz * nz) for px, pz in local)
            offset = w / 2 - across - PARK if kerb else w / 2 + margin(name) + across + 0.3
            for slide in (0, 3, -3, 6, -6, 9, -9, 12, -12, 18, -18, 24, -24):
                for s in (side, -side):
                    heading = turned if s == side or not is_car(name) else turned + math.pi
                    nxp, nzp = q[0] + dx * slide + nx * s * offset, q[1] + dz * slide + nz * s * offset
                    there = list(_points(boxes, nxp, nzp, heading))
                    new = _box(there)
                    if (max(abs(v) for v in new) >= half - 1.0 or any(_meets(new, t) for t in taken)):
                        continue
                    if (kerb or not is_car(name)) and intrudes(name, boxes, nxp, nzp, heading):
                        continue
                    # a vehicle with no room at the kerb: all of it off the road
                    if not kerb and is_car(name) and any(_near(p, a, b)[0] < w / 2 for p in there for a, b, w in roads):
                        continue
                    return nxp, nzp, heading, new
            return None

        # a vehicle goes to the kerb; with no room there it goes off the road like anything else (turned along it,
        # or else as it was)
        spot = _place(turned, is_car(name)) if is_car(name) else None
        if spot is None and is_car(name):
            spot = _place(turned, False) or _place(yaw, False)
        elif spot is None:
            spot = _place(yaw, False)
        if spot:
            moved += 1
            taken.append(spot[3])
            keep.append(dict(item, at=[round(spot[0], 2), round(spot[1], 2)],
                             yaw=round(math.degrees(spot[2]) % 360, 1)))
        else:
            out += 1
        if report is not None:
            report.append((name, 'moved' if spot else 'left out', (x, z)))
    layout['place'] = keep
    return moved, out
