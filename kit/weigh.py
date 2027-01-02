"""What a map costs to draw, without compiling it: triangles, drawn objects, textures, and which assets they come from.

python kit/weigh.py <layout.json> ... [--top 12] [--game <dir>]

triangles and objects are the records build.py would write (the compiler cuts a few more at light-map edges, so the
built level has about 2% more objects).  Every object is at least one draw call.  Textures are weighed as they would be
installed (kit/texpack.py).  Compare with the game's own levels, measured on 2027-01-01: 450 000 to 1 240 000 triangles,
900 to 3500 objects, 30 to 300 textures, 4 to 13 MB of them.
"""
import argparse
import collections
import contextlib
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(HERE, '..', 'scripts'), HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def weigh(path, game=None):
    import build
    import roof_check
    import textures as own
    import texpack
    import urban_props_scene                                    # noqa: F401
    import urban_textures_art
    with open(path, encoding='utf-8') as f:
        layout = json.load(f)
    items, real = {}, build.place_all

    def place_all(layout, ground, rng):
        pieces = real(layout, ground, rng)
        items.update({id(p): i['asset'] for p, i in zip(pieces, layout['place'])})
        return pieces
    build.place_all = place_all
    try:
        kept, hold = {}, build.records

        def records(placed, ground_meshes, forest):
            kept['placed'] = list(placed)
            kept['all'] = hold(placed, ground_meshes, forest)[0]
            raise roof_check._Captured
        build.records = records
        import tempfile
        with tempfile.TemporaryDirectory() as work, contextlib.redirect_stdout(io.StringIO()):
            try:
                build.build(path, work)
            except roof_check._Captured:
                pass
    finally:
        build.place_all, build.records = real, hold
    drawn = [r for r in kept['all'] if not r.get('unseen')]
    by = collections.Counter()
    for p in kept['placed']:
        by[items.get(id(p), 'lamps, clutter, roads')] += sum(
            len(m.faces) for (t, level, kind), m in p.meshes.items() if kind != 'unseen')
    by['ground'] = sum(len(r['shape'].faces) for r in drawn if r['name'].startswith(('EO4999', 'EO5000')))
    named = {r['texture'] for r in drawn}
    size = 0
    for t in named:
        if t in own.MAKERS:
            data = own.MAKERS[t]()
            size += len(texpack.packed(data) if texpack.wanted(layout) else data)
        elif game:
            size += next((len(game.read(p)) for p in ('media/%s.dds' % t, 'media/%s.tga' % t) if game.has(p)), 0)
    return {'triangles': sum(len(r['shape'].faces) for r in drawn), 'objects': len(drawn), 'textures': len(named),
            'mb': size / 1e6, 'by': by}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('layouts', nargs='+')
    ap.add_argument('--top', type=int, default=12)
    ap.add_argument('--game')
    args = ap.parse_args()
    import settings
    import vfs
    folder = args.game or settings.get('game', '')
    game = vfs.Game(folder, mods=None) if folder and os.path.isdir(folder) else None
    for path in args.layouts:
        w = weigh(path, game)
        print('%-26s %7d triangles  %5d objects  %4d textures, %.1f MB' % (
            os.path.splitext(os.path.basename(path))[0], w['triangles'], w['objects'], w['textures'], w['mb']))
        for name, n in w['by'].most_common(args.top):
            print('    %7d  %s' % (n, name))


if __name__ == '__main__':
    main()
