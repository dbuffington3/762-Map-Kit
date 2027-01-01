"""Shut a town map in with a wall that is a picture of the city, in place of the rows of scenery blocks outside it.

python kit/walled_edge.py <layout.json> [...]

Every city_block outside the walking square goes.  Along the square's edge stands the picture, one piece per 45 m:
it stops walkers, sight and bullets, and the build pulls the camera box in to it, so it cannot be flown through.
The layout remembers ("backdrop"), and the build then draws only a few metres of ground beyond it.

Where the sea (water running along 40 m or more of an edge) meets the square there is no wall and no picture: the
water carries on to the horizon instead.  Rivers and canals that only cross the edge are walled like the rest.
"""
import base64
import json
import math
import struct
import sys
import zlib

YAW = (180, 270, 0, 90)                     # faces inward on the north, east, south and west sides
LINE = 0.25                                 # the picture stands this far outside the walking square
SEA = 40.0                                  # this much water along an edge is open sea, less is a river crossing it


def water_spans(layout):
    """Per side (north, east, south, west) the stretches along it, (from, to), where open sea reaches the edge."""
    half = layout['size'] / 2.0
    found = [[], [], [], []]
    for p in layout['place']:
        if p['asset'] != 'terrain_water':
            continue
        x, z = p['at']
        for a, b, c, d in p['options']['faces']:
            a, b, c, d = x + a, z + b, x + c, z + d
            for side, touches, span in ((0, d >= half - 3, (a, c)), (1, c >= half - 3, (b, d)),
                                        (2, b <= -half + 3, (a, c)), (3, a <= -half + 3, (b, d))):
                low, high = max(span[0], -half), min(span[1], half)
                if touches and high > low:
                    found[side].append((low, high))
    spans = []
    for side in found:
        merged = []
        for low, high in sorted(side):
            if merged and low <= merged[-1][1] + 1.0:
                merged[-1][1] = max(merged[-1][1], high)
            else:
                merged.append([low, high])
        if sum(high - low for low, high in merged) >= half:         # a coast: piers standing in it stay in the open
            merged = [(merged[0][0], merged[-1][1])]
        spans.append([(low, high) for low, high in merged if high - low >= SEA])
    return spans


def sea_level(layout):
    """Height of the water surface: the bed under the first water piece, plus its depth of water."""
    field = next(p['field'] for p in layout['plateaus'] if 'field' in p)
    raw = zlib.decompress(base64.b64decode(field['data']))
    values = struct.unpack('<%dh' % (len(raw) // 2), raw)
    nx, nz = field['n']
    water = next(p for p in layout['place'] if p['asset'] == 'terrain_water')
    i, j = (int(round(v + field['half'])) for v in water['at'])
    return values[i * nz + j] / 100.0 + water['options']['level']


def drown_edge(layout):
    """Where the sea is open the outermost row of the height field is often still land, a metre-wide ridge standing
    in the water: put it down to the level of the row inside it.  Returns the number of points lowered."""
    spans = water_spans(layout)
    if not any(spans):
        return 0
    field = next(p['field'] for p in layout['plateaus'] if 'field' in p)
    raw = zlib.decompress(base64.b64decode(field['data']))
    values = list(struct.unpack('<%dh' % (len(raw) // 2), raw))
    nx, nz = field['n']
    lowered = 0
    for side, found in enumerate(spans):
        for low, high in found:
            for k in range(nx if side in (0, 2) else nz):
                if not low <= k - field['half'] <= high:
                    continue
                edge, inside = (((k, nz - 1), (k, nz - 3)), ((nx - 1, k), (nx - 3, k)),
                                ((k, 0), (k, 2)), ((0, k), (2, k)))[side]
                bed = values[inside[0] * nz + inside[1]]
                for i, j in (edge, ((edge[0] + inside[0]) // 2, (edge[1] + inside[1]) // 2)):
                    if values[i * nz + j] > bed + 100:
                        values[i * nz + j] = bed
                        lowered += 1
    field['data'] = base64.b64encode(zlib.compress(struct.pack('<%dh' % len(values), *values), 9)).decode('ascii')
    return lowered


def corner_water(layout):
    """The water pieces carry on past each edge but not past the corners, which leaves a small hole in the sea there:
    cover it from underneath."""
    half = layout['size'] / 2.0
    faces = [(p['at'][0] + a, p['at'][1] + b, p['at'][0] + c, p['at'][1] + d) for p in layout['place']
             if p['asset'] == 'terrain_water' for a, b, c, d in p['options']['faces']]
    if not any(water_spans(layout)):
        return 0
    added, level = 0, round(sea_level(layout) - 0.05, 2)
    for x, z in ((half, half), (half, -half), (-half, half), (-half, -half)):
        if any(a - 2 <= x <= c + 2 and b - 2 <= z <= d + 2 for a, b, c, d in faces):
            layout['place'].append({'asset': 'city_sea', 'at': [x + math.copysign(2.0, x), z + math.copysign(2.0, z)],
                                    'y': level - 0.03, 'options': {'width': 8.0, 'deep': 8.0}})
            added += 1
    return added


def seas(layout):
    """The rectangles beyond the square that are water: from each sea side outwards."""
    half = layout['size'] / 2.0
    spans, out = water_spans(layout), []
    far = 1e4
    for side, found in enumerate(spans):
        if not found or max(b - a for a, b in found) < half:        # only a mostly wet side makes a coast
            continue
        sign = 1 if side in (0, 1) else -1
        ends = []                                                   # how far the water comes round the next sides
        for other in ((1, 3) if side in (0, 2) else (0, 2)):
            for a, b in spans[other]:
                if b - a > 2 * half - 6:                            # that side is a coast of its own
                    continue
                reach = b if sign > 0 else a
                if abs(reach - sign * half) < 3.0:
                    ends.append(a if sign > 0 else b)
        coast = (min(ends) if sign > 0 else max(ends)) if ends else sign * (half + 3.0)
        axis = 1 if side in (0, 2) else 0
        r = [-far, -far, far, far]
        r[axis if sign > 0 else axis + 2] = coast
        out.append(tuple(r))
    return out


def wall_in(layout):
    if layout.get('backdrop'):
        return None
    half = layout['size'] / 2.0
    blocks = [p for p in layout['place'] if p['asset'] == 'city_block' and max(map(abs, p['at'])) > half - 0.5]
    layout['place'] = [p for p in layout['place'] if p not in blocks]

    spans = water_spans(layout)

    def add(asset, side, along, out, y=None, **options):
        x, z = ((along, out), (out, along), (along, -out), (-out, along))[side]
        item = {'asset': asset, 'at': [round(x, 2), round(z, 2)], 'yaw': YAW[side], 'options': options}
        if y is not None:
            item['y'] = y
        layout['place'].append(item)

    def pieces(side, reach, step):
        """The side from -reach to reach in pieces of at most `step` metres, leaving out the open sea."""
        dry, at = [], -reach
        for low, high in spans[side]:
            low, high = (-reach if low <= -half + 1 else low), (reach if high >= half - 1 else high)
            if low > at + 0.5:
                dry.append((at, low))
            at = max(at, high)
        if reach > at + 0.5:
            dry.append((at, reach))
        for low, high in dry:
            n = int(math.ceil((high - low) / step))
            for k in range(n):
                yield low + (k + 0.5) * (high - low) / n, (high - low) / n

    for side in range(4):
        at = half + LINE
        for k, (along, width) in enumerate(pieces(side, at, 48.0)):
            add('city_backdrop', side, along, at, y=0.0, width=round(width + 0.05, 3), n=side + k)
    ground_beyond(layout)
    drown_edge(layout)
    corner_water(layout)
    layout['backdrop'] = True
    return len(blocks)


def close_in(layout):
    """Bring a layout walled the old way (a solid wall, the picture 3 m behind it) to the picture alone."""
    if not layout.get('backdrop'):
        return
    half = layout['size'] / 2.0

    def out(item):
        return max(map(abs, item['at']))
    layout['place'] = [p for p in layout['place']
                       if not (p['asset'] == 'compound_wall' and abs(out(p) - half - LINE) < 0.05)
                       and not (p['asset'] == 'wall_sign' and abs(out(p) - half - LINE + 0.16) < 0.05)]
    for p in layout['place']:
        if p['asset'] == 'city_backdrop':
            p['at'] = [round(math.copysign(half + LINE, v), 2) if abs(abs(v) - half - 3.0) < 0.05 else v for v in p['at']]


def ground_beyond(layout, reach=600.0, tile=150.0):
    """Painted town on the ground from the backdrop to far out of sight."""
    half = layout['size'] / 2.0
    inner = half + 3.0
    wet = seas(layout)
    level = round(sea_level(layout) - 0.05, 2) if wet else 0.0
    n = int(math.ceil(2 * reach / tile))
    for i in range(n):
        for j in range(n):
            x0, z0 = -reach + i * 2 * reach / n, -reach + j * 2 * reach / n
            x1, z1 = x0 + 2 * reach / n, z0 + 2 * reach / n
            # cut the square the map stands on out of this tile
            parts = [(x0, z0, x1, min(z1, -inner)), (x0, max(z0, inner), x1, z1),
                     (x0, max(z0, -inner), min(x1, -inner), min(z1, inner)),
                     (max(x0, inner), max(z0, -inner), x1, min(z1, inner))]
            for part in parts:
                for asset, (a, b, c, d) in _shore(part, wet):
                    if c - a > 0.5 and d - b > 0.5:
                        layout['place'].append({'asset': asset, 'at': [round((a + c) / 2, 2), round((b + d) / 2, 2)],
                                                'y': level if asset == 'city_sea' else 0.0,
                                                'options': {'width': round(c - a, 2), 'deep': round(d - b, 2)}})


def _shore(part, wet):
    """A rectangle cut into its dry pieces (city_ground) and its wet ones (city_sea)."""
    land, out = [part], []
    for x0, z0, x1, z1 in wet:
        dry = []
        for a, b, c, d in land:
            i, j, k, l = max(a, x0), max(b, z0), min(c, x1), min(d, z1)
            if k <= i or l <= j:
                dry.append((a, b, c, d))
                continue
            out.append(('city_sea', (i, j, k, l)))
            dry += [(a, b, c, j), (a, l, c, d), (a, j, i, l), (k, j, c, l)]
        land = [r for r in dry if r[2] - r[0] > 0.5 and r[3] - r[1] > 0.5]
    return out + [('city_ground', r) for r in land]


if __name__ == '__main__':
    from urban_mockup import save
    for path in sys.argv[1:]:
        with open(path, encoding='utf-8') as f:
            layout = json.load(f)
        removed = wall_in(layout)
        if removed is None:
            print('%s: nothing to do' % path)
        else:
            save(layout, path)
            print('%s: %d blocks out, walled in' % (path, removed))
