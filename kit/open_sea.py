"""Open the sea edge to edge along the north side of a harbour map, so that boats have a way in.

A layout asks with "open_sea": metres.  That much of the map along its north edge (and the ground beyond it) becomes
water from side to side: piers are cut back, whatever stood there goes, and nobody can walk in it."""
import base64
import math
import struct
import zlib


def apply(layout):
    """Returns (items removed, pier ends faced)."""
    deep = layout.get('open_sea')
    if not deep:
        return 0, 0
    half = layout['size'] / 2.0
    cut = half - deep
    water = [p for p in layout['place'] if p['asset'] == 'terrain_water']
    first = water[0]

    # the height field: everything past the cut goes down to the bed
    field = next(p['field'] for p in layout['plateaus'] if 'field' in p)
    raw = zlib.decompress(base64.b64decode(field['data']))
    values = list(struct.unpack('<%dh' % (len(raw) // 2), raw))
    nx, nz = field['n']
    fh = field['half']

    def at(x, z):
        return int(round(x + fh)) * nz + int(round(z + fh))
    bed = values[at(*first['at'])]

    def wet(x, z):
        return any(p['at'][0] + a <= x <= p['at'][0] + c and p['at'][1] + b <= z <= p['at'][1] + d
                   for p in water for a, b, c, d in p['options']['faces'])
    # piers: stretches of land just inside the cut, west to east
    land, x = [], -half + 0.5
    while x < half:
        if not wet(x, cut - 0.5) and values[at(x, cut - 1)] > bed + 50:
            if land and x - land[-1][1] <= 1.01:
                land[-1][1] = x
            else:
                land.append([x, x])
        x += 1.0
    ends = [(a - 0.5, b + 0.5, values[at((a + b) / 2, cut - 2)]) for a, b in land]
    for i in range(nx):
        for j in range(nz):
            if j - fh > cut:
                values[i * nz + j] = bed
    field['data'] = base64.b64encode(zlib.compress(struct.pack('<%dh' % len(values), *values), 9)).decode('ascii')
    field.pop('_grid', None)

    before = len(layout['place'])
    layout['place'] = [p for p in layout['place']
                       if p['asset'] in ('terrain_water', 'city_sea') or p['at'][1] <= cut - 1.0]
    removed = before - len(layout['place'])

    # water where the piers were, out to where the other water pieces end
    far = max(p['at'][1] + d for p in water for a, b, c, d in p['options']['faces'])
    for a, b, deck in ends:
        x = (a + b) / 2
        faces = [[round(a - x, 2), 0.0, round(b - x, 2), round(far - cut, 2)]]
        options = dict(first['options'], faces=faces, solid=faces)
        layout['place'].append({'asset': 'terrain_water', 'at': [round(x, 2), round(cut, 2)], 'options': options})
        layout['place'].append({'asset': 'terrain_retaining', 'at': [round(x, 2), round(cut - 1.5, 2)], 'yaw': 0.0,
                                'options': {'length': round(b - a, 2), 'low': round((bed - deck) / 100.0, 2),
                                            'high': 0.0}})
    for road in layout.get('roads', []):
        road['points'] = [[px, min(pz, cut - 1.0)] for px, pz in road['points']]
    return removed, len(ends)
