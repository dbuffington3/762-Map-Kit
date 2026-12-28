"""Write docs/ASSETS-URBAN.md from the props themselves.

python kit/urban_catalogue_props.py <pictures folder as seen from docs/> [<notes file to put at the end>]
"""
import inspect
import random
import sys

import urban_check                            # noqa: F401  (also puts scripts/ on the path)
import urban_check_props
import urban_props

COVER = {
    'plaza_monument': 'Plinth 1.05 (half) with 8 turn points; shaft, column or statue blocks to 5-6 (full).',
    'stele': 'Full (2.3), turn points at both ends.',
    'fountain_grand': 'Basin wall 1.0 (half) all round; centre full. Octagon, so no turn points.',
    'fountain_small': '0.8 (low).', 'bandstand': 'Balustrade 1.05 on four sides (half), four ways in; columns.',
    'planter_large': 'Walls 1.05 (half), corner piers 2.1 (full), turn points at the corners.',
    'grove_planter': 'Walls 1.05 (half), corner piers 2.1 (full), turn points at the corners.',
    'planter_small': '1.05 (half). Square: turn points at its corners; octagon and round: none.',
    'palm_planter': '1.05 pot (half, small).', 'hedge': 'Hides to 1.05; turn points at the ends.',
    'garden_border': 'Hedges 0.95 (half) and a small planter.', 'news_kiosk': 'Full (2.25), turn points.',
    'stall_slope': 'Counter 0.85; back canvas stops walking.', 'poster_column': 'Full (2.6), narrow.',
    'park_bench': 'Stops walking (0.8); thin.', 'curved_bench': 'Stops walking (0.7).',
    'produce_cart': '1.0 (half).', 'ice_cream_cart': '1.05 (half).',
}
FRONT = 'Wall piece: origin on the wall face, sticks out to +z. No collision.'


def extent(piece):
    pts = [v for (_, _, kind), m in piece.meshes.items() if kind != 'inner' for v in m.verts]
    return tuple(max(v[k] for v in pts) - min(v[k] for v in pts) for k in (0, 1, 2))


def main(pictures, notes=None):
    out = ['# Urban props catalogue', '',
           'Assets from `kit/urban_props*.py`. `kit/urban_prefabs.py` loads them by itself, so a layout names them like '
           'any other piece: `{"asset": "planter_large", "at": [x, z], "yaw": 0, "options": {}}`.', '',
           'Sizes are width x height x depth in metres for one sample (seed 3); options left out are chosen at random '
           'from the layout seed. Heights for cover: a standing fighter is about 1.8 (measured from the body mesh: '
           '1.58 without the head); a crouching one about 1.2 (estimate, not measured). Half cover is 1.05, full 2.1.',
           'Benches, chairs, lamps and the like that stop walking but are not listed as cover are too thin to count on.',
           '', 'Pictures are Blender renders (high camera, then eye level), not game screenshots. They are kept outside '
           'the repository because some show the game\'s textures.', '']
    for group, functions in urban_props.CATALOGUE.items():
        out += ['## ' + group, '']
        for f in functions:
            name = f.__name__
            piece = f(random.Random(3))
            w, h, d = extent(piece)
            res = urban_check_props.check(name)
            params = list(inspect.signature(f).parameters)[1:]
            cover = COVER.get(name) or (FRONT if group == 'facades' else 'Walked over.' if res.get('walked_over')
                                        else 'Stops walking; not meant as cover.')
            out += ['### `%s`' % name,
                    '%.1f x %.1f x %.1f m, %d triangles. Options: %s.' % (w, h, d, res['tris'],
                                                                      ', '.join(params) if params else 'none'),
                    ' '.join((f.__doc__ or '').split()), 'Cover: ' + cover, '',
                    '![%s](%s/%s_high.jpg) ![%s at eye level](%s/%s_eye.jpg)' % (name, pictures, name, name, pictures,
                                                                              name), '']
    if notes:
        with open(notes, encoding='utf-8') as f:
            out.append(f.read())
    with open(__file__.rsplit('kit', 1)[0] + 'docs/ASSETS-URBAN.md', 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(out))
    print('catalogue: %d assets' % len(urban_props.PROPS))


if __name__ == '__main__':
    main(*sys.argv[1:3])
