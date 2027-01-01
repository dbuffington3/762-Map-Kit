"""Scatter graffiti unevenly over the blank walls of a layout: terrace retaining walls, the closed blocks and the
border walls.  Some walls get a cluster of overlapping pieces, most get none.

python kit/urban_tags.py <layout.json> [--spots 24] [--seed 11]

Graffiti already in the layout is taken out first, so it can be run again with another seed.
"""
import argparse
import json
import math
import random

# asset: (option giving the wall's length, its default, how far in front of the item the face stands)
WALLS = {'terrain_retaining': ('length', 6.0, lambda o: 2.2), 'border_wall': ('length', 8.0, lambda o: 0.25),
         'city_block': ('w', 9.0, lambda o: o.get('d', 10.0) / 2), 'border_block': ('w', 12.0, lambda o: o.get('d', 8.0) / 2)}


def faces(layout):
    """(middle x, z, yaw in degrees, length) of every usable wall face that looks into the walking square."""
    half = layout['size'] / 2.0
    for item in layout['place']:
        if item['asset'] not in WALLS:
            continue
        key, default, out = WALLS[item['asset']]
        options = item.get('options', {})
        length, off = options.get(key, default), out(options)
        yaw = item.get('yaw', 0)
        a = math.radians(yaw)
        x, z = item['at'][0] + math.sin(a) * off, item['at'][1] + math.cos(a) * off
        if item['asset'] == 'city_block' and not yaw and abs(x) > half - 15:
            continue                                # a row at the side edge: its face towards the map is its end
        if max(abs(x), abs(z)) < half + 3 and length >= 3.0:
            yield x, z, yaw, length


def scatter(layout, spots=24, seed=11):
    rng = random.Random(seed)
    layout['place'] = [i for i in layout['place'] if i['asset'] != 'graffiti']
    walls = list(faces(layout))
    rng.shuffle(walls)
    last, added = None, 0
    for x, z, yaw, length in walls[:spots]:
        many = rng.choice((1, 1, 1, 2, 2, 4))
        a = math.radians(yaw)
        along = rng.uniform(-0.35, 0.35) * length
        for k in range(many):
            width = round(min(rng.uniform(1.3, 3.4), length - 0.4), 2)
            shift = max(-(length - width) / 2, min((length - width) / 2, along + k * rng.uniform(0.9, 2.0)))
            n = rng.choice([p for p in range(8) if p != last])
            last = n
            out = 0.004 * k                                     # later paint lies over earlier
            layout['place'].append({'asset': 'graffiti',
                                    'at': [round(x + math.cos(a) * shift + math.sin(a) * out, 3),
                                           round(z - math.sin(a) * shift + math.cos(a) * out, 3)],
                                    'yaw': yaw, 'options': {'n': n, 'width': width,
                                                            'y': round(rng.uniform(0.15, 1.1), 2)}})
            added += 1
    return added, len(walls)


if __name__ == '__main__':
    from urban_mockup import save
    ap = argparse.ArgumentParser()
    ap.add_argument('layout')
    ap.add_argument('--spots', type=int, default=24)
    ap.add_argument('--seed', type=int, default=11)
    args = ap.parse_args()
    with open(args.layout, encoding='utf-8') as f:
        layout = json.load(f)
    added, walls = scatter(layout, args.spots, args.seed)
    save(layout, args.layout)
    print('%s: %d pieces of graffiti on %d of %d walls' % (args.layout, added, min(args.spots, walls), walls))
