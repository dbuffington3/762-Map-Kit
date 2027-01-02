"""Copy objects out of a shipped level (buildings, trees, rocks...) so they can be compiled into a new one.

A shipped level keeps its index.s3p and meshes in matching order: the k-th mesh file named in the index is
the k-th "AMF 3" mesh of _geom.mesh (INDEX.S3P) or _phys.mesh (PHYSICSGEOM\\INDEX.S3P).  Objects are the
records sharing one "EO<number>" name.  The output is game content: for local use only, never for a repo.
"""
import collections
import os, re, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import azp, maps, xmodel

_RECORD = re.compile(r'\s*(.*?)\s*((?:\bm\d+\.mesh(?:\.\d+)?\s+)+)(.*)"([^"]*)"\s*coord=')
_LATE = ('SWITCH', 'GROUND', 'CAMPHYS', 'LEVELCAMPHYS', 'PASSABLE', 'NOPHYS', 'VIRTUAL', 'NOCP',
         'ALWAYS_VISIBLE', 'TREE', 'GRASS', 'ONEBIT', 'VBACK', 'FAR_VBACK', 'LOD', 'THROW')


def _materials(data, m):
    """Texture names of every material; a merged leaf batch has one per face subset."""
    count = struct.unpack_from('<I', data, data.rfind(b'AMF ', 0, m['vo']) + 6)[0]
    p = m['ao'] + (m['ao'] - m['io']) // 6 * 4 + 12
    names = []
    for _ in range(count):
        p += 68
        names.append(data[p + 1:p + 1 + data[p]].decode('cp1251', 'replace'))
        p += 1 + data[p]
    return names


def _crowns(data, records, batches, reach=2.5):
    """The compiler merges every TREE mesh of a map cell into one batch.  Give each leaf cluster back to
    the trunk it touches: {object number: {texture: [triangle of (position, uv)]}}."""
    trunks, cells = {}, {}
    for r in records:
        if 'PLANT_WOOD' in r['mesh']['textures'][0].upper():
            v = vertices(data, r['mesh'])
            trunks.setdefault(r['id'], []).extend(v)
    base = {number: min(p[1] for p in v) for number, v in trunks.items()}
    for number, v in trunks.items():                        # one trunk point per 0.7 cube is plenty
        for p in {tuple(int(c // 0.7) for c in p): p for p in v}.values():
            cells.setdefault(tuple(int(c // reach) for c in p), []).append((p, number))

    def owner(points):
        best, found = reach * reach, None
        for p in points:
            x, y, z = (int(c // reach) for c in p)
            for i in (x - 1, x, x + 1):
                for j in (y - 1, y, y + 1):
                    for k in (z - 1, z, z + 1):
                        for q, number in cells.get((i, j, k), ()):
                            d = sum((p[a] - q[a]) ** 2 for a in range(3))
                            if d < best and p[1] > base[number] + 2:
                                best, found = d, number
        return found

    crowns = {}
    for m in batches:
        names, at = _materials(data, m), _uv_offset(data, m)
        verts, faces = vertices(data, m), triangles(data, m)
        subset = struct.unpack_from('<%dI' % len(faces), data, m['ao'])
        parent = list(range(m['nv']))

        def root(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i
        for a, b, c in faces:
            parent[root(b)] = root(a)
            parent[root(c)] = root(a)
        clusters = {}
        for f, face in enumerate(faces):
            clusters.setdefault(root(face[0]), []).append(f)
        for members in clusters.values():
            corners = [i for f in members for i in faces[f]]
            number = owner([verts[i] for i in corners[::max(1, len(corners) // 4)]])
            if number is None:
                continue
            for f in members:
                corners = [(verts[i], struct.unpack_from('<2f', data, m['vo'] + i * m['stride'] + at))
                           for i in faces[f]]
                crowns.setdefault(number, {}).setdefault(names[subset[f]], []).append(corners)
    return crowns


class Level:
    def __init__(self, base):
        self.points, self.links = control_points(base), walking_links(base)
        a = azp.Azp(base + '.azp')
        self.sides = []                                     # (data, records) for geom then phys
        for entry, suffix in (('INDEX.S3P', '_geom.mesh'), ('PHYSICSGEOM\\INDEX.S3P', '_phys.mesh')):
            text = a.read(next(e for e in a.entries if e[0].upper() == entry)).decode('cp1251', 'replace')
            data = open(base + suffix, 'rb').read()
            meshes = maps.meshes(data)
            records = []
            for line in text.splitlines():
                mo = _RECORD.match(line)
                if not mo:
                    continue
                prefix, files, middle, name = mo.groups()
                own = [next(meshes) for _ in files.split()]     # every file uses up one mesh
                number = re.match(r'(?:DOOR_)?EO(\d+)(.*)', name)
                if number:
                    records.append({'id': int(number.group(1)), 'rest': number.group(2), 'prefix': prefix,
                                    'middle': middle.strip(), 'mesh': own[0]})
                elif records:                                   # curtains are named after their texture
                    building = re.search(r'comp (\d+)', prefix)
                    if building:
                        owner = next((r for r in reversed(records) if building.group(0) in r['prefix']), None)
                        if owner:
                            records.append({'id': owner['id'], 'rest': 'Cloth', 'prefix': prefix,
                                            'middle': middle.strip(), 'mesh': own[0]})
            self.sides.append((data, records))
            if not self.sides[1:]:                          # what the index does not name: leaf batches
                self.crowns = _crowns(data, records, list(meshes))

    def take(self, number, side):
        """The records of one object that survive being moved: no doors, breakables or scripted things."""
        data, records = self.sides[side]
        return data, [r for r in records if r['id'] == number
                      and not re.search(r'\b(DOOR|DESTRUCTIBLE|DO)\b', r['prefix'])]


def vertices(data, m):
    return [struct.unpack_from('<3f', data, m['vo'] + i * m['stride']) for i in range(m['nv'])]


def triangles(data, m):
    index = struct.unpack_from('<%d%s' % ((m['ao'] - m['io']) // (4 if m['wide'] else 2), 'I' if m['wide'] else 'H'),
                               data, m['io'])
    return [index[i:i + 3] for i in range(0, len(index), 3)]


def _uv_offset(data, m):
    """Where the first texture coordinate sits, from the vertex declaration in front of the counts."""
    start = data.rfind(b'AMF ', 0, m['vo'])
    p = start + 6 + 4 * (struct.unpack_from('<I', data, start + 6)[0] + 2)
    while True:
        stream, offset, kind, _, usage, number = struct.unpack_from('<HHBBBB', data, p)
        p += 8
        if stream == 0xFF:
            return None
        if usage == 5 and number == 0 and kind == 1:
            return offset


def x_text(name, data, m, move, listed=''):
    verts = [tuple(v[k] + move[k] for k in range(3)) for v in vertices(data, m)]
    faces = triangles(data, m)
    at = _uv_offset(data, m)
    uvs = [struct.unpack_from('<2f', data, m['vo'] + i * m['stride'] + at) if at is not None else (0, 0)
           for i in range(m['nv'])]
    return _mesh_text(name, verts, faces, uvs, m['textures'][0], listed)


def _mesh_text(name, verts, faces, uvs, material, listed=''):
    texture = material.split('\\')[-1].rsplit('.', 1)[0].lower() + '.tga'
    # a Transparent list only takes effect when its spelling matches the material's exactly
    texture = next((t for t in re.findall(r'"([^"]*)"', listed) if t.lower() == texture), texture)

    def rows(values):
        if not len(values):
            return ';'
        row = '%.6f;' * len(values[0])
        return ',\n'.join([row] * len(values)) % tuple(x for r in values for x in r) + ';'
    polys = ',\n'.join(['3;%d,%d,%d;' % tuple(f) for f in faces]) + ';'
    return '\n'.join([
        'xof 0302txt 0032', '',
        'Mesh %s {' % name, '%d;' % len(verts), rows(verts), '%d;' % len(faces), polys,
        ' MeshNormals {', '%d;' % len(verts), rows(xmodel.normals(verts, faces)), '%d;' % len(faces), polys, ' }',
        ' MeshTextureCoords {', '%d;' % len(uvs), rows(uvs), ' }',
        ' MeshMaterialList {', '1;', '%d;' % len(faces), ',\n'.join('0' for _ in faces) + ';',
        '  Material {', '1;1;1;1;;', '10;', '0;0;0;;', '0;0;0;;',
        '   TextureFilename { "%s"; }' % texture, '  }', ' }', '}', ''])


def _prefix(old, building, inner=None):
    """inner: keep the "Building n INNER" mark (rooms you can see into) under this new number."""
    old = re.sub(r'\bSWITCH( -?[\d.]+){3}', '', old)
    if inner is not None:
        old = re.sub(r'\bBuilding \d+', 'Building %d' % inner, old)
    else:
        old = re.sub(r'\bBuilding \d+|\bINNER\b', '', old)
    words = re.sub(r'\bAnimatedMesh \d+( \.\d+)*|\bHasAnimation\b|\bSHARED\b', '', old).split()
    if building is not None:
        words[1] = str(building)                            # "comp <building> level <floor>"
    at = next((i for i, w in enumerate(words) if w in _LATE), len(words))
    words.insert(at, 'SELF_ILLUMINATION')
    return ' '.join(words)


def draw_always(rooms):
    """Parts tagged "Building n INNER" are drawn only with the camera or a merc inside.  Untag all but the
    smallest of them, so interiors show from outside and the game still knows the building."""
    geom = rooms[0]
    marked = [i for i, r in enumerate(geom) if 'INNER' in r['prefix']]
    if not marked:
        return rooms
    def size(i):
        v = [tuple(map(float, m)) for m in re.findall(r'^(-?[\d.]+);(-?[\d.]+);(-?[\d.]+);', geom[i]['mesh'], re.M)]
        spans = [max(c) - min(c) for c in zip(*v)] if v else [1e9]
        return sum(x * x for x in spans)
    keep = geom[min(marked, key=size)]['name']
    for records in rooms[:2]:
        for r in records:
            if r['name'] != keep:
                r['prefix'] = ' '.join(re.sub(r'\bBuilding \d+|\bINNER\b', '', r['prefix']).split())
    return rooms


def place(level, placements, ground, first_id=1000, first_building=0, inner=None, moves=None):
    """placements: [(object number, x, z)] -- the object's centre goes there.

    Returns ([geom records], [phys records], [solid triangles]).  A record is a dict with
    'group' (None, or (building, floor)), 'prefix', 'middle', 'name' and 'mesh' (.x text)."""
    out, solid = ([], []), []
    building = first_building
    for new_id, (number, x, z) in enumerate(placements, first_id):
        data, records = level.take(number, 0)
        if not records:
            raise ValueError('object %d has nothing to copy' % number)
        points = [v for r in records for v in vertices(data, r['mesh'])]
        lo = [min(p[k] for p in points) for k in range(3)]
        hi = [max(p[k] for p in points) for k in range(3)]
        is_building = any(r['prefix'].startswith('comp') for r in records)
        # buildings carry their own floor slab: line up the ground their walking points stand on
        around = [p[0][1] for p in level.points if lo[0] - 2 < p[0][0] < hi[0] + 2 and lo[2] - 2 < p[0][2] < hi[2] + 2]
        if is_building and around:
            dy = ground - collections.Counter(round(y, 1) for y in around).most_common(1)[0][0]
        else:
            dy = 0.0 if is_building else ground - lo[1] - 0.1
        move = (x - (lo[0] + hi[0]) / 2, dy, z - (lo[2] + hi[2]) / 2)
        if moves is not None:
            moves[number] = (move, lo, hi, is_building)
        for side in (0, 1):
            data, records = level.take(number, side)
            for r in records:
                floor = re.match(r'comp \d+ level (\d+)', r['prefix'])
                name = 'EO%d%s' % (new_id, r['rest'])
                out[side].append({'group': (building, int(floor.group(1))) if floor else None,
                                  'prefix': _prefix(r['prefix'], building if floor else None, inner),
                                  'middle': r['middle'], 'name': name,
                                  'mesh': x_text(name.replace('.', '_'), data, r['mesh'], move, r['middle'])})
                if side and not re.search('LEAVES|LEAF|GRASS', r['mesh']['textures'][0].upper()):
                    v = [tuple(p[k] + move[k] for k in range(3)) for p in vertices(data, r['mesh'])]
                    solid += [tuple(v[i] for i in f) for f in triangles(data, r['mesh'])]
        for n, (material, faces) in enumerate(sorted(level.crowns.get(number, {}).items())):
            corners = [c for face in faces for c in face]
            name = 'EO%dLeaves%d' % (new_id, n)
            out[0].append({'group': None, 'prefix': 'SELF_ILLUMINATION TREE', 'middle': '', 'name': name,
                           'mesh': _mesh_text(name, [tuple(p[k] + move[k] for k in range(3)) for p, _ in corners],
                                              [(i, i + 1, i + 2) for i in range(0, len(corners), 3)],
                                              [uv for _, uv in corners], material)})
        building += is_building
    return out[0], out[1], solid


def control_points(base):
    """[(position, the 28 bytes after it, name or None, 4 flag bytes)] of a shipped level's walking points.
    The 28 bytes are two normals (which walls a point stands against: corners, cover), safe, physSafe and
    building id."""
    m = azp.Azp(base + '.azp').read('MARKS.CP')
    o = 7 if m[:4] == b'ACPF' else 0
    count, = struct.unpack_from('<i', m, o + 4)
    o += 8
    out = []
    for _ in range(count):
        position = struct.unpack_from('<3f', m, o)
        kept = m[o + 12:o + 40]
        link, = struct.unpack_from('<i', m, o + 40)
        o += 44
        name = None
        if link != -1:
            n, = struct.unpack_from('<i', m, o)
            name, o = m[o + 4:o + 4 + n], o + 4 + n
        out.append((position, kept, name, m[o:o + 4]))
        o += 4
    return out


def graft(level, moved, margin, inner=None):
    """The shipped walking points around one placed object, with their wall directions and links.

    moved: what place() reported for it.  Returns (rectangle they replace, [(position, normals, building
    number, flags)], {index: [(index, link flag)]})."""
    move, lo, hi, _ = moved
    rect = (lo[0] - margin, lo[2] - margin, hi[0] + margin, hi[2] + margin)
    chosen = [i for i, p in enumerate(level.points)
              if rect[0] <= p[0][0] <= rect[2] and rect[1] <= p[0][2] <= rect[3] and p[0][1] < hi[1] + 1]
    new = {old: k for k, old in enumerate(chosen)}
    points = []
    for i in chosen:
        position, kept, _, flags = level.points[i]
        indoors = struct.unpack('<i', kept[24:28])[0] > 0
        points.append((tuple(position[k] + move[k] for k in range(3)), kept[:24],
                       inner if inner is not None and indoors else 0, flags))
    links = {new[i]: [(new[j], flag) for j, flag in level.links.get(i, []) if j in new] for i in chosen}
    moved_rect = (rect[0] + move[0], rect[1] + move[2], rect[2] + move[0], rect[3] + move[2])
    return moved_rect, points, links


def walking_links(base):
    """{point: [(neighbour, flag)]} of a shipped level (door blockers and visibility records are skipped)."""
    m = azp.Azp(base + '.azp').read('MARKS.CP')
    o = 7 if m[:4] == b'ACPF' else 0
    count, = struct.unpack_from('<i', m, o + 4)
    o += 8
    for _ in range(count):
        link, = struct.unpack_from('<i', m, o + 40)
        o += 44 + (0 if link == -1 else 4 + struct.unpack_from('<i', m, o + 44)[0]) + 4
    groups, = struct.unpack_from('<i', m, o)
    o += 4
    out = {}
    for _ in range(groups):
        src, n = struct.unpack_from('<HH', m, o)
        o += 4
        for _ in range(n):
            dst, blockers = struct.unpack_from('<HB', m, o)
            o += 3 + 4 * blockers
            visible, = struct.unpack_from('<H', m, o)
            o += 2 + 5 * visible
            out.setdefault(src, []).append((dst, m[o]))
            o += 1
    return out
