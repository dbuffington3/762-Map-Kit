"""What a shipped point's two vectors mean: where the walls are around points of known buildings."""
import os, sys, struct, collections, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gamemodels

def hit(o, d, tris, far=4.0):
    best = far
    for a, b, c in tris:
        e1 = [b[i]-a[i] for i in range(3)]; e2 = [c[i]-a[i] for i in range(3)]
        p = (d[1]*e2[2]-d[2]*e2[1], d[2]*e2[0]-d[0]*e2[2], d[0]*e2[1]-d[1]*e2[0])
        det = sum(e1[i]*p[i] for i in range(3))
        if abs(det) < 1e-9: continue
        t = [o[i]-a[i] for i in range(3)]
        u = sum(t[i]*p[i] for i in range(3))/det
        if u < 0 or u > 1: continue
        q = (t[1]*e1[2]-t[2]*e1[1], t[2]*e1[0]-t[0]*e1[2], t[0]*e1[1]-t[1]*e1[0])
        v = sum(d[i]*q[i] for i in range(3))/det
        if v < 0 or u+v > 1: continue
        s = sum(e2[i]*q[i] for i in range(3))/det
        if 0 < s < best: best = s
    return best

lv = gamemodels.Level(sys.argv[1])
rows = []
for number in map(int, sys.argv[2:]):
    data, recs = lv.take(number, 1)
    tris = []
    for r in recs:
        v = gamemodels.vertices(data, r['mesh'])
        tris += [tuple(v[i] for i in f) for f in gamemodels.triangles(data, r['mesh'])]
    lo = [min(p[k] for t in tris for p in t) for k in range(3)]; hi = [max(p[k] for t in tris for p in t) for k in range(3)]
    for pos, kept, name, flags in lv.points:
        if not (lo[0]-1 < pos[0] < hi[0]+1 and lo[2]-1 < pos[2] < hi[2]+1 and pos[1] < hi[1]): continue
        n1 = struct.unpack('<3f', kept[:12]); n2 = struct.unpack('<3f', kept[12:24])
        o = (pos[0], pos[1]+1.0, pos[2])
        neg = lambda a: tuple(-x for x in a)
        if math.hypot(n1[0], n1[2]) < .5:
            rows.append(('zero', flags.hex(), min(hit(o, d, tris) for d in ((1,0,0),(-1,0,0),(0,0,1),(0,0,-1)))))
            continue
        d = [hit(o, x, tris) for x in (n1, neg(n1), n2, neg(n2))]
        # walking along n2 and -n2: how far before the wall on the n1 side (or -n1) stops
        def ends(wall, along):
            for k in range(1, 13):
                s = k*0.25
                p = (o[0]+along[0]*s, o[1], o[2]+along[2]*s)
                if hit(p, wall, tris) > hit(o, wall, tris) + 0.6: return s
            return None
        wall = n1 if d[0] < d[1] else neg(n1)
        rows.append(('wall', flags.hex(), d, d[0] < d[1], ends(wall, n2), ends(wall, neg(n2)), [round(x) for x in (n1[0], n1[2], n2[0], n2[2])], pos))
w = [r for r in rows if r[0] == 'wall']; z = [r for r in rows if r[0] == 'zero']
print('wall points', len(w), 'zero points', len(z))
q = lambda x: round(x*4)/4
for i, name in enumerate(('along n1', 'along -n1', 'along n2', 'along -n2')):
    print(name, 'distance to wall', collections.Counter(q(r[2][i]) for r in w).most_common(8))
print('zero points: nearest wall', collections.Counter(q(r[2]) for r in z).most_common(8))
print('wall is on n1 side', sum(r[3] for r in w), 'on -n1 side', sum(not r[3] for r in w))
print('wall ends going +n2', collections.Counter(r[4] for r in w).most_common(6))
print('wall ends going -n2', collections.Counter(r[5] for r in w).most_common(6))
print('flags wall', collections.Counter(r[1] for r in w).most_common(8))
print('flags zero', collections.Counter(r[1] for r in z).most_common(5))

print('--- points with a wall 0.15-1.2 behind (-n1)')
s = [r for r in w if 0.1 < r[2][1] <= 1.2 and r[2][0] > r[2][1]]
def ends2(pos, n1, n2):                       # distance along n2 at which the wall behind stops
    o = (pos[0], pos[1]+1.0, pos[2]); d0 = hit(o, tuple(-x for x in n1), tris_all)
    for k in range(1, 41):
        t = k*0.1
        p = (o[0]+n2[0]*t, o[1], o[2]+n2[2]*t)
        if hit(o, n2, tris_all) < t: return ('blocked', round(hit(o, n2, tris_all), 1))
        if hit(p, tuple(-x for x in n1), tris_all) > d0 + 0.3: return ('free', round(t, 1))
    return ('long', None)
tris_all = []
for number in map(int, sys.argv[2:]):
    data, recs = lv.take(number, 1)
    for r in recs:
        v = gamemodels.vertices(data, r['mesh'])
        tris_all += [tuple(v[i] for i in f) for f in gamemodels.triangles(data, r['mesh'])]
bypos = {p: (struct.unpack('<3f', k[:12]), struct.unpack('<3f', k[12:24])) for p, k, _, _ in lv.points}
res = [(ends2(r[7], *bypos[r[7]]), r) for r in s]
print(len(s), 'points; behind distance', collections.Counter(round(r[2][1]*5)/5 for r in s).most_common(8))
print('along +n2', collections.Counter(a[0] for a, r in res).most_common())
print('free edge at', collections.Counter(a[1] for a, r in res if a[0] == 'free').most_common(10))
print('blocked at', collections.Counter(a[1] for a, r in res if a[0] == 'blocked').most_common(6))
for kind in ('free', 'blocked', 'long'):
    print(kind, 'flags', collections.Counter(r[1] for a, r in res if a[0] == kind).most_common(5))
# spacing between neighbouring shipped points
pts = [p for p, k, _, _ in lv.points]
near = collections.Counter(round(min(math.dist(p, q) for q in pts if q != p)*4)/4 for p in pts[:800])
print('nearest neighbour spacing', near.most_common(6))

print('=== doorways: wall behind, an opening beside, wall again beyond')
found = []
for r in w:
    pos = r[7]; n1, n2 = bypos[pos]
    back = tuple(-x for x in n1)
    for h in (0.5,):
        o = (pos[0], pos[1]+h, pos[2]); d0 = hit(o, back, tris_all)
        if not 0.05 < d0 <= 1.3: continue
        def solid(s):
            p = (o[0]+n2[0]*s, o[1], o[2]+n2[2]*s)
            return hit(p, back, tris_all) < d0 + 0.35
        if not solid(0): continue
        edge = next((k*0.02 for k in range(1, 76) if not solid(k*0.02)), None)
        if edge is None: continue
        far = next((edge+k*0.05 for k in range(1, 51) if solid(edge+k*0.05)), None)
        high = hit((o[0]+n2[0]*(edge+0.3), pos[1]+0.3, o[2]+n2[2]*(edge+0.3)), back, tris_all) > d0 + 0.35
        if far is None or not 0.5 <= far-edge <= 2.5 or not high: continue
        found.append((round(d0, 2), round(edge, 2), round(far-edge, 1), r[1], [round(v, 1) for v in pos]))
import statistics
print(len(found), 'doorway points')
if found:
    for i, n in ((0, 'off the face'), (1, 'short of the edge'), (2, 'opening width')):
        v = sorted(f[i] for f in found)
        print(n, 'quartiles', v[len(v)//4], statistics.median(v), v[3*len(v)//4])
    for f in found[:25]: print(f)
