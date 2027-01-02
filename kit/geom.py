"""Triangle meshes, oriented solid boxes and the Piece an asset is built into.

Local coordinates: x right, y up, z forward, origin on the ground at the middle of the asset.
"""
import math

import numpy as np


class Mesh:
    def __init__(self):
        self.verts, self.faces, self.uvs = [], [], []

    def poly(self, points, uvs, facing):
        """A flat polygon (fan), wound so that it looks towards `facing`."""
        (ax, ay, az), (bx, by, bz), (cx, cy, cz) = points[0], points[1], points[2]
        ux, uy, uz, vx, vy, vz = bx - ax, by - ay, bz - az, cx - ax, cy - ay, cz - az
        if (uy * vz - uz * vy) * facing[0] + (uz * vx - ux * vz) * facing[1] + (ux * vy - uy * vx) * facing[2] < 0:
            points, uvs = points[::-1], uvs[::-1]
        n = len(self.verts)
        self.verts += [tuple(map(float, p)) for p in points]
        self.uvs += [tuple(map(float, t)) for t in uvs]
        self.faces += [(n, n + k, n + k + 1) for k in range(1, len(points) - 1)]


class Solid:
    """An upright box turned by `yaw` that blocks walking and turn points."""

    def __init__(self, cx, cz, hx, hz, y0, y1, yaw=0.0):
        self.cx, self.cz, self.hx, self.hz, self.y0, self.y1, self.yaw = cx, cz, hx, hz, y0, y1, yaw

    def near(self, x, z, gap):
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        dx, dz = x - self.cx, z - self.cz
        return abs(c * dx - s * dz) < self.hx + gap and abs(s * dx + c * dz) < self.hz + gap

    def reach(self):
        return math.hypot(self.hx, self.hz)


def turn(x, z, yaw):
    """Rotate about the y axis: yaw 90 degrees takes +z (forward) to +x (right)."""
    c, s = math.cos(yaw), math.sin(yaw)
    return c * x + s * z, -s * x + c * z


class Piece:
    """What an asset function fills in.

    Meshes are keyed (texture, level, kind): level 1 = walls and floor, 2 = roof; kind 'solid',
    'inner' (the hidden patch that marks an enterable building) 'leaf' (cut-out foliage),
    'decal' (cut-out paint or paper lying on a surface) or 'blend' (soft stains).
    """

    def __init__(self, building=False):
        self.building = building
        self.meshes, self.solids, self.doors = {}, [], []
        self.leaves = []                    # doors that open: (hinge, shut end, open end, height, texture)
        self.panes = []                     # window glass: (one foot, other foot, sill, head, level)
        self.chests = []                    # containers that open: (box name, texture, Mesh)
        self.footprint = None               # (x0, z0, x1, z1) of the floor, buildings only
        self.decks = []                     # raised walking surfaces: (centre line start, end) as (x, y, z), width
        self.hollow = False                 # a building so large that loose things are scattered inside it
        self.post = False                   # a street lamp post: its lamp head shines down in a cone

    def mesh(self, texture, level=1, kind='solid'):
        return self.meshes.setdefault((texture, level, kind), Mesh())

    def block(self, x0, z0, x1, z1, y0, y1, yaw=0.0):
        self.solids.append(Solid((x0 + x1) / 2, (z0 + z1) / 2, (x1 - x0) / 2, (z1 - z0) / 2, y0, y1, yaw))

    def box(self, x0, z0, x1, z1, y0, y1, texture, scale=(2.5, 2.5), top=None, level=1, solid=True, bottom=False,
            lid=True):
        su, sv = scale
        m = self.mesh(texture, level)
        for axis, at, sign in ((0, x0, -1), (0, x1, 1), (2, z0, -1), (2, z1, 1)):
            a0, a1 = (z0, z1) if axis == 0 else (x0, x1)
            q = [(at, y0, a0), (at, y0, a1), (at, y1, a1), (at, y1, a0)] if axis == 0 else \
                [(a0, y0, at), (a1, y0, at), (a1, y1, at), (a0, y1, at)]
            facing = [0, 0, 0]
            facing[axis] = sign
            m.poly(q, [((p[2] if axis == 0 else p[0]) / su, -(p[1] - y0) / sv) for p in q], facing)
        for y, sign, wanted in ((y1, 1, lid), (y0, -1, bottom)):
            if wanted:
                q = [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]
                self.mesh(top or texture, level).poly(q, [(p[0] / su, p[2] / su) for p in q], (0, sign, 0))
        if solid:
            self.block(x0, z0, x1, z1, y0, y1)

    def tube(self, path, radii, texture, sides=7, level=1, scale=(1.5, 2.0), cap=True):
        """A bent, tapering trunk or pipe along `path` [(x, y, z)]."""
        m = self.mesh(texture, level)
        rings = []
        for k, (p, r) in enumerate(zip(path, radii)):
            d = np.array(path[min(k + 1, len(path) - 1)], float) - np.array(path[max(k - 1, 0)], float)
            d /= np.linalg.norm(d)
            u = np.cross(d, (0.0, 0.0, 1.0) if abs(d[2]) < 0.9 else (1.0, 0.0, 0.0))
            u /= np.linalg.norm(u)
            v = np.cross(d, u)
            rings.append([tuple(np.array(p, float) + r * (math.cos(a) * u + math.sin(a) * v))
                          for a in (math.tau * i / sides for i in range(sides + 1))])
        length = 0.0
        for k in range(len(path) - 1):
            step = math.dist(path[k], path[k + 1])
            for i in range(sides):
                q = [rings[k][i], rings[k][i + 1], rings[k + 1][i + 1], rings[k + 1][i]]
                out = np.mean(q, axis=0) - (np.array(path[k], float) + np.array(path[k + 1], float)) / 2
                around = math.tau * radii[0] / scale[0]
                uv = [(i / sides * around, length / scale[1]), ((i + 1) / sides * around, length / scale[1]),
                      ((i + 1) / sides * around, (length + step) / scale[1]), (i / sides * around, (length + step) / scale[1])]
                m.poly(q, uv, out)
            length += step
        if cap:
            top = rings[-1][:sides]
            m.poly(top, [(0.5 + 0.4 * math.cos(math.tau * i / sides), 0.5 + 0.4 * math.sin(math.tau * i / sides))
                         for i in range(sides)], np.array(path[-1], float) - np.array(path[-2], float))

    def card(self, corners, texture, uvs=((0, 1), (1, 1), (1, 0), (0, 0))):
        """A leaf card seen from both sides; `corners` bottom-left, bottom-right, top-right, top-left."""
        a, b, d = (np.array(corners[k], float) for k in (0, 1, 3))
        n = np.cross(b - a, d - a)
        m = self.mesh(texture, 1, 'leaf')
        m.poly(list(corners), list(uvs), n)
        m.poly(list(corners), list(uvs), -n)

    def place(self, x, y, z, yaw):
        """A copy standing at (x, y, z), turned by yaw (radians)."""
        out = Piece(self.building)
        out.hollow = self.hollow
        out.post = self.post
        move = lambda p: (turn(p[0], p[2], yaw)[0] + x, p[1] + y, turn(p[0], p[2], yaw)[1] + z)
        for key, mesh in self.meshes.items():
            m = out.mesh(*key)
            m.verts, m.faces, m.uvs = [move(p) for p in mesh.verts], list(mesh.faces), list(mesh.uvs)
        for s in self.solids:
            cx, cz = turn(s.cx, s.cz, yaw)
            out.solids.append(Solid(cx + x, cz + z, s.hx, s.hz, s.y0 + y, s.y1 + y, s.yaw + yaw))
        for dx, dz, ox, oz in self.doors:
            px, pz = turn(dx, dz, yaw)
            qx, qz = turn(ox, oz, yaw)
            out.doors.append((px + x, pz + z, qx, qz))
        out.leaves = [(move(a), move(b), move(c), h, tex) for a, b, c, h, tex in self.leaves]
        out.panes = [(move(a), move(b), s + y, h + y, level) for a, b, s, h, level in self.panes]
        for box, texture, mesh in self.chests:
            m = Mesh()
            m.verts, m.faces, m.uvs = [move(p) for p in mesh.verts], list(mesh.faces), list(mesh.uvs)
            out.chests.append((box, texture, m))
        for a, b, wide in self.decks:
            out.decks.append((move(a), move(b), wide))
        if self.footprint:
            x0, z0, x1, z1 = self.footprint
            xs, zs = zip(*(turn(a, b, yaw) for a in (x0, x1) for b in (z0, z1)))
            out.footprint = (min(xs) + x, min(zs) + z, max(xs) + x, max(zs) + z)
        return out

    def bounds(self):
        points = [p for m in [*self.meshes.values(), *(c[2] for c in self.chests)] for p in m.verts]
        return np.min(points, axis=0), np.max(points, axis=0)
