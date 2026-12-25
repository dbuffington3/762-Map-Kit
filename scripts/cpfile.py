"""Read a compiled MARKS.CP (control points and their links). args: level.azp"""
import os, struct, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import azp


def read(m):
    o = 7                                    # "ACPF 3 "
    def take(fmt):
        nonlocal o
        v = struct.unpack_from('<' + fmt, m, o); o += struct.calcsize('<' + fmt); return v
    def blob():
        nonlocal o
        n, = take('i'); b = m[o:o + n]; o += n; return b
    marker, count = take('fi')
    points = []
    for _ in range(count):
        v = take('9f'); f, link = take('fi')
        name = blob() if link != -1 else None
        points.append((v, f, link, name, take('4B')))
    ngroups, = take('i')
    groups = []
    for _ in range(ngroups):
        src, m_ = take('HH')
        nb = []
        for _ in range(m_):
            dst, named = take('HB')
            name = blob() if named else None
            n, = take('B')
            pairs = [take('HH') for _ in range(n)]
            k, = take('H')
            extra = [take('5B') for _ in range(k)]
            flag, = take('B')
            nb.append((dst, name, pairs, extra, flag))
        groups.append((src, nb))
    return points, groups, len(m) - o


if __name__ == '__main__':
    data = open(sys.argv[1], 'rb').read() if sys.argv[1].lower().endswith('.cp') else azp.Azp(sys.argv[1]).read('MARKS.CP')
    points, groups, left = read(data)
    print('points', len(points), 'groups', len(groups), 'bytes left', left)
    print('flag bytes', collections.Counter(p[4] for p in points).most_common(5))
    print('f', collections.Counter(p[1] for p in points).most_common(4), 'link', collections.Counter(p[2] for p in points).most_common(4))
    for src, nb in groups[:3]:
        print(src, [(d, f, len(p), p[:3], len(e)) for d, _, p, e, f in nb[:6]])
    links = [x for _, nb in groups for x in nb]
    print('links', len(links), 'per group', collections.Counter(len(nb) for _, nb in groups).most_common(6))
    print('pairs per link', collections.Counter(len(x[2]) for x in links).most_common(5))
    print('extra per link', collections.Counter(len(x[3]) for x in links).most_common(5))
    print('link flag', collections.Counter(x[4] for x in links).most_common(5))
