"""How well off each map is, and what that does to it: the paint and tops of its yard walls, the finish of its
houses, the things left about on the pavement (kit/clutter.py picks the style).

    apply(layout)     changes the layout in memory, before anything is built from it

Tiers:  affluent    fresh paint, one colour to a property, no broken glass, planters and flower pots, no litter
        ordinary    one colour to a property
        poor        rougher: the colour changes along a street, worn and broken plaster
        derelict    bombed out or abandoned: wrecked plaster, rubble
        industrial  a use, not a class: the industrial things about

A layout may name its own with "tier": "<one of these>", or "none" to be left exactly as written.
"""
import inspect
import math
import zlib

import assets
import clutter_models

TIERS = ('affluent', 'ordinary', 'poor', 'derelict', 'industrial')

MAPS = {
    'affluent': 'villas fortress hotels ministry boulevard u02 u07 u08 u28 u43',
    'ordinary': 'arches arena blank_plaza blank_safehouse plaza safehouse cathedral downtown hospital market monument '
                'oldstation school stadium university riverside canal barracks prison borderpost dam mile14 '
                'antennahill lighthouse cemetery ford gorge terraces quarry sawmill mission village '
                'u01 u04 u09 u10 u11 u16 u17 u18 u20 u21 u22 u26 u29 u30 u33 u36 u38 u41 u44 u45 u47 u49',
    'poor': 'blocks steps slums ravine mangroves deaddrop deadlite u03 u03_b u13 u14 u25 u27 u37 u48',
    'derelict': 'ruins quaketown buildingsite brokenbridge barricade u15 u35 u39 u40',
    'industrial': 'airfield brewery busdepot factory fishdocks harbor northpier oiltanks sugarmill garages mines '
                  'tower depot u05 u06 u12 u19 u23 u24 u31 u32 u34 u42 u46',
}

def mk_blossom(rng):
    return clutter_models.blossom(rng)


def mk_planter_box(rng, length=2.0):
    return clutter_models.planter_box(rng, length)


assets.ASSETS.update({'mk_blossom': mk_blossom, 'mk_planter_box': mk_planter_box})

WALLS = ('compound_wall', 'low_wall', 'railing', 'gate')
# buildings whose `colour` is a plaster paint
PLASTERED = ('fit_hall', 'fit_church', 'fit_tower', 'arcade', 'city_block', 'shop_house', 'roof_house',
             'colonial_house', 'apartment', 'office_block', 'church', 'corner_bar', 'gas_station')
HOUSE_PAINT = ('white', 'cream', 'yellow', 'rose')          # an affluent street's houses
PALETTES = {
    'ordinary': ('white', 'cream', 'ochre', 'yellow', 'rose'),
    'poor': ('ochre', 'terracotta', 'blue', 'green', 'turquoise', 'grey', 'cream', 'rose'),
    'derelict': ('ochre', 'terracotta', 'grey', 'cream', 'white'),
    'industrial': ('grey', 'white', 'cream'),
}


def tier_of(layout):
    if layout.get('tier'):
        return layout['tier']
    name = layout.get('name', '')
    name = name[3:] if name.startswith('mk_') else name
    return next((tier for tier, names in MAPS.items() if name in names.split()), 'ordinary')


def _pick(among, *key):
    return among[zlib.crc32(repr(key).encode()) % len(among)]


def _takes(name, option):
    function = assets.ASSETS.get(name)
    return function is not None and option in inspect.signature(function).parameters


def _runs(walls):
    """The wall items that touch, run by run: a property's wall is one run (or a few, between its gates)."""
    ends = []
    for item in walls:
        o = item.get('options', {})
        half = o.get('length', o.get('width', 4.0 if item['asset'] != 'compound_wall' else 8.0)) / 2
        a = math.radians(item.get('yaw', 0))
        x, z = item['at'][:2]
        dx, dz = math.cos(a) * half, -math.sin(a) * half
        ends.append((x, z, half, ((x - dx, z - dz), (x + dx, z + dz), (x, z))))
    parent = list(range(len(walls)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    cells = {}
    for i, (_, _, _, points) in enumerate(ends):
        for px, pz in points:
            gx, gz = int(px // 1.0), int(pz // 1.0)
            for cx in (gx - 1, gx, gx + 1):
                for cz in (gz - 1, gz, gz + 1):
                    for j, qx, qz in cells.get((cx, cz), ()):
                        if j != i and math.dist((px, pz), (qx, qz)) < 0.7:
                            parent[find(i)] = find(j)
        for px, pz in points:
            cells.setdefault((int(px // 1.0), int(pz // 1.0)), []).append((i, px, pz))
    runs = {}
    for i, item in enumerate(walls):
        runs.setdefault(find(i), []).append(item)
    return list(runs.values())


def _walls(layout, tier, name):
    """Paint, wear and tops of the yard walls, without touching where they stand."""
    items = [p for p in layout.get('place', []) if p['asset'] in WALLS]
    # the houses first get their paint, so that a property's wall can match its house
    houses = [(p['at'], p.get('options', {}).get('colour')) for p in layout.get('place', [])
              if p['asset'] in ('fit_hall', 'shop_house', 'colonial_house', 'roof_house', 'apartment')]
    for run in _runs(items):
        x = sum(p['at'][0] for p in run) / len(run)
        z = sum(p['at'][1] for p in run) / len(run)
        if tier == 'affluent':
            near = min(houses, key=lambda h: math.dist((x, z), h[0][:2]), default=None)
            colour = 'white' if near is not None and near[1] == 'white' else 'cream'
        else:
            colour = _pick(PALETTES[tier], name, round(x), round(z))
        # one top for the whole of a connected wall: tiles all over a good district, elsewhere whatever most of it has
        tops = [p.get('options', {}).get('top', 'glass') for p in run if p['asset'] == 'compound_wall']
        top = 'tile' if tier == 'affluent' else max(sorted(set(tops)), key=tops.count) if tops else None
        for item in run:
            o = item['options'] = dict(item.get('options', {}))
            wear = o.get('wear')
            if tier in ('poor', 'derelict'):                # by the stretch of street, not by the two-metre piece
                cell = (name, int(item['at'][0] // 8), int(item['at'][1] // 8))
                o.setdefault('colour', _pick(PALETTES[tier], *cell))
                wear = 'wrecked' if tier == 'derelict' or _pick((0, 0, 0, 1), 'wear', *cell) else 'worn'
            else:
                o.setdefault('colour', colour)
                wear = 'fine' if tier == 'affluent' else wear or 'worn'
            o['wear'] = wear
            if item['asset'] == 'compound_wall':
                o['top'] = top


def _affluent(layout):
    """Clean houses in a few pale paints, stone planters for the rough ones, blossom where rubbish lay."""
    for item in layout.get('place', []):
        name = item['asset']
        if name == 'rubbish':
            item['asset'] = 'mk_blossom'
            item['options'] = {}
        elif name == 'planter':
            item['asset'] = 'mk_planter_box'
        elif name not in WALLS:
            o = dict(item.get('options', {}))
            if _takes(name, 'wear'):
                o['wear'] = 'fine'
            if name in PLASTERED and _takes(name, 'colour') and o.get('colour') not in HOUSE_PAINT:
                o['colour'] = _pick(HOUSE_PAINT, layout.get('name'), round(item['at'][0]), round(item['at'][1]))
            if o:
                item['options'] = o


def _style(layout, tier):
    """The clutter style the tier asks for, or None to leave it to the lamps."""
    if tier == 'affluent':
        return 'affluent'
    if layout.get('clutter_style'):
        return None
    import lamps
    usual = lamps.style_of(layout)
    if usual == 'military':
        return None
    if tier in ('derelict', 'industrial'):
        return tier
    if tier == 'poor' and usual == 'city':
        return 'barrio'
    if tier == 'ordinary' and usual in ('barrio', 'derelict'):
        return 'city'
    return None


def apply(layout):
    """Change the layout in memory to suit its tier.  Returns the tier."""
    import urban_prefabs
    urban_prefabs.WELL_KEPT = False
    tier = 'none' if layout.get('e5') else tier_of(layout)
    if tier == 'none':
        return tier
    if tier not in TIERS:
        raise ValueError('%s: unknown tier %r' % (layout.get('name'), tier))
    urban_prefabs.WELL_KEPT = tier == 'affluent'
    _walls(layout, tier, layout.get('name', ''))
    if tier == 'affluent':
        _affluent(layout)
    style = _style(layout, tier)
    if style:
        layout['clutter_style'] = style
    return tier
