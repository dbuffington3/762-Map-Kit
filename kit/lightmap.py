"""Give every render triangle its own place on 512x512 light-map pages, as the game's own levels do.

python lightmap.py <src dir>      writes <src>\\LMInfo (read by the compiler) and <src>\\lightmap.npz
                                  (the world position and normal of every used texel, read by bake.py)

The compiler matches an entry by  Object "mat_<record name>" Frame 0 map <page>  and then one line per
triangle: each corner's position followed by its light-map coordinate.
"""
import os
import re
import sys

import numpy as np

import xmesh

PAGE = 512
MAX_PAGES = 12
MOST_PAGES = 24                             # as many as the largest shipped levels use
PAD = 1


def charts_of(verts, faces, normals):
    """Faces that lie in one plane and touch, as lists of face numbers."""
    parent = list(range(len(faces)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    plane = np.round(np.column_stack((normals, (normals * verts[faces[:, 0]]).sum(axis=1) / 4)), 2)
    seen = {}
    keys = np.round(verts, 3)
    for f, face in enumerate(faces):
        for v in face:
            key = (tuple(keys[v]), tuple(plane[f]))
            if key in seen:
                parent[root(f)] = root(seen[key])
            else:
                seen[key] = f
    groups = {}
    for f in range(len(faces)):
        groups.setdefault(root(f), []).append(f)
    return list(groups.values())


def axes(n):
    """Two unit vectors spanning the plane with normal n; the first is level where possible."""
    u = np.array((n[2], 0.0, -n[0]))
    if np.linalg.norm(u) < 1e-3:
        u = np.array((1.0, 0.0, 0.0))
    u /= np.linalg.norm(u)
    return u, np.cross(n, u)


def place(state, sizes):
    """Put every rectangle on one page (a list of shelves [y, height, next x]), or return None."""
    shelves, top = [list(s) for s in state[0]], state[1]
    out = {}
    for i, (w, h) in sorted(sizes, key=lambda e: (-e[1][1], -e[1][0])):
        shelf = next((s for s in shelves if s[1] >= h and s[2] + w <= PAGE and s[1] <= h * 1.5 + 6), None)
        if shelf is None:
            if top + h > PAGE:
                return None
            shelf = [top, h, 0]
            shelves.append(shelf)
            top += h
        out[i] = (shelf[2], shelf[0])
        shelf[2] += w
    return (shelves, top), out


def layout(charts, density):
    """Size every chart and place it, all charts of one object on the same page."""
    objects = {}
    for i, c in enumerate(charts):
        objects.setdefault(c['name'], []).append(i)
    sizes, scales, places = [None] * len(charts), [0] * len(charts), [None] * len(charts)

    def measure(members, shrink):
        for i in members:
            c = charts[i]
            span = c['flat'].max(axis=(0, 1)) - c['flat'].min(axis=(0, 1))
            d = density * shrink * (0.6 if c['ground'] else 1.0)
            if c['normal'][1] < -0.9:
                d *= 0.15                        # undersides are hardly ever seen
            if c['far']:
                d *= 0.14                       # the mountains are only ever seen from a distance
            d = min(d, (PAGE - 2 * PAD - 1) / max(span.max(), 1e-6))
            sizes[i] = tuple(int(np.ceil(s * d)) + 1 + 2 * PAD for s in span)
            scales[i] = d
        return [(i, sizes[i]) for i in members]

    pages = []
    area = lambda members: sum(np.prod(np.ptp(charts[i]['flat'].reshape(-1, 2), axis=0) + 1) for i in members)
    for members in sorted(objects.values(), key=area, reverse=True):
        shrink, done = 1.0, None
        while done is None:
            wanted = measure(members, shrink)
            for p in range(len(pages) + 1):
                got = place(pages[p] if p < len(pages) else ([], 0), wanted)
                if got:
                    done = p, got
                    break
            shrink *= 0.85                      # too big even for an empty page
            if shrink < 0.02:
                raise ValueError('%s has too many faces for one light map page' % charts[members[0]]['name'])
        p, (state, at) = done
        if p == len(pages):
            pages.append(state)
        else:
            pages[p] = state
        for i, xy in at.items():
            places[i] = (p,) + xy
    return sizes, scales, places, len(pages)


def texels(tri2d):
    """Texel centres inside (or within 0.75 texel of) one triangle, with barycentric weights on it."""
    lo = np.floor(tri2d.min(axis=0) - 1).astype(int)
    hi = np.ceil(tri2d.max(axis=0) + 1).astype(int)
    x, y = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
    p = np.column_stack((x.ravel(), y.ravel())).astype(float) + 0.5
    a, b, c = tri2d
    m = np.array((b - a, c - a)).T
    det = m[0, 0] * m[1, 1] - m[0, 1] * m[1, 0]
    if abs(det) < 1e-9:
        return None
    w = (p - a) @ np.linalg.inv(m).T
    bary = np.column_stack((1 - w[:, 0] - w[:, 1], w))
    centre = tri2d.mean(axis=0)
    dist = np.zeros(len(p))
    for i in range(3):
        s, e = tri2d[i], tri2d[(i + 1) % 3]
        edge = e - s
        n = np.array((edge[1], -edge[0])) / max(np.linalg.norm(edge), 1e-9)
        if (centre - s) @ n > 0:
            n = -n
        dist = np.maximum(dist, (p - s) @ n)
    keep = dist <= 0.75
    bary = np.clip(bary[keep], 0, 1)
    bary /= bary.sum(axis=1)[:, None]
    inside = (dist[keep] <= 0)
    return p[keep].astype(int), bary, inside


def main(src, density=4.0):
    charts = []
    for r, frame, path in [(r, k, p) for r in xmesh.records(src) for k, p in enumerate(r['frames'])]:
        if 'SELF_ILLUMINATION' in r['words']:
            continue                                        # foliage: drawn at full brightness
        verts, faces, vnormals, texture = xmesh.read_mesh(path)
        normals, _ = xmesh.face_normals(verts, faces, vnormals)
        for group in charts_of(verts, faces, normals):
            n = normals[group].mean(axis=0)
            n /= max(np.linalg.norm(n), 1e-9)
            u, v = axes(n)
            tri = verts[faces[group]]
            charts.append({'name': r['name'], 'frame': frame, 'faces': group, 'tri': tri, 'normal': n,
                           'flat': np.stack((tri @ u, tri @ v), axis=-1),
                           'ground': texture.lower().startswith('ground'), 'far': 'Far' in r['name']})
    # a big map cannot have the full resolution: start near what fits, or every step down is a whole layout again
    area = sum(np.prod(np.ptp(c['flat'].reshape(-1, 2), axis=0)) * (0.6 if c['ground'] else 1.0) ** 2
               * (0.14 if c['far'] else 1.0) ** 2 * (0.15 if c['normal'][1] < -0.9 else 1.0) ** 2 for c in charts)
    limit = MAX_PAGES
    if (limit * PAGE * PAGE * 0.7 / max(area, 1.0)) ** 0.5 < 2.0:        # shadows would be smears: a big map
        limit = MOST_PAGES
    wanted = min(density, (limit * PAGE * PAGE * 0.7 / max(area, 1.0)) ** 0.5)
    density = wanted
    while True:
        sizes, scales, places, count = layout(charts, density)
        if count <= limit:
            break
        density *= 0.9
        if density < 0.05:                  # smaller charts are all padding by now: it would never fit
            if limit == MOST_PAGES:
                raise SystemExit('light map: %d surfaces are too many for %d pages; use fewer trees, plants or props'
                                 % (len(charts), limit))
            limit, density = MOST_PAGES, wanted     # very busy maps only: more pages
    if limit == MAX_PAGES and density < 2.0:        # the estimate missed the padding: shadows would be smears
        limit, density = MOST_PAGES, wanted
        while True:
            sizes, scales, places, count = layout(charts, density)
            if count <= limit:
                break
            density *= 0.9
    lines, order = [], {}
    index, position, normal = [], [], []
    taken = np.zeros((count, PAGE, PAGE), np.uint8)          # 2 = a texel centre inside, 1 = padding only
    for c, size, d, (page, px, py) in zip(charts, sizes, scales, places):
        low = c['flat'].min(axis=(0, 1))
        coords = (c['flat'] - low) * d + (px + PAD + 0.5, py + PAD + 0.5)
        for f, tri, at in zip(c['faces'], c['tri'], coords):
            order.setdefault((c['name'], c['frame']), []).append((f, page, tri, at / PAGE))
            found = texels(at)
            if found is None:
                continue
            cells, bary, inside = found
            x, y = cells[:, 0], cells[:, 1]
            ok = (x >= px) & (x < px + size[0]) & (y >= py) & (y < py + size[1])
            x, y, bary, inside = x[ok], y[ok], bary[ok], inside[ok]
            new = np.where(inside, taken[page, y, x] < 2, taken[page, y, x] == 0)
            x, y, bary, inside = x[new], y[new], bary[new], inside[new]
            taken[page, y, x] = np.where(inside, 2, 1)
            index.append(page * PAGE * PAGE + y * PAGE + x)
            position.append(bary @ tri)
            normal.append(np.tile(c['normal'], (len(x), 1)))
    for (name, frame), entries in order.items():
        entries.sort(key=lambda e: e[0])
        lines.append('Object "mat_%s" Frame %d map %d' % (name.replace('.', '_'), frame, entries[0][1]))
        for _, _, tri, uv in entries:
            lines.append('tri ' + '  '.join('%.6f %.6f %.6f %.6f %.6f' % (tuple(p) + tuple(t))
                                            for p, t in zip(tri, uv)))
    with open(os.path.join(src, 'LMInfo'), 'w', newline='\r\n') as f:
        f.write('\n'.join(lines) + '\n')
    index, position, normal = (np.concatenate(a) for a in (index, position, normal))
    last = len(index) - 1 - np.unique(index[::-1], return_index=True)[1]      # the later write wins
    np.savez_compressed(os.path.join(src, 'lightmap.npz'), index=index[last], position=position[last],
                        normal=normal[last], pages=count)
    print('light map: %d objects, %d charts, %d pages at %.2f texels per unit, %d texels' % (
        len(order), len(charts), count, density, len(last)))


if __name__ == '__main__':
    main(sys.argv[1])
