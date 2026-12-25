"""Measure the shipped levels: sizes, textures, ground layers, lights, border shape.

python measure.py <game dir> <out.json>      reads the game only; the output holds numbers and texture names
"""
import collections, glob, json, math, os, re, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts'))
import azp, maps, gamemodels


def area(a, b, c):
    u = [b[k] - a[k] for k in range(3)]
    v = [c[k] - a[k] for k in range(3)]
    n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    return math.sqrt(sum(x * x for x in n)) / 2


def short(path):
    return path.split('\\')[-1].rsplit('.', 1)[0].lower()


def level(base):
    a = azp.Azp(base + '.azp')
    names = {e[0].upper(): e for e in a.entries}
    text = lambda n: a.read(names[n]).decode('cp1251', 'replace') if n in names else ''
    out = {'textures': collections.defaultdict(lambda: [0.0, 0, []]), 'ground': [], 'lights': []}
    for side, suffix in (('geom', '_geom.mesh'), ('phys', '_phys.mesh')):
        data = open(base + suffix, 'rb').read()
        lo, hi, tris, count = [1e9] * 3, [-1e9] * 3, 0, 0
        for m in maps.meshes(data):
            v = gamemodels.vertices(data, m)
            f = gamemodels.triangles(data, m)
            tris += len(f)
            count += 1
            for k in range(3):
                lo[k] = min(lo[k], min(p[k] for p in v))
                hi[k] = max(hi[k], max(p[k] for p in v))
            if side == 'phys' or not m['textures']:
                continue
            t = out['textures'][short(m['textures'][0])]
            at = gamemodels._uv_offset(data, m)
            whole = 0.0
            step = max(1, len(f) // 200)
            for i, face in enumerate(f):
                s = area(*[v[j] for j in face])
                whole += s
                if at is not None and i % step == 0 and s > 0.05:
                    uv = [struct.unpack_from('<2f', data, m['vo'] + j * m['stride'] + at) for j in face]
                    ua = abs((uv[1][0] - uv[0][0]) * (uv[2][1] - uv[0][1]) - (uv[2][0] - uv[0][0]) * (uv[1][1] - uv[0][1])) / 2
                    if ua > 1e-7:
                        t[2].append(math.sqrt(s / ua))
            t[0] += whole
            t[1] += len(f)
        out[side] = {'meshes': count, 'triangles': tris, 'lo': [round(x, 1) for x in lo], 'hi': [round(x, 1) for x in hi]}
    for t in out['textures'].values():
        t[0] = round(t[0])
        t[2] = round(sorted(t[2])[len(t[2]) // 2], 1) if t[2] else 0
    for n in names:
        if n.endswith('.GROUND'):
            g = text(n)
            out['ground'].append({'object': n[:-7], 'layers': re.findall(r'Layer\d\s+"([^"]+)"\s+Tiling\s+(\d+)', g)})
    for l in text('TORCH.INI').splitlines():
        w = l.split()
        if not w or w[0] not in ('Omni', 'Spot', 'Direct'):
            continue
        rng = re.search(r'Range ([\d.]+)', l)
        col = re.search(r'Color ([\d.]+) ([\d.]+) ([\d.]+)', l)
        inten = re.search(r'Intensity ([\d.]+)', l)
        out['lights'].append([w[0], float(rng.group(1)) if rng else 0,
                              [round(float(c) / 257) for c in col.groups()] if col else None,
                              float(inten.group(1)) if inten else 0])
    index = text('INDEX.S3P')
    out['buildings'] = len(set(re.findall(r'comp (\d+) level', index)))
    out['flags'] = {k: len(re.findall(r'\b%s\b' % k, index)) for k in
                    ('DOOR', 'WINDOW', 'DESTRUCTIBLE', 'TREE', 'VBACK', 'FAR_VBACK', 'SELF_ILLUMINATION', 'LOD', 'Ladder', 'Stair')}
    out['objects'] = len(set(re.findall(r'"(?:DOOR_)?EO(\d+)', index)))
    m = a.read(names['MARKS.CP'])
    out['walk_points'] = struct.unpack_from('<i', m, (7 if m[:4] == b'ACPF' else 0) + 4)[0]
    pts = [p[0] for p in gamemodels.control_points(base)]
    out['walk_box'] = [[round(min(p[k] for p in pts), 1), round(max(p[k] for p in pts), 1)] for k in range(3)]
    return out


if __name__ == '__main__':
    packs = os.path.join(sys.argv[1], 'Data', 'Media.pack')
    result = {}
    for p in sorted(glob.glob(os.path.join(packs, '*.azp'))):
        name = os.path.basename(p)[:-4]
        if name.startswith('mapkit'):
            continue
        try:
            result[name] = level(p[:-4])
        except Exception as e:
            print(name, 'FAILED', repr(e))
            continue
        r = result[name]
        print(name, r['geom']['triangles'], 'tris', r['buildings'], 'bld', len(r['lights']), 'lights', flush=True)
    json.dump(result, open(sys.argv[2], 'w'), separators=(',', ':'))
    print(len(result), 'levels')
