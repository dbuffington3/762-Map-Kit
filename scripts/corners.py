"""Every convex corner of our building should have a linked turn point on each of its two faces."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import outpost

def corners():
    """(face point x, z, away from the wall, towards open space) for both faces of every upright edge."""
    t = outpost.THICK / 2
    for axis, at, a, b, openings, outdoors in outpost.WALLS:
        edges = [(o0, 1) for o0, *_ in openings] + [(o1, -1) for _, o1, *_ in openings]
        for side in (-1, 1):
            ends = list(edges)
            if side == outdoors:
                lo, hi = (a, b) if axis == 0 else (-outpost.HALF_Z - t, outpost.HALF_Z + t)
                ends += [(lo, -1), (hi, 1)]
            for edge, towards in ends:
                p, n1, n2 = [0, 0], [0, 0], [0, 0]
                k = 0 if axis == 0 else 1
                p[k], p[1 - k] = edge, at + side * t
                n1[1 - k], n2[k] = side, towards
                yield p, tuple(n1), tuple(n2)
    for x0, z0, x1, z1, _ in outpost.BLOCKS:
        for x, sx in ((x0, -1), (x1, 1)):
            for z, sz in ((z0, -1), (z1, 1)):
                yield [x, z], (0, sz), (sx, 0)
                yield [x, z], (sx, 0), (0, sz)

def missing(points):
    """points: [(x, z, n1 (x, z), n2 (x, z), has a link)] in building coordinates."""
    out = []
    for p, n1, n2 in corners():
        if not any(l and a == n1 and b == n2 and abs(x - p[0]) < 0.25 and abs(z - p[1]) < 0.25 for x, z, a, b, l in points):
            out.append((tuple(round(v, 2) for v in p), n1, n2))
    return out

def from_marks(path, cx=-100.0, cz=-76.0):
    d = open(path, 'rb').read()
    n = struct.unpack_from('<i', d, 4)[0]
    at, pts = 8, []
    for _ in range(n):
        v = struct.unpack_from('<9f', d, at)
        pts.append(v); at += 48
    groups = struct.unpack_from('<i', d, at)[0]; at += 4
    linked = set()
    for _ in range(groups):
        p, k = struct.unpack_from('<2i', d, at); at += 8
        for _ in range(k):
            j, named, blockers, vis, flag = struct.unpack_from('<iBiiB', d, at); at += 14
            assert blockers == 0 and vis == 0
            linked |= {p, j}
    assert at == len(d), (at, len(d))
    return [(v[0] - cx, v[2] - cz, (round(v[3]), round(v[5])), (round(v[6]), round(v[8])), i in linked)
            for i, v in enumerate(pts) if abs(v[0] - cx) < 10 and abs(v[2] - cz) < 7]

if __name__ == '__main__':
    gone = missing(from_marks(sys.argv[1]))
    print(len(list(corners())), 'corner faces,', len(gone), 'without a turn point')
    for g in gone: print('  at', g[0], 'facing', g[1], 'leaning', g[2])
