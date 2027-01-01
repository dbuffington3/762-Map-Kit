"""The ground of a town by how well off it is (kit/tiers.py).  Opt in with "grounds": true in a layout.

    affluent    the thick lawn of Villas in place of dirt, its streets paved with sidewalks beside them, walks from
                the doors to the street, pots at every house door, house corner and wall end
    poor        the game's own rough grass (`ground_grass_j04`) showing through the packed earth

Other tiers are left as they are.  Changes the layout in memory; call after road_rules (paving is laid on the
streets as they are, and does not move or level anything).  Walls and clutter come from tiers.py as before.
"""
import math

import tiers

AFFLUENT = ['ground_mk_lawn', 'ground_mk_lawn', 'ground_grass_j02']     # lawn, worn places, under things
POOR = ['ground_grass_j04', 'ground_sand_n01', 'ground_sand_j03']       # rough grass, trodden earth, soil
CARRIAGEWAY, WIDE, SIDEWALK = 'ground_mku_cobbles', 'ground_asphalt_06', 'ground_mku_sidewalk'
WALK_WIDE = 2.0


def _to_segment(p, a, b):
    dx, dz = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / max(dx * dx + dz * dz, 1e-9)))
    return math.dist(p, (a[0] + dx * t, a[1] + dz * t))


def _sidewalks(road, others, half):
    """The strips beside one road, broken where another road crosses them."""
    strips = []
    for side in (-1, 1):
        off = side * (road.get('width', 3.0) / 2 + WALK_WIDE / 2)
        for a, b in zip(road['points'], road['points'][1:]):
            long = math.dist(a, b)
            if long < 0.1:
                continue
            ux, uz = (b[0] - a[0]) / long, (b[1] - a[1]) / long
            run = []
            for k in range(int(long * 2) + 2):
                s = min(long, k * 0.5)
                p = (a[0] + ux * s - uz * off, a[1] + uz * s + ux * off)
                clear = max(abs(p[0]), abs(p[1])) < half - 0.5 and all(
                    _to_segment(p, c, d) > w / 2 + 0.2 for c, d, w in others)
                if clear:
                    run.append(p)
                if run and (not clear or s >= long):
                    if math.dist(run[0], run[-1]) >= 2.0:
                        strips.append({'points': [list(run[0]), list(run[-1])], 'width': WALK_WIDE,
                                       'surface': SIDEWALK})
                    run = []
                if s >= long:
                    break
    return strips


def paving(layout):
    """Carriageways and sidewalks for the roads that have no surface of their own."""
    half = layout.get('size', 96) / 2.0
    roads = layout.get('roads', [])
    done = [(a, b, r.get('width', 3.0)) for r in roads if r.get('surface') for a, b in zip(r['points'], r['points'][1:])]

    def covered(road):                          # the layout already lays a surface along it
        return all(any(_to_segment((a[0] + (b[0] - a[0]) * k / 8, a[1] + (b[1] - a[1]) * k / 8), c, d) < w / 2
                       for c, d, w in done) for a, b in zip(road['points'], road['points'][1:]) for k in range(9))
    plain = [r for r in roads if not r.get('surface') and 3.0 <= r.get('width', 3.0) <= 20.0 and not covered(r)]
    out = []
    for road in plain:
        width = road.get('width', 3.0)
        out.append({'points': road['points'], 'width': width, 'surface': WIDE if width >= 10 else CARRIAGEWAY})
    for road in plain:
        others = done + [(a, b, r.get('width', 3.0)) for r in plain if r is not road
                         for a, b in zip(r['points'], r['points'][1:])]
        out += _sidewalks(road, others, half)
    return out


def apply(layout):
    """Returns the tier whose ground was laid, or None."""
    if not layout.get('grounds'):
        return None
    tier = tiers.tier_of(layout)
    if tier not in ('affluent', 'poor'):
        return None
    blend = AFFLUENT if tier == 'affluent' else POOR
    layout['blend_textures'] = list(blend)
    layout['textures'] = dict(layout.get('textures', {}), flat=blend[0], grass=blend[0])
    if tier == 'affluent':
        layout['paving'] = paving(layout)
    return tier
