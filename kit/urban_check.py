"""Check urban prefabs on flat ground with the kit's own walk grid: ways in, exits, decks, turn points.

python kit/urban_check.py [name ...]                     (no names: every urban prefab)
python kit/urban_check.py --text [name ...]              lettering that would read backwards
python kit/urban_check.py --layout <layout.json> <dir>    a whole map: where can nobody go?  Use after placing
                                                          pieces close together.
"""
import contextlib
import io
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import urban_prefabs
import geom
import walk
import walk_decks
import autocorners


def flat(x, z):
    return 0.0


def solve(piece, extra=()):
    """What build.py does for one piece on flat ground: (points (x, y, z, building, normals, flags), links)."""
    lo, hi = piece.bounds()
    half = math.ceil(max(abs(lo[0]), abs(hi[0]), abs(lo[2]), abs(hi[2]))) + 4
    solids = piece.solids + list(extra)
    tris = [tuple(m.verts[i] for i in face) for (t, level, kind), m in piece.meshes.items()
            if kind == 'solid' and level == 1 for face in m.faces]
    world = walk.World(flat, solids)
    prints = [(1,) + piece.footprint] if piece.building else []
    with contextlib.redirect_stdout(io.StringIO()):
        points, links = walk.grid(world, half - 1.0, prints, piece.doors, tris)
    if piece.decks:
        g = walk_decks.add_decks(points, links, piece.decks, world, tris)
        pts = [(p[0], p[1], p[2], g.number[k], g.normals[k], g.flags[k]) for k, p in enumerate(g.pos)]
        links = [list(n) for n in g.links]
    else:
        pts = [(x, 0.0, z, n, normals, flags) for x, z, normals, n, flags in points]
    return pts, links, tris, half


def outside(piece, pts, half):
    return min(range(len(pts)), key=lambda k: math.dist((pts[k][0], pts[k][2]), (-half + 2, half - 2)) + 100 * pts[k][1])


def seal(door):
    x, z, ox, oz = door
    return geom.Solid(x, z, 1.9 if oz else 0.25, 0.25 if oz else 1.9, 0.0, 3.0)


def exterior(piece):
    x0, z0, x1, z1 = piece.footprint
    return [d for d in piece.doors if 0 <= min(d[0] - x0, x1 - d[0], d[1] - z0, z1 - d[1]) < 0.15]


def check(name, **options):
    piece = urban_prefabs.URBAN[name](random.Random(3), **options)
    pts, links, tris, half = solve(piece)
    seen = walk.reachable(links, outside(piece, pts, half))
    turns = [k for k, p in enumerate(pts) if p[5] == walk.CORNER]
    ground_turns = [(pts[k][0], pts[k][2], (pts[k][4][0], pts[k][4][2]), (pts[k][4][3], pts[k][4][5]))
                    for k in turns if pts[k][1] < 0.5]
    lack = autocorners.lacking(tris, 1.3, ground_turns) if tris else []
    low = autocorners.lacking(tris, 0.8, ground_turns) if tris else []
    world = walk.World(flat, piece.solids)      # a "corner" inside something solid is where two boxes meet
    real = [v for v in lack + low if not world.blocked(v[0], v[0], 0.02)]
    out = {'points': len(pts), 'turn': len(turns), 'stranded': sum(not links[k] for k in turns),
           'unreached': len(pts) - len(seen),
           'lacking': sorted({(round(p[0], 2), round(p[1], 2)) for p, _, _ in real}),
           'tris': sum(len(m.faces) for m in piece.meshes.values())}
    if piece.decks:
        up = [k for k, p in enumerate(pts) if p[1] > 0.5]
        out['deck'] = '%d/%d reached' % (sum(k in seen for k in up), len(up))
    if piece.building:
        inside = [k for k, p in enumerate(pts) if p[3] == 1]
        out['inside'] = '%d/%d reached' % (sum(k in seen for k in inside), len(inside))
        doors = exterior(piece)
        real = 0
        for d in doors:                       # every other outside door sealed: can this one still be used?
            got, lk, _, h = solve(piece, [seal(o) for o in doors if o is not d])
            reach = walk.reachable(lk, outside(piece, got, h))
            mine = [k for k, p in enumerate(got) if p[3] == 1]
            real += sum(k in reach for k in mine) > 0.6 * len(mine)
        out['exits'] = '%d/%d' % (real, len(doors))
    return out


def check_layout(path, work):
    """Build the layout (into `work`) and list every group of walking points that cannot be got to."""
    import build
    import json
    kept = {}
    real_marks, real_graph = walk.marks, walk_decks.Graph.marks

    def marks(points, links, height, move, *more):
        kept['pos'] = [(p[0], 0.0, p[1]) for p in points]
        kept['turn'] = [p[4] == walk.CORNER for p in points]
        kept['links'] = links
        return real_marks(points, links, height, move, *more)

    def graph_marks(g, move, *more):
        kept['pos'], kept['links'] = g.pos, g.links
        kept['turn'] = [f == walk.CORNER for f in g.flags]
        return real_graph(g, move, *more)

    real_grid = walk.grid

    def grid(world, half, footprints, doors, tris, spacing=1):
        kept['world'], kept['tris'], kept['half'] = world, tris, half
        points, links = real_grid(world, half, footprints, doors, tris, spacing)
        kept['grid'] = [(x, z, (n[0], n[2]), (n[3], n[5])) for x, z, n, _, f in points if f == walk.CORNER]
        return points, links

    walk.marks, walk_decks.Graph.marks, walk.grid = marks, graph_marks, grid
    try:
        build.build(path, work)
    finally:
        walk.marks, walk_decks.Graph.marks, walk.grid = real_marks, real_graph, real_grid
    with open(path, encoding='utf-8') as f:
        at = json.load(f).get('start', (0, 0))
    pos, links = kept['pos'], kept['links']
    start = min(range(len(pos)), key=lambda k: math.dist((pos[k][0], pos[k][2]), at) + 100 * (pos[k][1] > 1.5))
    left = set(range(len(pos))) - walk.reachable(links, start)
    print('%d walking points cannot be got to, %d of them turn points' % (len(left), sum(kept['turn'][k] for k in left)))
    while left:
        group, todo = [], [left.pop()]
        while todo:
            k = todo.pop()
            group.append(k)
            for j in links[k]:
                if j in left:
                    left.discard(j)
                    todo.append(j)
        xs, ys, zs = zip(*(pos[k] for k in group))
        print('  %4d points at x %.1f..%.1f, height %.1f..%.1f, z %.1f..%.1f'
              % (len(group), min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)))
    world, half = kept['world'], kept['half']
    bare = sorted({(round(p[0], 1), round(p[1], 1)) for cut in (1.3, 0.8)
                   for p, _, _ in autocorners.lacking(kept['tris'], cut, kept['grid'])
                   if abs(p[0]) <= half and abs(p[1]) <= half and not world.blocked(p, p, 0.02)})
    print('%d wall corners in open space without a turn point%s' % (len(bare), ': %s' % bare if bare else ''))


# textures whose picture can be told from its mirror image: lettering, hung things, stencils
LETTERED = ('mku_signs', 'mku_dc_posters', 'mku_dc_graffiti', 'mku_dc_wall_ads', 'mku_dc_bills', 'mku_fc_', 'mku_fw_',
            'mku_crate', 'mku_dumpster', 'mku_mural', 'obj_metal@container_0')


def mirrored(names=None):
    """{name: {texture: faces}} of the lettered pictures that read backwards from the side they face."""
    import numpy as np
    import assets
    import urban_textures
    lettered = {t for t in list(urban_textures.MAKERS) if any(k in t for k in LETTERED)}
    lettered |= set(assets.CONTAINERS)
    every, bad = dict(urban_prefabs.URBAN), {}
    every.update(assets.ASSETS if names else {n: f for n, f in assets.ASSETS.items()
                                              if f.__module__.startswith('urban')})
    for name in names or sorted(every):
        for seed in (1, 2, 3, 5, 8):
            try:
                piece = every[name](random.Random(seed))
            except Exception as error:
                bad[name] = {'ERROR': repr(error)}
                break
            for (texture, _, _), mesh in piece.meshes.items():
                if texture not in lettered:
                    continue
                count = 0
                for f in mesh.faces:
                    a, b, c = (np.array(mesh.verts[i], float) for i in f)
                    ta, tb, tc = (np.array(mesh.uvs[i], float) for i in f)
                    d, e = tb - ta, tc - ta
                    det = d[0] * e[1] - d[1] * e[0]
                    if abs(det) < 1e-9:
                        continue
                    du = ((b - a) * e[1] - (c - a) * d[1]) / det
                    dv = ((c - a) * d[0] - (b - a) * e[0]) / det
                    normal = np.cross(b - a, c - a)
                    count += np.dot(np.cross(du, dv), normal) < 0
                if count:
                    row = bad.setdefault(name, {})
                    row[texture] = max(row.get(texture, 0), int(count))
    return bad


if __name__ == '__main__':
    if sys.argv[1:2] == ['--text']:
        for name, row in mirrored(sys.argv[2:] or None).items():
            print('%-18s backwards: %s' % (name, row))
        raise SystemExit
    if sys.argv[1:2] == ['--layout']:
        check_layout(*sys.argv[2:4])
        sys.exit()
    for name in sys.argv[1:] or urban_prefabs.URBAN:
        print('%-16s %s' % (name, check(name)), flush=True)
