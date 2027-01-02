"""One skin only on every wall and roof: no face lies in another one that looks the same way, no face is a mere line,
and no corner is written twice.

python kit/skins.py <layout.json> ...     what there is to tidy, and what is left afterwards (exit 1 if anything is)

build.py calls tidy() on the finished records, after the walking grid is made, so walking points and turn points never
change.  floors.py does the same for paving, before that.  Where two faces share a place the one in front stays; of two
in one plane the smaller: it is the detail (a ledge, the end of a lintel) on the larger.  The covered part of the other is
  cut away      when both belong to the same level of the same building, or both to none: they always show together;
  set back 1 cm otherwise, since the game lifts one house's roof and leaves the other's.
"""
import collections
import json
import math
import os
import sys

import numpy as np

import floors

GAP = 0.002         # two faces closer than this lie in each other,
PAVED = 0.0085      # two of paving this close: on a slope the strips of crossing roads are left to this file
FRONT = 0.0005      # a face this far before another is in front of it, not in its plane
LAP = 0.0005        # a cut stops this far inside the edge of what stays, or the wall behind glints through the joint
BACK = 0.01         # how far a covered part is set back
BIG = 0.001         # m2: smaller overlaps are let be
THIN = 2e-5         # a triangle less high than this is a line
CELL = 2.0
MOST = 6000         # faces of one record: more do not fit one light-map page (build.py)


def _shown(r):
    """May this record be cut, and cover others?  Not leaves, glass, doors, lids, lamp glass, nor what is hidden."""
    return not (r['leaf'] or r['far'] or r.get('glass') or r.get('unseen') or 'open' in r or 'box' in r
                or 'INNER' in r['words'] or 'Glow' in r['name'])


def _spread(count):
    return np.arange(count.sum()) - np.repeat(np.cumsum(count) - count, count)


def _height(t):
    """(unit normals, height over the longest side) of triangles."""
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    size = np.linalg.norm(n, axis=1)
    side = np.linalg.norm(t - np.roll(t, 1, axis=1), axis=2).max(1)
    return n / np.where(size > 0, size, 1.0)[:, None], size / np.maximum(side, 1e-12), size / 2


def pairs(t, n, area, gap=None):
    """[(triangle that stays, triangle it lies in)] for triangles t with unit normals n.  gap: how close counts, each."""
    gap = np.full(len(t), GAP) if gap is None else gap
    most = gap.max() if len(gap) else GAP
    far = np.einsum('ij,ij->i', n, t[:, 0])
    low, high = t.min(1), t.max(1)
    first, last = np.floor(low / CELL).astype(int), np.floor(high / CELL).astype(int)
    wide = last - first + 1
    many = wide.prod(1)
    k, own = _spread(many), np.repeat(np.arange(len(t)), many)
    w = wide[own]
    cell = first[own] + np.column_stack((k // (w[:, 1] * w[:, 2]), k // w[:, 2] % w[:, 1], k % w[:, 2]))
    shelf = np.floor(far[own] / 0.05).astype(int)
    near_top = far[own] / 0.05 - shelf > 1 - most / 0.05 * 1.01           # so close to the next shelf that it is on both
    own, cell, shelf = (np.concatenate((a, a[near_top] + b)) for a, b in ((own, 0), (cell, 0), (shelf, 1)))
    facing = np.argmax(np.round(np.abs(n), 4), axis=1)
    facing = facing * 2 + (n[np.arange(len(n)), facing] < 0)
    key = np.column_stack((cell, shelf, facing[own]))
    order = np.lexsort(key.T)
    key, own = key[order], own[order]
    start = np.nonzero(np.r_[True, (key[1:] != key[:-1]).any(1)])[0]
    size = np.diff(np.r_[start, len(own)])
    later = np.repeat(start + size, size) - np.arange(len(own)) - 1      # each with all that follow it in its square
    found, at, batch = {}, 0, 4000000
    area = np.round(area, 5)
    ahead = np.cumsum(later)
    while at < len(own):
        stop = max(at + 1, int(np.searchsorted(ahead, (ahead[at - 1] if at else 0) + batch)))
        a = np.repeat(np.arange(at, stop), later[at:stop])
        b = own[a + 1 + _spread(later[at:stop])]
        a, at = own[a], stop
        good = (a != b) & (np.minimum(high[a], high[b]) - np.maximum(low[a], low[b]) > -most).all(1)
        a, b = a[good], b[good]
        good = np.einsum('ij,ij->i', n[a], n[b]) > 0.9999
        a, b = a[good], b[good]
        good = np.abs(np.einsum('ijk,ik->ij', t[a] - t[b][:, :1], n[b])).max(1) <= np.minimum(gap[a], gap[b])
        a, b = a[good], b[good]
        for turn in (0, 1):                                 # is some side of one between it and the whole of the other?
            p, q = (b, a) if turn else (a, b)
            clear = np.zeros(len(a), bool)
            for i in range(3):
                side = t[p][:, (i + 1) % 3] - t[p][:, i]
                across = np.cross(n[p], side)
                across /= np.maximum(np.linalg.norm(across, axis=1), 1e-12)[:, None]
                clear |= np.einsum('ijk,ik->ij', t[q] - t[p][:, i:i + 1], across).max(1) < 1e-4
            a, b = a[~clear], b[~clear]
        smaller = (area[a] < area[b]) | ((area[a] == area[b]) & (a < b))
        before = np.einsum('ijk,ik->ij', t[a] - t[b][:, :1], n[b]).mean(1)
        first_wins = np.where(np.abs(before) > FRONT, before > 0, smaller)
        found.update(zip(zip(np.where(smaller, a, b).tolist(), np.where(smaller, b, a).tolist()),
                         (first_wins == smaller).tolist()))
    return _ordered(found)


def _ordered(found):
    """{(smaller, larger): does the smaller stay} -> [(stays, covered)] with no ring in it (a over b over c over a would
    leave a hole): faces in or behind a ring go by size alone."""
    beaten, left = collections.defaultdict(list), collections.Counter()
    for (small, large), stays in found.items():
        top, low = (small, large) if stays else (large, small)
        beaten[top].append(low)
        left[low] += 1
    free, done = [k for k in beaten if not left[k]], set()
    while free:
        top = free.pop()
        done.add(top)
        for low in beaten[top]:
            left[low] -= 1
            if not left[low]:
                free.append(low)
    return sorted((small, large) if stays or not (small in done or large in done) else (large, small)
                  for (small, large), stays in found.items())


def _edges(cutter, others, low):
    """The sides of a triangle that stays, each moved LAP inward if the covered face (low) shows beyond it: not where
    that ends too, or where another that stays goes on."""
    out = []
    for i in range(3):
        a, b, c = (cutter[(i + k) % 3] for k in range(3))
        dx, dz = b[0] - a[0], b[2] - a[2]
        size = math.hypot(dx, dz) or 1.0
        nx, nz = -dz / size, dx / size
        if nx * (c[0] - a[0]) + nz * (c[2] - a[2]) < 0:
            nx, nz = -nx, -nz
        x, z = (a[0] + b[0]) / 2 - nx * LAP, (a[2] + b[2]) / 2 - nz * LAP
        by = LAP if _holds(low, x, z) and not any(_holds(o, x, z) for o in others if o is not cutter) else 0.0
        out.append(tuple((p[0] + nx * by, 0.0, p[2] + nz * by) for p in (a, b)))
    return out


def _holds(tri, x, z):
    side = [(b[0] - a[0]) * (z - a[2]) - (b[2] - a[2]) * (x - a[0]) for a, b in zip(tri, tri[1:] + tri[:1])]
    return min(side) >= 0 or max(side) <= 0


def _cut(poly, cutter, edges=None):
    """(pieces of poly outside the convex cutter, the piece inside or None).  Points are (across, -, along, ...)."""
    sign = 1 if floors._area(cutter) > 0 else -1
    rest, pieces = poly, []
    for a, b in edges or zip(cutter, cutter[1:] + cutter[:1]):
        rest, out = floors._split(rest, a, b, sign)
        if len(out) > 2 and abs(floors._area(out)) > 1e-6:
            pieces.append(out)
        if len(rest) < 3:
            return [poly], None
    return (pieces, rest) if abs(floors._area(rest)) > BIG else ([poly], None)


def _gather(records):
    own, t = [], []
    for k, r in enumerate(records):
        if _shown(r) and len(r['shape'].faces):
            f = np.array(r['shape'].faces, int)
            own.append(np.column_stack((np.full(len(f), k), np.arange(len(f)))))
            t.append(np.array(r['shape'].verts, float)[f])
    if not t:
        return np.zeros((0, 2), int), np.zeros((0, 3, 3))
    return np.concatenate(own), np.concatenate(t)


def _gaps(records, own, n):
    paved = np.array([r['texture'].startswith('ground_') for r in records] or [False])
    return np.where(paved[own[:, 0]] & (n[:, 1] > 0.7), PAVED, GAP)


def one_skin(records):
    """Cut or set back what lies in something else.  -> (m2 cut away, m2 set back)."""
    own, t = _gather(records)
    n, high, area = _height(t)
    real = high > THIN
    own, t, n, area = own[real], t[real], n[real], area[real]
    under = collections.defaultdict(list)
    for top, low in pairs(t, n, area, _gaps(records, own, n)):
        under[low].append(top)
    gone = back = 0.0
    changed = collections.defaultdict(dict)
    for low, tops in under.items():
        k, f = own[low]
        r = records[k]
        flat = int(np.argmax(np.abs(n[low])))
        u, v = [i for i in range(3) if i != flat]
        shape, lean = r['shape'], abs(n[low][flat])
        left = [[(p[u], 0.0, p[v]) + tuple(p) + tuple(shape.uvs[i]) for i, p in
                 ((i, shape.verts[i]) for i in shape.faces[f])]]
        behind, whole, full = [], True, left[0][:3]
        tops.sort(key=lambda top: records[own[top][0]]['group'] != r['group'])      # cut first, then set back
        cutters = [[(p[u], 0.0, p[v]) for p in t[top].tolist()] for top in tops]
        for top, cutter in zip(tops, cutters):
            edges = _edges(cutter, cutters, full)
            together, after = records[own[top][0]]['group'] == r['group'], []
            for part in left:
                out, covered = _cut(part, cutter, edges)
                after += out
                if covered:
                    whole = False
                    if together:
                        gone += abs(floors._area(covered)) / lean
                    else:
                        back += abs(floors._area(covered)) / lean
                        behind.append([p[:3] + tuple(c - d * BACK for c, d in zip(p[3:6], n[low].tolist())) + p[6:]
                                       for p in covered])
            left = after
        if not whole:
            changed[k][f] = left + behind
    for k, faces in changed.items():
        old = records[k]['shape']
        more = sum(sum(len(part) - 2 for part in parts) - 1 for parts in faces.values())
        if len(old.faces) + more > max(MOST, len(old.faces)):       # a full light-map page: only what adds no face to it
            faces = {f: parts for f, parts in faces.items() if sum(len(part) - 2 for part in parts) < 2}
        new = type(old)()
        new.verts, new.uvs = list(old.verts), list(old.uvs)
        for f, face in enumerate(old.faces):
            if f not in faces:
                new.faces.append(face)
                continue
            for part in faces[f]:
                base = len(new.verts)
                new.verts += [tuple(p[3:6]) for p in part]
                new.uvs += [tuple(p[6:8]) for p in part]
                new.faces += [(base, base + i, base + i + 1) for i in range(1, len(part) - 1)]
        if not new.faces:                                   # all of it covered: a record must hold something
            facing = _height(np.array(old.verts, float)[np.array(old.faces, int)])[0][0].tolist()
            new.verts = [tuple(c - d * BACK for c, d in zip(p, facing)) for p in old.verts]
            new.faces = list(old.faces)
        records[k]['shape'] = new
    return gone, back


def slim(records):
    """Leave out triangles that are mere lines, and write corners that are alike in place, picture and light once.
    -> (triangles left out, corners before, corners after)."""
    lines = before = after = 0
    for r in records:
        for what in ('shape', 'open'):
            old = r.get(what)
            if old is None or not len(old.faces):
                continue
            verts, faces, uvs = np.array(old.verts, float), np.array(old.faces, int), np.array(old.uvs, float)
            before += len(verts)
            t = verts[faces]
            good = _height(t)[1] > THIN
            if not good.any():
                after += len(verts)
                continue
            lines += int((~good).sum())
            faces, t = faces[good], t[good]
            n = np.zeros_like(verts)                        # as xmodel.normals() will work them out
            face_n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            for i in range(3):
                np.add.at(n, faces[:, i], face_n)
            n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
            used = np.unique(faces)
            like = np.round(np.column_stack((verts[used] * 1e5, uvs[used] * 1e5, n[used] * 1e4))) + 0.0
            _, pick, where = np.unique(like, axis=0, return_index=True, return_inverse=True)
            order = np.argsort(pick)                        # in the order they were written
            rank = np.empty(len(pick), int)
            rank[order] = np.arange(len(pick))
            number = np.zeros(len(verts), int)
            number[used] = rank[where.reshape(-1)]
            keep = used[pick[order]]
            new = type(old)()
            new.verts = [tuple(p) for p in verts[keep].tolist()]
            new.uvs = [tuple(p) for p in uvs[keep].tolist()]
            new.faces = [tuple(f) for f in number[faces].tolist()]
            r[what] = new
            after += len(new.verts)
    return lines, before, after


def tidy(records):
    gone, back = one_skin(records)
    lines, before, after = slim(records)
    print('skins: %.1f m2 of covered faces cut away, %.1f m2 set back; %d triangles that were lines left out, '
          'corners %d -> %d' % (gone, back, lines, before, after))


def covered(records):
    """m2 of faces lying in others, as the records are, but for the narrow laps one_skin() leaves."""
    own, t = _gather(records)
    n, high, area = _height(t)
    real = high > THIN
    own, t, n, area = own[real], t[real], n[real], area[real]
    total = 0.0
    for top, low in pairs(t, n, area, _gaps(records, own, n)):
        flat = int(np.argmax(np.abs(n[low])))
        u, v = [i for i in range(3) if i != flat]
        inside = _cut(*([(p[u], 0.0, p[v]) for p in t[k].tolist()] for k in (low, top)))[1]
        if inside:
            size, p = abs(floors._area(inside)), np.array([q[:3] for q in inside])
            if size > 4 * LAP * np.linalg.norm(p.max(0) - p.min(0)):        # not the lap along a joint
                total += size / abs(n[low][flat])
    return total


def main(paths):
    """Each map's records as build.py makes them, without its walking grid or its pictures."""
    import contextlib
    import io
    import tempfile
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path[:0] = [here, os.path.join(here, '..', 'scripts')]
    import urban_prefabs                                    # noqa: F401  (registers the prefabs)
    import urban_props_scene                                # noqa: F401
    import build

    class Enough(Exception):
        pass
    real, makers, failed = build.records, build.own_textures.MAKERS, 0

    def records(*args):
        raise Enough(real(*args)[0])
    build.records, build.own_textures.MAKERS = records, dict.fromkeys(makers, bytes)
    try:
        for path in paths:
            with open(path, encoding='utf-8') as f:
                if 'place' not in json.load(f):
                    continue
            with tempfile.TemporaryDirectory() as work:
                try:
                    with contextlib.redirect_stdout(io.StringIO()):
                        build.build(path, work)
                except Enough as e:
                    found = e.args[0]
            was = covered(found)
            tidy(found)
            left = covered(found)
            failed += left > 1.0
            print('%-24s %7.1f m2 in other faces, %.1f after  %s' % (
                os.path.splitext(os.path.basename(path))[0], was, left, 'FAIL' if left > 1.0 else 'ok'), flush=True)
    finally:
        build.records, build.own_textures.MAKERS = real, makers
    print('%d map(s) fail' % failed)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
