"""Roads and paths meet in mitred corners: no wedge of bare ground at a turn, and no two strips lying in each other.

python kit/road_joins.py <layout.json> ...     check every turn for a gap (exit 1 when a map fails)

A layout lays a path as one entry per leg.  apply(), which build.py calls on the layout it has read, tells each
draped leg which way the next one goes (road_surface() then mitres the two), and lengthens flat `paving` pieces
that meet end to end until their outer edges meet; floors.one_layer() trims what then overlaps.
"""
import json
import math
import os
import sys

NEAR = 0.6          # ends this close are one joint
LIMIT = 2.0         # a mitre never runs further than this many half widths


def _unit(a, b):
    d = math.hypot(b[0] - a[0], b[1] - a[1])
    return ((b[0] - a[0]) / d, (b[1] - a[1]) / d) if d > 1e-6 else None


def offset(before, after, direction):
    """The across vector (for 1 m to the right of travel) at a joint of legs running `before` then `after`."""
    na, nb = (before[1], -before[0]), (after[1], -after[0])
    mx, mz = na[0] + nb[0], na[1] + nb[1]
    d = math.hypot(mx, mz)
    if d < 0.5:                     # doubles back: no mitre
        return (direction[1], -direction[0])
    mx, mz = mx / d, mz / d
    k = min(LIMIT, 1.0 / max(1e-6, mx * na[0] + mz * na[1]))
    return (mx * k, mz * k)


def offsets(road):
    """One across vector per point of the road."""
    points = road['points']
    legs = [_unit(a, b) or (1.0, 0.0) for a, b in zip(points, points[1:])]
    joins = road.get('joins') or [None, None]
    out = []
    for i in range(len(points)):
        before = legs[i - 1] if i else joins[0]
        after = legs[i] if i < len(legs) else joins[1]
        here = legs[min(i, len(legs) - 1)]
        out.append(offset(before or here, after or here, here))
    return out


def _legs(layout):
    """(kind, index, start, end, width, surface) of every strip of ground a joint can be made with."""
    for i, r in enumerate(layout.get('roads', []) + layout.get('paving', [])):
        if r.get('surface') and len(r['points']) > 1:
            yield 'road', i, r['points'][0], r['points'][-1], r['width'], r['surface']
    for i, item in enumerate(layout.get('place', [])):
        o = item.get('options', {})
        if item.get('asset') == 'paving' and 'w' in o and 'd' in o and max(o['w'], o['d']) >= 1:
            yaw = math.radians(item.get('yaw', 0.0))
            ux, uz = math.sin(yaw) * o['d'] / 2, math.cos(yaw) * o['d'] / 2
            x, z = item['at']
            yield 'paving', i, (x - ux, z - uz), (x + ux, z + uz), o['w'], o.get('surface')


def joints(layout):
    """[(leg, end, partner leg, partner end)] where exactly the two ends come together (best partner only)."""
    legs = list(_legs(layout))
    ends = [(k, e, leg[2 + e]) for k, leg in enumerate(legs) for e in (0, 1)]
    out = []
    for k, e, p in ends:
        best = None
        for k2, e2, q in ends:
            if k2 == k or math.dist(p, q) > NEAR or legs[k2][0] != legs[k][0]:
                continue
            like = (legs[k2][5] == legs[k][5], abs(legs[k2][4] - legs[k][4]) < 0.1, -abs(legs[k2][4] - legs[k][4]))
            if best is None or like > best[0]:
                best = (like, k2, e2)
        if best:
            out.append((legs[k], e, legs[best[1]], best[2]))
    return out


def _turn(leg, end, other, other_end):
    """(direction of travel into the joint, direction out of it) going from `leg` on to `other`."""
    mine = _unit(leg[2], leg[3])
    theirs = _unit(other[2], other[3])
    if not mine or not theirs:
        return None
    into = mine if end == 1 else (-mine[0], -mine[1])
    out = theirs if other_end == 0 else (-theirs[0], -theirs[1])
    return into, out


def apply(layout):
    """Mitre the draped roads and close the corners of flat paving (the layout in memory only)."""
    roads = layout.get('roads', []) + layout.get('paving', [])
    grow = {}
    for leg, end, other, other_end in joints(layout):
        turn = _turn(leg, end, other, other_end)
        if not turn:
            continue
        into, out = turn
        dot = into[0] * out[0] + into[1] * out[1]
        if dot < -0.85 or dot > 0.999:                  # doubles back, or runs straight on
            continue
        angle = math.acos(max(-1.0, min(1.0, dot)))
        if leg[0] == 'road':
            like = leg[5] == other[5] and abs(leg[4] - other[4]) < 0.1
            if like:
                # the other leg's heading, written the way this road runs: into it at its start, out at its end
                heading = out if end == 1 else (-out[0], -out[1])
                roads[leg[1]].setdefault('joins', [None, None])[end] = heading
        else:
            grow.setdefault(leg[1], [0.0, 0.0])[end] = min(LIMIT, math.tan(angle / 2)) * other[4] / 2
    for i, (a, b) in grow.items():
        item = layout['place'][i]
        yaw = math.radians(item.get('yaw', 0.0))
        shift = (b - a) / 2
        item['at'] = [item['at'][0] + math.sin(yaw) * shift, item['at'][1] + math.cos(yaw) * shift]
        item['options'] = dict(item['options'], d=item['options']['d'] + a + b)
    # roads whose ends differ in width or surface are run on past the joint instead
    for leg, end, other, other_end in joints(layout):
        turn = _turn(leg, end, other, other_end)
        if leg[0] != 'road' or not turn or (leg[5] == other[5] and abs(leg[4] - other[4]) < 0.1):
            continue
        into, out = turn
        dot = into[0] * out[0] + into[1] * out[1]
        if dot < -0.85 or dot > 0.999:
            continue
        run = min(LIMIT, math.tan(math.acos(max(-1.0, min(1.0, dot))) / 2)) * other[4] / 2
        road = roads[leg[1]]
        sign = 1 if end == 1 else -1
        p = road['points'][-end if end else 0]
        road['points'] = list(road['points'])
        road['points'][-1 if end else 0] = [p[0] + into[0] * run, p[1] + into[1] * run]


def corners(layout):
    """[(point, [sample points of the outer corner])] of every turn, from the layout as written."""
    out = []

    def corner(p, into, away, ha, hb):
        cross = into[0] * away[1] - into[1] * away[0]
        dot = into[0] * away[0] + into[1] * away[1]
        if abs(cross) < 0.09 or dot < -0.5:
            return
        side = 1 if cross > 0 else -1               # which normal points to the outside of the turn
        na = (side * into[1], -side * into[0])
        nb = (side * away[1], -side * away[0])
        a = (p[0] + na[0] * ha, p[1] + na[1] * ha)
        b = (p[0] + nb[0] * hb, p[1] + nb[1] * hb)
        t = ((b[0] - a[0]) * away[1] - (b[1] - a[1]) * away[0]) / cross     # where the outer edges meet
        m = (a[0] + into[0] * t, a[1] + into[1] * t)
        samples = []
        for i in range(1, 8):
            for j in range(1, 8):
                u, v = 0.04 + 0.92 * i / 8, 0.04 + 0.92 * j / 8
                top = (p[0] + (a[0] - p[0]) * u, p[1] + (a[1] - p[1]) * u)
                far = (b[0] + (m[0] - b[0]) * u, b[1] + (m[1] - b[1]) * u)
                samples.append((top[0] + (far[0] - top[0]) * v, top[1] + (far[1] - top[1]) * v))
        out.append((p, samples))

    for leg, end, other, other_end in joints(layout):
        turn = _turn(leg, end, other, other_end)
        if turn and (leg[1], end) <= (other[1], other_end):
            corner(leg[2 + end], turn[0], turn[1], leg[4] / 2, other[4] / 2)
    for r in layout.get('roads', []) + layout.get('paving', []):
        if r.get('surface'):
            for a, p, b in zip(r['points'], r['points'][1:], r['points'][2:]):
                if _unit(a, p) and _unit(p, b):
                    corner(p, _unit(a, p), _unit(p, b), r['width'] / 2, r['width'] / 2)
    return out


def _inside(p, tri):
    signs = [(b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) for a, b in zip(tri, tri[1:] + tri[:1])]
    return min(signs) >= -1e-6 or max(signs) <= 1e-6


def holes(layout, pieces):
    """[(joint, fraction of the outer corner with nothing drawn on it)] for the pieces built from the layout."""
    half = layout.get('size', 96) / 2.0
    cells = {}
    for piece in pieces:
        for (texture, level, kind), mesh in piece.meshes.items():
            if kind not in ('road', 'solid'):
                continue
            for face in mesh.faces:
                pts = [mesh.verts[i] for i in face]
                if min(p[1] for p in pts) > 60 or (kind == 'solid' and max(p[1] for p in pts) - min(p[1] for p in pts) > 0.01):
                    continue
                tri = [(p[0], p[2]) for p in pts]
                xs, zs = [p[0] for p in tri], [p[1] for p in tri]
                for i in range(int(min(xs) // 4), int(max(xs) // 4) + 1):
                    for j in range(int(min(zs) // 4), int(max(zs) // 4) + 1):
                        cells.setdefault((i, j), []).append(tri)
    out = []
    for joint, samples in corners(layout):
        inside = [s for s in samples if max(abs(s[0]), abs(s[1])) < half - 0.3]
        bare = [s for s in inside
                if not any(_inside(s, t) for t in cells.get((int(s[0] // 4), int(s[1] // 4)), ()))]
        if len(bare) > 1:
            out.append((joint, len(bare) / len(inside)))
    return out


def check(path, fixed=True):
    import contextlib
    import io
    import floors
    with open(path, encoding='utf-8') as f:
        written = json.load(f)
    with contextlib.redirect_stdout(io.StringIO()):
        pieces = floors.pieces_of(path, joined=fixed)
        if fixed:
            floors.one_layer(pieces)
    import build
    build.urban_prefabs.mitre(written.get('place', []))
    return len(corners(written)), holes(written, pieces)


def main(paths):
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path[:0] = [here, os.path.join(here, '..', 'scripts')]
    failed = 0
    print('%-28s %7s %9s' % ('map', 'turns', 'with gap'))
    for path in paths:
        with open(path, encoding='utf-8') as f:
            if 'place' not in json.load(f):
                continue
        try:
            turns, bad = check(path)
        except Exception as e:
            print('%-28s ERROR %s' % (os.path.basename(path), repr(e)[:90]), flush=True)
            failed += 1
            continue
        failed += bool(bad)
        where = ' '.join('(%.0f,%.0f %d%%)' % (p[0], p[1], 100 * f) for p, f in bad[:4])
        print('%-28s %7d %9d %s' % (os.path.splitext(os.path.basename(path))[0], turns, len(bad),
                                    'FAIL ' + where if bad else 'ok'), flush=True)
    print('%d map(s) fail' % failed)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
