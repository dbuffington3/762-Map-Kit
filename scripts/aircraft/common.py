"""Shared by the aircraft model builders: noise, per-texel positions and the kit's model files.

The builders work in a right-handed frame (x forward, y left, z up, metres, the ground at z = 0); write_model
turns that into the kit's frame (x, up, side: nose towards +x) that kit/urban_props_aircraft.py reads.
"""
import os

import numpy as np
from PIL import Image


def noise(p, scale, seed=0):
    """Smooth value noise in 0..1 at points p (N x 3)."""
    q = p / scale
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3 - 2 * f)

    def h(dx, dy, dz):
        n = (i[:, 0] + dx) * 374761393 + (i[:, 1] + dy) * 668265263 + (i[:, 2] + dz) * 1440662683 + seed * 1274126177
        n = (n ^ (n >> 13)) * 1274126177
        return ((n ^ (n >> 16)) & 0xffff) / 65535.0
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                out = out + h(dx, dy, dz) * (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) \
                    * (f[:, 2] if dz else 1 - f[:, 2])
    return out


def texel_positions(P, UV, F, width, height):
    """For every texel of a width x height picture (row 0 = v 0): the point of the model it paints.
    P vertices, UV faces x 3 x 2 (v downwards, 0..1 of this picture).  Returns (mask, positions, normals)."""
    pos = np.zeros((height, width, 3), np.float32)
    nor = np.zeros((height, width, 3), np.float32)
    mask = np.zeros((height, width), bool)
    for f, t in zip(F, UV):
        a, b, c = P[f]
        n = np.cross(b - a, c - a)
        n = n / (np.linalg.norm(n) + 1e-12)
        q = t * (width, height)
        x0, y0 = np.floor(q.min(0) - 1).astype(int)
        x1, y1 = np.ceil(q.max(0) + 1).astype(int)
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, width), min(y1, height)
        if x1 <= x0 or y1 <= y0:
            continue
        e1, e2 = q[1] - q[0], q[2] - q[0]
        det = e1[0] * e2[1] - e1[1] * e2[0]
        if abs(det) < 1e-9:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        dx, dy = gx - q[0, 0], gy - q[0, 1]
        u = (dx * e2[1] - dy * e2[0]) / det
        v = (dy * e1[0] - dx * e1[1]) / det
        pad = 1.2 / np.sqrt(abs(det))                       # a texel's spill over the seam
        inside = (u >= -pad) & (v >= -pad) & (u + v <= 1 + pad)
        ys, xs = np.nonzero(inside)
        u, v = np.clip(u[ys, xs], 0, 1), np.clip(v[ys, xs], 0, 1)
        pos[ys + y0, xs + x0] = a + u[:, None] * (b - a) + v[:, None] * (c - a)
        nor[ys + y0, xs + x0] = n
        mask[ys + y0, xs + x0] = True
    return mask, pos, nor


def write_model(out, P, F, UV, atlas):
    """mesh.npz and texture.tga in `out`.  F faces (indices into P), UV faces x 3 x 2, atlas a PIL picture."""
    os.makedirs(out, exist_ok=True)
    # one vertex per (point, uv) pair
    keys = {}
    verts, uvs, faces = [], [], []
    for f, t in zip(F, UV):
        tri = []
        for k in range(3):
            key = (int(f[k]), round(float(t[k, 0]), 5), round(float(t[k, 1]), 5))
            if key not in keys:
                keys[key] = len(verts)
                p = P[f[k]]
                verts.append((p[0], p[2], p[1]))            # up becomes y: a mirror, so the winding turns over
                uvs.append((t[k, 0], t[k, 1]))
            tri.append(keys[key])
        faces.append((tri[0], tri[2], tri[1]))
    np.savez_compressed(os.path.join(out, 'mesh.npz'), verts=np.array(verts, 'f4'), uvs=np.array(uvs, 'f4'),
                        faces=np.array(faces, 'i4'))
    atlas.convert('RGB').save(os.path.join(out, 'texture.tga'))
    v = np.array(verts)
    print('TRIS', len(faces), 'VERTS', len(verts), 'SIZE', np.round(v.max(0) - v.min(0), 2).tolist())


def load(npz, png):
    """The mesh and picture extract.py wrote; UV with v downwards."""
    d = np.load(npz)
    uv = d['T'].copy()
    uv[:, :, 1] = 1 - uv[:, :, 1]
    return d['V'].copy(), d['F'].copy(), uv, Image.open(png).convert('RGB')


def drop_unused(P, F):
    used = np.unique(F)
    index = np.full(len(P), -1)
    index[used] = np.arange(len(used))
    return P[used], index[F]
