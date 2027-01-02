"""The crashed C-47: the image-to-3D transport (see models/c47/CREDIT.txt) laid on its belly at true size,
broken open behind the wing, a wing and an engine torn off, soot, torn skin, frames and debris.

blender -b -P extract.py -- c47.glb c47.npz c47.png 18000   (first)
python wreck_c47.py c47.npz c47.png <out models/c47>
"""
import math
import sys

import numpy as np
from PIL import Image, ImageDraw

from common import noise, texel_positions, write_model, load, drop_unused

rng = np.random.default_rng(47)
V, F, UV, pic = load(sys.argv[1], sys.argv[2])
OUT = sys.argv[3]

# ---- true size: 19.4 m long, 29.1 m span.  The generated one has its nose at -x and too short a wing, so the wing
# outboard of the engines is drawn out more than the middle
x = -V[:, 0] * 20.15
y = -V[:, 1]
y = np.sign(y) * np.where(np.abs(y) <= 0.30, np.abs(y) * 20.0, 6.0 + (np.abs(y) - 0.30) * (14.55 - 6.0) / 0.20)
z = V[:, 2] * 19.0
P = np.stack([x, y, z], 1)
centre = P[F].mean(1)


def fuselage_slice(x0):
    s = P[(np.abs(P[:, 0] - x0) < 0.35) & (np.abs(P[:, 1]) < 0.7)]
    return (s[:, 2].min() + s[:, 2].max()) / 2, (s[:, 2].max() - s[:, 2].min()) / 2


zc_mid, r_mid = fuselage_slice(-4.4)
belly = zc_mid - r_mid

# ---- no undercarriage: whatever hangs below the belly goes, and the machine settles a little into the ground
keep = P[F][:, :, 2].max(1) > belly + 0.04
F, UV = F[keep], UV[keep]
SINK = 0.22
shift = -belly - SINK
P[:, 2] += shift
zc = zc_mid + shift

# ---- the atlas: the model's own picture above, swatches below (interior, torn metal, char, earth)
W, H = 2048, 2048
TOP = 1536
UV = UV * (1.0, TOP / H)


def swatch(k):
    return (k * 512 + 16, TOP + 16, k * 512 + 496, H - 16)


def swatch_uv(k, u, v):
    x0, y0, x1, y1 = swatch(k)
    return ((x0 + (x1 - x0) * u) / W, (y0 + (y1 - y0) * v) / H)


INSIDE, TORN, CHAR, SKIN = 0, 1, 2, 3


def fill(k, base, rough, ribs=False):
    yy, xx = np.mgrid[0:512, 0:512]
    p = np.stack([xx, yy, np.zeros_like(xx)], 2).reshape(-1, 3).astype(float)
    n = (noise(p, 40, k) * 0.6 + noise(p, 9, k + 7) * 0.4).reshape(512, 512)
    a = np.array(base, float)[None, None, :] * (1 - rough + 2 * rough * n[:, :, None])
    if ribs:
        a[(xx % 64) < 7] *= 0.45
        a[(yy % 150) < 6] *= 0.55
        a[((xx % 64) == 30) & (yy % 12 < 3)] *= 1.6
    return Image.fromarray(np.clip(a, 0, 255).astype('uint8'))


atlas = Image.new('RGB', (W, H))
atlas.paste(pic.resize((W, TOP), Image.LANCZOS), (0, 0))
for k, (base, rough, ribs) in enumerate((((82, 94, 66), 0.35, True), ((150, 148, 142), 0.45, False),
                                         ((32, 28, 25), 0.6, False), ((150, 152, 150), 0.18, False))):
    atlas.paste(fill(k, base, rough, ribs), (k * 512, TOP))


# ---- helpers to add geometry
class Extra:
    def __init__(self):
        self.P, self.F, self.UV = [], [], []

    def tri(self, pts, uvs, both=False):
        n = len(self.P)
        self.P += [tuple(p) for p in pts]
        self.F.append((n, n + 1, n + 2))
        self.UV.append(tuple(uvs))
        if both:
            self.F.append((n, n + 2, n + 1))
            self.UV.append((uvs[0], uvs[2], uvs[1]))

    def quad(self, pts, sw, both=True, u=None):
        u0, v0 = (rng.uniform(0, 0.7), rng.uniform(0, 0.7)) if u is None else u
        t = [swatch_uv(sw, a, b) for a, b in ((u0, v0), (u0 + 0.28, v0), (u0 + 0.28, v0 + 0.28), (u0, v0 + 0.28))]
        self.tri([pts[0], pts[1], pts[2]], [t[0], t[1], t[2]], both)
        self.tri([pts[0], pts[2], pts[3]], [t[0], t[2], t[3]], both)

    def bar(self, a, b, r, sw=TORN):
        a, b = np.array(a, float), np.array(b, float)
        d = (b - a) / np.linalg.norm(b - a)
        u = np.cross(d, (0, 0, 1) if abs(d[2]) < 0.9 else (1, 0, 0))
        u /= np.linalg.norm(u)
        v = np.cross(d, u)
        ring = [u * r + v * r, -u * r + v * r, -u * r - v * r, u * r - v * r]
        for i in range(4):
            j = (i + 1) % 4
            self.quad([a + ring[i], a + ring[j], b + ring[j], b + ring[i]], sw, both=False)


# ---- the break behind the wing
XC, HALF = -4.9, 1.75
centre = P[F].mean(1)
fus = (np.abs(centre[:, 1]) < 3.9) & (centre[:, 2] < zc + 1.9 + 3.0 * (centre[:, 0] < -6.5))
theta = np.arctan2(centre[:, 2] - zc, centre[:, 1])


def jag(theta, seed):
    p = np.stack([theta * 5.0, theta * 0 + seed * 7.3, theta * 0], 1)
    return (noise(p, 1.0, seed) - 0.5) * 1.5 + (noise(p, 0.35, seed + 3) - 0.5) * 0.7


lo, hi = XC - HALF + jag(theta, 1), XC + HALF + jag(theta, 2)
inbreak = (centre[:, 0] > lo) & (centre[:, 0] < hi) & (np.abs(centre[:, 1]) < 3.9)
front = (centre[:, 0] >= XC) & ~inbreak
rear = (centre[:, 0] < XC) & ~inbreak
F_all, UV_all = F, UV


def rim(mask_faces, x_from, x_to):
    """Open edges of the faces in mask whose middle lies between x_from and x_to."""
    edges = {}
    for f, t in zip(F_all[mask_faces], UV_all[mask_faces]):
        for k in range(3):
            a, b = int(f[k]), int(f[(k + 1) % 3])
            key = tuple(sorted((tuple(np.round(P[a], 3)), tuple(np.round(P[b], 3)))))
            edges.setdefault(key, []).append((a, b, t[k], t[(k + 1) % 3]))
    return [v[0] for v in edges.values() if len(v) == 1 and x_from < (P[v[0][0], 0] + P[v[0][1], 0]) / 2 < x_to
            and abs(P[v[0][0], 1]) < 2.2]


def torn_edge(ex, mask_faces, into):
    """Flaps of skin along the break, curled out or in; `into` is the way the gap lies (+1 / -1 along x)."""
    for a, b, ta, tb in rim(mask_faces, XC - HALF - 1.4, XC + HALF + 1.4):
        pa, pb = P[a], P[b]
        mid = (pa + pb) / 2
        out = np.array((0.0, mid[1], mid[2] - zc))
        out /= np.linalg.norm(out) + 1e-9
        if rng.random() < 0.6:
            reach = rng.uniform(0.15, 0.75)
            tip = mid + np.array((into * reach, 0, 0)) + out * rng.uniform(-0.15, 0.5) * reach
            tip[2] = max(tip[2], 0.02)
            ex.tri([pa, pb, tip], [swatch_uv(TORN, 0.2, 0.2), swatch_uv(TORN, 0.5, 0.2), swatch_uv(TORN, 0.35, 0.6)],
                   both=True)


def lining(ex, faces_mask, shrink=0.07, x_from=-9.0, x_to=1.5):
    """The inside of the hull where it can be looked into: the same skin turned inwards, in interior green."""
    c = P[F_all].mean(1)
    pick = faces_mask & (np.abs(c[:, 1]) < 1.9) & (c[:, 0] > x_from) & (c[:, 0] < x_to) & (c[:, 2] < zc + 1.7)
    for f in F_all[pick]:
        pts = []
        uvs = []
        for i in f:
            p = P[i].copy()
            d = np.array((0.0, p[1], p[2] - zc))
            p -= d / (np.linalg.norm(d) + 1e-9) * shrink
            pts.append(p)
            ang = math.atan2(p[2] - zc, p[1])
            uvs.append(swatch_uv(INSIDE, ((p[0] + 9.0) / 11.0) % 1.0, (ang + math.pi) / math.tau))
        ex.tri([pts[0], pts[2], pts[1]], [uvs[0], uvs[2], uvs[1]])


def frames(ex, x0, side):
    """Ribs and stringers standing out of a broken end."""
    zc0, r = fuselage_slice(x0) if False else (zc, r_mid)
    for k, (xx, bite) in enumerate(((x0, 1.0), (x0 - side * 0.55, 1.0), (x0 + side * 0.5, 0.65))):
        n = 20
        start = rng.uniform(0, math.tau)
        for i in range(int(n * bite)):
            a0, a1 = start + math.tau * i / n, start + math.tau * (i + 1) / n
            p0 = np.array((xx, r * 0.95 * math.cos(a0), zc0 + r * 0.95 * math.sin(a0)))
            p1 = np.array((xx, r * 0.95 * math.cos(a1), zc0 + r * 0.95 * math.sin(a1)))
            if min(p0[2], p1[2]) > -0.05:
                ex.bar(p0, p1, 0.055, INSIDE if k == 1 else TORN)
    for i in range(11):
        a = math.tau * i / 11 + 0.15
        base = np.array((x0 - side * 0.9, r * 0.93 * math.cos(a), zc + r * 0.93 * math.sin(a)))
        length = rng.uniform(0.9, 2.2)
        tip = base + (side * length, rng.uniform(-0.3, 0.3), rng.uniform(-0.45, 0.25))
        tip[2] = max(tip[2], 0.03)
        if base[2] > 0.0:
            ex.bar(base, tip, 0.03)
    for i in range(4):                                       # cables hanging out of the roof
        a = math.pi / 2 + rng.uniform(-0.8, 0.8)
        p = np.array((x0 - side * 0.2, r * 0.8 * math.cos(a), zc + r * 0.8 * math.sin(a)))
        for _ in range(4):
            q = p + (side * rng.uniform(0.05, 0.3), rng.uniform(-0.15, 0.15), -rng.uniform(0.2, 0.45))
            q[2] = max(q[2], 0.03)
            ex.bar(p, q, 0.018, CHAR)
            p = q
    z = max(0.05, zc - r * 0.55)                              # the cabin floor, ragged at the end
    for j in range(8):
        y0, y1 = -0.98 + j * 0.245, -0.98 + (j + 1) * 0.245
        end = x0 + side * rng.uniform(-0.1, 0.9)
        ex.quad([(x0 - side * 2.6, y0, z), (end, y0, z), (end, y1, z - rng.uniform(0, 0.08)), (x0 - side * 2.6, y1, z)],
                INSIDE)


ex_front, ex_rear = Extra(), Extra()
torn_edge(ex_front, front, -1)
torn_edge(ex_rear, rear, +1)
lining(ex_front, front)
lining(ex_rear, rear)
frames(ex_front, XC + HALF + 0.15, -1)
frames(ex_rear, XC - HALF - 0.15, +1)

# ---- the left wing torn off outboard of the engine, the right engine torn out of the wing
centre = P[F_all].mean(1)
cut = 8.4 + (noise(np.stack([centre[:, 0] * 2.2, centre[:, 0] * 0, centre[:, 0] * 0], 1), 1.0, 5) - 0.5) * 1.0
tip = front & (centre[:, 1] > cut)
engine = front & (centre[:, 1] < -1.9) & (centre[:, 1] > -5.9) & (centre[:, 0] > 2.0)
body = front & ~tip & ~engine


def spin(p, yaw=0.0, roll=0.0, pitch=0.0, about=(0, 0, 0), move=(0, 0, 0)):
    p = p - about
    for angle, (i, j) in ((roll, (1, 2)), (pitch, (0, 2)), (yaw, (0, 1))):
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        a, b = p[:, i].copy(), p[:, j].copy()
        p[:, i], p[:, j] = c * a - s * b, s * a + c * b
    return p + about + move


def part(faces, extra=None):
    """A piece of the machine as its own points: (P, F, UV)."""
    p, f = drop_unused(P, F_all[faces])
    t = UV_all[faces]
    if extra is not None and extra.F:
        f = np.concatenate([f, np.array(extra.F) + len(p)])
        p = np.concatenate([p, np.array(extra.P)])
        t = np.concatenate([t, np.array(extra.UV)])
    return p.copy(), f, t.copy()


def backed(p, f, t, near):
    """Add the inner side of the faces whose middle passes `near`, so a torn end is not seen through."""
    pick = near(p[f].mean(1))
    inner_uv = np.array([[swatch_uv(CHAR, 0.2, 0.2), swatch_uv(CHAR, 0.7, 0.3), swatch_uv(CHAR, 0.4, 0.8)]] * pick.sum())
    if pick.sum():
        f = np.concatenate([f, f[pick][:, ::-1]])
        t = np.concatenate([t, inner_uv])
    return p, f, t


# the bent propeller that stayed on
body_p, body_f, body_t = part(body, ex_front)
left = (body_p[:, 1] > 1.9) & (body_p[:, 1] < 5.9) & (body_p[:, 0] > 2.5)
hub_x = body_p[left, 0].max()
blade = left & (body_p[:, 0] > hub_x - 1.15)
hub = body_p[blade & (body_p[:, 0] > hub_x - 0.35)].mean(0)
radius = np.hypot(body_p[:, 1] - hub[1], body_p[:, 2] - hub[2])
bend = np.clip(radius - 0.55, 0, None)
body_p[blade, 0] -= 0.42 * bend[blade] ** 2
body_p[:, 2] = np.maximum(body_p[:, 2], np.where(blade, 0.04, -0.4))

stub = Extra()
for xx, zz in ((1.7, 0.55), (0.6, 0.6), (-0.4, 0.55)):                       # spars out of the torn wing
    for sgn, yy in ((1, 8.3), (-1, -2.6)):
        a = np.array((xx, yy - sgn * 0.4, zz))
        stub.bar(a, a + (rng.uniform(-0.3, 0.3), sgn * rng.uniform(0.5, 1.2), rng.uniform(-0.35, 0.15)), 0.06)
for i in range(16):                                                          # what held the engine
    a = math.tau * i / 16
    p0 = np.array((2.05, -3.75 + 0.75 * math.cos(a), zc - 0.15 + 0.75 * math.sin(a)))
    a += math.tau / 16
    p1 = np.array((2.05, -3.75 + 0.75 * math.cos(a), zc - 0.15 + 0.75 * math.sin(a)))
    stub.bar(p0, p1, 0.08, CHAR)
    stub.tri([p0, p1, (2.0, -3.75, zc - 0.15)], [swatch_uv(CHAR, 0.1, 0.1), swatch_uv(CHAR, 0.6, 0.1),
                                                 swatch_uv(CHAR, 0.3, 0.6)], both=True)
    if i % 3 == 0:
        stub.bar(p0, p0 + (rng.uniform(0.4, 1.1), rng.uniform(-0.3, 0.3), rng.uniform(-0.5, 0.2)), 0.035)
body_f = np.concatenate([body_f, np.array(stub.F) + len(body_p)])
body_p = np.concatenate([body_p, np.array(stub.P)])
body_t = np.concatenate([body_t, np.array(stub.UV)])
body_p, body_f, body_t = backed(body_p, body_f, body_t,
                                lambda c: ((c[:, 1] > 6.9) & (c[:, 1] < 9.6)) | ((np.abs(c[:, 1] + 3.7) < 1.4) & (c[:, 0] > 0.6)
                                                                                 & (c[:, 0] < 2.6)))

# the torn-off wing: flat on the ground, swung back
tp, tf, tt = part(tip)
tp = spin(tp, yaw=24, roll=-3, about=np.array((0.5, 8.4, tp[:, 2].mean())), move=(-1.6, 1.0, 0))
tp[:, 2] += 0.05 - tp[:, 2].min()
tp, tf, tt = backed(tp, tf, tt, lambda c: np.ones(len(c), bool))

# the torn-out engine: thrown forward, on its side, half dug in
ep, ef, et = part(engine)
middle = (ep.max(0) + ep.min(0)) / 2
ep = spin(ep, yaw=-48, roll=35, pitch=-14, about=middle, move=(4.6, -2.4, 0))
ep[:, 2] += -0.35 - ep[:, 2].min()
ep[:, 2] = np.maximum(ep[:, 2], -0.35)
ep, ef, et = backed(ep, ef, et, lambda c: np.ones(len(c), bool))

# the tail: kicked sideways and rolled over a little
rp, rf, rt = part(rear, ex_rear)
pivot = np.array((XC - HALF, 0.0, 0.0))
TAIL_YAW, TAIL_MOVE = 11.0, (-0.25, 0.0, 0.0)
rp = spin(rp, roll=8, yaw=TAIL_YAW, about=pivot, move=TAIL_MOVE)
rp[:, 2] = np.maximum(rp[:, 2], -0.3)

# ---- debris
deb = Extra()


def plate(x0, y0, size, sw, lift=0.0):
    a = rng.uniform(0, math.tau)
    pts = []
    for k in range(4):
        ang = a + k * math.pi / 2 + rng.uniform(-0.5, 0.5)
        r = size * rng.uniform(0.35, 0.75)
        pts.append(np.array((x0 + r * math.cos(ang), y0 + r * math.sin(ang), lift + 0.02 + rng.uniform(0, size * 0.22))))
    deb.quad(pts, sw)


for _ in range(34):
    plate(XC + rng.uniform(-3.5, 3.5), rng.choice((-1, 1)) * rng.uniform(1.7, 5.5), rng.uniform(0.25, 0.9),
          int(rng.choice((TORN, SKIN, SKIN, CHAR))))
for _ in range(10):
    plate(XC + rng.uniform(-1.2, 1.2), rng.uniform(-1.4, 1.4), rng.uniform(0.15, 0.45), int(rng.choice((TORN, CHAR))))
for _ in range(14):
    plate(rng.uniform(-18, -10), rng.uniform(-2.5, 2.5), rng.uniform(0.2, 1.1), int(rng.choice((SKIN, TORN))))
for _ in range(10):
    plate(rng.uniform(4, 9), rng.uniform(-7.5, -3.5), rng.uniform(0.2, 0.7), int(rng.choice((TORN, CHAR))))
for x0, y0 in ((-2.5, 9.5), (-1.0, 11.0)):
    plate(x0, y0, 1.4, SKIN)


# ---- paint: dull weathered aluminium, panel lines, olive glare panel and cheat line, soot and earth.  Painted by
# where each texel sits on the whole (unbroken) machine, so nothing smears when the pieces move
def weather(a, pos, nor, own):
    p = pos[own].astype(float)
    n = nor[own].astype(float)
    c = a[own].astype(float)
    lum = c @ (0.299, 0.587, 0.114)
    dark = lum < 70                                          # windows and the black of the airscrews stay
    metal = np.stack([lum * 0.80 + 8, lum * 0.82 + 9, lum * 0.82 + 10], 1)
    c = np.where(dark[:, None], c * 0.8, metal)
    zr = p[:, 2] - zc
    on_hull = np.abs(p[:, 1]) < 1.55
    # panels: each sheet a little its own shade, dark seams between
    px = np.floor(p[:, 0] / 1.05)
    ang = np.arctan2(zr, p[:, 1])
    py = np.where(on_hull, np.floor(ang / 0.55), np.floor(p[:, 1] / 1.2))
    tone = noise(np.stack([px * 3.7, py * 5.1, px * 0], 1), 1.0, 11)
    c *= np.where(dark, 1.0, 0.86 + 0.28 * tone)[:, None]
    seam = (np.abs(p[:, 0] / 1.05 - px - 0.5) > 0.481) \
        | np.where(on_hull, np.abs(ang / 0.55 - py - 0.5) > 0.47, np.abs(p[:, 1] / 1.2 - py - 0.5) > 0.484)
    c[seam & ~dark] *= 0.62
    # olive: the anti-glare panel ahead of the windscreen, a stripe below the windows, tail tip and wing tips
    olive = np.array((72, 80, 52.0))
    glare = on_hull & (p[:, 0] > 5.9) & (zr > 0.45) & (n[:, 2] > 0.25) & ~dark
    stripe = on_hull & (np.abs(zr - 0.02) < 0.17) & ~dark
    ends = ((np.abs(p[:, 1]) > 12.9) | ((p[:, 0] < -6.5) & (zr > 2.6))) & ~dark
    for m, col in ((glare, olive * 0.75), (stripe, olive), (ends, np.array((150, 52, 38.0)))):
        c[m] = col * (0.75 + 0.5 * (lum[m] / 255))[:, None] * (0.85 + 0.3 * tone[m])[:, None]
    # grime, streaks, the earth thrown up along the belly
    g = noise(p, 1.4, 3) * 0.6 + noise(p, 0.35, 4) * 0.4
    c *= (0.80 + 0.34 * g)[:, None]
    streak = noise(p * (0.25, 5.0, 5.0), 1.0, 9)
    c *= 1 - np.clip(streak - 0.62, 0, 1)[:, None] * 0.7 * (np.abs(p[:, 1]) > 1.6)[:, None]
    mud = np.clip((0.75 - p[:, 2] + (noise(p, 0.5, 21) - 0.5) * 0.9) / 0.6, 0, 1)
    c = c * (1 - 0.85 * mud)[:, None] + np.array((104, 84, 60.0)) * (0.85 * mud)[:, None]
    # soot: both ends of the break, the torn engine mount and the wing behind it, the torn wing root
    wob = (noise(p, 1.1, 31) - 0.5) * 1.8 + (noise(p, 0.3, 32) - 0.5) * 0.7
    soot = np.zeros(len(p))
    for at, reach, power, squash in (((XC + HALF, 0.0, zc + 0.5), 1.9, 1.0, (1, 0.7, 0.7)),
                                     ((XC - HALF, 0.0, zc + 0.5), 1.4, 0.85, (1, 0.7, 0.7)),
                                     ((1.2, -3.2, zc), 3.0, 1.0, (0.9, 1, 1)),
                                     ((0.5, -5.5, zc), 2.2, 0.8, (1, 1, 1)),
                                     ((0.6, 8.6, zc - 0.5), 1.7, 0.75, (1, 1, 1))):
        d = np.linalg.norm((p - at) * squash, axis=1) + wob
        soot = np.maximum(soot, power * np.clip(1.25 - d / reach, 0, 1))
    soot = np.clip(soot * 1.5, 0, 0.93)
    c = c * (1 - soot)[:, None] + np.array((20, 17, 15.0)) * soot[:, None]
    a[own] = np.clip(c, 0, 255).astype('uint8')


a = np.array(atlas)
mask, pos, nor = texel_positions(P, UV_all, F_all, W, H)
weather(a, pos, nor, mask)
atlas = Image.fromarray(a)
d = ImageDraw.Draw(atlas)
# the cabin windows, crisp: the generated ones are smeared
mask_w = mask
xs, ys, zs = pos[:, :, 0], pos[:, :, 1], pos[:, :, 2]
a = np.array(atlas)
side = mask_w & (np.abs(ys) > 0.7) & (np.abs(ys) < 1.6) & (np.abs(nor[:, :, 1]) > 0.55)
for k in range(8):
    wx = 4.3 - k * 1.08
    frame = side & (np.abs(xs - wx) < 0.30) & (np.abs(zs - zc - 0.43) < 0.27)
    glass = side & (np.abs(xs - wx) < 0.22) & (np.abs(zs - zc - 0.43) < 0.19)
    a[frame] = (96, 98, 96)
    a[glass] = (22, 30, 38)
for wx in (-7.4,):
    glass = side & (np.abs(xs - wx) < 0.22) & (np.abs(zs - zc - 0.43) < 0.19)
    a[glass] = (22, 30, 38)
atlas = Image.fromarray(a)

parts = [(body_p, body_f, body_t), (rp, rf, rt), (tp, tf, tt), (ep, ef, et),
         (np.array(deb.P), np.array(deb.F), np.array(deb.UV))]
P_out, F_out, T_out = [], [], []
base = 0
for p, f, t in parts:
    P_out.append(p)
    F_out.append(f + base)
    T_out.append(t)
    base += len(p)
P_out, F_out, T_out = np.concatenate(P_out), np.concatenate(F_out), np.concatenate(T_out)
write_model(OUT, P_out, F_out, T_out, atlas)
for name, (p, f, t) in zip(('body', 'tail', 'wingtip', 'engine'), parts):
    print(name, np.round(p.min(0), 2).tolist(), np.round(p.max(0), 2).tolist())
print('zc', round(float(zc), 2), 'r', round(float(r_mid), 2))
