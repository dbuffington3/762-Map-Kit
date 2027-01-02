"""Street barricade pieces: a bus on its side, a wall of torn-up paving stones, barbed wire, tyres.

urban_prefabs.py imports every urban_props*.py at its end, so layout files can name these.  Each lies along x.
Give every piece of a barricade "roadblock": true, so that kit/road_rules.py leaves it in the road.
"""
import assets
import clutter_models
from geom import Piece
from urban_textures import T


def bus_tipped(rng, length=10.3, width=2.7):
    """The game's bus tipped on to its side, underside towards +z: full cover, as high as the bus was wide."""
    p = assets.ASSETS['bus'](rng, length=length, width=width)
    top = max(v[1] for m in p.meshes.values() for v in m.verts)
    for mesh in p.meshes.values():                      # a quarter turn about its own length (winding is kept)
        mesh.verts = [(x, z + width / 2, top / 2 - y) for x, y, z in mesh.verts]
    p.solids = []
    # the game's bus has no underside: chassis rails, shaft, exhaust, axles and wheels on the face now at +z
    under = max(v[2] for m in p.meshes.values() for v in m.verts)
    long_, mid = length / 2 - 0.5, width / 2
    for y in (mid - 0.55, mid + 0.55):
        p.box(-long_, under - 0.05, long_ - 0.4, under + 0.12, y - 0.09, y + 0.09, T('iron'), solid=False, bottom=True)
    p.tube([(-long_ * 0.5, mid, under + 0.08), (long_ * 0.55, mid, under + 0.08)], [0.07, 0.07], T('iron'))
    p.tube([(-long_, mid - 0.9, under + 0.1), (0.4, mid - 0.9, under + 0.1), (1.2, mid - 0.3, under + 0.1)],
           [0.06, 0.06, 0.09], T('corrugated_rust'))
    for x in (-length * 0.27, length * 0.3):
        p.tube([(x, 0.3, under + 0.1), (x, width - 0.3, under + 0.1)], [0.08, 0.08], T('iron'))
        for y in (0.5, width - 0.5):
            assets.wheel(p, x, y, under + 0.2, 0.5, 0.34, axis=1)
    for x in (-length * 0.36, -length * 0.1, length * 0.1, length * 0.4):
        p.box(x - 0.05, under - 0.04, x + 0.05, under + 0.07, mid - 0.85, mid + 0.85, T('tar'), solid=False)
    p.block(-length / 2 + 0.1, -top / 2, length / 2 - 0.1, top / 2, 0, width)
    return p


def paving_wall(rng, length=3.0):
    """Paving stones torn up and stacked waist high, with a few dropped beside them: half cover."""
    p = Piece()
    stones = (T('kerb'), T('concrete_plain'), T('concrete_stained'))
    for row in range(5):
        x = -length / 2 + (0.0 if row % 2 == 0 else 0.22)
        while x < length / 2 - 0.2:
            wide = min(rng.uniform(0.42, 0.6), length / 2 - x)
            z = rng.uniform(-0.05, 0.05)
            p.box(x + 0.012, z - 0.28 + row * 0.015, x + wide - 0.012, z + 0.28 - row * 0.015, row * 0.21,
                  row * 0.21 + 0.19, rng.choice(stones), scale=(1.0, 1.0), solid=False)
            x += wide
    for _ in range(int(length * 2)):                    # loose ones
        x, z = rng.uniform(-length / 2, length / 2 - 0.4), rng.choice((-1, 1)) * rng.uniform(0.35, 0.75)
        p.box(x, z - 0.2, x + 0.4, z + 0.2, 0.0, 0.225, stones[0], scale=(1.0, 1.0),
              solid=False)
    p.block(-length / 2, -0.3, length / 2, 0.3, 0, 1.05)
    return p


def wire_coil(rng, long=2.6):
    """A loose coil of barbed wire on pickets: stops a walker, not sight or fire."""
    return clutter_models.wire_coil(rng, long)


def tyre_pile(rng):
    """A few lorry tyres heaped up."""
    return clutter_models.tyre_pile(rng)


def wreck_pile(rng, length=5.8, width=2.8):
    """Three burnt cars dumped on one another, long side along x: full cover.  Each rests on the roof below
    (car_stack's fixed steps leave a gap under the top car with the lower bodies)."""
    p = Piece()
    y = 0.0
    for tier, shift in enumerate((-0.45, 0.4, -0.15)):
        car = Piece()
        assets._stamp(car, rng.choice(('game_car_sedan', 'game_car_coupe', 'game_car_hatch')), wreck=True,
                      scale=(1.0, 0.65 if tier < 2 else 0.8, 1.0), yaw=rng.choice((1, -1)) * 1.5708
                      + rng.uniform(-0.12, 0.12))
        top = max(v[1] for m in car.meshes.values() for v in m.verts)
        for key, mesh in car.meshes.items():
            m = p.mesh(*key)
            n = len(m.verts)
            m.verts += [(v[0] + shift, v[1] + y, v[2]) for v in mesh.verts]
            m.uvs += mesh.uvs
            m.faces += [tuple(i + n for i in f) for f in mesh.faces]
        y += top * 0.72                                  # down on to the roof, through the wheel arches
    p.block(-length / 2 + 0.2, -width / 2 + 0.3, length / 2 - 0.2, width / 2 - 0.3, 0, max(2.1, min(y, 2.6)))
    return p


for _f in (bus_tipped, paving_wall, wire_coil, tyre_pile, wreck_pile):
    assert _f.__name__ not in assets.ASSETS, _f.__name__
    assets.ASSETS[_f.__name__] = _f
