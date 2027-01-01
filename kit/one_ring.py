"""One ring of buildings round a city map, with the walking square reaching their fronts.

python kit/one_ring.py <layout.json> [...]

The thin row lining the inside of the walking square is taken out and the square is made a little bigger, so that
it reaches the fronts of the first row of scenery buildings, which then is the only edge.  Roads that ran to the old edge run on to the new one, and a
pavement is laid along the foot of the buildings.  Run once: the layout remembers ("ringed").
"""
import json
import sys

OUT = 1.0               # urban_mockup sets the first row's fronts 1.5 m beyond the walking square
PAVE = 3.0


def ring(layout):
    half = layout['size'] / 2.0
    blocks = [p for p in layout['place'] if p['asset'] == 'city_block']

    def reach(item):
        return max(abs(item['at'][0]), abs(item['at'][1]))

    lining = [p for p in blocks if half - 5 < reach(p) <= half and p['options'].get('d', 99) < 6]
    if layout.get('ringed') or len(lining) < 8 or not any(half < reach(p) <= half + 12 for p in blocks):
        return None
    layout['place'] = [p for p in layout['place'] if p not in lining]
    new = half + OUT
    for road in layout.get('roads', []):
        road['points'] = [[c if abs(abs(c) - half) > 0.6 else (new if c > 0 else -new) for c in p]
                          for p in road['points']]
    at = new - PAVE / 2
    for a, b in (([-new, at], [new, at]), ([-new, -at], [new, -at]), ([at, -new], [at, new]), ([-at, -new], [-at, new])):
        layout.setdefault('roads', []).append({'points': [a, b], 'width': PAVE - 0.05, 'surface': 'ground_mku_sidewalk'})
    layout['size'] = int(2 * new)
    layout['ringed'] = True
    return len(lining)


if __name__ == '__main__':
    from urban_mockup import save
    for path in sys.argv[1:]:
        with open(path, encoding='utf-8') as f:
            layout = json.load(f)
        removed = ring(layout)
        if removed is None:
            print('%s: nothing to do' % path)
        else:
            save(layout, path)
            print('%s: %d lining blocks out, walking square now %d m' % (path, removed, layout['size']))
