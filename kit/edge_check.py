"""The edge of a town map: at most one row of scenery buildings along any side, and no walls running through each
other.

python kit/edge_check.py <layout.json> ...          report; exit 1 when a map fails
python kit/edge_check.py --fix <layout.json> ...    put it right and save (keep a copy first)

A "row" is a layer of scenery blocks (city_block, ruined_block, border_block) seen going in from the edge, with no
more than an alley (STREET m) between one layer and the next.  Blocks behind the front layer are never seen: they
only cost polygons.  The flat picture (city_backdrop) is not a row.

A scenery building (one nobody can enter) that stands behind any other building, a house with rooms included, is a
second row too, street or no street between them.  --fix brings
the picture (city_backdrop) in behind the houses, as mk_arches and mk_borderpost have it.  The picture itself is one
flat face and counts as nothing.

--fix works side by side.  Where nothing anybody uses is in the way, and the blocks are not themselves the front for
much of the side, the picture comes in to just behind the houses
and what it passes over goes; otherwise the hidden parts of blocks are cut away and the parts that show between
buildings stay.  It also keeps the front row (the one the player sees), takes out what stands behind it, and walls the gaps so that
nobody walks into the emptied ground.  A map without the picture that has rows outside the walking square gets
walled_edge instead, which takes all of those out.
"""
import json
import math
import os
import sys

BLOCKS = {'city_block': (9.0, 10.0), 'ruined_block': (12.0, 10.0), 'border_block': (12.0, 8.0)}   # w, d
BAND = 80.0             # how far in from the edge a row can reach
START = 25.0            # a stack of rows begins this close to the edge, or beyond it
STREET = 9.0            # more open ground than this between two layers and the inner one is not part of the edge
RUN = 45.0              # ...or this close, where the layer is part of a run of blocks half the side long
BEHIND = 30.0           # scenery this far back from the building in front of it still stands behind it
HOUSES = ('fit_hall', 'fit_church', 'fit_tower', 'civic_hall', 'shop_house', 'market_hall', 'house', 'block_house',
          'longhouse', 'hall', 'warehouse', 'shed_hall', 'station_hall', 'boiler_house')
LONG = 12.0             # a second layer shorter than this altogether is a corner, not a row
SIDES = ('north', 'east', 'south', 'west')

# walls and fences that lie along their own x axis: asset -> (default length, which one gives way: lowest first)
WALLS = {'low_wall': (4.0, 0), 'stone_wall': (4.0, 0), 'plank_fence': (4.0, 1), 'tin_fence': (4.0, 1),
         'site_fence': (6.0, 1), 'arena_fence': (6.0, 1), 'railing': (4.0, 2), 'compound_wall': (8.0, 3),
         'border_wall': (8.0, 4), 'niche_wall': (6.0, 5), 'prison_wall': (12.0, 6), 'fort_wall': (10.0, 6),
         'city_backdrop': (48.0, 9)}
THROUGH = 0.45          # a wall that goes this far past another's line runs through it (a butt joint is less)


def rect(item):
    """(x0, z0, x1, z1) of a scenery block."""
    w, d = BLOCKS.get(item['asset'], (14.0, 12.0))
    o = item.get('options', {})
    w, d = o.get('w', w), o.get('d', d)
    a = math.radians(item.get('yaw', 0))
    hx = (abs(math.cos(a)) * w + abs(math.sin(a)) * d) / 2
    hz = (abs(math.sin(a)) * w + abs(math.cos(a)) * d) / 2
    x, z = item['at']
    return x - hx, z - hz, x + hx, z + hz


def sides(layout):
    """{id(block): side} for every scenery block.  Away from the corners it is the edge it stands nearest.  In a
    corner it is the side whose row it carries on: the one with more blocks at the same distance in from the edge."""
    half = layout['size'] / 2.0
    edge = half - min(70.0, 0.45 * half)        # both coordinates beyond this: a corner
    blocks = [i for i in layout['place'] if i['asset'] in BLOCKS]

    def nearest(item):
        x, z = item['at']
        return (0 if z > 0 else 2) if abs(z) >= abs(x) else (1 if x > 0 else 3)

    def outward(item, side):
        return item['at'][(1, 0, 1, 0)[side]] * (1, 1, -1, -1)[side]
    plain = [i for i in blocks if min(map(abs, i['at'])) <= edge]
    found = {}
    for item in blocks:
        found[id(item)] = nearest(item)
        x, z = item['at']
        if min(abs(x), abs(z)) > edge:
            like = {side: sum(1 for p in plain if nearest(p) == side
                              and abs(outward(p, side) - outward(item, side)) < 6.0)
                    for side in (0 if z > 0 else 2, 1 if x > 0 else 3)}
            if max(like.values()) > min(like.values()):
                found[id(item)] = max(like, key=like.get)
    return found


def span(item, side, half):
    """(along low, along high, depth of the outer face, depth of the inner face); depth grows inwards from the edge."""
    x0, z0, x1, z1 = rect(item)
    return ((x0, x1, half - z1, half - z0), (z0, z1, half - x1, half - x0),
            (x0, x1, half + z0, half + z1), (z0, z1, half + x0, half + x1))[side]


def side_blocks(layout, side):
    half = layout['size'] / 2.0
    of = sides(layout)
    found = [(i, span(i, side, half)) for i in layout['place'] if i['asset'] in BLOCKS and of[id(i)] == side]
    found = [(i, s) for i, s in found if s[2] <= BAND]
    # a long run of blocks is a row wherever in the band it stands; each span carries that as a fifth value
    out = []
    for i, s in found:
        run, merged = sorted((t[0], t[1]) for _, t in found if abs(t[2] - s[2]) < 4.0), []
        for a, b in run:
            if merged and a <= merged[-1][1] + STREET:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        length = max((b - a for a, b in merged if a <= s[0] and s[1] <= b), default=0.0)
        out.append((i, s + (s[2] <= START or (s[2] <= RUN and length >= half),)))
    return out


def stack(blocks, t):
    """The layers met going in from the edge at t along the side."""
    chain = []
    for item, s in sorted((b for b in blocks if b[1][0] <= t < b[1][1]), key=lambda b: b[1][2]):
        if not chain:
            if s[4]:
                chain.append((item, s))
        elif s[2] - chain[-1][1][3] <= STREET:
            if s[3] > chain[-1][1][3] + 2.0:
                chain.append((item, s))
        else:
            break
    return chain


def rows(layout):
    """Rows of scenery buildings on each side: (north, east, south, west)."""
    half = layout['size'] / 2.0
    out = []
    for side in range(4):
        blocks = side_blocks(layout, side)
        reach = int(half + 40)
        depth = [len(stack(blocks, t + 0.5)) for t in range(-reach, reach)]            # one sample a metre
        n = 0
        while sum(d > n for d in depth) >= (LONG if n else 1):
            n += 1
        # a single row may stand well in from the edge (the ground behind it emptied): count it too
        if not n and sum(b[1] - b[0] for _, b in blocks) >= 40.0:
            n = 1
        out.append(n)
    return out


def doubled(layout):
    """Metres along each side (north, east, south, west) where a building nobody can enter stands behind another
    building, of either kind, seen from inside the map.  A street between the two does not excuse it."""
    half = layout['size'] / 2.0
    houses = [i for i in layout['place'] if i['asset'] in HOUSES and 'y' not in i]
    out = []
    for side in range(4):
        scenery = [s for _, s in side_blocks(layout, side)]
        front = [s for s in [span(i, side, half) for i in houses] + scenery if s[2] <= BAND]
        n = 0
        for k in range(-int(half) - 40, int(half) + 40):
            t = k + 0.5
            near = [s for s in front if s[0] <= t < s[1]]
            n += any(-2.0 <= f[2] - b[3] <= BEHIND for b in scenery if b[4] and b[0] <= t < b[1] for f in near)
        out.append(n)
    return out


# ------------------------------------------------------------------------------------------- walls
def segment(item):
    default, rank = WALLS[item['asset']]
    o = item.get('options', {})
    length = o.get('width' if item['asset'] == 'city_backdrop' else 'length', default)
    a = math.radians(item.get('yaw', 0))
    return item['at'], (math.cos(a), -math.sin(a)), length / 2.0, rank


def meeting(a, b):
    """None, or how b spoils a: (from, to) along a, measured from a's middle, and whether they run side by side."""
    (p, u, h, _), (q, v, k, _) = a, b
    cross = u[0] * v[1] - u[1] * v[0]
    dx, dz = q[0] - p[0], q[1] - p[1]
    if abs(cross) < 0.15:                                       # parallel
        off = abs(dx * u[1] - dz * u[0])
        mid = dx * u[0] + dz * u[1]
        low, high = max(-h, mid - k), min(h, mid + k)
        return (low, high, True) if off < 0.3 and high - low > 0.5 else None
    s = (dx * v[1] - dz * v[0]) / cross                         # along a
    t = (dx * u[1] - dz * u[0]) / cross                         # along b
    if h - abs(s) > THROUGH and k - abs(t) > THROUGH:
        return s, s, False
    return None


def crossings(layout):
    """[(item, item, how, x, z)] for every pair of walls or fences that cross or run through each other."""
    walls = [i for i in layout['place'] if i['asset'] in WALLS]
    segs = [segment(i) for i in walls]
    out = []
    for i in range(len(walls)):
        for j in range(i + 1, len(walls)):
            if math.dist(segs[i][0], segs[j][0]) > segs[i][2] + segs[j][2]:
                continue
            if walls[i]['asset'] == walls[j]['asset'] == 'city_backdrop':
                continue                        # two lengths of the picture may pass each other beyond a corner
            if abs(walls[i].get('y', 0.0) - walls[j].get('y', 0.0)) > 2.0:
                continue
            m = meeting(segs[i], segs[j])
            if m:
                (p, u) = segs[i][0], segs[i][1]
                s = (m[0] + m[1]) / 2
                out.append((walls[i], walls[j], 'runs along' if m[2] else 'crosses',
                            round(p[0] + u[0] * s, 1), round(p[1] + u[1] * s, 1)))
    return out


def untangle(layout):
    """Cut the wall that gives way so that it stops at the other one.  -> number of cuts."""
    cuts = 0
    while cuts < 2000:
        found = crossings(layout)
        if not found:
            break
        a, b = found[0][:2]
        sa, sb = segment(a), segment(b)

        def stub(x, y):
            m = meeting(x, y)
            return x[2] - abs(m[0]) if not m[2] else x[2]
        # the lower rank gives way (never the picture); of two alike, the one with the shorter end sticking out
        if (sa[3], stub(sa, sb)) > (sb[3], stub(sb, sa)):
            a, b, sa, sb = b, a, sb, sa
        low, high, beside = meeting(sa, sb)
        h = sa[2]
        if beside:
            keep = [(-h, low), (high, h)]
        else:
            keep = [(-h, low - 0.12), (low + 0.12, h)]
            short = min(keep, key=lambda k: k[1] - k[0])
            if short[1] - short[0] < 6.0:                       # an end poking through: gone
                keep.remove(short)
        at = layout['place'].index(a)
        pieces = []
        for x0, x1 in keep:
            if x1 - x0 < 0.4:
                continue
            p, u = sa[0], sa[1]
            piece = json.loads(json.dumps(a))
            piece['at'] = [round(p[0] + u[0] * (x0 + x1) / 2, 3), round(p[1] + u[1] * (x0 + x1) / 2, 3)]
            piece.setdefault('options', {})['length'] = round(x1 - x0, 3)
            pieces.append(piece)
        layout['place'][at:at + 1] = pieces
        cuts += 1
    return cuts


# ------------------------------------------------------------------------------------------- rows, fixed
def used(layout):
    """Every [x, z] where somebody starts, arrives, is put or walks to."""
    def walk(value):
        if isinstance(value, list) and len(value) >= 2 and all(isinstance(v, (int, float)) for v in value[:2]):
            yield value[0], value[1]
        elif isinstance(value, list):
            for v in value:
                yield from walk(v)
        elif isinstance(value, dict):
            for v in value.values():
                yield from walk(v)
    for key in ('start', 'entries', 'exits', 'battle_places', 'patrols', 'places'):
        yield from walk(layout.get(key, []))


def one_row(layout, log=lambda line: None):
    """Keep the front row of each side.  -> (blocks taken out, walls put across gaps)."""
    half = layout['size'] / 2.0
    if not layout.get('backdrop') and max(rows(layout)) > 1 and any(
            i['asset'] == 'city_block' and max(map(abs, i['at'])) > half - 0.5 for i in layout['place']):
        import walled_edge
        before = sum(i['asset'] in BLOCKS for i in layout['place'])
        walled_edge.wall_in(layout)
        # what still stands beyond the picture cannot be seen
        layout['place'] = [i for i in layout['place']
                           if not (i['asset'] in BLOCKS and max(map(abs, i['at'])) > half + 0.25)]
        log('walled in: %d blocks outside the square taken out' %
            (before - sum(i['asset'] in BLOCKS for i in layout['place'])))
    out, walled = 0, 0
    for side in range(4):
        if rows(layout)[side] <= 1:
            continue
        blocks = side_blocks(layout, side)
        gone = []
        while True:                                             # peel from the back: hidden behind another block
            left = [b for b in blocks if b[0] not in gone]
            hidden = []                                         # (share of the block that is behind another, block)
            for item, s in left:
                ts = [s[0] + 0.5 + k for k in range(max(1, int(s[1] - s[0])))]
                behind = sum(any(i is item for i, _ in stack(left, t)[:-1]) for t in ts)
                if behind:
                    hidden.append((behind / len(ts), item))
            most = [i for share, i in hidden if share > 0.5]
            if not most:
                # only partly covered ones left: the most covered goes, until this side is one row
                if not hidden or rows(dict(layout, place=[i for i in layout['place'] if i not in gone]))[side] <= 1:
                    break
                most = [max(hidden, key=lambda h: h[0])[1]]
            gone += most
        if not gone:
            continue
        front = [(i, s) for i, s in blocks if i not in gone]
        low = min(s[0] for _, s in blocks)
        high = max(s[1] for _, s in blocks)
        low, high = (-half if low <= -half + 3 else low), (half if high >= half - 3 else high)
        emptied = [s for i, s in blocks if i in gone]
        layout['place'] = [i for i in layout['place'] if i not in gone]
        out += len(gone)
        # the front row: the blocks nearest the map on the stretches where something was taken out
        covered = sorted((s[0], s[1]) for _, s in front
                         if any(s[2] >= e[2] - 1.0 for e in emptied))
        line = min([s[2] for _, s in front if any(s[2] >= e[2] - 1.0 for e in emptied)] or [0.0])
        at, holes = max(low, -half), []
        for a, b in covered + [(min(high, half), min(high, half))]:
            if a - at > 0.5:
                holes.append((at, min(a, half)))
            at = max(at, b)
        # only the openings that lead into ground emptied here: those at, or within a street of, what was taken out
        near = []
        for a, b in holes:
            parts = sorted((max(a, e[0] - STREET * 2), min(b, e[1] + STREET * 2))
                           for e in emptied if a < e[1] + 3.0 and b > e[0] - 3.0)
            merged = []
            for c, d in parts:
                if merged and c <= merged[-1][1] + 0.5:
                    merged[-1][1] = max(merged[-1][1], d)
                else:
                    merged.append([c, d])
            near += merged
        # never shut anybody in: where an entry, a start or a fighter's place is behind the row, that ground stays open
        # (the picture still closes the edge, so nobody gets off the map)
        if any((half - z, half - x, half + z, half + x)[side] < line - 0.5 and
               abs(x if side in (0, 2) else z) <= half for x, z in used(layout)):
            near = []
        for a, b in near:
            if b - a <= 0.5:
                continue
            depth = max(0.3, line + 0.3)
            mid = (a + b) / 2
            x, z = ((mid, half - depth), (half - depth, mid), (mid, depth - half), (depth - half, mid))[side]
            layout['place'].append({'asset': 'compound_wall', 'at': [round(x, 2), round(z, 2)],
                                    'yaw': (180, 270, 0, 90)[side],
                                    'options': {'length': round(b - a + 0.4, 2), 'high': 5.0, 'colour': 'cream',
                                                'wear': 'fine', 'top': 'tile'}})
            walled += 1
        # paint and boards that hung on what is gone
        def lost(item):
            if item['asset'] not in ('graffiti', 'wall_sign'):
                return False
            x, z = item['at']
            d = (half - z, half - x, half + z, half + x)[side]
            t = x if side in (0, 2) else z
            return any(s[0] <= t <= s[1] and s[2] - 0.4 <= d <= s[3] + 0.4 for s in emptied) and \
                not any(s[0] <= t <= s[1] and s[2] - 0.4 <= d <= s[3] + 0.4 for _, s in front)
        layout['place'] = [i for i in layout['place'] if not lost(i)]
        log('%s: %d blocks behind the front row taken out' % (SIDES[side], len(gone)))
    return out, walled


# ------------------------------------------------------------------------------------------- behind the front row
# what may go when the picture comes in over it: nobody uses it and no quest names it (walls are cut to length)
DECOR = ('rubbish', 'graffiti', 'wall_sign', 'utility_pole', 'jungle_tree', 'palm_tree', 'bush', 'planter',
         'planter_small', 'kiosk', 'dumpster', 'crates', 'shed', 'bench', 'park_bench', 'market_stall', 'barrels',
         'paving', 'street_lamp', 'ornate_lamp')
GROUND = ('city_ground', 'city_sea', 'terrain_water')
LEAST = 4.0             # the shortest piece of a block kept, and the least the picture is worth moving
DEEPEST = 75.0          # the picture never comes further in than this
BARE = 0.35             # ...nor where more of the side than this would lose blocks that no house stands in front of
ROOM = 2.0              # between the picture and the back of a house, for its back door


def depth(side, x, z, half):
    return (half - z, half - x, half + z, half + x)[side]


def line_for(layout, side):
    """(how far in from the edge the picture can come on this side, what stops it)"""
    half = layout['size'] / 2.0
    best, why = DEEPEST, 'nothing'
    found = []
    for item in layout['place']:
        a = item['asset']
        if a in BLOCKS or a in WALLS or a in DECOR or a in GROUND:
            continue
        if a in HOUSES or 'w' in item.get('options', {}):
            found.append((span(item, side, half)[2] - ROOM, a))
        else:
            found.append((depth(side, item['at'][0], item['at'][1], half) - 3.0, a))
    game = layout.get('game', {})
    for key, value, margin in [(k, layout.get(k, []), 2.5) for k in ('start', 'entries', 'exits')] + \
            [(k, layout.get(k, []), 1.5) for k in ('battle_places', 'patrols', 'places', 'perches')] + \
            [('game places', game.get('places', {}), 1.5), ('visit', game.get('visit_foes', []), 1.5)]:
        for x, z in used({'start': value}):
            found.append((depth(side, x, z, half) - margin, '%s %s' % (key, [x, z])))
    for value, what in found:
        if value < best:
            best, why = value, what
    return best, why


def ground_rises(layout, side, line):
    """How much higher the ground stands along the new line than at the edge: the picture stands at height 0."""
    import build
    half = layout['size'] / 2.0
    ground = build.land.Terrain(half, layout.get('seed', 1), [tuple(h) for h in layout.get('hills', [])],
                                layout.get('peak', 46.0), layout.get('channels', []), layout.get('plateaus', []),
                                layout.get('relief', []), layout.get('roads', []), layout.get('rough', 1.0))
    worst = 0.0
    for k in range(int(-half) + 2, int(half) - 1, 4):
        def at(d):
            x, z = ((k, half - d), (half - d, k), (k, d - half), (d - half, k))[side]
            return float(ground.height(x, z))
        worst = max(worst, abs(at(line) - at(1.0)))
    return worst


def cut_walls(layout, moved):
    """moved: {side: depth of the new picture}.  Pictures on those sides come in to it; every other wall is cut off
    at it, and what ran along the old edge goes."""
    half = layout['size'] / 2.0
    bound = [half - moved[k] if k in moved else half + 100.0 for k in range(4)]      # how far out things may stand
    low, high = (-bound[3], -bound[2]), (bound[1], bound[0])                      # (x, z)
    out = []
    for item in layout['place']:
        a = item['asset']
        x, z = item['at']
        if a in GROUND or (a not in WALLS and a not in DECOR):
            out.append(item)
            continue
        gone = [k for k in moved if depth(k, x, z, half) < moved[k] - 0.01]
        if a not in WALLS:
            if not [k for k in moved if depth(k, x, z, half) < moved[k] + 0.5]:
                out.append(item)
            continue
        (px, pz), u, h, _ = segment(item)
        axis = 0 if abs(u[0]) > 0.99 else 1 if abs(u[1]) > 0.99 else None
        if axis is None:
            if not gone:
                out.append(item)
            continue
        across = 1 - axis
        flat = False
        for k in moved:                                         # a wall lying along a side that moves
            if across == (1, 0, 1, 0)[k] and depth(k, px, pz, half) < moved[k] + 1.0:
                if a == 'city_backdrop' and depth(k, px, pz, half) < 1.0:
                    item = json.loads(json.dumps(item))
                    item['at'][across] = round((1, 1, -1, -1)[k] * (half - moved[k]), 3)
                    px, pz = item['at']
                else:
                    flat = True
        if flat:
            continue
        c = (px, pz)[axis]
        if not low[across] - 0.5 <= (px, pz)[across] <= high[across] + 0.5:
            continue
        x0, x1 = max(c - h, low[axis]), min(c + h, high[axis])
        if x1 - x0 < 0.5:
            continue
        if x1 - x0 < 2 * h - 0.05:
            item = json.loads(json.dumps(item))
            item['at'][axis] = round((x0 + x1) / 2, 3)
            item.setdefault('options', {})['width' if a == 'city_backdrop' else 'length'] = round(x1 - x0, 3)
        out.append(item)
    layout['place'] = out


def unhang(layout, gone):
    """Paint and boards that hung on rectangles that are no longer there."""
    solid = [rect(i) for i in layout['place'] if i['asset'] in BLOCKS or i['asset'] in HOUSES]

    def on(x, z, r):
        return r[0] - 0.4 <= x <= r[2] + 0.4 and r[1] - 0.4 <= z <= r[3] + 0.4
    layout['place'] = [i for i in layout['place'] if i['asset'] not in ('graffiti', 'wall_sign')
                       or not any(on(*i['at'], r) for r in gone) or any(on(*i['at'], r) for r in solid)]


def bring_in(layout, side, log):
    """Move the picture on one side in to just behind the houses.  -> True when done."""
    import walled_edge
    half = layout['size'] / 2.0
    if not layout.get('backdrop') or walled_edge.water_spans(layout)[side]:
        log('%s: picture left (%s)' % (SIDES[side], 'none' if not layout.get('backdrop') else 'sea'))
        return False
    line, why = line_for(layout, side)
    blocks = [(i, s) for i, s in side_blocks(layout, side)]
    # a block that reaches further in than the line and still has LEAST of depth inside it holds the line back
    # only if it is the front there; otherwise it is cut to the line
    # never past the innermost block of the side, and only where that takes a block away altogether
    line = min(line, max((s[3] for _, s in blocks), default=0.0))
    if line < LEAST or not any(s[3] - line < LEAST for _, s in blocks):
        log('%s: picture held at %.1f m by %s' % (SIDES[side], line, why))
        return False
    houses = [span(i, side, half) for i in layout['place'] if i['asset'] in HOUSES]
    bare = sum(1 for k in range(int(-half), int(half))
               if any(s[0] <= k + 0.5 < s[1] and s[2] < line for _, s in blocks)
               and not any(h[0] <= k + 0.5 < h[1] and h[2] < line + BEHIND for h in houses)) / (2 * half)
    if bare > BARE:
        log('%s: picture left, the blocks are the front along %d%% of the side' % (SIDES[side], 100 * bare))
        return False
    rise = ground_rises(layout, side, line)
    if rise > 1.5:
        log('%s: picture left, the ground there is %.1f m off' % (SIDES[side], rise))
        return False
    gone = []
    for item in [i for i in layout['place'] if i['asset'] in BLOCKS]:
        s = span(item, side, half)
        if s[2] >= line - 0.01:
            continue
        gone.append(rect(item))
        if s[3] - line < LEAST:
            layout['place'].remove(item)
        else:
            resize(item, side, half, s[0], s[1], line, s[3])
    cut_walls(layout, {side: round(line, 2)})
    unhang(layout, gone)
    log('%s: picture brought in %.1f m (to %s)' % (SIDES[side], line, why))
    return True


def resize(item, side, half, t0, t1, d0, d1):
    """Make a block cover t0..t1 along the side and d0..d1 in from the edge."""
    o = item.setdefault('options', {})
    straight = int(round(item.get('yaw', 0) / 90.0)) % 2 == 0
    t, d = (t0 + t1) / 2, (d0 + d1) / 2
    item['at'] = [round(v, 3) for v in ((t, half - d), (half - d, t), (t, d - half), (d - half, t))[side]]
    along_x = side in (0, 2)
    o['w' if along_x == straight else 'd'] = round(t1 - t0, 3)
    o['d' if along_x == straight else 'w'] = round(d1 - d0, 3)
    if 'signs' in o:
        o['signs'] = min(o['signs'], int(o.get('w', 9.0) // 6))


def trim(layout, side, log):
    """Cut away the parts of blocks that stand behind another building; what still shows between them stays."""
    half = layout['size'] / 2.0
    houses = [span(i, side, half) for i in layout['place'] if i['asset'] in HOUSES and 'y' not in i]
    order = sorted((b for b in side_blocks(layout, side) if b[1][4]), key=lambda b: b[1][2])
    gone, cut, walls = [], 0, 0
    for item, s in order:
        others = [t for i, t in side_blocks(layout, side) if i is not item]
        covered = sorted((max(s[0], f[0]), min(s[1], f[1])) for f in houses + others
                         if -2.0 <= f[2] - s[3] <= BEHIND and f[1] > s[0] and f[0] < s[1])
        at, free = s[0], []
        for a, b in covered:
            if a > at:
                free.append((at, a))
            at = max(at, b)
        if s[1] > at:
            free.append((at, s[1]))
        if s[1] - s[0] - sum(b - a for a, b in free) < 2.0:
            continue
        index = next(k for k, i in enumerate(layout['place']) if i is item)
        pieces = []
        for a, b in free:
            a, b = max(a, -half), min(b, half)
            if b - a >= LEAST:
                piece = json.loads(json.dumps(item))
                resize(piece, side, half, a, b, s[2], s[3])
                pieces.append(piece)
            elif b - a > 1.2:
                d = s[3] - 0.3
                x, z = (((a + b) / 2, half - d), (half - d, (a + b) / 2), ((a + b) / 2, d - half),
                        (d - half, (a + b) / 2))[side]
                pieces.append({'asset': 'compound_wall', 'at': [round(x, 2), round(z, 2)], 'yaw': (180, 270, 0, 90)[side],
                               'options': {'length': round(b - a + 0.4, 2), 'high': 5.0, 'colour': 'cream',
                                           'wear': 'fine', 'top': 'tile'}})
                walls += 1
        gone.append(rect(item))
        layout['place'][index:index + 1] = pieces
        cut += 1
    unhang(layout, gone)
    if cut:
        log('%s: %d blocks behind buildings cut back, %d narrow gaps walled' % (SIDES[side], cut, walls))


def clear_behind(layout, log=lambda line: None):
    """Every side where something stands behind the front: bring the picture in where nothing is in the way,
    and cut back what is still hidden."""
    for side in range(4):
        if report(layout)[0][side] <= 1:
            continue
        bring_in(layout, side, log)
        if report(layout)[0][side] > 1:
            trim(layout, side, log)


def report(layout):
    """(rows on each side, two where a building nobody can enter stands behind another; walls that cross)"""
    return [max(n, 2) if d >= LONG else n for n, d in zip(rows(layout), doubled(layout))], crossings(layout)


def main(args):
    fix = '--fix' in args
    paths = [a for a in args if a != '--fix']
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    failed = 0
    print('%-28s %-11s %s' % ('map', 'rows NESW', 'walls through walls'))
    for path in paths:
        with open(path, encoding='utf-8') as f:
            layout = json.load(f)
        if 'place' not in layout or 'size' not in layout:
            continue
        name = os.path.splitext(os.path.basename(path))[0]
        notes = []
        if fix and (max(report(layout)[0]) > 1 or crossings(layout)):
            clear_behind(layout, notes.append)
            out, walled = one_row(layout, notes.append)
            cuts = untangle(layout)
            from urban_mockup import save
            save(layout, path)
            notes.append('%d taken out, %d gaps walled, %d walls cut' % (out, walled, cuts))
        found, through = report(layout)
        bad = max(found) > 1 or through
        failed += bool(bad)
        print('%-28s %-11s %-4d %s%s' % (name, ' '.join(map(str, found)), len(through), 'FAIL' if bad else 'ok',
                                         '   (%s)' % '; '.join(notes) if notes else ''))
    print('%d map(s) fail' % failed)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
