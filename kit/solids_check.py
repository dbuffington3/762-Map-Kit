"""Do big solid things stand in each other, and do the pieces of a run (an aqueduct, a wall) line up and meet?

python kit/solids_check.py <layout.json> ... [--jobs 4] [--all]      exit 1 when a map fails

The pieces are looked at where build.py puts them, not where the layout says: the road rules may have moved one.
Four faults:
  inside   a building, a row block or a wall reaches more than INTO m into another building, or into a run
  moved    the road rules pushed a building, crane or wagon aside because it stood in a road, or a road runs into a
           pier of a run: what is built is not what the layout says
  step     two pieces of one run stand beside each other's line
  break    two neighbouring pieces of an arch run do not meet, or something else stands in the run's line
Walls of one kind may have openings (gates), so for walls only ends that nearly meet are looked at ("step").
--all also lists the walls' steps one by one.  Nothing is compiled or installed.
"""
import argparse
import concurrent.futures
import contextlib
import io
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(HERE, '..', 'scripts'), HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

INTO = 0.35             # two fronts may share this much (trims, plaster, a party wall)
MEET = 0.05             # pieces of an arch run meet within this
LINE = 0.05             # and stand on one line within this
# pieces that only make sense end to end: asset -> length along x from its options
RUNS = {'aqueduct_pier': lambda o: o.get('w', 11.0) + o.get('span', 8.5) * {'both': 1.0, 'none': 0.0}.get(
    o.get('arches', 'both'), 0.5)}
# made to stand on, in or against a building
JOINS = ('roof_', 'terrain_', 'city_', 'catwalk', 'perch', 'stairs', 'arcade', 'platform_canopy', 'balcony',
         'arch_fill')
try:                    # your own campaign's pieces of the same sort: JOINS in kit/urban_names.py, ignored by git
    from urban_names import JOINS as _mine
    JOINS += tuple(_mine)
except ImportError:
    pass
BIG = ('fit_', 'city_block', 'block_house', 'shop_house', 'dock_crane', 'wagon', 'locomotive', 'storage_tank')
BLOCKS = ('city_block', 'ruined_block', 'border_block', 'flat_neighbour')


class Rect:
    """A turned rectangle on the ground with a height range."""

    def __init__(self, x, z, hx, hz, yaw, y0, y1):
        self.x, self.z, self.hx, self.hz, self.y0, self.y1 = x, z, hx, hz, y0, y1
        c, s = math.cos(yaw), math.sin(yaw)
        self.u, self.v = (c, -s), (s, c)                     # its own x and z axes, as geom.turn has them

    def reach(self, axis):
        return self.hx * abs(self.u[0] * axis[0] + self.u[1] * axis[1]) + \
            self.hz * abs(self.v[0] * axis[0] + self.v[1] * axis[1])


def depth(a, b):
    """How far two rectangles stand in each other (the least push that parts them); 0 or less: they do not."""
    if min(a.y1, b.y1) - max(a.y0, b.y0) < 0.3:
        return 0.0
    dx, dz = b.x - a.x, b.z - a.z
    return min(a.reach(n) + b.reach(n) - abs(dx * n[0] + dz * n[1]) for n in (a.u, a.v, b.u, b.v))


class _Placed(Exception):
    pass


def placed(path):
    """(layout as written, [(item, piece)] as built, the road rules' report)."""
    import build
    import road_rules
    import urban_props_scene                                # noqa: F401  (registers the border block)
    kept, report, real, rules = {}, [], build.place_all, road_rules.apply

    def place_all(layout, ground, rng):
        kept['items'] = layout['place']
        kept['pieces'] = real(dict(layout, rows=[], scatter=[]), ground, rng)
        raise _Placed
    build.place_all = place_all
    road_rules.apply = lambda layout, _=None: rules(layout, report)
    try:
        import tempfile
        with tempfile.TemporaryDirectory() as work, contextlib.redirect_stdout(io.StringIO()):
            try:
                build.build(path, work)
            except _Placed:
                pass
    finally:
        build.place_all, road_rules.apply = real, rules
    with open(path, encoding='utf-8') as f:
        return json.load(f), list(zip(kept['items'], kept['pieces'])), report


def local_bounds(item):
    import assets
    p = assets.ASSETS[item['asset']](random.Random(0), **item.get('options', {}))
    return p.bounds()


def local_footprint(item):
    import assets
    return assets.ASSETS[item['asset']](random.Random(0), **item.get('options', {})).footprint


def shapes(pairs):
    """[(item, kind, [Rect])] of everything big and solid.  kind: 'house', 'run' or 'wall'."""
    import edge_check
    out = []
    for item, piece in pairs:
        name = item['asset']
        if name.startswith(JOINS) or piece.hollow:
            continue
        yaw = math.radians(item.get('yaw', 0))
        x, z = item['at']
        if name in RUNS:
            o = item.get('options', {})
            lo, hi = local_bounds(item)
            solid = piece.solids[0]
            half = min(solid.hx, solid.hz)                  # its thickness as walkers meet it, without the trims
            mid = {'left': -1, 'right': 1}.get(o.get('arches'), 0) * o.get('span', 8.5) / 4
            c, s = math.cos(yaw), math.sin(yaw)
            whole = Rect(x + c * mid, z - s * mid, RUNS[name](o) / 2, half, yaw, 0.0, hi[1])
            whole.pier = Rect(solid.cx, solid.cz, solid.hx, solid.hz, solid.yaw, 0.0, 3.0)
            out.append((item, 'run', [whole]))
        elif name in edge_check.WALLS and name != 'city_backdrop':
            out.append((item, 'wall', [Rect(s.cx, s.cz, s.hx, s.hz, s.yaw, s.y0, s.y1) for s in piece.solids]))
        elif piece.building and piece.footprint:
            lo, hi = piece.bounds()
            x0, z0, x1, z1 = piece.footprint
            if abs(math.sin(2 * yaw)) > 0.02:               # turned: a placed footprint is the square round it
                x0, z0, x1, z1 = local_footprint(item)
                c, s, mx, mz = math.cos(yaw), math.sin(yaw), (x0 + x1) / 2, (z0 + z1) / 2
                out.append((item, 'house', [Rect(x + c * mx + s * mz, z - s * mx + c * mz, (x1 - x0) / 2, (z1 - z0) / 2,
                                                 yaw, max(lo[1], hi[1] - 40), hi[1])]))
                continue
            out.append((item, 'house', [Rect((x0 + x1) / 2, (z0 + z1) / 2, (x1 - x0) / 2, (z1 - z0) / 2, 0.0,
                                             max(lo[1], hi[1] - 40), hi[1])]))
        elif name.startswith(BLOCKS) and piece.solids:
            big = max(piece.solids, key=lambda s: s.hx * s.hz)
            out.append((item, 'house', [Rect(big.cx, big.cz, big.hx, big.hz, big.yaw, big.y0, big.y1)]))
    return out


def inside(things):
    """[(depth, item, item)]"""
    found = []
    boxes = [(min(r.x - math.hypot(r.hx, r.hz) for r in rs), max(r.x + math.hypot(r.hx, r.hz) for r in rs),
              min(r.z - math.hypot(r.hx, r.hz) for r in rs), max(r.z + math.hypot(r.hx, r.hz) for r in rs))
             if rs else (1e9, -1e9, 1e9, -1e9) for _, _, rs in things]
    for i, (a, kind, ra) in enumerate(things):
        for j in range(i + 1, len(things)):
            b, other, rb = things[j]
            if kind == other and kind in ('wall', 'run'):   # walls: edge_check.py; runs: line() below
                continue
            p, q = boxes[i], boxes[j]
            if p[0] > q[1] or q[0] > p[1] or p[2] > q[3] or q[2] > p[3]:
                continue
            into = 0.0
            for r in ra:
                for s in rb:
                    if 'wall' in (kind, other):             # a wall is thin: how much of it is behind the front?
                        w, h = (r, s) if kind == 'wall' else (s, r)
                        shy = Rect(h.x, h.z, h.hx - INTO, h.hz - INTO, 0.0, h.y0, h.y1)
                        shy.u, shy.v = h.u, h.v
                        if depth(w, shy) > 0.02:
                            into = max(into, INTO + depth(w, shy))
                    else:
                        into = max(into, depth(r, s))
            if into > INTO:
                found.append((round(into, 2), a, b))
    return found


def open_road(layout, r):
    """Does every road pass this piece of a run by?"""
    import road_rules
    for a, b, w in road_rules._segments(layout):
        long = math.dist(a, b)
        u = ((b[0] - a[0]) / long, (b[1] - a[1]) / long)
        strip = Rect((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, long / 2, w / 2, 0.0, 0.0, 3.0)
        strip.u, strip.v = u, (-u[1], u[0])
        if depth(r.pier, strip) > 0.05:
            return False
    return True


def line(things):
    """Faults along the runs: [(what, metres, item, item)]."""
    runs = [(i, rs[0]) for i, kind, rs in things if kind == 'run']
    out, done = [], set()
    for k, (item, r) in enumerate(runs):
        if k in done:
            continue
        mates = [(j, i, s) for j, (i, s) in enumerate(runs) if i['asset'] == item['asset']
                 and abs(r.u[0] * s.u[1] - r.u[1] * s.u[0]) < 0.3
                 and abs((s.x - r.x) * r.v[0] + (s.z - r.z) * r.v[1]) < 2 * (r.hz + s.hz)]
        done |= {j for j, _, _ in mates}
        along = sorted([((s.x - r.x) * r.u[0] + (s.z - r.z) * r.u[1], i, s) for _, i, s in mates], key=lambda m: m[0])
        for (ta, a, ra), (tb, b, rb) in zip(along, along[1:]):
            side = abs((rb.x - ra.x) * ra.v[0] + (rb.z - ra.z) * ra.v[1])
            turn = abs(ra.u[0] * rb.u[1] - ra.u[1] * rb.u[0])
            if side > LINE or turn > 0.01:
                out.append(('step', round(max(side, turn * ra.hx), 2), a, b))
            gap = (tb - rb.hx) - (ta + ra.hx)
            if abs(gap) > MEET:
                out.append(('break', round(gap, 2), a, b))
    return out


def wall_steps(things):
    """Ends of two walls of one kind, on one line, that nearly meet but stand beside each other."""
    walls = [(i, rs[0]) for i, kind, rs in things if kind == 'wall' and len(rs) == 1]
    out = []
    for k, (a, r) in enumerate(walls):
        for b, s in walls[k + 1:]:
            if a['asset'] != b['asset'] or abs(r.u[0] * s.u[1] - r.u[1] * s.u[0]) > 0.02:
                continue
            dx, dz = s.x - r.x, s.z - r.z
            gap = abs(dx * r.u[0] + dz * r.u[1]) - r.hx - s.hx
            side = abs(dx * r.v[0] + dz * r.v[1])
            if -0.3 < gap < 0.6 and 0.08 < side < 0.6:
                out.append(('step', round(side, 2), a, b))
    return out


def check(path):
    """(map, {fault: [(metres, text)]})"""
    layout, pairs, report = placed(path)

    def say(i):
        return '%s (%g, %g)' % (i['asset'], round(i['at'][0], 1), round(i['at'][1], 1))
    things = shapes(pairs)
    found = {'inside': [(d, '%s in %s' % (say(a), say(b))) for d, a, b in inside(things)],
             'moved': [(0, '%s (%g, %g) %s: it stood in a road' % (n, at[0], at[1], what))
                       for n, what, at in report if n.startswith(BIG)]
             + [(0, '%s: a road runs into it' % say(i)) for i, kind, rs in things if kind == 'run'
                and not open_road(layout, rs[0])],
             'step': [], 'break': []}
    for what, m, a, b in line(things):
        found[what].append((m, '%s / %s' % (say(a), say(b))))
    found['wall steps'] = [(m, '%s / %s' % (say(a), say(b))) for _, m, a, b in wall_steps(things)]
    return os.path.splitext(os.path.basename(path))[0], found


def _safe(path):
    try:
        return check(path)
    except Exception as e:
        return os.path.splitext(os.path.basename(path))[0], repr(e)[:120]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('layouts', nargs='+')
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--all', action='store_true')
    args = ap.parse_args()
    paths = []
    for p in args.layouts:
        with open(p, encoding='utf-8') as f:
            if 'place' in json.load(f):
                paths.append(p)
    failed = 0
    with concurrent.futures.ProcessPoolExecutor(args.jobs) as pool:
        for name, found in pool.map(_safe, paths):
            if isinstance(found, str):
                print('%-26s ERROR %s' % (name, found), flush=True)
                failed += 1
                continue
            bad = sum(len(found[k]) for k in ('inside', 'moved', 'step', 'break'))
            failed += bool(bad)
            print('%-26s inside %-3d moved %-2d step %-2d break %-2d (walls out of line %d)  %s' % (
                name, len(found['inside']), len(found['moved']), len(found['step']), len(found['break']),
                len(found['wall steps']), 'FAIL' if bad else 'ok'), flush=True)
            for k, rows in found.items():
                if k == 'wall steps' and not args.all:
                    continue
                for m, text in sorted(rows, key=lambda r: -abs(r[0])):
                    print('    %-7s %5.2f m  %s' % (k, m, text))
    print('%d map(s) fail' % failed)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
