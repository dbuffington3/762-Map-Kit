"""Keep the ground under every outdoor stair to the stair's own slope.

A layout's height field already slopes evenly under its terrain_stair pieces, but the ground is then levelled along
streets, and a street that stops at a stair's foot and starts again at its head pulls the earth up through the treads.
This marks where the stairs are on the field, for terrain.Terrain to leave alone."""
import math


def apply(layout):
    """Returns how many stairs were marked."""
    fields = [p for p in layout.get('plateaus', []) if 'field' in p]
    stairs = [p for p in layout.get('place', []) if p['asset'] == 'terrain_stair']
    if not fields or not stairs:
        return 0
    marks = []
    for item in stairs:
        a = math.radians(item.get('yaw', 0.0))
        o = item['options']
        marks.append((item['at'][0], item['at'][1], math.sin(a), math.cos(a), o['length'], o['width'] / 2 + 0.5))
    fields[0]['stairs'] = marks
    return len(marks)
