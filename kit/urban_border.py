"""Make the chosen edges of a layout one solid row of cheap buildings.

python kit/urban_border.py <layout.json> north,south

The scenery blocks beyond the walking square on those sides are taken out (both rows of them) and one row of
border_block goes in, end to end, with no gap left for a street.  The other sides are left as they are.
Water is not looked for: do not use it on a side that ends in water.
"""
import json
import random
import sys

SIDES = {'north': (1, 1), 'south': (1, -1), 'east': (0, 1), 'west': (0, -1)}      # (axis of 'at', sign)


def border(layout, sides, seed=7):
    rng = random.Random(seed)
    half = layout['size'] / 2.0
    place = layout['place']
    if layout.get('backdrop'):              # walled by the picture: blocks beyond it would never be seen
        return 0

    def beyond(item, side):
        axis, sign = SIDES[side]
        at = item['at']
        return item['asset'] in ('city_block', 'border_block') and at[axis] * sign > half \
            and abs(at[axis]) >= abs(at[1 - axis])

    removed = 0
    for side in sides:
        kept = [i for i in place if not beyond(i, side)]
        removed += len(place) - len(kept)
        place = kept
        axis, sign = SIDES[side]
        end, along, deep = half + 12.0, -(half + 12.0), 8.0
        while along < end - 0.01:
            wide = rng.uniform(10.0, 17.0)
            if end - along - wide < 8.0:
                wide = end - along
            at = [0.0, 0.0]
            at[axis] = round(sign * (half + 1.0 + deep / 2), 2)
            at[1 - axis] = round(along + wide / 2, 2)
            place.append({'asset': 'border_block', 'at': at, 'yaw': ((180 if sign > 0 else 0) if axis == 1 else (270 if sign > 0 else 90)),
                          'options': {'w': round(wide, 2), 'd': deep, 'storeys': rng.randint(2, 4)}})
            along += wide
    layout['place'] = place
    return removed


def fill(layout, side):
    """A concrete wall across every gap in the outermost row of buildings that stands inside the walking square on
    the east or west side (yaw 0 blocks: w runs out towards the edge, d along it)."""
    axis, sign = SIDES[side]
    assert axis == 0, 'fill works on the east and west sides'
    half = layout['size'] / 2.0
    row = [i for i in layout['place'] if i['asset'] == 'city_block' and not i.get('yaw')
           and half - 15 < i['at'][0] * sign <= half]
    if not row:
        return 0
    face = min(i['at'][0] * sign - i['options']['w'] / 2 for i in row) + 0.3
    spans = sorted((i['at'][1] - i['options']['d'] / 2, i['at'][1] + i['options']['d'] / 2) for i in row)
    last, walls = -half, 0
    for a, b in spans + [(half, half)]:
        if a - last > 0.3:
            layout['place'].append({'asset': 'border_wall', 'at': [round(sign * face, 2), round((last + a) / 2, 2)],
                                    'yaw': 270 if sign > 0 else 90, 'options': {'length': round(a - last + 0.6, 2)}})
            walls += 1
        last = max(last, b)
    return walls


if __name__ == '__main__':
    from urban_mockup import save
    path, sides = sys.argv[1], sys.argv[2].split(',')
    with open(path, encoding='utf-8') as f:
        layout = json.load(f)
    removed = border(layout, sides)
    save(layout, path)
    print('%s: %d blocks out, %d border blocks in' % (path, removed,
                                                       sum(i['asset'] == 'border_block' for i in layout['place'])))
