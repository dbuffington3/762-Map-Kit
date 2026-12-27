"""Turn one of Brigade E5's levels into level compiler source, in place of build.py.

python e5port.py <layout.json> <work dir>

The layout names the E5 level: {"name": "e5_smugoutpost", "e5": "A6_SmugOutPost", "game": {"battle": true}}.
E5 is read from MAPKIT_E5 (default: the Steam folder).  Everything written here is E5's own content: it is for
a player who owns both games, on their own machine, and none of it belongs in a repository.
"""
import collections
import io
import json
import math
import os
import re
import struct
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'scripts')]
import build
import e5open
import e5pack
import e5spots
import gamemodels
import images
import minimap
import settings
import walk

E5 = settings.get('e5', r'C:\Program Files (x86)\Steam\steamapps\common\E5')
GAME = settings.get('game', r'C:\Program Files (x86)\Steam\steamapps\common\7.62 Hard Life')


def mesh(data):
    """(vertices, uvs, faces, texture names, each face's texture number) of one .mesh.bin."""
    _, nv, nt = struct.unpack_from('<BII', data)
    # a vertex is position, a colour in some (32 bytes, not 28), then two sets of texture coordinates;
    # the right size is the one whose triangle list uses every vertex
    for stride in (28, 32):
        at = 9 + nv * stride
        if at + 6 * nt > len(data):
            continue
        index = struct.unpack_from('<%dH' % (3 * nt), data, at)
        if not index or (min(index) == 0 and max(index) == nv - 1):
            break
    else:
        raise ValueError('unknown vertex layout: %d vertices, %d triangles, %d bytes' % (nv, nt, len(data)))
    verts, uvs = [], []
    for k in range(nv):
        x, y, z = struct.unpack_from('<3f', data, 9 + k * stride)
        u, v = struct.unpack_from('<2f', data, 9 + k * stride + stride - 16)    # past the colour, where there is one
        verts.append((x, y, z))
        uvs.append((u if math.isfinite(u) else 0.0, v if math.isfinite(v) else 0.0))   # some panes hold NaN
    faces = [index[k:k + 3] for k in range(0, 3 * nt, 3)]
    names = [m.decode('cp1251') for m in re.findall(rb'MEDIA\\([^\x00]*?\.(?:TGA|DDS|BMP))', data[at:], re.I)]
    at += 6 * nt
    used = struct.unpack_from('<%dI' % nt, data, at) if at + 4 * nt <= len(data) else (0,) * nt
    return verts, uvs, faces, names, [k if k < len(names) else 0 for k in used]


def split(verts, uvs, faces, limit=6000):
    """One object's light map must fit on one page."""
    for start in range(0, len(faces), limit):
        index, v, t, f = {}, [], [], []
        for face in faces[start:start + limit]:
            for i in face:
                if i not in index:
                    index[i] = len(v)
                    v.append(verts[i])
                    t.append(uvs[i])
            f.append(tuple(index[i] for i in face))
        yield v, t, f


def walk_grid(data):
    """E5's marks.cp: (points, links).  Records are 44 bytes (7.62's have one more number), links 6 or more."""
    count = struct.unpack_from('<I', data, 4)[0]
    points = [(struct.unpack_from('<3f', data, 8 + 44 * k), struct.unpack_from('<6f', data, 20 + 44 * k),
               data[48 + 44 * k:52 + 44 * k]) for k in range(count)]
    at = 8 + 44 * count
    if struct.unpack_from('<I', data, at)[0] != count:
        raise ValueError('walk links: unexpected count')
    at += 4
    links = []
    for k in range(count):
        own, many = struct.unpack_from('<HH', data, at)
        at += 4
        if own != k:
            raise ValueError('walk links: point %d out of order' % k)
        near = []
        for _ in range(many):
            other, kind = struct.unpack_from('<HB', data, at)
            if other >= count or kind > 32:
                raise ValueError('walk links: point %d has a link of an unknown form' % k)
            near.append(other)
            # number, how many doors or climbs it has, two bytes each, count of extra items, 0, items, 0
            head = 3 + 2 * kind
            at += head + 3 + 5 * data[at + head]
        links.append(near)
    return points, links


def main_area(links):
    """The largest set of walking points that are all connected."""
    left, best = set(range(len(links))), set()
    while left:
        seen = walk.reachable(links, next(iter(left)))
        left -= seen
        best = max(best, seen, key=len)
    return best


def spread(points, many, start):
    """`many` of the points, as far from each other as they can be."""
    chosen = [min(points, key=lambda p: math.dist(p, start))]
    while len(chosen) < many:
        chosen.append(max(points, key=lambda p: min(math.dist(p, c) for c in chosen)))
    return chosen


def lamp(at, reach, strength, colour=(255, 190, 110)):
    return 'Omni %f %f %f  Range %f  Color %d %d %d  Intensity %f' % (
        tuple(at) + (reach,) + tuple(c * 257 for c in colour) + (strength,))


def e5_lamps(pack):
    """E5's lamps, warmed.  Its wide dim tinted lamps out of doors are its own moonlight and are left out:
    7.62 lights the night itself, and they tinted the whole map."""
    out = []
    if 'TORCH.INI' in pack.entries:
        for line in pack.read('TORCH.INI').decode('cp1251').splitlines():
            w = line.split()
            if not w or w[0] not in ('Omni', 'Spot'):
                continue
            reach, strength = float(w[w.index('Range') + 1]), float(w[w.index('Intensity') + 1])
            if reach >= 16 and strength < 0.6:
                continue
            at = w.index('Color') + 1
            w[at:at + 3] = [str(c * 257) for c in (255, 190, 110)]
            out.append(' '.join(w))
    return out


def main(layout_path, work):
    with open(layout_path, encoding='utf-8') as f:
        layout = json.load(f)
    name = layout['name']
    pack = e5pack.Pack(os.path.join(E5, 'Media.pack', layout['e5']))
    src, media = os.path.join(work, 'src'), os.path.join(work, 'media')
    text = pack.read('INDEX.S3P').decode('cp1251').split('\r\n')

    records, open_group, portals, cache = [], [], 0, {}
    for line in text[1:]:
        line = line.strip()
        if not line:
            continue
        if line in ('GroupStart', 'GroupEnd'):
            records.append(line)
            continue
        found = re.match(r'(.*?)\b(m\d+\.mesh)(?:\s+m\d+\.mesh\.acopy)?\b(.*?)"([^"]*)"\s*coord=(?:\s*-?[\d.]+){3}(.*)', line)
        if not found:
            portals += 1            # portal lines have no mesh; the compiler's source form of them is unknown
            continue
        words, file, middle, title, after = found.groups()         # after: ZBias, the drawing order
        words = re.sub(r'\bSWITCH(\s+-?[\d.]+){3}|\bHasAnimation\b', ' ', words)
        records.append((' '.join(words.split()), file, ' '.join(middle.split()), title, after.strip()))

    pieces, dropped = [], set()
    points, links = walk_grid(pack.read('MARKS.CP'))     # the walking grid, as E5's makers laid it out
    if layout.get('open'):                              # solid blocks become buildings that can be entered
        meshes = [None if isinstance(r, str) else mesh(pack.read(r[1].upper() + '.BIN')) for r in records]
        at = [k for k, m in enumerate(meshes) if m and m[2] and m[3]]
        objs = [{'words': records[k][0], 'verts': meshes[k][0], 'uvs': meshes[k][1], 'faces': meshes[k][2],
                 'texture': meshes[k][3][0].split(chr(92))[-1],
                 'mats': [meshes[k][3][m].split(chr(92))[-1] for m in meshes[k][4]]} for k in at]
        pieces, drop, points, links, report = e5open.open_blocks(objs, points, links)
        dropped = {at[k] for k in drop}
        print(*report, sep='\n')

    index, phys, textures, footprints = [], [], set(), {}
    verts_all, number, triangles = [], 0, []
    standing = []                                       # what one can stand on or bump into
    smallest = {}
    for position, record in enumerate(records):
        found = None if isinstance(record, str) else re.search(r'Building (\d+) INNER', record[0])
        if not found:
            continue
        verts = mesh(pack.read(record[1].upper() + '.BIN'))[0]
        if not verts:
            continue
        footprints.setdefault(int(found.group(1)), []).extend(verts)
        size = sum((max(c) - min(c)) ** 2 for c in zip(*verts))
        if size < smallest.get(found.group(1), (1e18, 0))[0]:
            smallest[found.group(1)] = (size, position)
    keep = {position for _, position in smallest.values()}
    for position, record in enumerate(records):
        if position in dropped:
            continue
        if isinstance(record, str):
            index.append(record)
            phys.append(record)
            continue
        words, file, middle, title, after = record
        verts, uvs, faces, names, used = mesh(pack.read(file.upper() + '.BIN'))
        if not faces or not names:
            continue
        textures.update(names)
        textures.update(re.findall(r'"([^"]+\.(?:tga|dds|bmp))"', middle, re.I))
        verts_all += verts
        if position not in keep and re.search(r'Building \d+ INNER', words):
            words = ' '.join(re.sub(r'\bBuilding \d+|\bINNER\b', '', words).split())
        pieces_of = []                                  # one record for each texture the mesh uses
        for k in sorted(set(used)):
            mine = [face for face, m in zip(faces, used) if m == k]
            pieces_of += [(names[k], part) for part in split(verts, uvs, mine)]
        for part, (material, (v, t, f)) in enumerate(pieces_of):
            label = 'EO%d%s' % (number, re.sub(r'[^\w]', '_', title) + ('_%d' % part if part else ''))
            body = gamemodels._mesh_text(label, v, f, t, material, middle)
            line = ' '.join(x for x in (words, 'm%d.mesh' % number, middle, '"%s"' % label, 'coord=0.0 0.0 0.0', after) if x)
            build.put(src, 'm%d.mesh' % number, body)
            index.append(line)
            if 'PASSABLE' not in words.split():
                build.put(src, os.path.join('PhysicsGeom', 'm%d.mesh' % number), body)
                phys.append(line)
                standing += [[v[i] for i in face] for face in f]
            triangles += [([v[i] for i in face], material) for face in f]
            number += 1

    # the new walls, floors and stairs of the opened buildings, grouped as the kit's own buildings are
    group = None
    for r in build.records(pieces, [], build.assets.geom.Piece())[0] if pieces else []:
        if r['group'] != group:
            if group is not None:
                closed = ['GroupEnd'] + ([] if r['group'][0] == group[0] else ['GroupEnd'])
                index += closed
                phys += closed
            opening = ([] if group and r['group'][0] == group[0] else ['GroupStart']) + ['GroupStart']
            index += opening
            phys += opening
            group = r['group']
        shape, texture = r['shape'], r['texture'] + '.tga'
        textures.add(texture)
        verts_all += shape.verts
        triangles += [([shape.verts[i] for i in face], texture) for face in shape.faces]
        standing += [[shape.verts[i] for i in face] for face in shape.faces]
        body = gamemodels._mesh_text(r['name'], shape.verts, shape.faces, shape.uvs, texture)
        line = '%s m%d.mesh "%s" coord=0.0 0.0 0.0' % (r['words'], number, r['name'])
        build.put(src, 'm%d.mesh' % number, body)
        build.put(src, os.path.join('PhysicsGeom', 'm%d.mesh' % number), body)
        index.append(line)
        phys.append(line)
        number += 1
    if group is not None:
        index += ['GroupEnd', 'GroupEnd']
        phys += ['GroupEnd', 'GroupEnd']

    boxes = {n: (min(p[0] for p in v), min(p[2] for p in v), max(p[0] for p in v), max(p[2] for p in v))
             for n, v in footprints.items()}
    boxes.update({3 + k: (p.footprint[0], p.footprint[1], p.footprint[2], p.footprint[3]) for k, p in enumerate(pieces)})
    out = [struct.pack('<fi', -1.0, len(points))]
    for pos, normals, flags in points:
        inside = next((n for n, (x0, z0, x1, z1) in boxes.items() if x0 < pos[0] < x1 and z0 < pos[2] < z1), 0)
        out.append(struct.pack('<3f6fii', *pos, *normals, inside, -1) + flags)
    out.append(struct.pack('<i', len(points)))
    for k, near in enumerate(links):
        out.append(struct.pack('<ii', k, len(near)))
        out += [struct.pack('<iBiiB', j, 0, 0, 0, 0) for j in near]
    build.put(src, 'marks.cp', b''.join(out))

    # the box the camera stays in, and the speck beyond it (see build.grid_marker)
    xs, zs = [p[0][0] for p in points], [p[0][2] for p in points]
    ys = [p[0][1] for p in points]
    half = max(map(abs, xs + zs)) + 45
    low, high = min(ys) - 10, max(ys) + 55
    far = 1.04 * max(half, max(max(abs(v[0]), abs(v[2])) for v in verts_all))
    box = build.assets.geom.Mesh()
    for axis in range(3):
        for sign in (-1, 1):
            u, v = [k for k in range(3) if k != axis]
            lo, hi = (-half, low, -half), (half, high, half)
            quad = []
            for p, q in ((0, 0), (1, 0), (1, 1), (0, 1)):
                point = [0, 0, 0]
                point[axis] = hi[axis] if sign > 0 else lo[axis]
                point[u], point[v] = (hi if p else lo)[u], (hi if q else lo)[v]
                quad.append(tuple(point))
            inward = [0, 0, 0]
            inward[axis] = -sign
            box.poly(quad, [(0, 0)] * 4, inward)
    speck = build.assets.geom.Mesh()
    speck.poly([(-far, low, -far), (-far + 0.1, low, -far), (-far, low, -far + 0.1)], [(0, 0)] * 3, (0, 1, 0))
    plain = 'ground_dirt_j03.tga'
    for words, label, shape in (('CAMPHYS LEVELCAMPHYS NOCP', 'EO9999CamBox', box), ('NOCP', 'EO9998GridEdge', speck)):
        build.put(src, os.path.join('PhysicsGeom', 'm%d.mesh' % number),
                  gamemodels._mesh_text(label, shape.verts, shape.faces, shape.uvs, plain))
        phys.append('%s m%d.mesh "%s" coord=0.0 0.0 0.0' % (words, number, label))
        number += 1
    for folder, lines in (('', index), ('PhysicsGeom', phys)):
        count = sum(' coord=' in x for x in lines)
        build.put(src, os.path.join(folder, 'index.s3p'), 'Version 3\n%d\n' % count + ''.join(x + '\n' for x in lines))

    lamps = e5_lamps(pack) + [lamp((x, y, z), r, i) for p in pieces for x, y, z, r, i in p.lamps]
    build.put(src, 'Torch.ini', 'ALIF 2\nCount %d\n' % len(lamps) + ''.join(l + '\n' for l in lamps))
    build.put(src, 'LevelBuild.cfg', 'ProcessSamples ' + '1 ' * 16 + '\n')
    build.put(src, os.path.join('Spots', 'Spots.dir'), 'END\n')
    build.put(src, 'LMInfo', '\n')
    build.put(src, 'StairEdges', 'END\n')
    build.put(src, 'VirtualTris', 'END\n')
    build.put(src, 'grass', 'Grass\nEndGrass\n')
    build.put(src, 'LMPInfo', b'')

    # textures 7.62 does not have come from E5's media pack
    with zipfile.ZipFile(os.path.join(GAME, 'Data', 'HardLife.zip')) as z:
        have = {os.path.splitext(n[6:])[0].upper() for n in z.namelist() if n.upper().startswith('MEDIA/')}
    store = e5pack.Pack(os.path.join(E5, 'media1'))
    copied, lost = 0, []
    for texture in sorted({t.upper() for t in textures}):
        stem = os.path.splitext(texture)[0]
        if stem in have:
            continue
        entries = [k for k in ('MEDIA\\%s.TGA' % stem, 'MEDIA\\%s.DDS' % stem) if k in store.entries]
        for key in entries:
            build.put(os.path.join(work, 'textures'), key.split('\\', 1)[1], store.read(key))
        copied += bool(entries)
        if not entries:
            lost.append(texture)

    # where squads arrive and fighters stand: from the walking grid
    area = main_area(links)
    ground = [points[k][0] for k in area if points[k][0][1] < sorted(ys)[len(ys) // 2] + 1.5]
    xz = [(p[0], p[2]) for p in ground]
    at = {(p[0], p[2]): p for p in ground}
    cx, cz = (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2
    edges = [(cx, min(zs)), (max(xs), cz), (cx, max(zs)), (min(xs), cz)]
    ground_of = e5spots.Ground(standing)

    def safe(p, reach):
        return ground_of.place(at[p], reach)

    entries = []
    for edge_at in edges:                               # the nearest spot to each side with room for a squad
        for reach in (3.0, 2.0, 1.2):
            found = next((q for p in sorted(xz, key=lambda p: math.dist(p, edge_at)) if (q := safe(p, reach))), None)
            if found:
                break
        entries.append(list(found or at[min(xz, key=lambda p: math.dist(p, edge_at))]))
    build.put(work, 'places.json', json.dumps(entries).encode())
    build.put(work, 'exits.json', json.dumps(entries).encode())
    build.put(work, 'named.json', b'{}')
    south = sorted(xz, key=lambda p: p[1])[:max(40, len(xz) // 12)]
    rest = [p for p in xz if p[1] > min(zs) + (max(zs) - min(zs)) * 0.4]
    roomy = {p: q for p in xz if (q := safe(p, 1.2))}
    south = [p for p in south if p in roomy] or south
    rest = [p for p in rest if p in roomy] or rest
    spots = [['attack', list(roomy.get(p) or at[p])] for p in spread(south, 4, (cx, min(zs)))]
    chosen = spread(rest, 19, (cx, cz))
    kinds = ['commander'] + ['guard'] * 12 + ['sniper'] * 2 + ['machinegunner'] * 2 + ['defend'] * 2
    spots += [[kind, list(roomy.get(p) or at[p])] for kind, p in zip(kinds, chosen)]
    build.put(work, 'spots.json', json.dumps({'spots': spots, 'patrols': []}).encode())

    # the in-game map picture
    edge = half - 37
    build.put(src, 'Minimap.tga', minimap.draw(triangles, edge, os.path.join(work, 'textures'), GAME))
    build.put(src, 'Minimap.ini', 'Move 0 0\r\nSize %d %d \r\n' % (2 * edge, 2 * edge))
    print('%s: %d records (%d for walking into), %d portal lines left out' % (name, len(index), len(phys), portals))
    print('walking points %d (%d connected), buildings %d, lamps %d' % (len(points), len(area), len(boxes), len(lamps)))
    print('places with room: %d of %d walking points on the ground' % (len(roomy), len(xz)))
    print('textures %d, %d copied from E5, not found: %s' % (len(textures), copied, lost or 'none'))


if __name__ == '__main__':
    main(*sys.argv[1:3])
