"""A walkable upper floor has its stair inside, and what is over it lifts when a fighter stands there.

python kit/upper_check.py <layout.json> ... ; ends "N map(s) fail", exit 1 when N is not 0

Looks at every building the layout places.  A walking surface 2 m or more up, inside its outline, is either a
FLOOR (something of the building is over it) or a ROOF (open sky).
  fails   a floor with no stair inside the outline;
  fails   a floor whose cover is not a higher level than the floor (the game would leave it on);
  listed  walkable roofs and how they are reached, for information: an outside stair is meant for the roof of a
          building nobody enters, or for a quest.
"""
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'scripts'))
from wire_check import _piece, as_built       # noqa: E402  (also registers the prefabs)

HIGH = 2.0
INSET = 0.6


def _column(piece, x, z):
    """[(height, level)] of the piece's faces crossing the upright line at x, z."""
    out = []
    for (texture, level, kind), mesh in piece.meshes.items():
        if kind == 'inner':
            continue
        for face in mesh.faces:
            a, b, c = (mesh.verts[i] for i in face)
            d = (b[0] - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (b[2] - a[2])
            if abs(d) < 1e-6:
                continue
            u = ((x - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (z - a[2])) / d
            v = ((b[0] - a[0]) * (z - a[2]) - (x - a[0]) * (b[2] - a[2])) / d
            if u >= 0 and v >= 0 and u + v <= 1:
                out.append((a[1] + u * (b[1] - a[1]) + v * (c[1] - a[1]), level))
    return out


def look(piece):
    """None, or (kind 'floor' | 'roof', stair inside, share of floor spots whose cover would stay on)."""
    x0, z0, x1, z1 = piece.footprint

    def within(p, by=0.0):
        return x0 - by < p[0] < x1 + by and z0 - by < p[2] < z1 + by

    flat = [(a, b) for a, b, w in piece.decks if abs(a[1] - b[1]) < 0.2 and a[1] >= HIGH]
    spots = []
    for a, b in flat:
        for k in range(1, 10):
            p = tuple(a[i] + (b[i] - a[i]) * k / 10 for i in range(3))
            if within(p, -INSET):
                spots.append(p)
    if not spots:
        return None
    inside = any(abs(a[1] - b[1]) > 1.0 and within(a) and within(b) for a, b, w in piece.decks)
    covered = stays = 0
    for x, y, z in spots:
        line = _column(piece, x + 0.013, z + 0.017)
        under = [(h, lv) for h, lv in line if h <= y + 0.5]
        over = [(h, lv) for h, lv in line if h > y + 1.9]
        if over and under:
            covered += 1
            stays += any(lv <= max(under)[1] for h, lv in over)
    if covered < len(spots) / 2:
        return 'roof', inside, 0.0
    return 'floor', inside, stays / covered


def main(paths):
    failed = 0
    for path in paths:
        try:
            with open(path, encoding='utf-8') as f:
                if 'place' not in json.load(f):
                    continue
            layout = as_built(path)
        except Exception as e:
            print('%s: ERROR %r' % (os.path.basename(path), e))
            failed += 1
            continue
        faults, roofs = [], collections.Counter()
        for item in layout.get('place', []):
            try:
                piece = _piece(item['asset'], json.dumps(item.get('options', {}), sort_keys=True))
            except Exception as e:
                faults.append('%s at %s does not build: %r' % (item['asset'], item['at'], e))
                continue
            if not piece.building:
                continue
            found = look(piece)
            if not found:
                continue
            kind, inside, stays = found
            where = '%s at %s' % (item['asset'], item['at'])
            if kind == 'roof':
                roofs['%s, %s stair' % (item['asset'], 'inside' if inside else 'outside')] += 1
                continue
            if not inside:
                faults.append('%s: walkable upper floor with no stair inside' % where)
            if stays > 0.1:
                faults.append('%s: the cover over the upper floor does not lift (%d%% of it)' % (where, 100 * stays))
        name = os.path.basename(path)
        for f in faults:
            print('%s: %s' % (name, f))
        if roofs:
            print('%s: walkable roofs: %s' % (name, '; '.join('%d x %s' % (n, k) for k, n in sorted(roofs.items()))))
        failed += bool(faults)
    print('%d map(s) fail' % failed)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
