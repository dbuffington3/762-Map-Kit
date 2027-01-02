"""Turn a layout file into level compiler source: geometry, walking grid, turn points, lamps, minimap.

python build.py <layout.json> <work dir>      writes <work>/src and, for the ground blend, <work>/media

See layouts/village.json for the format.  Coordinates are metres from the middle of the map, x east, z north;
"yaw" is in degrees, 0 facing north (a house's front door), 90 facing east.
"""
import collections
import functools
import json
import math
import os
import random
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'scripts')]
import assets
import lamps as lamp_posts
import urban_prefabs                      #  (adds the town prefabs and textures)
import gamemodels
import images
import floors
import meshfile
import terrain as land
import textures as own_textures
import texture_cache
import thin
import minimap
import settings
import walk
import walk_decks
import road_joins

# where the middle of the map sits in the game's world (the squad arrives there when the sector has no
# entry points of its own)
CX, GROUND, CZ = -82.0, -8.2, -98.0
TEXTURES = {'flat': 'ground_dirt_j03', 'grass': 'ground_grass_j04', 'rock': 'ground_stone@rock002j'}
BLEND = ['ground_grass_j04', 'ground_sand_n01', 'ground_sand_j03']      # jungle grass, sandy dirt, brown soil
HILLS = ['ground_grass_j04', 'ground_stone@rock002a', 'ground_grass_j02']   # hills: grass, rock, undergrowth


GAME = r'C:\Program Files (x86)\Steam\steamapps\common\7.62 Hard Life'


def move(p):
    return p[0] + CX, p[1] + GROUND, p[2] + CZ


def put(root, name, data):
    path = os.path.join(root, name)
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data if isinstance(data, bytes) else data.replace('\n', '\r\n').encode('cp1251'))


# ------------------------------------------------------------------------------------------- placing
def footprint_of(piece):
    if piece.footprint:
        return piece.footprint
    lo, hi = piece.bounds()
    return lo[0], lo[2], hi[0], hi[2]


def place_all(layout, ground, rng):
    """Returns the placed pieces: [(piece, is building)]."""
    import urban_textures_art
    urban_textures_art.reset_signs()                    # no two houses of one map under the same sign
    wanted = []
    for item in layout.get('place', []):
        function = assets.ASSETS[item['asset']]
        local = function(random.Random(rng.randrange(1 << 30)), **item.get('options', {}))
        wanted.append((local, item['at'][0], item['at'][1], math.radians(item.get('yaw', 0))))
    for local, x, z, yaw in wanted:                  # flatten the ground under buildings first
        if local.building:
            x0, z0, x1, z1 = local.place(x, 0, z, yaw).footprint
            ground.add_pad(x0, z0, x1, z1)
    placed = []
    for (local, x, z, yaw), item in zip(wanted, layout.get('place', [])):
        piece = local.place(x, item['y'] if 'y' in item else ground.height(x, z), z, yaw)   # 'y' beyond the edge
        options = item.get('options', {})           # people live here: a light switch by the door
        piece.home = item['asset'] in ('house', 'fit_hall') and options.get('use', 'rooms') == 'rooms' \
            and not options.get('sign')
        placed.append(piece)

    for row in layout.get('rows', []):              # planted or stacked in lines: crops, fences, log piles
        (ax, az), (bx, bz) = row['from'], row['to']
        length = math.dist((ax, az), (bx, bz))
        yaw = math.atan2(bx - ax, bz - az) + math.radians(row.get('yaw', 90))
        gaps = row.get('gaps', [])                  # [from, to] in metres along the row
        d = 0.0
        while d <= length:
            if not any(a <= d <= b for a, b in gaps):
                local = assets.ASSETS[row['asset']](random.Random(rng.randrange(1 << 30)), **row.get('options', {}))
                x, z = ax + (bx - ax) * d / length, az + (bz - az) * d / length
                placed.append(local.place(x, ground.height(x, z), z, yaw))
            d += row.get('step', 2.0)

    taken = [footprint_of(p) for p in placed if not p.hollow]
    taken += [(s.cx - s.reach(), s.cz - s.reach(), s.cx + s.reach(), s.cz + s.reach())
              for p in placed if p.hollow for s in p.solids]
    doors = [d for p in placed for d in p.doors]
    roads = [(a, b, road.get('width', 3.0)) for road in layout.get('roads', [])
             for a, b in zip(road['points'], road['points'][1:])]
    for group in layout.get('scatter', []):
        x0, z0, x1, z1 = group.get('area', [-ground.half, -ground.half, ground.half, ground.half])
        keep = group.get('spacing', 0.6)
        done, tries = 0, 0
        while done < group['count'] and tries < group['count'] * 60:
            tries += 1
            name = rng.choice(group['assets'])
            local = assets.ASSETS[name](random.Random(rng.randrange(1 << 30)), **group.get('options', {}))
            x, z = rng.uniform(x0, x1), rng.uniform(z0, z1)
            yaw = rng.uniform(0, math.tau) if group.get('turn', 'any') == 'any' else math.pi / 2 * rng.randrange(4)
            if layout.get('sheer') and walk.World(ground.height, []).cliff(x, z):
                continue
            piece = local.place(x, ground.height(x, z), z, yaw)
            if piece.solids:
                xs = [s.cx for s in piece.solids]
                box = (min(s.cx - s.reach() for s in piece.solids), min(s.cz - s.reach() for s in piece.solids),
                       max(s.cx + s.reach() for s in piece.solids), max(s.cz + s.reach() for s in piece.solids))
            else:
                box = (x - 0.6, z - 0.6, x + 0.6, z + 0.6)
            solid = bool(piece.solids)
            if any(abs(v) > ground.half - 0.5 for v in box):
                continue
            if solid and any(box[0] - keep < t[2] and t[0] < box[2] + keep and box[1] - keep < t[3] and t[1] < box[3] + keep
                             for t in taken):
                continue
            if solid and any(math.dist((x, z), (d[0] + d[2], d[1] + d[3])) < 2.2 for d in doors):
                continue
            if not group.get('on_roads') and any(_to_segment((x, z), a, b) < w / 2 + (0.8 if solid else 0.0) for a, b, w in roads):
                continue
            placed.append(piece)
            done += 1
            if solid:
                taken.append(box)
        if done < group['count']:
            print('scatter %s: room for only %d of %d' % (group['assets'], done, group['count']))
    return placed


def _drape(ground, quad, lift):
    """A paved quad [((x, y, z), uv)] as it is, if it lies clear of the drawn ground; where that stands up through it (a
    bank, a cliff's lip), cut along the ground's own triangles and laid on each."""
    step, half = ground.step, ground.half
    a, b, c, d = (v[0] for v in quad)

    def clear(p, q, o):
        return all(u * p[1] + v * q[1] + (4 - u - v) * o[1] - 4 * ground.height(*(
            (u * p[k] + v * q[k] + (4 - u - v) * o[k]) / 4 for k in (0, 2))) > 4 * (lift - 0.035)
            for u in range(5) for v in range(5 - u))
    if clear(a, b, c) and clear(a, c, d) and clear(b, c, d) and clear(a, b, d):     # whichever way it is halved
        return [quad]
    poly = [(p[0], 0.0, p[2]) + tuple(uv) for p, uv in quad]
    i0, i1 = (int((f(p[0] for p in poly) + half) // step) for f in (min, max))
    j0, j1 = (int((f(p[2] for p in poly) + half) // step) for f in (min, max))
    out = []
    for i in range(i0, i1 + 1):
        for j in range(j0, j1 + 1):
            x0, z0 = -half + step * i, -half + step * j
            x1, z1 = x0 + step, z0 + step
            for tri in (((x0, 0, z0), (x1, 0, z0), (x1, 0, z1)), ((x0, 0, z0), (x1, 0, z1), (x0, 0, z1))):
                part = floors.inside(poly, tri)
                if part:
                    out.append([((p[0], ground.height(p[0], p[2]) + lift, p[2]), p[3:]) for p in part])
    return out or [quad]


def road_surface(ground, road, order=0):
    """A paved strip laid on the ground along a road ('surface': texture name), mitred at its turns."""
    piece = assets.geom.Piece()
    mesh = piece.mesh(road['surface'], 1, 'road')
    half, edge = road['width'] / 2, ground.half - 0.1
    across = max(2, int(road['width']))
    points, sides = road['points'], road_joins.offsets(road)
    way, last = 0.0, None
    lift = 0.05 + 0.002 * (order % 20)      # each road a hair higher than the last: two strips at one height flicker
    for a, b, ma, mb in zip(points, points[1:], sides, sides[1:]):
        leg = math.dist(a, b)
        steps = max(1, int(leg))
        ends = []
        for i in range(across + 1):
            s = -half + 2 * half * i / across
            p, q = (a[0] + ma[0] * s, a[1] + ma[1] * s), (b[0] + mb[0] * s, b[1] + mb[1] * s)
            if (q[0] - p[0]) * (b[0] - a[0]) + (q[1] - p[1]) * (b[1] - a[1]) < 0:     # inside a sharp turn
                p = q = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
            ends.append((s, p, q))
        for k in range(0 if last is None else 1, steps + 1):
            t = k / steps
            row = []
            for s, p, q in ends:
                x, z = (max(-edge, min(edge, p[c] + (q[c] - p[c]) * t)) for c in (0, 1))
                row.append(((x, ground.height(x, z) + lift, z),
                            (s / 4.0, (way + leg * t) / 4.0)))
            if last:
                for i in range(across):
                    quad = [last[i], last[i + 1], row[i + 1], row[i]]
                    if quad[0][0] != quad[3][0] or quad[1][0] != quad[2][0]:
                        for part in _drape(ground, quad, lift) if ground.drawn else [quad]:
                            mesh.poly([v[0] for v in part], [v[1] for v in part], (0, 1, 0))
            last = row
        way += leg
    return piece


def hill_blend(ground, seed, size=512):
    """Which texture shows where on the hills around the map: red = bare rock (steep and high ground, ragged
    edged), alpha = dense dark undergrowth in patches.  Same shader as the playing area's ground."""
    noise = land.Noise(seed + 23)
    reach = ground.half + land.SKIRT
    cell = 2 * reach / size
    line = -reach + (np.arange(size) + 0.5) * cell
    x, z = np.meshgrid(line, line)
    heights = land.heights(ground.height, x, z)
    k = np.arange(size)
    up, down = np.minimum(k + 1, size - 1), np.maximum(k - 1, 0)
    slope = np.hypot(heights[:, up] - heights[:, down], heights[up] - heights[down]) / (2 * cell)
    ragged = noise.many(x, z, 14) * 0.9 + noise.many(x, z, 4) * 0.45
    outside = np.array([[ground.outside(a, b) for a in line.tolist()] for b in line.tolist()])
    away = np.minimum(1.0, outside / 14.0)                    # none where the hills meet the playing area
    rock = away * land.smooth_many((slope + ragged - 0.9) / 0.4)
    scrub = away * land.smooth_many((noise.many(x + 57, z - 91, 11) * 2.4 + 0.45)) * (1 - rock)
    rgba = np.empty((size, size, 4), np.uint8)
    rgba[..., :3], rgba[..., 3] = (rock * 255).astype(int)[..., None], (scrub * 230).astype(int)
    return size, size, rgba.tobytes()


def _to_segment(p, a, b):
    ax, az = a
    dx, dz = b[0] - ax, b[1] - az
    t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - az) * dz) / max(dx * dx + dz * dz, 1e-9)))
    return math.dist(p, (ax + t * dx, az + t * dz))


# ------------------------------------------------------------------------------------------- records
GLASS = 'windows_black'             # the game's own window glass


def _slab_mesh(a, b, low, high, thick=0.07):
    """A door leaf standing on the line a-b."""
    ux, uz = b[0] - a[0], b[2] - a[2]
    long = math.hypot(ux, uz)
    nx, nz = -uz / long * thick / 2, ux / long * thick / 2
    y0, y1 = a[1] + low, a[1] + high
    mesh = assets.geom.Mesh()
    ends = ((a[0], a[2]), (b[0], b[2]))
    for k in (-1, 1):                                       # the two faces, the picture across the whole leaf
        quad = [(ends[0][0] + k * nx, y0, ends[0][1] + k * nz), (ends[1][0] + k * nx, y0, ends[1][1] + k * nz),
                (ends[1][0] + k * nx, y1, ends[1][1] + k * nz), (ends[0][0] + k * nx, y1, ends[0][1] + k * nz)]
        mesh.poly(quad, [(0, 1), (1, 1), (1, 0), (0, 0)], (k * nx, 0, k * nz))
    for (x, z), sign in zip(ends, (-1, 1)):                 # edges
        mesh.poly([(x - nx, y0, z - nz), (x + nx, y0, z + nz), (x + nx, y1, z + nz), (x - nx, y1, z - nz)],
                  [(0, 1), (0.05, 1), (0.05, 0), (0, 0)], (sign * ux, 0, sign * uz))
    mesh.poly([(ends[0][0] - nx, y1, ends[0][1] - nz), (ends[1][0] - nx, y1, ends[1][1] - nz),
               (ends[1][0] + nx, y1, ends[1][1] + nz), (ends[0][0] + nx, y1, ends[0][1] + nz)],
              [(0, 0), (1, 0), (1, 0.05), (0, 0.05)], (0, 1, 0))
    return mesh


def _pane_mesh(a, b, sill, head):
    ux, uz = b[0] - a[0], b[2] - a[2]
    mesh = assets.geom.Mesh()
    quad = [(a[0], sill, a[2]), (b[0], sill, b[2]), (b[0], head, b[2]), (a[0], head, a[2])]
    for k in (-1, 1):
        mesh.poly(quad, [(0, 1), (1, 1), (1, 0), (0, 0)], (-uz * k, 0, ux * k))
    return mesh


def _working(records, only):
    """only [x, z, radius]: doors further off than that are left standing open and do not work."""
    if only is None:
        return records
    x, z, radius = only
    for r in records:
        if 'open' in r and math.dist((r['swing'][0][0], r['swing'][0][2]), (x, z)) > radius:
            r['shape'] = r.pop('open')
            del r['swing']
    return records


def door_lines(records):
    """[(shut line, open line, foot, height)] of the working doors, in index order: the game numbers them so."""
    return [((h[0], h[2]), (s[0], s[2]), (w[0], w[2]), h[1], tall)
            for h, s, w, tall in (r['swing'] for r in records if 'open' in r)]


def records(placed, ground_meshes, forest):
    """The index records: ground, loose things merged per texture and tile, buildings floor by floor, leaves."""
    out, merged = [], collections.OrderedDict()

    def add(name, mesh, texture, words='', group=None, transparent=False, far=False):
        if not mesh.faces:
            return
        out.append({'name': name, 'words': words, 'group': group, 'far': far, 'leaf': transparent, 'texture': texture,
                    'shape': mesh})

    for name, texture, mesh, far in ground_meshes:
        add('EO%d%s' % (4999 if not far else 5000, name), mesh, texture, far=far)

    number, buildings = 0, []
    for piece in placed:
        if piece.building:
            number += 1
            buildings.append((number,) + piece.footprint)
            for k, ((texture, level, kind), mesh) in enumerate(piece.meshes.items()):
                words = 'comp %d level %d' % (number, level)
                if kind == 'inner':
                    words += ' Building %d INNER' % number
                for part, square in enumerate(_squares(mesh, 24.0)):
                    add('EO%dHouse%d' % (4000 + number, k + 1) + ('_%d' % part if part else ''), square, texture,
                        words, (number, level))
            for k, (hinge, shut, swung, high, texture) in enumerate(piece.leaves):
                rolls = math.dist(shut, swung) < 0.01       # a roll-up door: open, it is a roll under the lintel
                opened = _slab_mesh(hinge, shut, high - 0.3, high, 0.3) if rolls else _slab_mesh(hinge, swung, 0.0, high)
                out.append({'name': 'EO%dDoor%dSHARED' % (4000 + number, k), 'words': 'comp %d level 1' % number,
                            'group': (number, 1), 'far': False, 'leaf': False, 'texture': texture,
                            'shape': _slab_mesh(hinge, shut, 0.0, high), 'open': opened,
                            'swing': (hinge, shut, swung, high)})
            for k, (a, b, sill, head, level) in enumerate(piece.panes):
                out.append({'name': 'EO%dWindow%dSHARED' % (4000 + number, k),
                            'words': 'comp %d level %d' % (number, level), 'group': (number, level), 'far': False,
                            'leaf': False, 'glass': True, 'texture': GLASS, 'shape': _pane_mesh(a, b, sill, head)})
        else:
            _merge(merged, piece)
        for box, texture, mesh in piece.chests:
            out.append({'name': 'EO8000Box%d' % sum(1 for r in out if 'box' in r), 'words': '', 'group': None,
                        'far': False, 'leaf': False, 'texture': texture, 'shape': mesh, 'box': box})
    _merge(merged, forest, big=True)
    for k, ((kind, texture, tile), mesh) in enumerate(merged.items()):
        if kind == 'leaf':
            add('EO%dLeaf%d' % (6000, k), mesh, texture, 'SELF_ILLUMINATION TREE ONEBIT', transparent=True)
        elif kind == 'glow':                    # lamp glass: light-mapped, so bright only while its lamp is on
            add('EO%dGlow%d' % (6700, k), mesh, texture)
        elif kind == 'unseen':          # never drawn: it is there for sight and bullets only
            for part, piece in enumerate(_split(mesh, 6000)):
                add('EO%dUnseen%d' % (6800, k) + ('_%d' % part if part else ''), piece, texture)
                out[-1]['unseen'] = True
        elif kind in ('decal', 'blend'):
            # paint and paper ('decal', hard-edged) and stains ('blend', soft): written as the shipped levels write
            # their wire fences and signs.  Transparent records are left out of the physics, so they stop nothing
            for part, piece in enumerate(_split(mesh, 6000)):
                add('EO%dDecal%d' % (6500, k) + ('_%d' % part if part else ''), piece, texture,
                    'ONEBIT' if kind == 'decal' else '', transparent=True)
        else:
            # one object's light map must fit on one page, so a big heap of rocks is cut into several
            for part, piece in enumerate(_split(mesh, 6000)):
                add('EO%dProp%d' % (7000, k) + ('_%d' % part if part else ''), piece, texture)
    out.sort(key=lambda r: (r['group'] is not None, r['group'] or (0, 0)))
    return out, buildings


def _pieces(r):
    """An edited record, cut up if it is now too big for one light-map page."""
    if r['leaf'] or len(r['shape'].faces) <= 6000:
        yield r
        return
    for k, part in enumerate(_split(r['shape'], 6000)):
        yield dict(r, shape=part, name=r['name'] + ('_s%d' % k if k else ''))


def _footprints(records):
    """[(number, x0, z0, x1, z1)] of the buildings, from their ground-floor meshes."""
    found = {}
    for r in records:
        if r['group'] and r['group'][1] == 1:
            found.setdefault(r['group'][0], []).extend(r['shape'].verts)
    return [(n, min(p[0] for p in v), min(p[2] for p in v), max(p[0] for p in v), max(p[2] for p in v))
            for n, v in sorted(found.items())]


def _squares(mesh, size):
    """A big building's mesh as one mesh per size x size square of ground; a small one as it is."""
    xs, zs = [v[0] for v in mesh.verts], [v[2] for v in mesh.verts]
    if not mesh.verts or max(max(xs) - min(xs), max(zs) - min(zs)) <= 48.0:
        yield mesh
        return
    squares = collections.OrderedDict()
    for face in mesh.faces:
        x = sum(mesh.verts[i][0] for i in face) / 3 - min(xs)
        z = sum(mesh.verts[i][2] for i in face) / 3 - min(zs)
        squares.setdefault((int(x / size), int(z / size)), []).append(face)
    for faces in squares.values():
        part, index = type(mesh)(), {}
        for face in faces:
            for v in face:
                if v not in index:
                    index[v] = len(part.verts)
                    part.verts.append(mesh.verts[v])
                    part.uvs.append(mesh.uvs[v])
            part.faces.append(tuple(index[v] for v in face))
        yield part


def _split(mesh, limit):
    if len(mesh.faces) <= limit:
        yield mesh
        return
    for start in range(0, len(mesh.faces), limit):
        part, index = type(mesh)(), {}
        for face in mesh.faces[start:start + limit]:
            for v in face:
                if v not in index:
                    index[v] = len(part.verts)
                    part.verts.append(mesh.verts[v])
                    part.uvs.append(mesh.uvs[v])
            part.faces.append(tuple(index[v] for v in face))
        yield part


def _merge(merged, piece, big=False):
    for (texture, level, kind), mesh in piece.meshes.items():
        for face in mesh.faces:
            p = mesh.verts[face[0]]
            size = 64 if big else 24
            key = (kind, texture, (int((p[0] + 400) // size), int((p[2] + 400) // size)))
            m = merged.setdefault(key, type(mesh)())
            n = len(m.verts)
            m.verts += [mesh.verts[i] for i in face]
            m.uvs += [mesh.uvs[i] for i in face]
            m.faces.append((n, n + 1, n + 2))


_TEXTS = {}                  # holds each shape too, so that no id() is used twice


def mesh_text(r):
    shape = r['shape']
    key = r['name'], r['texture'], id(shape)                # the drawn and the solid copy are the same text
    if key not in _TEXTS:
        _TEXTS[key] = shape, gamemodels._mesh_text(r['name'], [move(p) for p in shape.verts], shape.faces, shape.uvs,
                                                   r['texture'] + '.tga').replace('\n', '\r\n').encode('cp1251')
    return _TEXTS[key][1]


def add_switches(recs, entries, lit):
    """A wall plate for each house with lamps to turn off.  The record names every lamp by its exact position."""
    wired = collections.OrderedDict()
    for item, light in zip(entries, lit):               # lights() answers for the entries first, in their order
        if item.get('switch'):
            wired.setdefault(item['switch'], []).append(light[:3])
    for (number, x, y, z, out_x, out_z), lamps in wired.items():
        own = [k for k, r in enumerate(recs) if r['group'] == (number, 1)]
        if not own:
            continue
        words = 'comp %d level 1 Building %d INNER' % (number, number)
        words += ''.join(' SWITCH %f %f %f' % move(at) for at in lamps)
        ax, az = out_z * 0.0625, -out_x * 0.0625              # half the plate's width, along the wall
        back, front = (x, z), (x - out_x * 0.012, z - out_z * 0.012)
        shape = assets.geom.Mesh()
        shape.poly([(front[0] - ax, y - 0.108, front[1] - az), (front[0] + ax, y - 0.108, front[1] + az),
                    (front[0] + ax, y + 0.108, front[1] + az), (front[0] - ax, y + 0.108, front[1] - az)],
                   [(0, 1), (1, 1), (1, 0), (0, 0)], (-out_x, 0, -out_z))
        recs.insert(own[-1] + 1, {'name': 'SWITCHEO%d_1SHARED' % (4000 + number), 'words': words,
                                  'group': (number, 1), 'far': False, 'leaf': False, 'texture': 'switch',
                                  'shape': shape})


def index(root, sub, recs, extra=''):
    lines, open_group = [], None
    for k, r in enumerate(recs):
        g = r['group']
        if g != open_group:
            if open_group is not None:
                lines += ['GroupEnd'] + ([] if g and g[0] == open_group[0] else ['GroupEnd'])
            if g is not None:
                lines += ([] if open_group and g[0] == open_group[0] else ['GroupStart']) + ['GroupStart']
            open_group = g
        words, files = r['words'], 'm%d.mesh' % k
        if 'box' in r and sub:              # the solid copy carries what opens it: DO OPEN <box file> <number>
            words = ('DO OPEN %s %d %s' % (r['box'], sum(1 for x in recs[:k] if 'box' in x), words)).strip()
        middle = 'Transparent 1 "%s.tga" "%s.tga"' % (r['texture'], r['texture']) if r['leaf'] else ''
        if 'open' in r:                     # two frames, shut and open; SHARED pairs the drawn and solid ones
            words += ('' if sub else ' SHARED') + ' DOOR AnimatedMesh 2'
            files += ' m%d.mesh' % (20000 + k)
            put(root, os.path.join(sub, 'm%d.mesh' % (20000 + k)), mesh_text(dict(r, shape=r['open'])))
        if r.get('glass'):                  # as the game's own windows are written: a bullet breaks them
            words += ('' if sub else ' SHARED') + ' WINDOW'
            middle = 'Transparent 1 "%s.tga" %s' % (r['texture'], 'OP 178' if sub else '""')
        lines.append(' '.join(x for x in (words, files, middle, '"%s"' % r['name'], 'coord=0.0 0.0 0.0') if x))
        put(root, os.path.join(sub, 'm%d.mesh' % k), mesh_text(r))
    if open_group is not None:
        lines += ['GroupEnd', 'GroupEnd']
    put(root, os.path.join(sub, 'index.s3p'),
        'Version 3\n%d\n' % (len(recs) + extra.count('\n')) + ''.join(x + '\n' for x in lines) + extra)


def grid_marker(name, half, low):
    """A speck beyond the camera box's farthest wall.

    The game sizes its collision grid from the farthest vertex from the world's zero and cuts every ray off at 99%
    of that.  If the camera box is the farthest thing, the rays stop short of its outer wall, the game decides the
    camera is outside the level and refuses every camera jump (portrait double-click, heard noise)."""
    corners = (move((-half, low, -half)), move((half, low, half)))
    far = 1.04 * max(abs(p[k]) for p in corners for k in (0, 2))
    y = corners[0][1]
    mesh = assets.geom.Mesh()
    mesh.poly([(-far, y, -far), (-far + 0.1, y, -far), (-far, y, -far + 0.1)], [(0, 0)] * 3, (0, 1, 0))
    return gamemodels._mesh_text(name, mesh.verts, mesh.faces, mesh.uvs, TEXTURES['flat'] + '.tga')


def camera_box(name, half, low, high, deep=None):
    """Closed box, faces turned inward, that the camera has to stay inside (without it the screen goes black).
    deep: its half size north to south, for a map less deep than it is wide."""
    mesh = assets.geom.Mesh()
    deep = deep or half
    lo, hi = move((-half, low, -deep)), move((half, high, deep))
    for axis in range(3):
        for sign in (-1, 1):
            u, v = [k for k in range(3) if k != axis]
            quad = []
            for p, q in ((0, 0), (1, 0), (1, 1), (0, 1)):
                point = [0, 0, 0]
                point[axis] = hi[axis] if sign > 0 else lo[axis]
                point[u], point[v] = (hi if p else lo)[u], (hi if q else lo)[v]
                quad.append(tuple(point))
            inward = [0, 0, 0]
            inward[axis] = -sign
            mesh.poly(quad, [(0, 0)] * 4, inward)
    return gamemodels._mesh_text(name, mesh.verts, mesh.faces, mesh.uvs, TEXTURES['flat'] + '.tga')


# ------------------------------------------------------------------------------- ground blend and map
def blend_map(layout, placed, half, ground=None, size=256):
    """Which ground texture shows where.  The game's ground shader does
    colour = lerp(Layer0, Layer1, KMap.red); colour = lerp(colour, Layer2, KMap.alpha)
    so red (green and blue carry the same, as in the shipped maps) is packed earth and alpha dark soil."""
    noise = land.Noise(layout.get('seed', 1) + 11)
    roads = [(a, b, road.get('width', 3.0)) for road in layout.get('roads', [])
             for a, b in zip(road['points'], road['points'][1:])]
    yards = [p.footprint for p in placed if p.building]
    shade = [(s.cx, s.cz, s.reach()) for p in placed if not p.building for s in p.solids]
    line = (np.arange(size) + 0.5) / size * 2 * half - half
    x, z = np.meshgrid(line, line)
    wobble = noise.many(x, z, 3.5) * 2.2 + noise.many(x, z, 1.2) * 0.7
    earth = np.zeros((size, size))
    for (ax, az), (bx, bz), w in roads:
        dx, dz = bx - ax, bz - az
        t = np.maximum(0.0, np.minimum(1.0, ((x - ax) * dx + (z - az) * dz) / max(dx * dx + dz * dz, 1e-9)))
        earth = np.maximum(earth, (w / 2 + 1.2 - np.hypot(x - (ax + t * dx), z - (az + t * dz)) + wobble) / 1.6)
    for x0, z0, x1, z1 in yards:
        d = np.hypot(np.maximum(np.maximum(x0 - x, 0), x - x1), np.maximum(np.maximum(z0 - z, 0), z - z1))
        earth = np.maximum(earth, (2.4 - d + wobble) / 1.8)
    # broad patches of sandy dirt through the grass, about half the open ground
    bare = noise.many(x + 17, z + 5, 17) * 1.8 + noise.many(x - 31, z + 47, 5) * 0.9 + noise.many(x, z, 1.6) * 0.5 + 0.54
    earth = np.maximum(0.0, np.minimum(1.0, np.maximum(earth, bare)))
    soil = np.maximum(0.0, np.minimum(1.0, noise.many(x + 90, z - 50, 9) * 3.2 - 0.35))
    for cx, cz, r in shade:
        i0, i1 = np.searchsorted(line, (cx - 3, cx + 3))
        j0, j1 = np.searchsorted(line, (cz - 3, cz + 3))
        w = np.s_[j0:j1, i0:i1]
        soil[w] = np.maximum(soil[w], np.minimum(1.0, r + 0.9 - np.hypot(x[w] - cx, z[w] - cz) + wobble[w] * 0.4))
    if ground is not None:                            # banks and cliff faces are bare
        h = functools.partial(land.heights, ground.height)
        steep = np.hypot(h(x + 0.5, z) - h(x - 0.5, z), h(x, z + 0.5) - h(x, z - 0.5)) > 0.45
        soil[steep], earth[steep] = 1.0, np.maximum(earth[steep] * 0.4, 0.0)
    soil = np.maximum(0.0, soil) * (1 - earth)
    rgba = np.empty((size, size, 4), np.uint8)
    rgba[..., :3], rgba[..., 3] = (earth * 255).astype(int)[..., None], (soil * 200).astype(int)
    return size, size, rgba.tobytes()


# ------------------------------------------------------------------------------------------ the level
def build(layout_path, work, edited=None):
    with open(layout_path, encoding='utf-8') as f:
        layout = json.load(f)
    urban_prefabs.mitre(layout.get('place', []))       # bends laid in straight pieces meet flush
    import tiers
    tiers.apply(layout)                                 # paint, wall tops and clutter to suit how well off it is
    import walled_edge
    walled_edge.close_in(layout)
    import edge_check
    rows, through = edge_check.report(layout)
    if max(rows) > 1 or through:
        print('EDGE CHECK FAILED: rows of buildings north/east/south/west %s, walls through walls %d.  Fix with: '
              'python kit/edge_check.py --fix %s' % (rows, len(through), layout_path))
    import open_sea
    gone, faced = open_sea.apply(layout)
    if faced or gone:
        print('open sea: %d things removed, %d pier ends faced' % (gone, faced))
    import stairs_fit
    graded = stairs_fit.apply(layout)
    if graded:
        print('stairs: street levelling kept off %d' % graded)
    import vehicles
    swapped, coloured = vehicles.apply(layout)
    if swapped or coloured:
        print('vehicles: %d changed to civilian ones, %d in the owner\'s colour' % (swapped, coloured))
    import road_rules
    moved, out = road_rules.apply(layout)
    if moved or out:
        print('roads: %d things moved off them, %d left out' % (moved, out))
    import grounds
    laid = grounds.apply(layout)                        # lawns and paving, or rough grass: "grounds": true
    if laid:
        print('grounds: %s' % laid)
    land.SKIRT = 6.0 if layout.get('backdrop') else 110.0   # a town shut in by wall and backdrop needs no hills
    name = layout['name']
    half = layout.get('size', 96) / 2.0
    seed = layout.get('seed', 1)
    rng = random.Random(seed)
    src, media = os.path.join(work, 'src'), os.path.join(work, 'media')

    ground = land.Terrain(half, seed, [tuple(h) for h in layout.get('hills', [])], layout.get('peak', 46.0),
                          layout.get('channels', []), layout.get('plateaus', []),
                          layout.get('relief', []), layout.get('roads', []), layout.get('rough', 1.0))
    if layout.get('sheer') or not ground.level():     # what is walked on is what is drawn; level ground is both anyway
        ground.use_drawn(1.0)
    lamp_posts.darken(layout)
    road_joins.apply(layout)                          # turns of roads and paths meet, with no bare wedge
    placed = place_all(layout, ground, rng)
    posts, own_lamps = lamp_posts.add(layout, ground, placed)
    placed += posts
    if layout.get('clutter'):                           # ground dressing, for the layouts that ask for it
        import clutter
        placed += clutter.add(layout, ground, placed)
    put(work, 'moon.txt', '%d\n' % lamp_posts.moon_of(layout))
    splat = layout.get('blend', True)
    textures = dict(TEXTURES, **layout.get('textures', {}))
    meshes = land.ground_meshes(ground, textures)
    surfaces = [road_surface(ground, r, k) for k, r in
                enumerate(layout.get('roads', []) + layout.get('paving', [])) if r.get('surface')]
    cut = floors.one_layer(placed + surfaces)          # one surface only on the ground: nothing flickers
    if cut:
        print('ground: %d m2 of covered paving cut away' % cut)
    used = {t for p in placed for t, _, _ in p.meshes}
    used |= {t for p in surfaces for t, _, _ in p.meshes if layout.get('paving')}
    used |= set(textures.values()) | set(layout.get('blend_textures', BLEND)) | set(layout.get('hill_textures', HILLS))
    for texture in sorted(used & set(own_textures.MAKERS)):     # make_map copies these into the game
        put(os.path.join(work, 'textures'), texture + '.tga', texture_cache.paint(texture))
    geom_records, buildings = records(placed + surfaces, meshes,
                                      land.forest(ground, seed) if layout.get('forest') else assets.geom.Piece())

    _working(geom_records, layout.get('working_doors'))
    doors = [d for p in placed for d in p.doors]
    unseen = [r for r in geom_records if r.get('unseen')]            # in the physics only, never drawn
    geom_records = [r for r in geom_records if not r.get('unseen')]
    if edited:                                          # geometry from a .glb someone has worked on
        geom_records, doors = meshfile.load(edited)
        geom_records = [part for r in geom_records for part in _pieces(r)]
        world = meshfile.MeshWorld(geom_records, half)
        buildings = _footprints(geom_records)
        tris = [tuple(r['shape'].verts[i] for i in face) for r in geom_records
                if not r['leaf'] and not r['name'].startswith(meshfile.GROUND) and 'Far' not in r['name'] and 'INNER' not in r['words']
                and not (r['group'] and r['group'][1] > 1) for face in r['shape'].faces]
        ground.height = world.height                    # places, lamps and the map picture follow the edit
    else:
        solids = [s for p in placed for s in p.solids]
        tris = [tuple(m.verts[i] for i in face) for p in placed for (t, level, kind), m in p.meshes.items()
                if kind in ('solid', 'unseen') and level == 1 for face in m.faces]
        world = walk.World(ground.height, solids)
        world.sheer = layout.get('sheer', False)
    os.makedirs(work, exist_ok=True)
    meshfile.save(os.path.join(work, name + '.glb'), geom_records, doors)
    points, links = walk.grid(world, half - 1.0, buildings, doors, tris, layout.get('spacing', 1))
    dense = None
    if layout.get('sparse'):                            # few points and long links, as the game's levels have
        dense = points, links                           # fighters are still placed by the full grid
        points, links = thin.thin(points, links, world, half - 1.0, doors)
    graph, floor = None, len(points)                    # floor: how many of the points are on the ground
    decks = [d for p in placed for d in p.decks]
    if decks:                                           # catwalks and stairs: points above the ground as well
        graph = walk_decks.add_decks(points, links, decks, world, tris)
        points = [(p[0], p[2], graph.normals[k], graph.number[k], graph.flags[k]) for k, p in enumerate(graph.pos)]
        links, floor = [list(n) for n in graph.links], graph.ground_count
        print('decks: %d, %d points on them, %d turn points up there' % (len(decks), len(points) - floor, graph.turns))
    # The game never tests a stored link against the walls, so none may run through one.  Cut before anything is counted
    # as reachable: what can only be got to through a wall is then left out, and never joined up again.
    at = graph.pos if graph else [(p[0], ground.height(p[0], p[1]), p[1]) for p in points]
    ways = graph.links if graph else links
    stone = [tuple(r['shape'].verts[i] for i in face) for r in geom_records + unseen
             if not (r['leaf'] or r['far'] or r.get('glass') or 'open' in r) for face in r['shape'].faces]
    through = walk.wall_links(at, ways, stone, 0.0)
    if not edited:
        through |= walk.window_links(at, ways, [w for p in placed for w in p.panes])
    for k, n in through:
        if isinstance(ways[k], dict):
            ways[k].pop(n, None)
        elif n in ways[k]:
            ways[k].remove(n)
    if graph:
        links = [list(n) for n in graph.links]
    print('links through walls cut: %d' % len(through))
    ways, found = set(), set()                  # start in the main body of the walking grid, not on a point cut off
    for k in range(floor):                      # from it (a turn point pressed against a post can be)
        if k not in found:
            part = walk.reachable(links, k)
            found |= set(part)
            ways = max(ways, set(part), key=len)
    start = min((k for k in ways if k < floor), key=lambda k: math.dist(points[k][:2], layout.get('start', (0, 0))))
    seen = walk.reachable(links, start)
    # a building is entered when a point of its own can be reached; a solid one has none on the ground (a stand: rooms
    # off), and is entered by what can be reached on top of it
    lost = [b[0] for b in buildings if not any(points[k][3] == b[0] for k in seen) and not (
        not any(p[3] == b[0] for p in points[:floor]) and
        any(k >= floor and b[1] < points[k][0] < b[3] and b[2] < points[k][1] < b[4] for k in seen))]
    print('buildings: %d, doors: %d, cannot be entered: %s' % (len(buildings), len(doors), lost or 'none'))
    ends = {}                                   # entries and exits: how big is the patch a squad would arrive on?
    corners = [[0, -half + 4], [half - 4, 0], [0, half - 4], [-half + 4, 0]]
    for what in ('entries', 'exits'):
        for at in layout.get(what, layout.get('entries', corners)):
            k = min(range(floor), key=lambda k: math.dist(points[k][:2], at))
            if k not in seen:
                ends['%s %s' % (what, at)] = {'patch': len(walk.reachable(links, k)), 'off': math.dist(points[k][:2], at),
                                              'main': min(math.dist(points[j][:2], at) for j in seen if j < floor)}
    if ends:
        print('entries and exits cut off: %s' % ends)
    # points nobody can walk to (cliff faces, the lip outside a wall, flat tops with no way up) are left out: a fighter
    # or a destination put on one is stuck there
    left_out = []
    # "perches" [[x, z, height above the ground]]: points up there that someone is put on, though nobody can climb to them
    for px, pz, high in layout.get('perches', []) if graph else []:
        seen = set(seen) | {k for k in range(floor, len(points)) if math.dist(points[k][:2], (px, pz)) <= 2.5
                            and abs(graph.pos[k][1] - ground.height(px, pz) - high) < 0.5}
    seen = set(seen) - walk.walled_in(
        graph.pos if graph else [(p[0], ground.height(p[0], p[1]), p[1]) for p in points], links,
        [tuple(r['shape'].verts[i] for i in face) for r in geom_records + unseen
         if not (r['leaf'] or r['far'] or r.get('glass') or 'open' in r or 'Door' in r['name'])
         for face in r['shape'].faces], floor, start)
    if len(seen) < len(points):
        left_out = [points[k][:2] for k in range(len(points)) if k not in seen]
        new = {old: k for k, old in enumerate(sorted(seen))}
        if graph:
            graph.keep(seen)
        links = [[new[j] for j in links[k] if j in new] for k in sorted(seen)]
        points = [points[k] for k in sorted(seen)]
        floor = sum(k < floor for k in seen)
        start, seen = new[start], set(range(len(points)))
        print('walking points nobody can get to, left out: %d' % len(left_out))
    print('walking points: %d, %d reachable from the start' % (len(points), len(seen)))
    if os.environ.get('MAPKIT_WALK_ONLY'):           # diagnosis: write where the cut-off points are, and stop
        cut = sorted(set(range(floor)) - set(seen))
        where = {}
        for b in buildings:
            own = [points[k][:2] for k in range(floor) if points[k][3] == b[0]]
            if b[0] in lost:
                where[b[0]] = [len(own), [sum(float(p[i]) for p in own) / max(1, len(own)) for i in (0, 1)]]
        at = graph.pos if graph else [(p[0], ground.height(p[0], p[1]), p[1]) for p in points]
        stone = [tuple(r['shape'].verts[i] for i in face) for r in geom_records + unseen
                 if not (r['leaf'] or r['far'] or r.get('glass') or 'open' in r) for face in r['shape'].faces]
        ways = graph.links if graph else links
        walk.shorten_at_doors(at, ways, door_lines(geom_records), start,
                              also=walk.wall_links(at, ways, stone, 0.0))
        walls = sorted((k, n) for k, n in walk.wall_links(at, ways, stone, 0.0) if k < n)
        rock = []                               # links the ground stands more than 0.6 m above, somewhere along them
        for k in range(len(at)):
            for n in ways[k]:
                if k < n:
                    (ax, ay, az), (bx, by, bz) = at[k], at[n]
                    steps = int(math.hypot(bx - ax, bz - az) / 0.25) + 1
                    deep = max(ground.height(ax + (bx - ax) * s / steps, az + (bz - az) * s / steps)
                               - (ay + (by - ay) * s / steps) for s in range(steps + 1))
                    if deep > 0.6:
                        rock.append((at[k], at[n], deep))
        print('links left through upright faces: %d; through the ground: %d' % (len(walls), len(rock)))
        put(work, 'links.json', json.dumps({'ends': ends, 'walls': [(at[k], at[n]) for k, n in walls],
                                            'rock': rock,
                                            'lost': [at[k] for k in range(len(at)) if k not in seen]}, default=float).encode())
        put(work, 'lost.json', json.dumps({'lost': [points[k][:2] for k in cut], 'left_out': left_out,
                                           'buildings': where}, default=float).encode())
        raise SystemExit('walk only: lost.json written')

    top = max(ground.height(x, z) for x in range(-int(half + land.SKIRT), int(half + land.SKIRT), 6)
              for z in range(-int(half + land.SKIRT), int(half + land.SKIRT), 6))
    top = max([top] + [v[1] for r in geom_records if not r['far'] for v in r['shape'].verts[::7]])
    low = min(-4.0, min(ground.height(x, z) for x in range(-int(half), int(half) + 1, 4)
                        for z in range(-int(half), int(half) + 1, 4)))
    if not edited:                                      # no face inside another, no corner twice: drawn and solid alike
        import skins
        skins.tidy(geom_records)
    entries = layout.get('lamps', []) + own_lamps
    lit = lamp_posts.lights(entries, geom_records, ground, lamp_posts.post_heads(placed))
    add_switches(geom_records, entries, lit)
    phys = [r for r in geom_records if not r['leaf']] + unseen
    index(src, '', geom_records)
    n = len(phys)
    index(src, 'PhysicsGeom', phys, 'CAMPHYS LEVELCAMPHYS NOCP m%d.mesh "EO9999CamBox" coord=0.0 0.0 0.0\n' % n
          + 'NOCP m%d.mesh "EO9998GridEdge" coord=0.0 0.0 0.0\n' % (n + 1))
    reach = half + land.SKIRT + 20
    camera = half - 0.1 if layout.get('backdrop') else reach     # a walled town: the camera stays inside the wall
    put(src, os.path.join('PhysicsGeom', 'm%d.mesh' % n), camera_box(
        'EO9999CamBox', camera, low - 8, top + 30, min(camera, layout['deep'] / 2.0) if layout.get('deep') else None))
    put(src, os.path.join('PhysicsGeom', 'm%d.mesh' % (n + 1)), grid_marker('EO9998GridEdge', half + land.SKIRT + 20, low - 8))

    lamps = []
    cone = 'Direction 0.000000 -1.000000 0.000000  Phi %f  Theta %f  ' % (lamp_posts.PHI, lamp_posts.THETA)
    for x, y, z, reach, colour, power, spot in lit:
        lamps.append('%s %f %f %f  %sRange %f  Color %d %d %d  Intensity %f' % (
            ('Spot' if spot else 'Omni',) + move((x, y, z)) + (cone if spot else '', reach)
            + tuple(c * 257 for c in colour) + (power,)))
    put(src, 'Torch.ini', 'ALIF 2\nCount %d\n' % len(lamps) + ''.join(l + '\n' for l in lamps))
    put(src, 'LevelBuild.cfg', 'ProcessSamples ' + '1 ' * 16 + '\n')
    put(src, os.path.join('Spots', 'Spots.dir'), 'END\n')
    put(src, 'LMInfo', '\n')
    put(src, 'StairEdges', 'END\n')
    put(src, 'VirtualTris', 'END\n')
    put(src, 'grass', 'Grass\nEndGrass\n')
    if len(points) > 65535:     # the compiled level numbers walking points in 16 bits: past that, links wrap round
        raise SystemExit('%s: %d walking points, and a level can number only 65535; make the map smaller or its '
                         'walking grid coarser' % (name, len(points)))
    leaves = door_lines(geom_records)
    at = graph.pos if graph else [(p[0], ground.height(p[0], p[1]), p[1]) for p in points]
    print('long links through doors taken out: %d' % walk.shorten_at_doors(
        at, graph.links if graph else links, leaves, start))
    if graph:
        blockers = walk.door_links(graph.pos, graph.links, leaves)
    else:
        blockers = walk.door_links([(p[0], ground.height(p[0], p[1]), p[1]) for p in points], links, leaves)
    print('working doors: %d, %d of them with no walking link through; glass panes: %d' % (
        len(leaves), len(leaves) - len({i for pairs in blockers.values() for i, frame in pairs if frame == 0}),
        sum(1 for r in geom_records if r.get('glass'))))
    put(src, 'marks.cp', graph.marks((CX, GROUND, CZ), blockers) if graph else
        walk.marks(points, links, ground.height, (CX, GROUND, CZ), blockers))
    put(src, 'LMPInfo', b'')

    if splat:
        put(media, os.path.join(name, 'ground_blend.tga'), images.tga_write(blend_map(layout, placed, half, ground)))
        text = 'Version  1 \n\nKMap  "%s\\ground_blend.tga"\n' % name
        for k, texture in enumerate(layout.get('blend_textures', BLEND)):
            text += 'Layer%d  "%s.tga"\nTiling  %d \n' % (k, texture, round(2 * half / 5.0))
        text += 'MoveScale  0 0 1 1 \n'
        for r in geom_records:
            if r['name'].startswith('EO4999'):
                put(src, r['name'].upper() + '.GROUND', text)
        put(media, os.path.join(name, 'hill_blend.tga'), images.tga_write(hill_blend(ground, seed)))
        text = 'Version  1 \n\nKMap  "%s\\hill_blend.tga"\n' % name
        for k, texture in enumerate(layout.get('hill_textures', HILLS)):
            text += 'Layer%d  "%s.tga"\nTiling  %d \n' % (k, texture, round(2 * (half + land.SKIRT) / 7.0))
        text += 'MoveScale  0 0 1 1 \n'
        for r in geom_records:
            if r['far'] and 'FarHill' in r['name']:
                put(src, r['name'].upper() + '.GROUND', text)

    # where a squad arrives and leaves, for a world-map sector: [{'at': [x, z, y]}] in the game's world
    entries = layout.get('entries', [[0, -half + 4], [half - 4, 0], [0, half - 4], [-half + 4, 0]])
    put(work, 'places.json', json.dumps([list(move((x, ground.height(x, z), z))) for x, z in entries]).encode())
    put(work, 'exits.json', json.dumps([list(move((x, ground.height(x, z), z)))
                                        for x, z in layout.get('exits', entries)]).encode())
    named = {k: list(move((at[0], ground.height(at[0], at[1]) + (at[2] if len(at) > 2 else 0.0), at[1])))  # [x, z(, up)]
             for k, at in layout.get('game', {}).get('places', {}).items()}
    put(work, 'named.json', json.dumps(named).encode())

    # where fighters and patrol routes go, each moved to the nearest walking point that can be got to
    indoors = layout.get('indoors', False)              # the fight is inside: fighters may start under a roof
    open_points = [points[k][:2] for k in seen if k < floor and (indoors or not points[k][3])] \
        or [p[:2] for p in points[:floor]]
    if dense:
        near = walk.reachable(dense[1], min(range(len(dense[0])), key=lambda k: math.dist(dense[0][k][:2], points[start][:2])))
        open_points = [dense[0][k][:2] for k in near if indoors or not dense[0][k][3]]

    def crowded(p):                     # the game may set a fighter down anywhere within the spot's radius
        return world.blocked(p, p, 1.0)

    roomy = [p for p in open_points if not crowded(p)] or open_points

    def snap(at, what):
        best = min(roomy, key=lambda p: math.dist(p, at))
        if math.dist(best, at) > 2.5:
            print('%s at %s moved %.1f m to open, reachable ground' % (what, at, math.dist(best, at)))
        x, z = best if math.dist(best, at) > 0.8 or crowded(at) else at
        return list(move((x, ground.height(x, z), z)))

    battle = layout.get('battle_places', {})
    spots = [[kind, snap(at, kind)] for kind, many in battle.items() for at in many]
    patrols = [[p['name'], [snap(at, p['name']) for at in p['nodes']]] for p in layout.get('patrols', [])]
    put(work, 'spots.json', json.dumps({'spots': spots, 'patrols': patrols}).encode())
    edge = half + 8
    shown = [([r['shape'].verts[i] for i in face], r['texture']) for r in geom_records
             if not r['far'] and not (r['group'] and r['group'][1] > 1)     # upper floors and roofs off: a plan
             for face in r['shape'].faces]
    put(src, 'Minimap.tga', minimap.draw(shown, edge, os.path.join(work, 'textures'),
                                         settings.get('game', GAME)))
    put(src, 'Minimap.ini', 'Move %g %g\r\nSize %d %d \r\n' % (CX, CZ, 2 * edge, 2 * edge))
    print('%s: %d records, %d lamps' % (name, len(geom_records), len(lamps)))


if __name__ == '__main__':
    build(*sys.argv[1:4])
