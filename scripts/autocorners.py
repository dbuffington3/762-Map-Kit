"""Find the upright corners of any building from its triangles and give each one its turn points.

A horizontal cut through the walls gives every face as a line with a side it looks towards, at whatever angle
it stands.  A face that ends where another turns away behind it, by more than about 80 degrees, is a corner
one can lean round.
"""
import math, struct

OFF, SHORT = 0.14, 0.03                 # where a turn point sits: off the face, short of the edge
LEAST, MOST = 80.0, 160.0               # how far the wall has to turn, in degrees


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def _angle(a, b):
    return math.degrees(math.acos(max(-1.0, min(1.0, _dot(a, b)))))


def _step(p, direction, far):
    return p[0] + direction[0] * far, p[1] + direction[1] * far


def faces(tris, height):
    """[{n: the way it looks, t: the way it runs, at: distance along n, lo, hi: extent along t}] at this height."""
    cut = {}
    for a, b, c in tris:
        e = [b[i] - a[i] for i in range(3)]
        f = [c[i] - a[i] for i in range(3)]
        n = (e[1] * f[2] - e[2] * f[1], e[2] * f[0] - e[0] * f[2], e[0] * f[1] - e[1] * f[0])
        size = math.sqrt(sum(v * v for v in n))
        flat = math.hypot(n[0], n[2])
        if not size or abs(n[1]) > 0.1 * size or not flat:
            continue
        ends = []
        for p, q in ((a, b), (b, c), (c, a)):
            if (p[1] - height) * (q[1] - height) < 0:
                s = (height - p[1]) / (q[1] - p[1])
                ends.append((p[0] + (q[0] - p[0]) * s, p[2] + (q[2] - p[2]) * s))
        if len(ends) != 2:
            continue
        heading = round(math.degrees(math.atan2(n[2], n[0])) / 2) * 2 % 360      # to the nearest 2 degrees
        look = (math.cos(math.radians(heading)), math.sin(math.radians(heading)))
        run = (-look[1], look[0])
        at = (_dot(ends[0], look) + _dot(ends[1], look)) / 2
        cut.setdefault((heading, round(at / 0.03)), [look, run, at, []])[3].append(
            sorted((_dot(ends[0], run), _dot(ends[1], run))))
    out = []
    for look, run, at, spans in cut.values():
        spans.sort()
        merged = [spans[0]]
        for lo, hi in spans[1:]:
            if lo <= merged[-1][1] + 0.03:
                merged[-1][1] = max(merged[-1][1], hi)
            else:
                merged.append([lo, hi])
        out += [{'n': look, 't': run, 'at': at, 'lo': lo, 'hi': hi} for lo, hi in merged]
    return out


def _on(face, p, slack):
    """Does the point lie on this face?"""
    return abs(_dot(p, face['n']) - face['at']) <= slack and face['lo'] - slack <= _dot(p, face['t']) <= face['hi'] + slack


def _end(face, along):
    return _step((face['n'][0] * face['at'], face['n'][1] * face['at']), face['t'], along)


def _inside_wall(cut, p):
    """A face running right past the point means it is inside a wall or a frame."""
    return any(abs(_dot(p, f['n']) - f['at']) < 0.03 and f['lo'] + 0.03 < _dot(p, f['t']) < f['hi'] - 0.03 for f in cut)


def _index(cut):
    """near(p): the faces that pass within a couple of metres of p.  A big map has thousands of them, and
    comparing every one with every other takes many minutes."""
    cells = {}
    for f in cut:
        steps = int((f['hi'] - f['lo']) / 1.0) + 1
        for k in range(steps + 1):
            x, z = _end(f, f['lo'] + (f['hi'] - f['lo']) * k / steps)
            found = cells.setdefault((int(x // 3), int(z // 3)), {})
            found[id(f)] = f

    def near(p):
        i, j = int(p[0] // 3), int(p[1] // 3)
        out = {}
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                out.update(cells.get((i + di, j + dj), ()))
        return out.values()
    return near


def corners(tris, height, run=0.45):
    """[(point (x, z), away from the wall, towards open space)] for both faces of every convex edge.
    run: a face shorter than this is too short to hide behind (posts, rails, trim)."""
    cut = faces(tris, height)
    near = _index(cut)
    out = []
    for f in cut:
        if f['hi'] - f['lo'] < run:
            continue
        for along, sign in ((f['lo'], -1), (f['hi'], 1)):
            edge, towards = _end(f, along), (f['t'][0] * sign, f['t'][1] * sign)
            behind = _step(edge, f['n'], -0.06)
            if not any(g is not f and LEAST <= _angle(f['n'], g['n']) <= MOST and _dot(g['n'], towards) > 0
                       and _on(g, behind, 0.06) for g in near(behind)):
                continue
            p = _step(_step(edge, towards, -SHORT), f['n'], OFF)
            if not _inside_wall(near(p), p):
                out.append((p, f['n'], towards))
    return out


def _same(a, b, c, d):
    """Do two turn points look and lean the same way?"""
    return _angle(a, c) < 20 and _angle(b, d) < 20


def lacking(tris, height, points, reach=0.45):
    """points: [(x, z, n1 (x, z), n2 (x, z))] that exist.  Corner faces none of them serves."""
    return [(p, n1, n2) for p, n1, n2 in corners(tris, height)
            if not any(math.hypot(x - p[0], z - p[1]) < reach and _same(a, b, n1, n2) for x, z, a, b in points)]


def doorways(tris, floor):
    """Both turn points at both edges of every doorway jamb: one on the wall beside the door, one inside the
    doorway against the jamb.  Turning from the first leaves a man in front of the door looking through;
    turning from the second takes him in, facing back along the wall he came past."""
    low, high = faces(tris, floor + 0.4), faces(tris, floor + 1.3)
    near_low, near_high = _index(low), _index(high)
    found = []
    for f in high:
        lo, hi, n, t = f['lo'], f['hi'], f['n'], f['t']
        if not 0.06 <= hi - lo <= 0.7:                      # a jamb is as deep as its wall
            continue
        middle = _end(f, (lo + hi) / 2)

        def opposite(g):
            if _angle(n, g['n']) < 160:
                return False
            gap = _dot(_end(g, (g['lo'] + g['hi']) / 2), n) - f['at']
            return 0.7 <= gap <= 2.2 and g['lo'] - 0.05 <= _dot(_step(middle, n, gap), g['t']) <= g['hi'] + 0.05
        if not any(opposite(g) for g in near_high(middle)):              # nothing facing it: not an opening
            continue
        if not any(_angle(n, g['n']) < 10 and _on(g, middle, 0.08) for g in near_low(middle)):
            continue                                        # a sill below: a window
        for along, sign in ((lo, -1), (hi, 1)):
            edge, towards = _end(f, along), (t[0] * sign, t[1] * sign)
            found.append((f['at'], _step(_step(edge, towards, -SHORT), n, OFF), n, towards))     # in the doorway
            found.append((f['at'], _step(_step(edge, towards, OFF), n, -SHORT), towards, n))     # beside it
    out = []                                                # a frame inside a jamb: keep the innermost
    for _, p, n1, n2 in sorted(found, key=lambda v: v[0], reverse=True):
        if not any(math.dist(p, q) < 0.35 and _same(a, b, n1, n2) for q, a, b in out):
            out.append((p, n1, n2))
    return out


def _crosses(p, q, cut):
    for f in cut:
        a, b = _dot(p, f['n']) - f['at'], _dot(q, f['n']) - f['at']
        if a * b < 0:
            s = a / (a - b)
            along = _dot((p[0] + (q[0] - p[0]) * s, p[1] + (q[1] - p[1]) * s), f['t'])
            if f['lo'] - 0.02 <= along <= f['hi'] + 0.02:
                return True
    return False


def augment(tris, points, links):
    """Add a turn point at every corner of a copied building that has none, and a pair at every doorway edge.

    points: [(pos, two normals as 24 bytes, building, flags)], links: {index: [(index, flag)]}, as
    gamemodels.graft gives them; both are added to.  Returns (added, of them at doorways, corners with
    nowhere to stand: [(x, floor, z, away, towards)])."""
    def vectors(i):
        n = struct.unpack('<6f', points[i][1])
        return (n[0], n[2]), (n[3], n[5])
    floors = []
    for y in sorted(p[0][1] for p in points):
        if not floors or y - floors[-1][-1] > 0.35:
            floors.append([])
        floors[-1].append(y)
    added = doors = 0
    stranded = []
    for ys in (f for f in floors if len(f) >= 10):
        floor = sorted(ys)[len(ys) // 2]
        here = [i for i, p in enumerate(points) if abs(p[0][1] - floor) < 0.4 and links.get(i)]
        walls = faces(tris, floor + 0.7)
        have = [(points[i][0][0], points[i][0][2], *vectors(i)) for i in here]
        have = [h for h in have if math.hypot(*h[2]) > 0.5 and math.hypot(*h[3]) > 0.5]     # open ground has none
        wanted = [(p, a, b, 0.1) for p, a, b in doorways(tris, floor)]
        wanted += [(p, a, b, 0.45) for p, a, b in lacking(tris, floor + 1.3, have)]
        for (x, z), n1, n2, reach in wanted:
            if any(math.hypot(u - x, v - z) < reach and _same(a, b, n1, n2) for u, v, a, b in have):
                continue
            near = sorted((math.dist((x, z), (points[i][0][0], points[i][0][2])), i) for i in here)
            near = [i for d, i in near if d <= 2.2 and not _crosses((x, z), (points[i][0][0], points[i][0][2]), walls)]
            if not near:
                if any(math.dist((x, z), (points[i][0][0], points[i][0][2])) <= 3 for i in here):   # floor there
                    stranded.append((round(x, 2), round(floor, 1), round(z, 2), tuple(round(v, 2) for v in n1),
                                     tuple(round(v, 2) for v in n2)))
                continue
            k = len(points)
            points.append(((x, points[near[0]][0][1], z), struct.pack('<6f', n1[0], 0, n1[1], n2[0], 0, n2[1]),
                           points[near[0]][2], bytes((1, 1, 1, 1))))
            links[k] = []
            for j in near[:8]:
                links[k].append((j, 0))
                links.setdefault(j, []).append((k, 0))
            have.append((x, z, n1, n2))
            here.append(k)
            added += 1
            doors += reach == 0.1
    return added, doors, stranded
