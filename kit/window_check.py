"""Can anyone walk through a window?  python kit/window_check.py <layout.json> [more ...] [--simulate]

The walking grid never links through a window, but the game does not use the grid for a short move (under 20 m):
it drops a ray from above at points along the straight line, and whatever level face it meets (steeper than 45
degrees does not count) is floor, so a waist-high sill with a flat top is a step to walk over.  Glass panes do not
stop walking.  Read from CalculateDistRLenCurvedWithDoors in the decompiled game (HLA.exe 6194a0).

For every window pane the builder places, this checks that (1) no face anyone could stand on lies in the opening
or on its sill between 0.3 and 1.9 m above that floor, and (2) something upright closes it at 0.6 m.
--simulate also walks a port of the game's test across each ground floor window.  The port is approximate (it
lets a few moves through that depend on sample spacing, not on the sill); (1) and (2) are the check that counts.
"""
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'scripts')]
import urban_prefabs                      # noqa: E402,F401  (registers the prefabs)
import urban_props_scene                  # noqa: E402,F401
import build                              # noqa: E402
import terrain as land                    # noqa: E402

LEVEL = 0.7071                            # |normal y| above this is floor to the game
REACH = 0.19                              # either side of the wall line: half the wall plus what juts out


def pieces(layout):
    urban_prefabs.mitre(layout.get('place', []))
    ground = land.Terrain(layout.get('size', 96) / 2.0, layout.get('seed', 1), [tuple(h) for h in layout.get('hills', [])],
                          layout.get('peak', 46.0), layout.get('channels', []), layout.get('plateaus', []),
                          layout.get('relief', []), layout.get('roads', []), layout.get('rough', 1.0))
    return build.place_all(layout, ground, random.Random(layout.get('seed', 1))), ground


def triangles(piece):
    """The piece's faces that end up in the physics level, as (corners, |normal y|)."""
    out = []
    for (_, _, kind), mesh in piece.meshes.items():
        if kind in ('leaf', 'decal', 'blend'):
            continue
        for face in mesh.faces:
            a, b, c = (mesh.verts[i] for i in face)
            u, v = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
            n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
            size = math.sqrt(sum(x * x for x in n))
            if size > 1e-9:
                out.append(((a, b, c), abs(n[1]) / size))
    return out


def height_at(tri, x, z):
    """Height of the triangle over (x, z), or None."""
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = tri
    det = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz)
    if abs(det) < 1e-12:
        return None
    s = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / det
    t = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / det
    if s < -1e-6 or t < -1e-6 or s + t > 1 + 1e-6:
        return None
    return s * ay + t * by + (1 - s - t) * cy


def hits(tri, p, q):
    """Does the segment p-q pass through the triangle?"""
    a, b, c = tri
    d = [q[i] - p[i] for i in range(3)]
    u, v = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
    h = (d[1] * v[2] - d[2] * v[1], d[2] * v[0] - d[0] * v[2], d[0] * v[1] - d[1] * v[0])
    det = sum(u[i] * h[i] for i in range(3))
    if abs(det) < 1e-12:
        return False
    s = [p[i] - a[i] for i in range(3)]
    k = sum(s[i] * h[i] for i in range(3)) / det
    r = (s[1] * u[2] - s[2] * u[1], s[2] * u[0] - s[0] * u[2], s[0] * u[1] - s[1] * u[0])
    m = sum(d[i] * r[i] for i in range(3)) / det
    return k >= 0 and m >= 0 and k + m <= 1 and 0 <= sum(v[i] * r[i] for i in range(3)) / det <= 1


# ------------------------------------------------------------------------- the game's short-move test, ported
def direct_move(tris, ground, start, goal, half=0.2, bottom=0.34, top=1.75):
    """True if the game would let a man walk the straight line start-goal (x, y, z).  As the game does it: floor is
    sampled every 0.5 m from the goal back; an upright face is tried only when the sample two past it comes up
    (or in the last stretch, from the last corner of the path to the start, where every face is tried)."""
    d = math.hypot(goal[0] - start[0], goal[2] - start[2])
    n = 40 if d / 39.0 >= 0.5 else max(2, int(d * 2 + 1))
    step = d / (n - 1)
    floors = [t for t, ny in tris if ny > LEVEL]
    walls = [t for t, ny in tris if ny <= 0.866]
    bucket = {}
    for t, ny in tris:
        if ny > LEVEL:
            continue
        a, b = max(((t[0], t[1]), (t[1], t[2]), (t[2], t[0])), key=lambda e: math.hypot(e[0][0] - e[1][0], e[0][2] - e[1][2]))
        ex, ez = b[0] - a[0], b[2] - a[2]
        det = (goal[0] - start[0]) * ez - (goal[2] - start[2]) * ex
        if abs(det) < 1e-9:
            continue
        f = ((a[0] - start[0]) * ez - (a[2] - start[2]) * ex) / det        # from the start towards the goal
        if f <= 1:
            bucket.setdefault(min(39, int(math.ceil((1 - f) * d / step)) + 2), []).append(t)

    def blocked(a, b, faces):
        flat, rise = math.hypot(b[0] - a[0], b[2] - a[2]), abs(b[1] - a[1])
        if rise > 0.4 and flat < rise:
            return True
        low = bottom + (0.3 if flat > 0.1 and rise / flat > 0.325 else 0.0)
        ux, uz = ((b[0] - a[0]) / flat, (b[2] - a[2]) / flat) if flat else (1.0, 0.0)
        for side in (-half, 0.0, half):                         # the body swept along, as rays
            for up in (low, (low + top) / 2, top):
                p = (a[0] - uz * side, a[1] + up, a[2] + ux * side)
                q = (b[0] - uz * side, b[1] + up, b[2] + ux * side)
                if any(hits(t, p, q) for t in faces):
                    return True
        return False

    y, last, prev, delta, emitted = goal[1], None, None, 0.0, None
    for i in range(n):
        f = i / (n - 1)
        x, z = goal[0] + (start[0] - goal[0]) * f, goal[2] + (start[2] - goal[2]) * f
        from_y = y + top + 0.1
        found = [h for t in floors if (h := height_at(t, x, z)) is not None and from_y - (top + 0.5) <= h <= from_y]
        g = ground.height(x, z)
        if from_y - (top + 0.5) <= g <= from_y:
            found.append(g)
        if not found:
            return False
        y = max(found)
        here = (x, y, z)
        if i == 0:
            last = prev = here
            continue
        change = y - prev[1]
        if i == 1:
            delta, prev = change, here
            continue
        fresh = emitted != i - 1                                # the sample after a corner is not tried
        if fresh and blocked(last, prev, bucket.get(i, ())):
            return False
        if abs(change - delta) > step * 0.035:
            if fresh:
                last, emitted = prev, i
            delta = change
        prev = here
    return not blocked(last, (start[0], prev[1], start[2]), walls)


# ------------------------------------------------------------------------------------------------ the check
def check(layout, simulate=False):
    """(windows, [faults], moves tried, moves that got through)"""
    placed, ground = pieces(layout)
    faults, count, tried, through = [], 0, 0, 0
    everything = [t for p in placed for t in triangles(p)]
    cells, wide_ones = {}, []                               # triangles by 4 m square; the few huge ones apart
    for t in everything:
        xs, zs = [v[0] for v in t[0]], [v[2] for v in t[0]]
        i0, i1, j0, j1 = (int(q // 4) for q in (min(xs), max(xs), min(zs), max(zs)))
        if (i1 - i0 + 1) * (j1 - j0 + 1) > 64:
            wide_ones.append(t)
            continue
        for i in range(i0, i1 + 1):
            for j in range(j0, j1 + 1):
                cells.setdefault((i, j), []).append(t)
    for piece in placed:
        for a, b, sill, head, level in piece.panes:
            count += 1
            floor = a[1] if a[1] > 0.5 else ground.height(a[0], a[2])
            wide = math.hypot(b[0] - a[0], b[2] - a[2])
            ux, uz = (b[0] - a[0]) / wide, (b[2] - a[2]) / wide
            mid = ((a[0] + b[0]) / 2, (a[2] + b[2]) / 2)
            reach = wide / 2 + (4.0 if simulate else 1.0)
            near = {id(t): t for i in range(int((mid[0] - reach) // 4), int((mid[0] + reach) // 4) + 1)
                    for j in range(int((mid[1] - reach) // 4), int((mid[1] + reach) // 4) + 1)
                    for t in cells.get((i, j), ())}
            near = list(near.values()) + wide_ones
            stand, open_at = None, None
            for i in range(11):
                along = 0.06 + (wide - 0.12) * i / 10
                x, z = a[0] + ux * along, a[2] + uz * along
                for k in range(13):
                    off = -REACH + 2 * REACH * k / 12
                    for t, ny in near:
                        if ny > LEVEL:
                            h = height_at(t, x - uz * off, z + ux * off)
                            low = floor + max(0.3, (sill - (floor if a[1] > 0.5 else 0)) - 0.35)
                            if h is not None and low < h < floor + 1.9:
                                stand = round(h - floor, 2)
                p, q = (x + uz * 0.5, floor + 0.6, z - ux * 0.5), (x - uz * 0.5, floor + 0.6, z + ux * 0.5)
                if not any(hits(t, p, q) for t, _ in near):
                    open_at = round(along, 2)
            if stand is not None or open_at is not None:
                faults.append({'x': round(mid[0], 2), 'z': round(mid[1], 2), 'floor': round(floor, 2), 'sill': round(sill - (floor if a[1] > 0.5 else 0), 2),
                               'stand_on': stand, 'open_low': open_at})
            if simulate and floor < 0.5 and sill < 1.9:
                for far in (1.2, 1.5, 1.8, 2.0, 2.3, 2.7, 3.1):
                    for skew in (-0.5, 0.0, 0.5):
                        ends = [(mid[0] - uz * s * far + ux * s * skew, floor, mid[1] + ux * s * far + uz * s * skew)
                                for s in (1, -1)]
                        for one, two in (ends, ends[::-1]):
                            tried += 1
                            through += direct_move(near, ground, one, two)
    return count, faults, tried, through


def main():
    args = [a for a in sys.argv[1:] if a != '--simulate']
    bad = 0
    for path in args:
        with open(path, encoding='utf-8') as f:
            layout = json.load(f)
        if layout.get('e5'):
            continue
        count, faults, tried, through = check(layout, '--simulate' in sys.argv)
        bad += bool(faults)
        print('%-22s windows %4d  walk-through %4d%s' % (layout['name'], count, len(faults),
              '  moves through %d of %d' % (through, tried) if tried else ''))
        for f in faults[:4] if len(args) > 1 else faults:
            print('    ', f)
    raise SystemExit(1 if bad else 0)


if __name__ == '__main__':
    main()
