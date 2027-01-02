"""Which triangles of a vehicle are painted bodywork: a paint job, not the whole vehicle.

The game's models often put bodywork, tyres, seats and chassis on one picture, so this is decided triangle by
triangle.  A triangle takes the owner's colour when its picture carries paintwork (vehicles.PAINTWORK), its front
can be seen from outside (not from underneath), and none of the model's RULES below leaves it out.  The rest keep
the game's own texture.

Coordinates are the kit's, as gamevehicles places the model: x across, y up, z towards the front, in metres.

    ('wheel', z, y, radius, x)          pieces lying wholly inside that wheel, further out than x from the middle
    ('part', ax0, ax1, y0, y1, z0, z1)  pieces (joined triangles) lying wholly inside the box; ax is |x|
    ('area', ax0, ax1, y0, y1, z0, z1)  triangles whose centre is inside the box
    ('tub', ax1, y0, y1, z0, z1)        inside of an open body or load bed: faces in the box that look up or inwards
"""
import numpy as np

ANY = 9.0


def _wheels(x, y, radius, *along):
    return [('wheel', z, y, radius, x) for z in along]


def _under(y, z0=-ANY, z1=ANY):
    return ('area', 0, ANY, -ANY, y, z0, z1)


_URAL = _wheels(.65, .6, .68, -2.32, -.92, 2.47) + [
    ('part', 0, ANY, .9, 2.45, .27, .92),                # spare wheel and its carrier behind the cab
    _under(1.4, -ANY, .4), _under(.98),
    ('tub', 1.45, 1.25, 2.05, -3.75, .4),
    ('area', 0, ANY, 1.97, ANY, -3.8, .34),             # wooden stake sides, canvas hoops
]

RULES = {
    'willys': _wheels(.5, .38, .4, -1.0, 1.21) + [
        ('part', 0, ANY, .35, 1.6, -1.9, -1.55),        # spare wheel and can on the back
        ('part', 0, .73, .5, 1.27, -.72, .05),          # seats
        ('part', 0, .66, .55, 1.48, -.25, .34),         # steering wheel, column, levers
        ('tub', .76, .35, 1.25, -1.57, .36),
        _under(.47),
    ],
    'uaz': _wheels(.6, .44, .47, -1.07, 1.41) + [
        ('part', 0, ANY, .6, 1.75, -2.15, -1.75),       # spare wheel
        ('area', 0, ANY, 1.97, ANY, -ANY, ANY),         # canvas roof
        ('area', 0, ANY, 1.36, ANY, -ANY, -.65),        # canvas back
        _under(.5),
    ],
    'gaz': _wheels(.5, .47, .5, -1.22, 1.38) + [
        ('part', .65, ANY, .3, 1.5, -.9, .05),         # spare wheel on the side
        ('area', 0, ANY, 1.23, ANY, -ANY, .45),         # canvas top
        _under(.52),
    ],
    'hummer': _wheels(.7, .46, .5, -1.53, 1.75) + [_under(.42)],
    'btr': _wheels(1.1, .56, .6, -2.3, -.98, .75, 2.1) + [
        ('part', 0, ANY, 1.3, 2.0, -3.85, -2.35),       # exhaust pipes
        ('part', .85, 1.35, 1.35, 1.9, 2.2, 2.85),      # head lamps and their guards
        _under(.52),
    ],
    'btr40': _wheels(.6, .56, .58, -1.35, 1.52) + [
        ('tub', 1.01, .6, 2.1, -2.42, .25),
        _under(.74, -.75, .8),                          # exhaust and steps
        _under(.5),
    ],
    'unimog': [
        ('area', 0, ANY, 1.76, ANY, -ANY, .52),         # canvas over the load bed
        _under(1.38, -ANY, .55), _under(.95),
        ('tub', 1.2, 1.3, 1.8, -2.9, .52),
    ],
    'ural': _wheels(.7, .55, .58, -2.03, -.9, 2.2) + [
        ('part', 0, ANY, .95, 2.15, .25, .72),          # spare wheel
        _under(1.22, -ANY, .25), _under(.99),
        ('tub', 1.2, 1.2, 1.75, -3.47, .2),
    ],
    'ural_tent': _URAL,
    'ural_open': _URAL,
}


def pieces(parts):
    """A label per triangle: triangles that share a corner (to a millimetre) are one piece."""
    corners = {}
    index = np.array([corners.setdefault(tuple(p), len(corners)) for p in np.round(parts[0][1], 3)])
    parent = list(range(len(corners)))

    def root(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for _, _, _, tris in parts:
        for a, b, c in tris:
            top = root(index[a])
            parent[root(index[b])] = top
            parent[root(index[c])] = top
    return np.array([root(index[t[0]]) for _, _, _, tris in parts for t in tris])


def normals(tris):
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    length = np.linalg.norm(n, axis=1)
    return n / np.where(length > 0, length, 1)[:, None], length > 1e-9


def _spread(count):
    """0..count[0]-1, 0..count[1]-1, ... end to end."""
    return np.arange(count.sum()) - np.repeat(np.cumsum(count) - count, count)


def _clear(points, own, flat, depth, first, last, low, cell, solid, a, b, d):
    """For each point: does nothing but its own triangle stand between it and the far end of d?"""
    q = np.column_stack((points @ a, points @ b))
    at = ((q - low) // cell).astype(int)
    size = last[solid].max(0) + 1
    good = ((at >= 0) & (at < size)).all(1)
    wanted = np.zeros(size, bool)                           # only the squares some point falls in
    wanted[at[good, 0], at[good, 1]] = True
    t = np.nonzero(solid)[0]
    wide = last[t] - first[t] + 1
    many = wide[:, 0] * wide[:, 1]
    k = _spread(many)
    t, across = np.repeat(t, many), np.repeat(wide[:, 1], many)
    i, j = first[t, 0] + k // across, first[t, 1] + k % across
    hit = wanted[i, j]
    t, key = t[hit], i[hit] * size[1] + j[hit]
    order = np.argsort(key, kind='stable')
    t, key = t[order], key[order]
    p = np.nonzero(good)[0]
    mine = at[p, 0] * size[1] + at[p, 1]
    start = np.searchsorted(key, mine)
    many = np.searchsorted(key, mine, 'right') - start
    near = t[np.repeat(start, many) + _spread(many)]
    p = np.repeat(p, many)
    tri = flat[near]
    e, f, s = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0], q[p] - tri[:, 0]
    det = e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]
    ok = np.abs(det) > 1e-12
    det = np.where(ok, det, 1)
    u = (s[:, 0] * f[:, 1] - s[:, 1] * f[:, 0]) / det
    v = (e[:, 0] * s[:, 1] - e[:, 1] * s[:, 0]) / det
    over = ok & (u >= -1e-4) & (v >= -1e-4) & (u + v <= 1.0001)
    z = depth[near, 0] + u * (depth[near, 1] - depth[near, 0]) + v * (depth[near, 2] - depth[near, 0])
    hidden = over & (z > (points @ d)[p] + .002) & (near != own[p])
    return np.bincount(p[hidden], minlength=len(points)) == 0


def seen(tris, want, cell=0.08):
    """True for the triangles in `want` whose front can be seen from outside, looking level or from above."""
    n, solid = normals(tris)
    count, golden = 160, (1 + 5 ** .5) / 2
    up = 1 - 2 * (np.arange(count) + .5) / count
    ring, turn = np.sqrt(1 - up * up), 2 * np.pi * np.arange(count) / golden
    views = np.column_stack((ring * np.cos(turn), up, ring * np.sin(turn)))[up > -0.12]
    # four points of a triangle: at least two must have a clear line out
    spots = np.array([(1 / 3, 1 / 3, 1 / 3), (.7, .15, .15), (.15, .7, .15), (.15, .15, .7)])
    found = np.zeros(len(tris), bool)
    want = want[solid[want]]
    for d in views:
        todo = want[~found[want] & (n[want] @ d > 0.8)]
        if not len(todo):
            continue
        a = np.cross(d, (0, 1, 0) if abs(d[1]) < .9 else (1, 0, 0))
        a /= np.linalg.norm(a)
        flat = np.stack((tris @ a, tris @ np.cross(d, a)), -1)              # the model seen along d
        depth = tris @ d
        low = flat[solid].reshape(-1, 2).min(0)
        first = ((flat.min(1) - low) // cell).astype(int)
        last = ((flat.max(1) - low) // cell).astype(int)
        starts = np.einsum('sk,tkx->tsx', spots, tris[todo]) + n[todo][:, None, :] * .004
        found[todo] = _clear(starts.reshape(-1, 3), np.repeat(todo, 4), flat, depth, first, last, low, cell, solid,
                             a, np.cross(d, a), d).reshape(-1, 4).sum(1) >= 2
    return found


def left_out(parts, rules):
    """True for the triangles a model's rules keep as the game painted them."""
    tris = np.concatenate([v[np.array(f)] for _, v, _, f in parts])
    n, _ = normals(tris)
    centre = tris.mean(1)
    piece = pieces(parts)
    labels = np.unique(piece)
    out = np.zeros(len(tris), bool)

    def boxed(points, ax0, ax1, y0, y1, z0, z1):
        ax = np.abs(points[..., 0])
        return ((ax >= ax0) & (ax <= ax1) & (points[..., 1] >= y0) & (points[..., 1] <= y1)
                & (points[..., 2] >= z0) & (points[..., 2] <= z1))

    def whole(inside):                                  # pieces whose every corner is inside
        spoilt = np.unique(piece[~inside.all(1)])
        return np.isin(piece, np.setdiff1d(labels, spoilt))

    for kind, *a in rules:
        if kind == 'wheel':
            z, y, radius, x = a
            round_it = np.hypot(tris[..., 2] - z, tris[..., 1] - y) <= radius
            out |= whole(round_it & (np.abs(tris[..., 0]) >= x))
        elif kind == 'part':
            out |= whole(boxed(tris, *a))
        elif kind == 'area':
            out |= boxed(centre, *a)
        else:
            ax1, y0, y1, z0, z1 = a
            inwards = n[:, 0] * centre[:, 0] + n[:, 2] * (centre[:, 2] - (z0 + z1) / 2) < 0
            out |= boxed(centre, 0, ax1, y0, y1, z0, z1) & (inwards | (n[:, 1] > .7)) & (n[:, 1] > -.7)
    return out


def bodywork(key, parts, paintwork):
    """[one True/False array per part]: which of its triangles are painted bodywork.  `parts` as gamevehicles
    places them; `key` is the layout's name for the vehicle."""
    tris = np.concatenate([v[np.array(f)] for _, v, _, f in parts])
    sheet = np.concatenate([np.full(len(f), t in paintwork) for t, _, _, f in parts])
    wanted = sheet & ~left_out(parts, RULES.get(key, []))
    body = seen(tris, np.nonzero(wanted)[0])
    return np.split(body, np.cumsum([len(f) for *_, f in parts])[:-1])
