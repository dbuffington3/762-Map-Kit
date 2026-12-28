"""A map's geometry as a .glb file that Blender (or any 3D editor) opens, and back into a level.

save() writes <name>.glb and <name>.mesh.json beside it.  load() reads an edited pair back into the records
build.py packs.  One object per record; the material's name is the game texture it uses, so to retexture
something give it a material named after another game texture.  Metres, map middle at the origin, +Y up and
north towards -Z in the file (Blender shows this as Z up, north towards +Y).

A MeshWorld answers the walking-grid questions from the edited triangles instead of from the layout.
"""
import json
import math
import re
import struct

import numpy as np

import geom
import walk

GROUND = 'EO4999'                       # names of the records that are the walkable ground
_SUFFIX = re.compile(r'\.\d{3}$')       # what Blender adds to a duplicate's name


def sidecar(path):
    return path[:-4] + '.mesh.json' if path.lower().endswith('.glb') else path + '.mesh.json'


# ------------------------------------------------------------------------------------------- writing
def _about(r):
    """What the .glb itself does not hold.  A door's open frame is kept here: move a door in an editor and it has to
    be moved in here as well."""
    out = {k: r[k] for k in ('words', 'group', 'far', 'leaf', 'texture')}
    if 'open' in r:
        out.update(swing=r['swing'], open=[r['open'].verts, r['open'].uvs, r['open'].faces])
    if r.get('glass'):
        out['glass'] = True
    return out


def save(path, records, doors):
    """records: dicts with name, words, group, far, leaf, texture and shape (a geom.Mesh, map coordinates)."""
    blob, views, accessors, meshes, nodes, materials = bytearray(), [], [], [], [], {}

    def put(array, kind, component, target, bounds=False):
        while len(blob) % 4:
            blob.append(0)
        views.append({'buffer': 0, 'byteOffset': len(blob), 'byteLength': array.nbytes, 'target': target})
        blob.extend(array.tobytes())
        entry = {'bufferView': len(views) - 1, 'componentType': component, 'count': len(array), 'type': kind}
        if bounds:
            entry['min'], entry['max'] = array.min(axis=0).tolist(), array.max(axis=0).tolist()
        accessors.append(entry)
        return len(accessors) - 1

    for r in records:
        shape = r['shape']
        points = np.array(shape.verts, '<f4') * np.array((1, 1, -1), '<f4')          # mirrored: north is -Z
        faces = np.array(shape.faces, '<u4')[:, ::-1]                                 # so the winding turns too
        key = (r['texture'], r['leaf'])
        if key not in materials:
            materials[key] = len(materials)
        primitive = {'attributes': {'POSITION': put(points, 'VEC3', 5126, 34962, True),
                                    'TEXCOORD_0': put(np.array(shape.uvs, '<f4'), 'VEC2', 5126, 34962)},
                     'indices': put(np.ascontiguousarray(faces).reshape(-1), 'SCALAR', 5125, 34963),
                     'material': materials[key]}
        meshes.append({'name': r['name'], 'primitives': [primitive]})
        nodes.append({'name': r['name'], 'mesh': len(meshes) - 1})

    colours = (('LEAVES', (.1, .3, .08)), ('PLANT', (.1, .3, .08)), ('GRASS', (.2, .32, .1)), ('GROUND', (.3, .22, .12)),
               ('WOOD', (.25, .14, .06)), ('STONE', (.3, .3, .3)))

    def material(texture, leaf):
        colour = next((c for k, c in colours if k in texture.upper()), (.4, .37, .32))
        out = {'name': texture, 'doubleSided': leaf,
               'pbrMetallicRoughness': {'baseColorFactor': list(colour) + [1], 'metallicFactor': 0}}
        if leaf:
            out['alphaMode'] = 'MASK'
        return out

    text = json.dumps({'asset': {'version': '2.0', 'generator': '762-Map-Kit'}, 'scene': 0,
                       'scenes': [{'nodes': list(range(len(nodes)))}], 'nodes': nodes, 'meshes': meshes,
                       'materials': [material(*k) for k in materials], 'accessors': accessors, 'bufferViews': views,
                       'buffers': [{'byteLength': len(blob)}]}, separators=(',', ':')).encode()
    text += b' ' * (-len(text) % 4)
    blob += bytes(-len(blob) % 4)
    with open(path, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, 28 + len(text) + len(blob)))
        f.write(struct.pack('<I4s', len(text), b'JSON') + text + struct.pack('<I4s', len(blob), b'BIN\0') + blob)
    with open(sidecar(path), 'w', encoding='utf-8') as f:
        json.dump({'records': {r['name']: _about(r) for r in records}, 'doors': [list(d) for d in doors]},
                  f, separators=(',', ':'))


# ------------------------------------------------------------------------------------------- reading
_DTYPE = {5120: 'i1', 5121: 'u1', 5122: '<i2', 5123: '<u2', 5125: '<u4', 5126: '<f4'}
_WIDTH = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}


def _matrix(node):
    if 'matrix' in node:
        return np.array(node['matrix'], float).reshape(4, 4).T
    x, y, z, w = node.get('rotation', (0, 0, 0, 1))
    turned = np.array(((1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
                       (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
                       (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y))))
    out = np.eye(4)
    out[:3, :3] = turned * np.array(node.get('scale', (1, 1, 1)), float)
    out[:3, 3] = node.get('translation', (0, 0, 0))
    return out


def load(path):
    """(records, doors) from a .glb and its .mesh.json."""
    with open(path, 'rb') as f:
        data = f.read()
    if data[:4] != b'glTF':
        raise SystemExit('%s is not a .glb file (in Blender choose the format "glTF Binary")' % path)
    size = struct.unpack_from('<I', data, 12)[0]
    doc = json.loads(data[20:20 + size])
    blob = data[28 + size:]
    if 'KHR_draco_mesh_compression' in doc.get('extensionsRequired', []):
        raise SystemExit('%s is Draco compressed: export it again without compression' % path)
    with open(sidecar(path), encoding='utf-8') as f:
        known = json.load(f)

    def read(number):
        a = doc['accessors'][number]
        view = doc['bufferViews'][a['bufferView']]
        kind, width = np.dtype(_DTYPE[a['componentType']]), _WIDTH[a['type']]
        start = view.get('byteOffset', 0) + a.get('byteOffset', 0)
        stride = view.get('byteStride', kind.itemsize * width)
        raw = np.frombuffer(blob, np.uint8, stride * (a['count'] - 1) + kind.itemsize * width, start)
        at = np.arange(a['count'])[:, None] * stride + np.arange(kind.itemsize * width)
        return raw[at].view(kind).reshape(a['count'], width)

    records, names, added = [], set(), [0]

    def walk_nodes(number, parent):
        node = doc['nodes'][number]
        here = parent @ _matrix(node)
        if 'mesh' in node:
            title = node.get('name', 'object')
            title = title if title in known['records'] else _SUFFIX.sub('', title)
            for primitive in doc['meshes'][node['mesh']]['primitives']:
                if primitive.get('mode', 4) != 4:
                    continue
                material = doc['materials'][primitive['material']] if 'material' in primitive else {}
                texture = _SUFFIX.sub('', material.get('name', 'ground_dirt_j03'))
                points = read(primitive['attributes']['POSITION']).astype(float)
                points = points @ here[:3, :3].T + here[:3, 3]
                points[:, 2] *= -1
                uvs = (read(primitive['attributes']['TEXCOORD_0']) if 'TEXCOORD_0' in primitive['attributes']
                       else points[:, (0, 2)] / 2.5)
                index = (read(primitive['indices']).reshape(-1) if 'indices' in primitive
                         else np.arange(len(points))).reshape(-1, 3)
                if np.linalg.det(here[:3, :3]) > 0:                    # an object mirrored in the editor
                    index = index[:, ::-1]
                info = known['records'].get(title)
                name = title
                if info is None:                                       # something new was added
                    leaf = material.get('alphaMode', 'OPAQUE') != 'OPAQUE'
                    info = {'words': 'SELF_ILLUMINATION TREE ONEBIT' if leaf else '', 'group': None, 'far': False,
                            'leaf': leaf}
                    added[0] += 1
                    name = 'EO7000User%d' % added[0]
                base, n = name, 1
                while name in names:
                    n += 1
                    name = '%s_%d' % (base, n)
                names.add(name)
                shape = geom.Mesh()
                shape.verts = [tuple(p) for p in points.tolist()]
                shape.uvs = [tuple(t) for t in np.asarray(uvs, float).tolist()]
                shape.faces = [tuple(f) for f in index.tolist()]
                records.append({'name': name, 'words': info['words'], 'far': info['far'], 'leaf': info['leaf'],
                                'group': tuple(info['group']) if info['group'] else None, 'texture': texture,
                                'shape': shape})
                if info.get('glass'):
                    records[-1]['glass'] = True
                if 'open' in info:
                    opened = geom.Mesh()
                    opened.verts, opened.uvs, opened.faces = ([tuple(v) for v in part] for part in info['open'])
                    records[-1].update(open=opened, swing=info['swing'])
        for child in node.get('children', []):
            walk_nodes(child, here)

    for root in doc['scenes'][doc.get('scene', 0)]['nodes']:
        walk_nodes(root, np.eye(4))
    records.sort(key=lambda r: (r['group'] is not None, r['group'] or (0, 0)))
    return records, known['doors']


# ------------------------------------------------------------------------- walking over edited geometry
def _sample(records, step):
    """Points spread over every triangle of the records, about `step` apart."""
    out = []
    for r in records:
        v = np.array(r['shape'].verts, float)
        tri = v[np.array(r['shape'].faces, int)]
        edge = np.max(np.linalg.norm(tri - np.roll(tri, 1, axis=1), axis=2), axis=1)
        many = np.clip(np.ceil(edge / step).astype(int), 1, 400)
        for n in np.unique(many):
            i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1))
            keep = i + j <= n
            a, b = i[keep] / n, j[keep] / n
            w = np.column_stack((1 - a - b, a, b))
            out.append(np.einsum('pk,tkd->tpd', w, tri[many == n]).reshape(-1, 3))
    return np.concatenate(out) if out else np.zeros((0, 3))


class MeshWorld(walk.World):
    """walk.World for edited geometry: ground heights from the ground records, obstacles from the rest."""
    CELL, FINE = 0.5, 0.1

    def __init__(self, records, half):
        super().__init__(None, [])
        self.half = half
        n = int(2 * half / self.CELL) + 1
        ground = _sample([r for r in records if r['name'].startswith(GROUND)], self.CELL / 2)
        if not len(ground):
            raise SystemExit('the mesh has no ground left: keep the names of the objects starting with %s' % GROUND)
        grid = np.full((n, n), -np.inf)
        at = np.round((ground[:, (0, 2)] + half) / self.CELL).astype(int)
        ok = np.all((at >= 0) & (at < n), axis=1)
        np.maximum.at(grid, (at[ok, 0], at[ok, 1]), ground[ok, 1])
        if not np.isfinite(grid).all():
            print('warning: the ground has holes; they are treated as flat')
            grid[~np.isfinite(grid)] = 0.0
        self.grid = grid
        self.height = self._height
        solid = [r for r in records if not r['leaf'] and not r['name'].startswith(GROUND) and 'Far' not in r['name'] and 'INNER' not in r['words']
                 and not (r['group'] and r['group'][1] > 1)]
        points = _sample(solid, self.FINE * 0.75)
        self.taken = set()
        if len(points):
            heights = self._heights(points[:, 0], points[:, 2])
            body = (points[:, 1] > heights + 0.45) & (points[:, 1] < heights + 1.7)
            cells = np.floor(points[body][:, (0, 2)] / self.FINE).astype(int)
            self.taken = set(map(tuple, cells.tolist()))

    def _heights(self, x, z):
        n = len(self.grid)
        u = np.clip((x + self.half) / self.CELL, 0, n - 1.001)
        v = np.clip((z + self.half) / self.CELL, 0, n - 1.001)
        i, j = u.astype(int), v.astype(int)
        fu, fv = u - i, v - j
        g = self.grid
        return ((g[i, j] * (1 - fu) + g[i + 1, j] * fu) * (1 - fv) + (g[i, j + 1] * (1 - fu) + g[i + 1, j + 1] * fu) * fv)

    def _height(self, x, z):
        n = len(self.grid)
        u = min(max((x + self.half) / self.CELL, 0.0), n - 1.001)
        v = min(max((z + self.half) / self.CELL, 0.0), n - 1.001)
        i, j = int(u), int(v)
        fu, fv = u - i, v - j
        g = self.grid
        return float((g[i, j] * (1 - fu) + g[i + 1, j] * fu) * (1 - fv) + (g[i, j + 1] * (1 - fu) + g[i + 1, j + 1] * fu) * fv)

    def blocked(self, a, b, gap):
        steps = max(1, int(math.dist(a, b) / 0.1))
        reach = int(math.ceil(gap / self.FINE))
        for k in range(steps + 1):
            t = k / steps
            x, z = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            i, j = math.floor(x / self.FINE), math.floor(z / self.FINE)
            for di in range(-reach, reach + 1):
                for dj in range(-reach, reach + 1):
                    if (i + di, j + dj) in self.taken and math.hypot(
                            (i + di + 0.5) * self.FINE - x, (j + dj + 0.5) * self.FINE - z) <= gap + self.FINE / 2:
                        return True
        return False
