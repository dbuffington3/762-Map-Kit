"""Move world map squares apart until none overlap, keeping each as near its true spot as it can, on dry land.

python kit/worldmap_spread.py <table.json> [--gap 20]

Rewrites the table's places[].at; where each started is kept in true_at, so running it again starts from the truth.
Look at the result with `worldmap.py preview` before installing.  docs/WORLDMAP.md.
"""
import argparse
import json
import math
import random

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('table')
ap.add_argument('--gap', type=float, default=20.0, help='least distance, map units (a square is about 18 at 4096)')
args = ap.parse_args()
PATH, GAP = args.table, args.gap
with open(PATH, encoding='utf-8') as f:
    table = json.load(f)


def inside(p, poly):
    x, y, hit = p[0], p[1], False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def dry(p):
    if not (10 <= p[0] <= 490 and 10 <= p[1] <= 490):
        return False
    if any(inside(p, i) for i in table.get('islands', [])):
        return True
    return not any(inside(p, s) for s in table.get('sea', [])) and not any(inside(p, l['points']) for l in table.get('lakes', []))


places = table['places']
for p in places:
    p.setdefault('true_at', p['at'])
home = [p['true_at'] for p in places]
pos = [list(map(float, h)) for h in home]
rnd = random.Random(1)


def clash(a, b):                                           # squares overlap when both offsets are under a side
    return max(abs(a[0] - b[0]), abs(a[1] - b[1])) < GAP - 0.05


for step in range(6000):
    moved = False
    for i in range(len(pos)):
        for j in range(i + 1, len(pos)):
            if not clash(pos[i], pos[j]):
                continue
            moved = True
            dx, dy = pos[j][0] - pos[i][0], pos[j][1] - pos[i][1]
            if abs(dx) + abs(dy) < 0.5:
                dx, dy = rnd.uniform(-1, 1), rnd.uniform(-1, 1)
            axis = 0 if abs(dx) >= abs(dy) else 1          # push along the easier way out
            d = (dx, dy)[axis]
            push = (GAP - abs(d)) * 0.26 * (1 if d >= 0 else -1)
            for k, s in ((i, -1), (j, 1)):
                new = list(pos[k])
                new[axis] += s * push
                new[1 - axis] += s * rnd.uniform(-0.3, 0.3)
                if dry(new):
                    pos[k] = new
    if step < 4000:                                        # a gentle pull home
        for i, h in enumerate(home):
            new = [pos[i][0] + (h[0] - pos[i][0]) * 0.004, pos[i][1] + (h[1] - pos[i][1]) * 0.004]
            if dry(new):
                pos[i] = new
    elif not moved:
        break
for p, q in zip(places, pos):
    p['at'] = [round(q[0]), round(q[1])]
# any square still caught between others goes to the nearest free dry spot
for i, p in enumerate(places):
    if any(clash(p['at'], q['at']) for q in places if q is not p):
        spots = sorted(((x, y) for x in range(10, 491) for y in range(10, 491)), key=lambda c: math.dist(c, p['true_at']))
        p['at'] = list(next(c for c in spots if dry(c) and not any(clash(c, q['at']) for q in places if q is not p)))
left = [(a['id'], b['id']) for i, a in enumerate(places) for b in places[i + 1:] if clash(a['at'], b['at'])]
shift = sorted(math.dist(p['at'], p['true_at']) for p in places)
print(len(places), 'places; still overlapping:', len(left), left[:8])
print('moved: median %.0f, largest %.0f units' % (shift[len(shift) // 2], shift[-1]), '; in water:',
      [p['id'] for p in places if not dry(p['at'])])
open(PATH, 'w', encoding='utf-8').write(json.dumps(table, ensure_ascii=False, indent=1) + '\n')
