"""Is every box that opens on the bare floor, clear of furniture, with room to stand beside it?

    python kit/stash_check.py <layout.json> [more ...]
"""
import json
import math
import sys

import window_check as w

BODY = 0.3                                              # half the room a man needs


def solids(piece):
    for s in piece.solids:
        c, n = abs(math.cos(s.yaw)), abs(math.sin(s.yaw))
        hx, hz = s.hx * c + s.hz * n, s.hx * n + s.hz * c
        yield s.cx - hx, s.cz - hz, s.cx + hx, s.cz + hz, s.y0, s.y1


def meets(a, b, gap=0.02):
    return a[0] < b[2] - gap and a[2] > b[0] + gap and a[1] < b[3] - gap and a[3] > b[1] + gap


def check(layout):
    placed, _ = w.pieces(layout)
    out = []
    for piece in placed:
        for box, _, mesh in piece.chests:
            lo, hi = [[f(v[i] for v in mesh.verts) for i in range(3)] for f in (min, max)]
            rect = (lo[0], lo[2], hi[0], hi[2])
            under = [s for other in placed if other is not piece for s in solids(other)
                     if meets(rect, s) and s[5] > lo[1] + 0.02 and s[4] < hi[1]]
            cx, cz = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
            sides = 0
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                x = (rect[2] if dx > 0 else rect[0]) + dx * (BODY + 0.05) if dx else cx
                z = (rect[3] if dz > 0 else rect[1]) + dz * (BODY + 0.05) if dz else cz
                spot = (x - BODY, z - BODY, x + BODY, z + BODY)
                sides += not any(meets(spot, s) and s[5] > lo[1] + 0.3 and s[4] < lo[1] + 1.7
                                 for other in placed for s in solids(other))
            out.append((box, round(cx, 2), round(cz, 2), len(under), sides,
                        [tuple(round(float(v), 2) for v in s) for s in under[:3]]))
    return out


def main():
    bad = 0
    for path in sys.argv[1:]:
        with open(path, encoding='utf-8') as f:
            layout = json.load(f)
        if layout.get('e5'):
            continue
        for box, x, z, under, sides, what in check(layout):
            fault = under or not sides
            bad += bool(fault)
            if fault or len(sys.argv) == 2:
                print('%-16s %-12s at %6.2f %6.2f  overlaps %d  free sides %d %s' % (layout['name'], box, x, z, under,
                      sides, what if fault else ''))
    print('%d boxes at fault' % bad)
    raise SystemExit(1 if bad else 0)


if __name__ == '__main__':
    main()
