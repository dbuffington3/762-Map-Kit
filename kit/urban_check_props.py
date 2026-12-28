"""Check the props (urban_props*.py) on flat ground with the kit's walk grid, and count their triangles.

python kit/urban_check_props.py [name ...]        (no names: all of them)

turn: turn points; stranded: turn points with no way to them; unreached: walking points nobody can get to;
bare: wall corners in open space without a turn point; cover: solid heights (0.45 and lower is walked over).
"""
import random
import sys

import urban_check                            # also puts scripts/ on the path
import autocorners
import walk
import urban_props


def check(name):
    piece = urban_props.PROPS[name](random.Random(3))
    drawn = sum(len(m.faces) for (_, _, kind), m in piece.meshes.items() if kind != 'inner')
    if not piece.solids:
        return {'tris': drawn, 'walked_over': True}
    pts, links, tris, half = urban_check.solve(piece)
    seen = walk.reachable(links, urban_check.outside(piece, pts, half))
    turns = [k for k, p in enumerate(pts) if p[5] == walk.CORNER]
    at = [(pts[k][0], pts[k][2], (pts[k][4][0], pts[k][4][2]), (pts[k][4][3], pts[k][4][5]))
          for k in turns if pts[k][1] < 0.5]
    world = walk.World(urban_check.flat, piece.solids)
    bare = {(round(p[0], 2), round(p[1], 2)) for cut in (1.3, 0.8) if tris
            for p, _, _ in autocorners.lacking(tris, cut, at) if not world.blocked(p, p, 0.02)}
    return {'tris': drawn, 'turn': len(turns), 'stranded': sum(not links[k] for k in turns),
            'unreached': len(pts) - len(seen), 'bare': len(bare),
            'cover': sorted({round(s.y1, 2) for s in piece.solids})}


if __name__ == '__main__':
    for name in sys.argv[1:] or urban_props.PROPS:
        print('%-22s %s' % (name, check(name)), flush=True)
