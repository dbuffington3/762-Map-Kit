"""Where a squad or a fighter can safely be set down on a ported E5 level.

E5's walking points can lie level with the ground or a hair under it, and 7.62 drops whoever it places: from
under the ground that means through to whatever is below.  So a place takes its height from the ground itself,
a little above it, and must have open sky and no wall within reach of the spot's radius.
"""
import collections
import math

import numpy as np

CELL, LIFT = 8.0, 0.15


class Ground:
    def __init__(self, triangles):
        t = np.array(triangles, float).reshape(-1, 3, 3)
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        size = np.linalg.norm(n, axis=1)
        self.tris, n, size = t[size > 1e-6], n[size > 1e-6], size[size > 1e-6]
        self.upright = np.abs(n[:, 1]) < 0.5 * size
        self.cells = collections.defaultdict(list)
        lo, hi = self.tris.min(1), self.tris.max(1)
        for k in range(len(self.tris)):
            for i in range(int(lo[k, 0] // CELL), int(hi[k, 0] // CELL) + 1):
                for j in range(int(lo[k, 2] // CELL), int(hi[k, 2] // CELL) + 1):
                    self.cells[i, j].append(k)

    def near(self, x, z, reach):
        found = set()
        for i in range(int((x - reach) // CELL), int((x + reach) // CELL) + 1):
            for j in range(int((z - reach) // CELL), int((z + reach) // CELL) + 1):
                found.update(self.cells.get((i, j), ()))
        return np.array(sorted(found), int)

    def heights(self, x, z, keep):
        """Where a plumb line at (x, z) crosses the triangles `keep`."""
        t = self.tris[keep]
        a, e1, e2 = t[:, 0], t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
        det = e1[:, 0] * e2[:, 2] - e2[:, 0] * e1[:, 2]
        ok = np.abs(det) > 1e-9
        d = np.where(ok, det, 1)
        dx, dz = x - a[:, 0], z - a[:, 2]
        u, v = (dx * e2[:, 2] - e2[:, 0] * dz) / d, (e1[:, 0] * dz - dx * e1[:, 2]) / d
        hit = ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
        return (a[:, 1] + u * e1[:, 1] + v * e2[:, 1])[hit]

    def place(self, point, reach):
        """The spot at `point` with its height on the ground, or None if there is no room `reach` metres around."""
        x, y, z = point
        keep = self.near(x, z, reach)
        if not len(keep):
            return None
        under = self.heights(x, z, keep)
        floor = under[(under > y - 0.6) & (under < y + 0.6)]
        if not len(floor):
            return None
        y = float(floor.max())
        if ((under > y + 0.3) & (under < y + 40)).any():
            return None                                     # under a roof, a tree or inside something
        walls = self.tris[keep[self.upright[keep]]]
        if len(walls):
            a, e1, e2 = walls[:, 0], walls[:, 1] - walls[:, 0], walls[:, 2] - walls[:, 0]
            for turn in range(16):
                d = np.array((math.cos(turn * math.pi / 8) * reach, 0.0, math.sin(turn * math.pi / 8) * reach))
                h = np.cross(d, e2)
                det = (e1 * h).sum(1)
                ok = np.abs(det) > 1e-9
                f = np.where(ok, 1 / np.where(ok, det, 1), 0)
                for up in (0.5, 1.2):
                    s = np.array((x, y + up, z)) - a
                    u, q = f * (s * h).sum(1), np.cross(s, e1)
                    v, t = f * (q @ d), f * (e2 * q).sum(1)
                    if (ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0) & (t < 1)).any():
                        return None
        # flat enough to stand on all round
        for dx, dz in ((reach / 2, 0), (-reach / 2, 0), (0, reach / 2), (0, -reach / 2)):
            around = self.heights(x + dx, z + dz, keep)
            if not ((around > y - 1.0) & (around < y + 0.8)).any():
                return None
        return (x, y + LIFT, z)
