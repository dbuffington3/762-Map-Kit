"""Check a built map's walking links against its walls and doors, as the game gets them.

python kit/check_links.py <map name> [<map name> ...] --game <game dir>

Reads the installed level (walking data and collision mesh).  Two counts matter:
  through a shut door the link does not list - must be 0: people walk through the door and it stays shut;
  through a wall - looks at links that cross an upright face more than 12 cm from its edge.  Loose props are
  listed with the walls; open the names printed to judge them.
"""
import collections
import math
import os
import re
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts'))
import azp
import maps
import settings


def check(game, name):
    G = os.path.join(game, 'Data', 'Media.pack', '')
    a = azp.Azp(G + name + '.azp'); m = a.read('MARKS.CP')
    o = 7 if m[:4] == b'ACPF' else 0
    count, = struct.unpack_from('<i', m, o+4); o += 8
    pts = []
    for _ in range(count):
        pts.append(struct.unpack_from('<3f', m, o)); link, = struct.unpack_from('<i', m, o+40)
        o += 44 + (0 if link == -1 else 4 + struct.unpack_from('<i', m, o+44)[0]) + 4
    for named in (0, 1):
        try:
            q = o; groups, = struct.unpack_from('<i', m, q); q += 4; links = []
            for _ in range(groups):
                src, n = struct.unpack_from('<HH', m, q); q += 4
                for _ in range(n):
                    dst, = struct.unpack_from('<H', m, q); q += 2 + named; b = m[q]; q += 1
                    ps = [struct.unpack_from('<HH', m, q+4*i) for i in range(b)]; q += 4*b
                    vis, = struct.unpack_from('<H', m, q); q += 2 + 5*vis + 1
                    links.append((src, dst, ps))
            break
        except (IndexError, struct.error): pass
    data = open(G + name + '_phys.mesh', 'rb').read()
    idx = [l for l in a.read('PHYSICSGEOM\\INDEX.S3P').decode('cp1251','replace').splitlines() if '.mesh' in l]
    files = []
    for l in idx: files.append((re.findall(r'"([^"]*)"\s*coord', l) or ['?'], l))
    meshes = list(maps.meshes(data))
    tris = []; k = 0; doors = []
    for l in idx:
        nfiles = len(re.findall(r'\bm\d+\.mesh', l))
        label = (re.findall(r'"([^"]*)"\s+coord', l) or ['?'])[0]
        for f in range(nfiles):
            ms = meshes[k]; k += 1
            v = [struct.unpack_from('<3f', data, ms['vo'] + i*ms['stride']) for i in range(ms['nv'])]
            nf = (ms['ao'] - ms['io']) // (12 if ms['wide'] else 6)
            fc = [struct.unpack_from('<3I' if ms['wide'] else '<3H', data, ms['io'] + i*(12 if ms['wide'] else 6)) for i in range(nf)]
            t = [tuple(v[i] for i in f_) for f_ in fc]
            if 'AnimatedMesh' in l:
                if ' DOOR' in l and f == 0: doors.append((label, t))
            elif not re.search('CamBox|GridEdge|EO4999|EO5000|Leaf|Door|Window', label): tris += [(x, label) for x in t]
    pos = [p for p in pts]
    def sub(a,b): return (a[0]-b[0],a[1]-b[1],a[2]-b[2])
    def cross(a,b): return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
    def dot(a,b): return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
    def grid(items):
        cells = collections.defaultdict(list)
        for t, n in items:
            nm = cross(sub(t[1],t[0]), sub(t[2],t[0])); L = math.sqrt(dot(nm,nm))
            if L < 1e-9 or abs(nm[1])/L > 0.3: continue
            xs=[p[0] for p in t]; zs=[p[2] for p in t]
            for i in range(int(min(xs)//4), int(max(xs)//4)+1):
                for j in range(int(min(zs)//4), int(max(zs)//4)+1): cells[i,j].append((t,n))
        return cells
    def hit(o,e,t):
        v=sub(e,o); e1=sub(t[1],t[0]); e2=sub(t[2],t[0]); p=cross(v,e2); det=dot(e1,p)
        if abs(det)<1e-9: return None
        s=sub(o,t[0]); u=dot(s,p)/det
        if u<0 or u>1: return None
        q=cross(s,e1); w=dot(v,q)/det
        if w<0 or u+w>1: return None
        k=dot(e2,q)/det
        return k if 0.001<k<0.999 else None
    walls = grid(tris)
    doorcells = grid([(t, n+1) for n, (lab, ts) in enumerate(doors) for t in ts])
    def crossings(cells, p, q):
        steps=int(math.hypot(q[0]-p[0],q[2]-p[2])//2)+1
        cs={(int((p[0]+(q[0]-p[0])*s/steps)//4), int((p[2]+(q[2]-p[2])*s/steps)//4)) for s in range(steps+1)}
        for h in (0.6,1.2):
            o_=(p[0],p[1]+h,p[2]); e=(q[0],q[1]+h,q[2])
            for c in cs:
                for t,n in cells.get(c,()):
                    k = hit(o_,e,t)
                    if k is not None: yield t, n, tuple(o_[i]+(e[i]-o_[i])*k for i in range(3))
    def graze(t, x):          # within 12 cm of a vertical edge of the face it crosses: a jamb corner
        xs = sorted({(round(v[0],2), round(v[2],2)) for v in t})
        return min(math.hypot(x[0]-a_, x[2]-b_) for a_, b_ in xs) < 0.12
    hard = collections.Counter(); unmarked = 0; seen = set()
    for s, d, ps in links:
        if (d, s) in seen: continue
        seen.add((s, d)); p, q = pos[s], pos[d]
        for t, n, x in crossings(walls, p, q):
            if not graze(t, x):
                hard[n] += 1
                break
        marked = {a_ for a_, f in ps}
        for t, n, x in crossings(doorcells, p, q):
            if not any(abs(n - mk) == 0 for mk in marked): unmarked += 1; break
    print(name, '| links', len(seen), '| through a wall:', sum(hard.values()), '| through a shut door the link does not list:', unmarked, '| door meshes', len(doors))
    if hard:
        print('  walls:', hard.most_common(8))
    return unmarked


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('name', nargs='+')
    ap.add_argument('--game', help='default: see kit/settings.py')
    args = ap.parse_args()
    game = settings.need(args.game, 'game')
    bad = sum([check(game, name) for name in args.name])
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
