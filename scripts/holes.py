"""Look for holes in the town's ground: draw the terrain alone from several angles, one-sided faces only.

usage: holes.py        (every sight line comes from above, so one that hits nothing has found a hole)
"""
import collections, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shanty as s

town = s.Town()
s.terrain(town)
tris = [[m.verts[i] for i in f] for m in town.meshes.values() for f in m.faces]
PPM, EDGE = 12, s.HALF - 6
SIZE = EDGE * 2 * PPM

found = collections.Counter()
for yaw in range(8):
    dx, dz = math.cos(yaw * math.pi / 4) * 0.8, math.sin(yaw * math.pi / 4) * 0.8    # the sight line is (dx, -1, dz)
    hit = bytearray(SIZE * SIZE)
    for tri in tris:
        a, b, c = tri
        e, f = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
        n = (e[1] * f[2] - e[2] * f[1], e[2] * f[0] - e[0] * f[2], e[0] * f[1] - e[1] * f[0])
        if n[0] * dx - n[1] + n[2] * dz >= -1e-9:           # seen from behind or edge on
            continue
        (u0, v0), (u1, v1), (u2, v2) = [((p[0] + dx * p[1] + EDGE) * PPM, (p[2] + dz * p[1] + EDGE) * PPM) for p in tri]
        area = (u1 - u0) * (v2 - v0) - (u2 - u0) * (v1 - v0)
        if abs(area) < 1e-9:
            continue
        for j in range(max(0, int(min(v0, v1, v2) - 0.5)), min(SIZE, int(max(v0, v1, v2) + 1))):
            y = j + 0.5
            xs = []
            for (p, q), (r, t) in (((u0, v0), (u1, v1)), ((u1, v1), (u2, v2)), ((u2, v2), (u0, v0))):
                if (q - y) * (t - y) <= 0 and q != t:
                    xs.append(p + (r - p) * (y - q) / (t - q))
            if xs:
                lo, hi = max(0, math.ceil(min(xs) - 0.5 - 1e-6)), min(SIZE, math.floor(max(xs) - 0.5 + 1e-6) + 1)
                if hi > lo:
                    hit[j * SIZE + lo:j * SIZE + hi] = b'\1' * (hi - lo)
    k = hit.find(0)
    while k >= 0:
        u, v = (k % SIZE + 0.5) / PPM - EDGE, (k // SIZE + 0.5) / PPM - EDGE
        found[(math.floor(u), math.floor(v))] += 1
        k = hit.find(0, k + 1)

print('pixels that see through the ground:', sum(found.values()))
for (u, v), count in found.most_common(25):
    near = [n for n, r in enumerate(s.RAMPS) if r[0] - 3 <= u <= r[2] + 3 and r[1] - 3 <= v <= r[3] + 3]
    print('  around (%d, %d): %d pixels, ramps %s' % (u, v, count, [(n, s.STYLES[n]) for n in near]))
