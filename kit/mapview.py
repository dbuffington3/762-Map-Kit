"""Draw a level from above, and read its walking points.  The drawing is the one in 762-Item-Editor."""
import array
import math
import re
import struct
import zlib

FOLIAGE = re.compile(r'PLANT_LEA|BACKTREE|PLANT_GRASS|LEAVES')

_ELEMENT = {0: 4, 1: 8, 2: 12, 3: 16, 4: 4, 5: 4, 6: 4, 7: 8, 8: 4, 9: 4, 10: 8, 11: 4, 12: 8, 15: 4, 16: 8}
_COLOURS = [('WATER', (60, 110, 190)), ('LEAVES', (45, 105, 45)), ('PALM', (45, 105, 45)), ('TREE', (70, 100, 50)),
            ('GRASS', (105, 140, 70)), ('GROUND', (160, 135, 95)), ('BEACH', (205, 190, 140)),
            ('ROAD', (125, 115, 100)), ('ASPHALT', (95, 95, 100)), ('WOOD', (150, 105, 60)),
            ('STONE', (150, 150, 150)), ('WALL', (185, 175, 160)), ('METAL', (110, 135, 150)), ('ROOF', (150, 80, 70))]


def meshes(data):
    """The 'AMF 3' meshes packed one after another in a .mesh file."""
    o = data.find(b'AMF ')
    while o >= 0:
        n = struct.unpack_from('<I', data, o + 6)[0]
        if n > 64:
            raise ValueError('unrecognised mesh file')
        p = o + 6 + 4 * (n + 2)
        stride = 0
        while True:
            stream, offset, kind = struct.unpack_from('<HHB', data, p)
            p += 8
            if stream == 0xFF:
                break
            stride = max(stride, offset + _ELEMENT[kind])
        nv, nf = struct.unpack_from('<II', data, p)
        vo = p + 8
        io = vo + nv * stride
        wide = nv > 65535
        ao = io + nf * 3 * (4 if wide else 2)
        p = ao + nf * 4
        _, _, nm = struct.unpack_from('<III', data, p)
        p += 12
        if nm > 256:
            raise ValueError('unrecognised mesh file')
        textures = []
        for _ in range(nm):
            p += 68
            length = data[p]
            textures.append(data[p + 1:p + 1 + length].decode('cp1251', 'replace'))
            p += 1 + length
        yield {'nv': nv, 'vo': vo, 'io': io, 'ao': ao, 'stride': stride, 'wide': wide,
               'textures': textures, 'bbox': struct.unpack_from('<6f', data, p)}
        o = data.find(b'AMF ', p + 24)


def surfaces(geometry, points, skip=FOLIAGE):
    """For each (x, z): the heights of every surface straight above or below it."""
    out = [[] for _ in points]
    for m in meshes(geometry):
        bb = m['bbox']
        inside = [i for i, (x, z) in enumerate(points) if bb[0] <= x <= bb[3] and bb[2] <= z <= bb[5]]
        name = (m['textures'][0] if m['textures'] else '').upper().split('\\')[-1]
        if not inside or bb[3] - bb[0] > 900 or skip.search(name):
            continue
        verts = [struct.unpack_from('<3f', geometry, m['vo'] + i * m['stride']) for i in range(m['nv'])]
        index = array.array('I' if m['wide'] else 'H', geometry[m['io']:m['ao']])
        for k in range(0, len(index), 3):
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = (verts[index[k + j]] for j in range(3))
            den = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz)
            if -1e-9 < den < 1e-9:
                continue
            for i in inside:
                x, z = points[i]
                u = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / den
                v = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / den
                if u >= -0.001 and v >= -0.001 and 1 - u - v >= -0.001:
                    out[i].append(u * ay + v * by + (1 - u - v) * cy)
    return out


def nav_points(data):
    """[(x, y, z)] of the path finding corner points in marks.cp."""
    o = 7 if data[:4] == b'ACPF' else 0
    _, count = struct.unpack_from('<fI', data, o)
    o += 8
    out = []
    for _ in range(count):
        out.append(struct.unpack_from('<3f', data, o))
        ref = struct.unpack_from('<i', data, o + 40)[0]
        o += 44
        if ref != -1:
            o += 4 + struct.unpack_from('<I', data, o)[0]
        o += 4
    return out


def render(geometry, box, width=1100, skip=None):
    """Top-down, shaded picture of the meshes inside box=(x0, x1, z0, z1). North (+Z) is up."""
    x0, x1, z0, z1 = box
    s = width / max(x1 - x0, z1 - z0)
    w, h = max(1, int((x1 - x0) * s)), max(1, int((z1 - z0) * s))
    img = bytearray(b'\x18\x18\x1a\xff' * (w * h))
    top = array.array('f', [-1e9]) * (w * h)
    ceiling = 60.0
    for m in meshes(geometry):
        bb = m['bbox']
        if bb[3] < x0 or bb[0] > x1 or bb[5] < z0 or bb[2] > z1 or bb[3] - bb[0] > 900:     # outside, or the sky
            continue
        stride, vo = m['stride'], m['vo']
        verts = [struct.unpack_from('<3f', geometry, vo + i * stride) for i in range(m['nv'])]
        flat = [((v[0] - x0) * s, (z1 - v[2]) * s, v[1]) for v in verts]
        index = array.array('I' if m['wide'] else 'H', geometry[m['io']:m['ao']])
        name = (m['textures'][0] if m['textures'] else '').upper().split('\\')[-1]
        if skip and skip.search(name):
            continue
        colour = next((c for k, c in _COLOURS if k in name), (170, 160, 140))
        for k in range(0, len(index), 3):
            a, b, c = index[k], index[k + 1], index[k + 2]
            (ax, ay, ah), (bx, by, bh), (cx, cy, ch) = flat[a], flat[b], flat[c]
            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if -1e-9 < den < 1e-9:
                continue
            left, right = max(0, int(min(ax, bx, cx))), min(w - 1, int(max(ax, bx, cx)) + 1)
            upper, lower = max(0, int(min(ay, by, cy))), min(h - 1, int(max(ay, by, cy)) + 1)
            if left > right or upper > lower:
                continue
            p, q, r = verts[a], verts[b], verts[c]
            e0, e1, e2 = q[0] - p[0], q[1] - p[1], q[2] - p[2]
            f0, f1, f2 = r[0] - p[0], r[1] - p[1], r[2] - p[2]
            nx, ny, nz = e1 * f2 - e2 * f1, e2 * f0 - e0 * f2, e0 * f1 - e1 * f0
            light = 0.45 + 0.6 * abs((nx * -0.4 + ny * 0.8 + nz * 0.45) / (math.sqrt(nx * nx + ny * ny + nz * nz) or 1))
            pixel = bytes(min(255, int(v * light)) for v in colour) + b'\xff'
            for y in range(upper, lower + 1):
                py = y + 0.5
                for x in range(left, right + 1):
                    px = x + 0.5
                    u = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / den
                    v = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) / den
                    t = 1 - u - v
                    if u < -0.001 or v < -0.001 or t < -0.001:
                        continue
                    height = u * ah + v * bh + t * ch
                    i = y * w + x
                    if top[i] < height < ceiling:
                        top[i] = height
                        img[4 * i:4 * i + 4] = pixel
    return (w, h, img), {'x0': x0, 'z1': z1, 'scale': s}


def png(width, height, rgba):
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    rows = b''.join(b'\x00' + bytes(rgba[y * width * 4:(y + 1) * width * 4]) for y in range(height))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(rows, 6)) + chunk(b'IEND', b''))
