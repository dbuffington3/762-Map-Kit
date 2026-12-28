"""Turn a town layout (yours, with its story) into a blank battle map that is safe to share.

python kit/blank_layout.py <layout.json> <out.json> --work <folder> [--title "Old Square"] [--visit X Y]

Kept: the town itself.  Removed: every character, quest, journal line, shop and New Game change.  Shop signs that are
your own names (kit/urban_names.py) become the kit's public ones.  Where an ambush puts the defenders, and two patrol
loops, are picked from the walking points, which means building the walk grid once (minutes for a town).
Read the result before publishing it: names typed into asset options or the layout's name are yours to check.
"""
import argparse
import ast
import json
import math
import os
import sys

KIT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KIT)


def literal(path, name):
    with open(path, encoding='utf-8') as f:
        for node in ast.walk(ast.parse(f.read())):
            if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', None) == name:
                return ast.literal_eval(node.value)
    raise SystemExit('%s: no %s' % (path, name))


PUBLIC = literal(os.path.join(KIT, 'urban_textures_art.py'), 'SIGNS')
mine = os.path.join(KIT, 'urban_names.py')
OWN = literal(mine, 'SIGNS') if os.path.exists(mine) else PUBLIC
SIGN = dict(zip(OWN, PUBLIC))


def spread(points, count, first, gap=3.0):
    """Farthest point sampling: `count` of `points`, starting with the one nearest `first`."""
    if not points:
        return []
    out = [min(points, key=lambda p: math.dist(p, first))]
    best = [math.dist(p, out[0]) for p in points]
    while len(out) < count:
        k = max(range(len(points)), key=best.__getitem__)
        if best[k] < gap:
            break
        out.append(points[k])
        best = [min(b, math.dist(p, points[k])) for b, p in zip(best, points)]
    return out


def walking_points(path, work):
    """Build the layout offline and keep what the walk grid made: positions, links and which are inside a building."""
    import walk
    import walk_decks
    import urban_check
    kept = {}
    real_marks, real_graph = walk.marks, walk_decks.Graph.marks

    def marks(points, links, height, move, *more):
        kept.update(pos=[(p[0], p[1], p[2]) if len(p) > 5 else (p[0], 0.0, p[1]) for p in points], links=links,
                    building=[False] * len(points))
        return real_marks(points, links, height, move, *more)

    def graph_marks(g, move, *more):
        kept.update(pos=g.pos, links=g.links, building=[False] * len(g.pos))
        return real_graph(g, move, *more)

    walk.marks, walk_decks.Graph.marks = marks, graph_marks
    try:
        urban_check.check_layout(path, work)                 # also prints what cannot be reached
    finally:
        walk.marks, walk_decks.Graph.marks = real_marks, real_graph
    return kept


def battle(layout, got):
    pos, links = got['pos'], got['links']
    half = layout['size'] / 2 - 4
    start = tuple(layout['start'])
    left, seen = set(range(len(pos))), set()                 # the largest connected piece
    while left:
        group = {left.pop()}
        todo = list(group)
        while todo:
            for j in links[todo.pop()]:
                if j in left:
                    left.discard(j)
                    group.add(j)
                    todo.append(j)
        seen = max(seen, group, key=len)
    live = [k for k in seen if abs(pos[k][0]) <= half and abs(pos[k][2]) <= half]
    hilly = bool(layout.get('plateaus'))                    # there, height says nothing about roofs
    low = [k for k in live if (hilly or pos[k][1] < 0.5) and not got['building'][k]]
    high = [] if hilly else [(pos[k][0], pos[k][2]) for k in live if 2.5 < pos[k][1] < 7.5]
    flat = [(pos[k][0], pos[k][2]) for k in low] or [(pos[k][0], pos[k][2]) for k in live]
    cover = [e['at'] for e in layout['place'] if e['asset'] in (
        'barricade', 'sandbags', 'crates', 'fit_crate', 'low_wall', 'container', 'stack', 'dumpster', 'planter',
        'kiosk', 'market_stall', 'rubble_pile', 'fountain', 'monument', 'bench') or e['asset'] in
        ('chevi', 'benz', 'ford', 'willys', 'gaz', 'uaz', 'hilux', 'ural', 'ural_tent', 'ural_civ', 'unimog')]
    near = [p for p in flat if any(math.dist(p, c) < 3.0 for c in cover)]
    size = layout['size']
    attack = []                                             # the nearest five, a little apart (the grid is thinned)
    for p in sorted(flat, key=lambda p: math.dist(p, start)):
        if len(attack) < 5 and all(math.dist(p, q) >= 2.0 for q in attack):
            attack.append(p)
    away = [p for p in (near if len(near) > 60 else flat) if math.dist(p, start) > 0.42 * size]
    away = away or [p for p in flat if math.dist(p, start) > 0.3 * size]
    centre = (sum(p[0] for p in away) / len(away), sum(p[1] for p in away) / len(away))
    mid = [p for p in (near or flat) if math.dist(p, start) > 0.3 * size]
    guard = spread(away, 16, centre, 5.0)
    taken = guard + attack
    free = lambda pts, gap=4.0: [p for p in pts if all(math.dist(p, q) > gap for q in taken)]
    roofs = [p for p in high if math.dist(p, start) > 0.3 * size]
    sniper = spread(free(roofs or away), 3, centre, 20.0)
    taken += sniper
    gunner = spread(free(mid), 2, (centre[0] * 0.5, centre[1] * 0.5), 25.0)
    taken += gunner
    commander = spread(free(away) or free(flat, 2.0), 1, centre)
    taken += commander
    defend = spread(free([p for p in away if math.dist(p, centre) < 40], 2.0), 5, centre, 4.0)
    if len(defend) < 5:                                     # a thin grid: take more from further out
        taken += commander + defend
        defend += spread(free(flat, 2.0), 5 - len(defend), centre, 4.0)

    def loop(c, r):
        nodes = [min(flat, key=lambda p: math.dist(p, (c[0] + dx, c[1] + dz))) for dx, dz in
                 ((-r, -r), (r, -r), (r, r), (-r, r))]
        return [list(map(lambda v: round(v, 1), p)) for p in nodes]

    other = max(away, key=lambda p: math.dist(p, centre))
    round_ = lambda pts: [[round(x, 1), round(z, 1)] for x, z in pts]
    places = {'attack': round_(attack), 'guard': round_(guard), 'sniper': round_(sniper),
              'machinegunner': round_(gunner), 'commander': round_(commander), 'defend': round_(defend)}
    patrols = [{'name': layout['name'] + '_patrol_a', 'nodes': loop(centre, size * 0.12)},
               {'name': layout['name'] + '_patrol_b', 'nodes': loop(((other[0] + centre[0]) / 2,
                                                                     (other[1] + centre[1]) / 2), size * 0.08)}]
    return places, patrols


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('layout')
    ap.add_argument('out')
    ap.add_argument('--work', required=True, help='scratch folder for the offline build, no spaces')
    ap.add_argument('--title')
    ap.add_argument('--visit', nargs=2, type=int, help="world map square for looking round")
    args = ap.parse_args()
    with open(args.layout, encoding='utf-8') as f:
        layout = json.load(f)
    name = os.path.splitext(os.path.basename(args.out))[0]
    for e in layout['place']:
        options = e.get('options', {})
        if options.get('sign'):
            options['sign'] = SIGN.get(options['sign'], options['sign'])
            if options['sign'] not in PUBLIC:
                raise SystemExit('sign %r is not one of the public ones' % options['sign'])
    title = args.title or name.replace('mk_', '').replace('_', ' ').title()
    game = {'id': 'Mk' + title.replace(' ', ''), 'battle': True}
    if args.visit:
        game['visit'] = args.visit
    layout.update(name=name, title=title, game=game,
                  description='A blank town battle map: %s. No characters or quests.' % title.lower())
    layout['battle_places'], layout['patrols'] = battle(layout, walking_points(args.layout, args.work))
    with open(args.out, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(layout, f, indent=1)
    print(args.out, {k: len(v) for k, v in layout['battle_places'].items()})


if __name__ == '__main__':
    main()
