"""Checks on a layout that nothing else makes: named places and long sight lines.  Installs nothing.

python kit/check_map.py <layout.json> <scratch folder> [--long 40]

It builds the level source into the scratch folder (no compiler, no game run), then:
  * lists every game.places entry and map start/entry/exit that is inside something solid, or has no reachable
    walking point within 2 m (quest.py and the game use these positions as written: nothing moves them);
  * casts rays at standing eye height over the open ground and lists the longest clear ones.
Walls and other solids stop a ray; leaves, ground relief and anything a layout scatters without a solid do not.
Run kit/urban_check.py --layout for unreachable ground and wall corners without a turn point.
"""
import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build
import walk
import walk_decks

EYE = 1.5


def capture(layout_path, work):
    """Build, and keep what the walking grid was made of."""
    kept = {}
    real_grid, real_marks, real_graph = walk.grid, walk.marks, walk_decks.Graph.marks

    def grid(world, half, *rest):                  # the full grid: what fighters are placed by, sparse or not
        points, links = real_grid(world, half, *rest)
        kept.update(world=world, half=half, pos=[(p[0], p[1], None) for p in points],
                    links=[list(n) for n in links])
        return points, links

    def graph_marks(g, *rest):                    # decks and stairs: their points above the ground as well
        kept['deck'] = [p for p in g.pos[g.ground_count:]]
        return real_graph(g, *rest)

    walk.grid, walk_decks.Graph.marks = grid, graph_marks
    try:
        build.build(layout_path, work)
    finally:
        walk.grid, walk_decks.Graph.marks = real_grid, real_graph
    return kept


def blocked_at(world, x, z, height):
    return any(s.y0 < height < s.y1 and s.near(x, z, 0.0) for s in world.cells.get((int(x // 2), int(z // 2)), ()))


def ray(world, half, x, z, angle, step=0.25):
    dx, dz, far = math.cos(angle), math.sin(angle), 0.0
    eye = world.height(x, z) + EYE
    while True:
        u, v = x + dx * (far + step), z + dz * (far + step)
        if max(abs(u), abs(v)) > half or blocked_at(world, u, v, eye) or world.height(u, v) > eye:
            return far, (u, v)
        far += step


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('layout')
    ap.add_argument('work')
    ap.add_argument('--long', type=float, default=40.0, help='metres from which a clear line is listed')
    args = ap.parse_args()
    with open(args.layout, encoding='utf-8') as f:
        layout = json.load(f)
    kept = capture(args.layout, args.work)
    world, half, pos, links = kept['world'], kept['half'], kept['pos'], kept['links']

    named = dict(layout.get('game', {}).get('places', {}))
    for key in ('entries', 'exits'):
        named.update({'%s %d' % (key, k + 1): at for k, at in enumerate(layout.get(key, []))})
    named['start'] = layout.get('start', [0, 0])
    start = min(range(len(pos)), key=lambda k: math.dist(pos[k][:2], named['start'][:2]))
    seen = walk.reachable(links, start)
    bad = 0
    for name, at in sorted(named.items()):
        up = at[2] if len(at) > 2 else 0.0
        if up:                                  # [x, z, height above the ground]: on a roof or a deck
            near = [p for p in kept.get('deck', ()) if abs(p[0] - at[0]) <= 2.0 and abs(p[2] - at[1]) <= 2.0
                    and abs(p[1] - world.height(at[0], at[1]) - up) < 1.0]
        else:
            near = [k for k in seen if abs(pos[k][0] - at[0]) <= 2.0 and abs(pos[k][1] - at[1]) <= 2.0]
        inside = not up and world.blocked(at[:2], at[:2], 0.2)
        if inside or not near:
            bad += 1
            print('BAD PLACE %s %s: %s' % (name, at, 'in or against something solid' if inside
                                           else 'no reachable walking point within 2 m'))
    print('places: %d checked, %d bad' % (len(named), bad))

    lines, edge = [], half - 1.0
    z = -edge
    while z <= edge:
        x = -edge
        while x <= edge:
            if not world.blocked((x, z), (x, z), 0.3):
                for k in range(24):
                    far, end = ray(world, half, x, z, k * math.pi / 12)
                    lines.append((far, (x, z), end))
            x += 4.0
        z += 4.0
    if not lines:
        raise SystemExit('no open ground found')
    lengths = sorted(l[0] for l in lines)
    print('sight lines: median %.0f m, 90th percentile %.0f m, longest %.0f m, over %.0f m: %.1f%%'
          % (lengths[len(lengths) // 2], lengths[len(lengths) * 9 // 10], lengths[-1], args.long,
             100.0 * sum(v >= args.long for v in lengths) / len(lengths)))
    listed = []
    for far, a, b in sorted(lines, reverse=True):
        if far < args.long or len(listed) == 8:
            break
        if all(math.dist(a, c) + math.dist(b, d) > 20 and math.dist(a, d) + math.dist(b, c) > 20 for c, d in listed):
            listed.append((a, b))
            print('  %.0f m from (%.0f, %.0f) to (%.0f, %.0f)' % (far, a[0], a[1], b[0], b[1]))


if __name__ == '__main__':
    main()
