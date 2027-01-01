"""The delivery lorry: clean surfaces built to the photograph's proportions, textured from the photograph.

python -I build_truck.py <photo.jpg> <out folder>      writes mesh.npz (the kit's frame) and texture.tga (2048 x 1024)

The generated (image-to-3D) meshes came out wavy, so none of their geometry is used.  camera.json beside this script
is the photograph's camera, solved from about twenty points on the truck; the side of the cab is sampled through it.
Model frame: X forward (0 at the front of the cargo box), Y to the truck's left (the photographed side), Z up; metres.
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

PHOTO, OUT = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
CAM = json.load(open(os.path.join(HERE, 'camera.json')))
photo = Image.open(PHOTO).convert('RGB')
PW, PH = photo.size
AW, AH = 2048, 1024
atlas = Image.new('RGB', (AW, AH), (200, 202, 200))


def z1(x, y):
    """A point read off the enlarged crop of the cab, in photograph pixels."""
    return x / 1.111, y / 1.111 + 600


def disp(x, y):
    """A point read off the photograph shown 2576 wide."""
    return x * PW / 2576, y * PW / 2576


# ------------------------------------------------------------------------------------------------- the photograph
clean = photo.copy()


def patch(box, dx, dy, feather=4):
    """Paint `box` over with the part of the picture dx, dy away (to take mirrors and stains off flat panels)."""
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    piece = clean.crop((x0 + dx, y0 + dy, x1 + dx, y1 + dy))
    mask = Image.new('L', piece.size, 0)
    ImageDraw.Draw(mask).rectangle((feather, feather, piece.size[0] - feather, piece.size[1] - feather), fill=255)
    clean.paste(piece, (x0, y0), mask.filter(ImageFilter.GaussianBlur(feather / 2)))


mirror_picture = photo.crop([int(v) for v in z1(1160, 140) + z1(1243, 300)])
# the mirrors and their stalks, off the door and its window (they are modelled)
plate = photo.crop([int(v) for v in z1(160, 912) + z1(238, 984)])
patch(z1(150, 905) + z1(248, 990), 95, 6)
# stains low on the front of the cargo side: a maintained truck
for box in (disp(1255, 745) + disp(1345, 890), disp(2230, 800) + disp(2300, 885)):
    patch(box, int(disp(110, 0)[0]), 0, 12)


def coeffs(dst, src):
    """PIL's perspective coefficients: output pixel -> input pixel."""
    rows, rhs = [], []
    for (x, y), (u, v) in zip(dst, src):
        rows += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        rhs += [u, v]
    return np.linalg.solve(np.array(rows, float), np.array(rhs, float))


charts = {}


def chart(name, x, y, w, h, picture):
    atlas.paste(picture.resize((w, h), Image.LANCZOS), (x, y))
    charts[name] = (x, y, w, h)


BALANCE = np.array((1.025, 0.995, 0.965))                   # the overcast sky's blue, taken out


def lift(picture, gain=1.10, gamma=0.92, sharp=70):
    a = np.asarray(picture, float) / 255 * BALANCE
    out = Image.fromarray((np.clip(a ** gamma * gain, 0, 1) * 255).astype(np.uint8))
    return out.filter(ImageFilter.UnsharpMask(1.2, sharp, 2))


def rect(quad, w, h, source=None):
    """The photograph's quadrilateral (top left, top right, bottom right, bottom left) laid flat."""
    c = coeffs([(0, 0), (w, 0), (w, h), (0, h)], quad)
    return lift((source or clean).transform((w, h), Image.PERSPECTIVE, tuple(c), Image.BICUBIC))


def project(points):
    """Model points -> photograph pixels."""
    yaw, pitch, roll = CAM['yaw'], CAM['pitch'], CAM['roll']
    f = np.array([math.cos(pitch) * math.cos(yaw), math.cos(pitch) * math.sin(yaw), math.sin(pitch)])
    r = np.cross(f, [0, 0, 1.0])
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    c, s = math.cos(roll), math.sin(roll)
    r, u = c * r + s * u, -s * r + c * u
    d = points - np.array([CAM['cx'], CAM['cy'], CAM['cz']])
    z = d @ f
    return PW / 2 + CAM['f'] * (d @ r) / z, PH / 2 - CAM['f'] * (d @ u) / z


def sample(px, py):
    a = np.asarray(clean, float)
    x0 = np.clip(np.floor(px).astype(int), 0, PW - 2)
    y0 = np.clip(np.floor(py).astype(int), 0, PH - 2)
    fx, fy = np.clip(px - x0, 0, 1)[..., None], np.clip(py - y0, 0, 1)[..., None]
    return (a[y0, x0] * (1 - fx) * (1 - fy) + a[y0, x0 + 1] * fx * (1 - fy)
            + a[y0 + 1, x0] * (1 - fx) * fy + a[y0 + 1, x0 + 1] * fx * fy)


# --- the side of the cab, hood and fenders, through the camera ---
SIDE = (0.40, 3.10, 0.38, 2.80)                          # x0, x1, z0, z1
sw, sh = 700, 628
xs = SIDE[0] + (np.arange(sw) + 0.5) / sw * (SIDE[1] - SIDE[0])
zs = SIDE[3] - (np.arange(sh) + 0.5) / sh * (SIDE[3] - SIDE[2])
X, Z = np.meshgrid(xs, zs)
Y = np.where((X > 1.72) & (Z > 1.52), 0.90, 1.18)        # the hood stands inboard of the doors
# Clean paint, shaded by height alone, and on it only the photograph's small fittings: nothing melted, no ghosts.
px, py = project(np.stack([X, Y, Z], -1))
shot = sample(px, py)
paint = np.array((188.0, 190, 188))
side = paint * np.interp(Z, [0.4, 0.9, 1.1, 1.5, 2.8], [0.80, 0.88, 0.95, 1.0, 1.03])[..., None]
side = side + np.random.default_rng(3).normal(0, 1.6, X.shape)[..., None]


def on_chart(x, z):
    return (x - SIDE[0]) / (SIDE[1] - SIDE[0]) * sw * 3, (SIDE[3] - z) / (SIDE[3] - SIDE[2]) * sh * 3


def smoothed(draw):
    """What `draw` draws on a sheet three times the size, as a soft mask over the chart."""
    m = Image.new('L', (sw * 3, sh * 3), 0)
    draw(ImageDraw.Draw(m))
    return np.asarray(m.resize((sw, sh), Image.LANCZOS), float)[..., None] / 255


def lay(mask, what):
    global side
    side = side * (1 - mask) + what * mask


# the door's seam, the swage line and the window
seam = [(0.58, 1.05), (0.58, 2.62), (0.64, 2.69), (1.50, 2.69), (1.60, 2.60), (1.70, 1.95), (1.70, 1.05), (0.58, 1.05)]
lay(smoothed(lambda d: d.line([on_chart(*p) for p in seam], fill=255, width=12, joint='curve')), np.array((96.0, 98, 96)))
lay(smoothed(lambda d: d.line([on_chart(0.62, 1.66), on_chart(1.66, 1.62)], fill=150, width=14)), np.array((150.0, 152, 150)))
window = [(0.70, 1.98), (0.70, 2.50), (0.76, 2.57), (1.46, 2.57), (1.53, 2.50), (1.62, 1.93), (1.56, 1.87), (0.80, 1.90)]
lay(smoothed(lambda d: d.line([on_chart(*p) for p in window + window[:2]], fill=255, width=40, joint='curve')),
    np.array((16.0, 16, 16)))
shine = np.clip(1 - np.abs((X - 0.7) * 0.9 - (Z - 1.9)) / 0.22, 0, 1)[..., None]
lay(smoothed(lambda d: d.polygon([on_chart(*p) for p in window], fill=255)),
    np.array((24.0, 31, 34)) + np.clip(Z - 1.9, 0, 0.7)[..., None] * 22 + shine * 14)
# fittings, outlined on the enlarged crop of the photograph
fittings = [[(1306, 522), (1392, 518), (1394, 548), (1308, 552)],                        # door handle
            [(1366, 558), (1388, 558), (1388, 578), (1366, 578)],                        # lock
            [(902, 651), (938, 649), (940, 671), (904, 673)],                            # marker lamp
            [(752, 562), (778, 522), (835, 492), (944, 473), (947, 532), (905, 548)]]    # hood vent
for shape in fittings:
    m = Image.new('L', (PW, PH), 0)
    ImageDraw.Draw(m).polygon([z1(*p) for p in shape], fill=255)
    m = np.asarray(m.filter(ImageFilter.GaussianBlur(1.2)), float)
    inside = m[np.clip(py.astype(int), 0, PH - 1), np.clip(px.astype(int), 0, PW - 1)][..., None] / 255
    lay(inside, shot * 1.08)
chart('side', 1024, 0, sw, sh, Image.fromarray(np.clip(side * BALANCE, 0, 255).astype(np.uint8)))

# --- flat things, laid out from four corners each ---
chart('box', 0, 0, 1024, 644, rect([disp(1100, 180), (disp(1100, 180)[0] + 0.62 * (disp(2505, 266)[0] - disp(1100, 180)[0]),
                                   disp(1100, 180)[1] + 0.59 * (disp(2505, 266)[1] - disp(1100, 180)[1])),
                                  (disp(1082, 895)[0] + 0.62 * (disp(2508, 885)[0] - disp(1082, 895)[0]),
                                   disp(1082, 895)[1] + 0.59 * (disp(2508, 885)[1] - disp(1082, 895)[1])),
                                  disp(1082, 895)], 1024, 644))
chart('windshield', 1728, 0, 320, 224, rect([z1(622, 122), z1(1018, 103), z1(972, 425), z1(550, 416)], 320, 224))
chart('grille', 1024, 640, 448, 224, rect([z1(108, 548), z1(452, 552), z1(390, 828), z1(76, 816)], 448, 224))
# the bumper's photographed right-hand half, and its reflection
half = rect([z1(48, 830), z1(345, 850), z1(345, 1003), z1(52, 984)], 256, 128)
bumper = Image.new('RGB', (512, 128))
bumper.paste(half, (0, 0))
bumper.paste(half.transpose(Image.FLIP_LEFT_RIGHT), (256, 0))
chart('bumper', 1472, 640, 512, 128, bumper)
chart('lamp', 1728, 224, 256, 128, rect([z1(452, 690), z1(708, 672), z1(668, 782), z1(428, 806)], 256, 128))
chart('mirror', 1984, 224, 64, 192, lift(mirror_picture))


def wheel_picture(n=1024):
    """Tyre wall, steel rim, hand holes, wheel nuts and hub, seen square on.  The disc of radius 0.47 m fills 0.47 of the
    picture each way, as disc() and wheel_face() lay it out."""
    im = Image.new('RGB', (n, n), (24, 24, 25))
    d = ImageDraw.Draw(im)
    mid, per_m = n / 2, n * 0.47 / 0.47

    def ring(r, fill=None, line=None, width=1):
        k = r * per_m
        d.ellipse((mid - k, mid - k, mid + k, mid + k), fill=fill, outline=line, width=width)

    def spot(angle, at, r, fill, line=None, width=1):
        x, y = mid + at * per_m * math.cos(angle), mid + at * per_m * math.sin(angle)
        k = r * per_m
        d.ellipse((x - k, y - k, x + k, y + k), fill=fill, outline=line, width=width)

    ring(0.47, (28, 28, 29))
    for r, c in ((0.44, (44, 44, 46)), (0.40, (17, 17, 18)), (0.33, (40, 40, 42))):      # the tyre wall's ribs
        ring(r, line=c, width=7)
    ring(0.300, (112, 113, 110))                                                         # the rim flange
    ring(0.286, (176, 176, 170))
    ring(0.270, (96, 96, 92))
    ring(0.255, (168, 167, 160))
    for k in range(8):                                                                   # hand holes
        spot(math.tau * (k + 0.5) / 8, 0.195, 0.038, (20, 20, 21), (110, 110, 105), 5)
    ring(0.135, (146, 145, 138), (96, 96, 90), 5)
    for k in range(10):                                                                  # wheel nuts
        spot(math.tau * k / 10, 0.112, 0.020, (188, 188, 182), (66, 64, 60), 4)
    ring(0.075, (74, 72, 68), (40, 38, 36), 5)
    ring(0.045, (128, 126, 118))
    a = np.asarray(im, float) + np.random.default_rng(11).normal(0, 3.0, (n, n, 1))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


chart('wheel', 0, 656, 256, 256, wheel_picture())

# --- painted: clean panels in the photograph's own white ---
rng = np.random.default_rng(7)
white = paint * BALANCE


def flat(w, h, colour, grain=2.0):
    a = np.array(colour, float) + rng.normal(0, grain, (h, w, 1))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def panel(w, h, ribs):
    p = flat(w, h, white)
    d = ImageDraw.Draw(p)
    for k in range(1, ribs):
        x = round(k * w / ribs)
        d.line((x, 0, x, h), fill=tuple(int(c * 0.80) for c in white), width=2)
        d.line((x + 2, 0, x + 2, h), fill=tuple(min(255, int(c * 1.06)) for c in white), width=1)
        for y in range(8, h, 16):
            d.point((x - 3, y), fill=(120, 120, 115))
    return p


for name, where in {'top': (256, 656, 256, 256), 'front': (1472, 768, 192, 160), 'back': (1664, 768, 192, 160),
                    'side': (1728, 416, 320, 208)}.items():
    chart('paint_' + name, *where, flat(where[2], where[3], white, 2.0))
chart('front', 512, 656, 256, 256, panel(256, 256, 5))
chart('roof', 768, 656, 256, 256, panel(256, 256, 7))
doors = panel(360, 360, 1)
d = ImageDraw.Draw(doors)
frame = (150, 150, 144)
d.rectangle((0, 0, 359, 359), outline=frame, width=14)
d.line((180, 0, 180, 360), fill=(70, 70, 68), width=5)
for x in (14, 166, 188, 340):
    d.line((x, 14, x, 346), fill=(182, 184, 180), width=4)
for y in (40, 130, 230, 320):
    for x in (14, 326):
        d.rectangle((x, y, x + 20, y + 10), fill=(96, 96, 92))
chart('doors', 1024, 880, 144, 144, doors)
chart('plate', 1184, 880, 96, 72, lift(plate))
doors_x = None
chart('badge', 1184, 960, 96, 16, lift(photo.crop([int(v) for v in z1(1234, 724) + z1(1384, 747)])))
COLOURS = {'white': white, 'dark': (44, 44, 45), 'black': (17, 17, 18), 'chrome': (168, 170, 172), 'steel': (112, 113, 112),
           'alloy': (142, 140, 134), 'amber': (214, 128, 24), 'red': (150, 30, 26), 'seam': (112, 112, 108)}
for k, (name, colour) in enumerate(COLOURS.items()):
    chart(name, 1280 + k * 48, 960, 48, 48, flat(48, 48, colour, 3.0))

# ------------------------------------------------------------------------------------------------------- geometry
faces = []                                   # (corner points, corner atlas uvs), anticlockwise seen from outside


def tex(name, u, v):
    """(u, v) in 0..1 of a chart -> atlas uv, top row v = 0, kept a texel inside."""
    x, y, w, h = charts[name]
    return ((x + 1 + min(max(u, 0), 1) * (w - 2)) / AW, (y + 1 + min(max(v, 0), 1) * (h - 2)) / AH)


def poly(points, uvs, outward=None):
    p = [np.array(q, float) for q in points]
    if outward is not None:
        n = sum((np.cross(p[i], p[(i + 1) % len(p)]) for i in range(len(p))))
        if np.dot(n, outward) < 0:
            p, uvs = p[::-1], uvs[::-1]
    faces.append((p, list(uvs)))


def by(name, points, axes, ranges, outward, mirror=False):
    """A face whose picture is its flat shadow along an axis: axes (i, j) of the point run u, v over `ranges`."""
    (i, j), ((u0, u1), (v0, v1)) = axes, ranges
    uvs = [tex(name, (q[i] - u0) / (u1 - u0), (q[j] - v0) / (v1 - v0)) for q in points]
    poly(points, uvs, outward)


def plain(name, points, outward):
    if name == 'white':
        return painted(points, outward)
    poly(points, [tex(name, u, v) for u, v in ([(0.2, 0.2), (0.8, 0.2), (0.8, 0.8), (0.2, 0.8)] * len(points))[:len(points)]],
         outward)


def painted(points, outward):
    """White bodywork: laid out flat as seen from above, ahead, behind or the side, whichever the face looks at
    (left and right share one chart)."""
    nx, ny, nz = (abs(c) for c in outward)
    if nz >= max(nx, ny):
        by('paint_top', points, (0, 1), ((0.35, 3.25), (-1.25, 1.25)), outward)
    elif nx >= ny:
        by('paint_front' if outward[0] > 0 else 'paint_back', points, (1, 2), ((-1.25, 1.25), (2.85, 0.35)), outward)
    else:
        by('paint_side', points, (0, 2), ((0.35, 3.25), (2.85, 0.35)), outward)


def side_uv(points, sign):
    by('side', points, (0, 2), ((SIDE[0], SIDE[1]), (SIDE[3], SIDE[2])), (0, sign, 0))


def slab(profile, y0, y1, r, cap, rim):
    """A side profile [(x, z)] run from y0 to y1 with its two edges rounded off by r.  cap(points, sign) textures
    the side faces; rim(k, points, outward) the strip that goes round, k being the profile's edge."""
    pts = np.array(profile, float)
    n = len(pts)
    area = sum(pts[i, 0] * pts[(i + 1) % n, 1] - pts[(i + 1) % n, 0] * pts[i, 1] for i in range(n))
    if area < 0:
        pts = pts[::-1]

    def inset(d):
        out = []
        for i in range(n):
            a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
            n1 = np.array((-(b - a)[1], (b - a)[0])) / np.linalg.norm(b - a)
            n2 = np.array((-(c - b)[1], (c - b)[0])) / np.linalg.norm(c - b)
            m = n1 + n2
            out.append(b + m * d / max(1 + np.dot(n1, n2), 0.5))
        return np.array(out)

    steps = [(y0, r), (y0 + r, 0), (y1 - r, 0), (y1, r)] if r \
        else [(y0, 0), (y1, 0)]
    rings = [[(q[0], y, q[1]) for q in inset(d)] for y, d in steps]
    cap(rings[0], -1)
    cap(rings[-1], 1)
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            e = pts[j] - pts[i]
            rim(i, [a[i], a[j], b[j], b[i]], (e[1], 0, -e[0]))


def box(x0, x1, y0, y1, z0, z1, name, skip=''):
    for key, pts, n in (('-x', [(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)], (-1, 0, 0)),
                        ('+x', [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], (1, 0, 0)),
                        ('-y', [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], (0, -1, 0)),
                        ('+y', [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], (0, 1, 0)),
                        ('-z', [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], (0, 0, -1)),
                        ('+z', [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 0, 1))):
        if key not in skip:
            plain(name, pts, n)


def revolve(profile, centre, axis_sign, segments, names):
    """profile [(radius, y)] turned about the y axis through `centre` (x, z).  names[k]: the swatch of band k."""
    cx, cz = centre
    for k in range(len(profile) - 1):
        (r0, y0), (r1, y1) = profile[k], profile[k + 1]
        for s in range(segments):
            a, b = math.tau * s / segments, math.tau * (s + 1) / segments
            q = [(cx + r0 * math.cos(a), y0, cz + r0 * math.sin(a)), (cx + r0 * math.cos(b), y0, cz + r0 * math.sin(b)),
                 (cx + r1 * math.cos(b), y1, cz + r1 * math.sin(b)), (cx + r1 * math.cos(a), y1, cz + r1 * math.sin(a))]
            m = (a + b) / 2
            # outward: across the band's slope
            dr, dy = r1 - r0, y1 - y0
            n = (dy * math.cos(m) * axis_sign, -dr * axis_sign, dy * math.sin(m) * axis_sign)
            plain(names[k], q, n)


def disc(name, centre, y, r, sign, segments):
    cx, cz = centre
    pts, uvs = [], []
    for s in range(segments):
        a = math.tau * s / segments
        pts.append((cx + r * math.cos(a), y, cz + r * math.sin(a)))
        uvs.append(tex(name, 0.5 + 0.47 * math.cos(a) * (1 if sign > 0 else -1), 0.5 - 0.47 * math.sin(a)))
    poly(pts, uvs, (0, sign, 0))


R = 0.525


SEG = 20


def rubber(inner, outer):
    return [(0.30, inner), (R - 0.05, inner), (R, inner + 0.06), (R, outer - 0.06), (R - 0.05, outer), (0.47, outer)]


def wheel_face(x, y, sign, profile):
    """Rings [(radius, depth out from the face)] and a cap, all under the one front-on picture."""
    def at(r, depth, a):
        return (x + r * math.cos(a), sign * (y + depth), R + r * math.sin(a))

    def uv(p):
        return tex('wheel', 0.5 + (p[0] - x) * sign * -1, 0.5 - (p[2] - R))

    for (r0, d0), (r1, d1) in zip(profile, profile[1:]):
        for s in range(SEG):
            a, b = math.tau * s / SEG, math.tau * (s + 1) / SEG
            q = [at(r0, d0, a), at(r0, d0, b), at(r1, d1, b), at(r1, d1, a)]
            m = (a + b) / 2
            slope = (d1 - d0, r0 - r1)                   # radial and outward parts of the ring's normal
            poly(q, [uv(p) for p in q], (slope[0] * math.cos(m), sign * slope[1], slope[0] * math.sin(m)))
    r, depth = profile[-1]
    q = [at(r, depth, math.tau * s / SEG) for s in range(SEG)]
    poly(q, [uv(p) for p in q], (0, sign, 0))


def tyre(x, inner, outer):
    """A wheel on the ground between |y| = inner and outer on both sides, its face at the outer."""
    for sign in (1, -1):
        prof = rubber(inner, outer)
        revolve([(r, sign * y) for r, y in prof], (x, R), sign, SEG, ['black'] * (len(prof) - 1))
        wheel_face(x, outer, sign, [(0.47, 0.0), (0.30, 0.0), (0.27, -0.05), (0.14, -0.05), (0.09, 0.035)])
        disc('black', (x, R), sign * inner, 0.30, -sign, SEG)


# --- wheels, axles, frame ---
XF, XR = 2.02, -2.55
tyre(XF, 0.90, 1.19)
tyre(XR, 0.92, 1.20)
for sign in (1, -1):                                                       # the inner wheel of each rear pair
    prof = rubber(0.60, 0.89)
    revolve([(r, sign * y) for r, y in prof], (XR, R), sign, SEG, ['black'] * (len(prof) - 1))
    disc('black', (XR, R), sign * 0.89, 0.47, sign, SEG)
    disc('black', (XR, R), sign * 0.60, 0.30, -sign, SEG)
for x in (XF, XR):
    box(x - 0.07, x + 0.07, -0.95, 0.95, R - 0.07, R + 0.07, 'dark')
for sign in (1, -1):
    box(-4.05, 2.70, sign * 0.40 - 0.05, sign * 0.40 + 0.05, 0.74, 1.02, 'dark')
box(-0.28, 0.28, -0.28, 0.28, 0.40, 0.70, 'black')                          # gearbox
box(XR - 0.22, XR + 0.22, -0.22, 0.22, 0.33, 0.72, 'black')                 # differential

# --- the cargo box ---
BX0, BX1, BY, BZ0, BZ1 = -4.10, 0.0, 1.25, 1.22, 3.72
for sign in (1, -1):
    y = sign * BY
    q = [(BX1, y, BZ0), (BX0, y, BZ0), (BX0, y, BZ1), (BX1, y, BZ1)]
    # u runs front to back on the left and back to front on the right, so the lettering reads on both
    uv = [((BX1 - p[0]) / 4.1 if sign > 0 else (p[0] - BX0) / 4.1, (BZ1 - p[2]) / (BZ1 - BZ0)) for p in q]
    poly(q, [tex('box', u, v) for u, v in uv], (0, sign, 0))
by('front', [(BX1, -BY, BZ0), (BX1, BY, BZ0), (BX1, BY, BZ1), (BX1, -BY, BZ1)], (1, 2), ((-BY, BY), (BZ1, BZ0)), (1, 0, 0))
by('doors', [(BX0, -BY, BZ0), (BX0, BY, BZ0), (BX0, BY, BZ1), (BX0, -BY, BZ1)], (1, 2), ((BY, -BY), (BZ1, BZ0)), (-1, 0, 0))
by('roof', [(BX0, -BY, BZ1), (BX1, -BY, BZ1), (BX1, BY, BZ1), (BX0, BY, BZ1)], (0, 1), ((BX0, BX1), (-BY, BY)), (0, 0, 1))
plain('dark', [(BX0, -BY, BZ0), (BX1, -BY, BZ0), (BX1, BY, BZ0), (BX0, BY, BZ0)], (0, 0, -1))
for sign in (1, -1):                                                        # rails and corner posts
    a, b = sorted((sign * (BY - 0.07), sign * (BY + 0.025)))
    for z in (BZ0 - 0.05, BZ1 - 0.07):
        box(BX0 - 0.02, BX1 + 0.02, a, b, z, z + 0.11, 'alloy')
    for x in (BX0 - 0.02, BX1 - 0.07):
        box(x, x + 0.09, a, b, BZ0 + 0.06, BZ1 - 0.07, 'alloy')
for z in (BZ0 - 0.05, BZ1 - 0.07):
    for x in (BX0 - 0.02, BX1 - 0.07):
        box(x, x + 0.09, -BY + 0.07, BY - 0.07, z, z + 0.11, 'alloy', skip='-y+y')
for y in (-0.95, -0.14, 0.14, 0.95):                                        # lock rods and their handles
    box(BX0 - 0.05, BX0, y - 0.018, y + 0.018, BZ0 + 0.04, BZ1 - 0.06, 'chrome', skip='+x')
for sign in (1, -1):
    for x in (BX0, -2.0, BX1 - 0.25):                                       # marker lamps
        a, b = sorted((sign * (BY + 0.025), sign * (BY + 0.04)))
        box(x + 0.05, x + 0.15, a, b, BZ1 - 0.04, BZ1 + 0.0, 'red' if x == BX0 else 'amber')
    # underride guard's uprights, tail lamps, mud flaps
    box(BX0 + 0.02, BX0 + 0.10, sign * 0.80 - 0.04, sign * 0.80 + 0.04, 0.50, BZ0, 'dark')
    box(BX0 - 0.03, BX0 + 0.02, sign * 1.02 - 0.16, sign * 1.02 + 0.16, 1.02, 1.16, 'red')
    box(BX0 - 0.01, BX0 + 0.02, sign * 1.02 - 0.19, sign * 1.02 + 0.19, 0.99, 1.19, 'black', skip='-x')
    box(XR - 0.72, XR - 0.69, sign * 0.94 - 0.28, sign * 0.94 + 0.28, 0.22, 1.08, 'black')
box(BX0 - 0.02, BX0 + 0.10, -1.15, 1.15, 0.46, 0.60, 'dark')

# --- the cab ---
CAB_Y = 1.16
cab = [(0.42, 1.02), (1.70, 1.02), (1.70, 1.86), (1.55, 2.66), (1.62, 2.74), (1.45, 2.80), (0.52, 2.80), (0.42, 2.72)]


def cab_rim(k, q, n):
    if n[0] > abs(n[2]) and min(p[2] for p in q) > 1.80 and max(p[2] for p in q) < 2.70:
        by('windshield', q, (1, 2), ((-1.08, 1.08), (2.66, 1.86)), n)
    elif n[2] < -0.5 * np.linalg.norm(n):
        plain('dark', q, n)
    else:
        plain('white', q, n)


slab(cab, -CAB_Y, CAB_Y, 0.07, side_uv, cab_rim)
for y in (-0.62, 0.0, 0.62):                                    # roof lamps
    box(1.52, 1.60, y - 0.055, y + 0.055, 2.775, 2.815, 'amber')


# --- the hood: a skin over cross sections, mirrored ---
def section(x, top, hw):
    return [(x, hw * f, top - d) for f, d in ((0, 0), (0.70, 0.03), (0.94, 0.10), (1.0, 0.22))] + [(x, hw, 1.00)]


hood = [section(*v) for v in ((1.70, 1.87, 0.93), (2.38, 1.765, 0.878), (3.05, 1.61, 0.77))]
for sign in (1, -1):
    for a, b in zip(hood, hood[1:]):
        for k in range(len(a) - 1):
            q = [(p[0], p[1] * sign, p[2]) for p in (a[k], a[k + 1], b[k + 1], b[k])]
            if k >= 2:
                side_uv(q, sign)
            else:
                plain('white', q, (0, 0, 1))
front = hood[-1]
outline = [(3.05, p[1], p[2]) for p in front[::-1]] + [(3.05, -p[1], p[2]) for p in front[1:]]
plain('white', outline, (1, 0, 0))
# the grille and its shallow surround, kept inside the nose's outline
grille = [(-0.69, 0.97), (0.69, 0.97), (0.56, 1.565), (-0.56, 1.565)]
by('grille', [(3.075, y, z) for y, z in grille], (1, 2), ((-0.69, 0.69), (1.565, 0.97)), (1, 0, 0))
for (ay, az), (by_, bz) in zip(grille, grille[1:] + grille[:1]):
    plain('chrome', [(3.05, ay, az), (3.075, ay, az), (3.075, by_, bz), (3.05, by_, bz)], (0, bz - az, -(by_ - ay)))
plain('dark', [(3.05, -0.75, 0.92), (3.05, 0.75, 0.92), (3.05, 0.75, 1.00), (3.05, -0.75, 1.00)], (1, 0, 0))

# --- fenders: between the wheel arch and the hood's line ---
outer = [(1.36, 0.42), (1.42, 1.02), (1.72, 1.46), (2.22, 1.54), (2.74, 1.42), (3.06, 1.20), (3.07, 0.93)]
ARCH = 0.61


def nose(x, y):
    """The fender's front corner, cut away at a slant: how far out it reaches at x."""
    return math.copysign(min(abs(y), 1.19 - max(x - 2.74, 0) * (0.37 / 0.33)), y)


def clip(points, at, keep):
    """The part of a polygon with x below `at` (keep 1) or above it (keep -1)."""
    out = []
    for a, b in zip(points, points[1:] + points[:1]):
        da, db = (at - a[0]) * keep, (at - b[0]) * keep
        if da >= 0:
            out.append(a)
        if da * db < 0:
            out.append(tuple(a[i] + (b[i] - a[i]) * da / (da - db) for i in range(3)))
    return out


def tucked(points):
    return [(p[0], nose(p[0], p[1]), p[2]) for p in points]


def arch(a):
    return (XF + ARCH * math.cos(math.radians(a)), R + ARCH * math.sin(math.radians(a)))


inner = [arch(a) for a in (190, 150, 112, 75, 38)] + [(2.68, 0.93)]
inner = [tuple(p) for p in inner]
# as many points along the arch as along the top, so the two can be joined strip by strip
len_in = np.concatenate([[0], np.cumsum([math.dist(a, b) for a, b in zip(inner, inner[1:])])])
inner = [(float(np.interp(t, len_in, [p[0] for p in inner])), float(np.interp(t, len_in, [p[1] for p in inner])))
         for t in np.linspace(0, len_in[-1], len(outer))]
fender = outer + inner[::-1]
for sign in (1, -1):
    y0, y1 = sorted((sign * 0.74, sign * 1.19))
    for k in range(len(outer) - 1):                       # both faces, strip by strip (the shape is not convex)
        q = [outer[k], outer[k + 1], inner[k + 1], inner[k]]
        for y, s in ((sign * 1.19, sign), (sign * 0.74, -sign)):
            if s == sign:
                for keep in (1, -1):                           # cut at the slant's start, so each half stays flat
                    half_ = clip([(x, y, z) for x, z in q], 2.74, keep)
                    if len(half_) > 2:
                        side_uv(tucked(half_), sign)
            else:
                plain('dark', [(x, y, z) for x, z in q], (0, s, 0))
    for edge, name, out in ((outer, 'white', 1), (inner, 'black', -1)):
        for k in range(len(edge) - 1):
            (ax, az), (bx, bz) = edge[k], edge[k + 1]
            nx, nz = -(bz - az), bx - ax
            if out * ((ax + bx) / 2 - XF) * nx + out * ((az + bz) / 2 - R) * nz < 0:
                nx, nz = -nx, -nz
            plain(name, tucked([(ax, y0, az), (bx, y0, bz), (bx, y1, bz), (ax, y1, az)]), (nx, 0, nz))
    plain('dark', [(1.36, y0, 0.42), (inner[0][0], y0, inner[0][1]), (inner[0][0], y1, inner[0][1]), (1.36, y1, 0.42)],
          (0, 0, -1))
    plain('white', tucked([(3.07, y0, 0.93), (2.68, y0, 0.93), (2.68, y1, 0.93), (3.07, y1, 0.93)]), (0, 0, -1))
    plain('white', tucked([(3.07, y0, 0.93), (3.07, y0, 1.20), (3.07, y1, 1.20), (3.07, y1, 0.93)]), (1, 0, 0))
    # headlamp on the fender's nose, side marker, HINO-side step and tank
    # the headlamp lies flat on the slanted corner, a few millimetres proud, inside its outline
    q = [(2.74 + (1.19 - y) / (0.37 / 0.33) + 0.005, sign * (y + 0.005), z)
         for y, z in ((0.835, 0.975), (1.175, 0.975), (1.175, 1.29), (0.835, 1.175))]
    poly(q, [tex('lamp', u, v) for u, v in [(0.03, 0.97), (0.97, 0.97), (0.97, 0.05), (0.03, 0.12)]], (1, sign, 0))
    bq = [(1.16, sign * 1.166, 1.14), (0.80, sign * 1.166, 1.14), (0.80, sign * 1.166, 1.20), (1.16, sign * 1.166, 1.20)]
    uv = [(0, 1), (1, 1), (1, 0), (0, 0)] if sign > 0 else [(1, 1), (0, 1), (0, 0), (1, 0)]
    poly(bq, [tex('badge', u, v) for u, v in uv], (0, sign, 0))
    for x in (0.66, 1.08):                                                   # the tank's straps
        box(x, x + 0.06, *sorted((sign * 1.17, sign * 1.185)), 0.41, 0.89, 'black')
    a, b = sorted((sign * 0.66, sign * 1.17))
    slab([(0.46, 0.46), (0.52, 0.40), (1.28, 0.40), (1.34, 0.46), (1.34, 0.90), (0.46, 0.90)], a, b, 0.04,
         lambda pts, s, sg=sign: plain('steel' if s == sg else 'dark', pts, (0, s, 0)),
         lambda k, q, n: plain('dark' if n[2] < 0.5 * np.linalg.norm(n) else 'alloy', q, n))
    a, b = sorted((sign * 0.80, sign * 1.21))
    for z in (0.52, 0.90):                                                   # step treads
        box(0.50, 1.30, a, b, z, z + 0.035, 'alloy')
    # mirrors: two stalks and two rounded housings
    for z in (2.20,):
        a, b = sorted((sign * 1.14, sign * 1.40))
        box(1.57, 1.60, a, b, z, z + 0.03, 'black')
    a, b = sorted((sign * 1.38, sign * 1.405))
    box(1.57, 1.60, a, b, 1.90, 2.55, 'black')
    for z0, z1_, v0, v1 in ((2.08, 2.50, 0.0, 0.66), (1.86, 2.05, 0.70, 1.0)):
        y0, y1 = sorted((sign * 1.33, sign * 1.53))
        box(1.53, 1.65, y0, y1, z0, z1_, 'chrome', skip='+x')
        q = [(1.65, y0, z0), (1.65, y1, z0), (1.65, y1, z1_), (1.65, y0, z1_)]
        poly(q, [tex('mirror', (p[1] - y0) / (y1 - y0), v0 + (v1 - v0) * (z1_ - p[2]) / (z1_ - z0)) for p in q], (1, 0, 0))

# --- the bumper, rounded at the ends ---
plan = [(3.22, -0.86), (3.22, 0.86), (3.13, 1.10), (2.94, 1.22), (2.72, 1.22), (2.72, -1.22), (2.94, -1.22), (3.13, -1.10)]
BZ = ((0.50, 0.0), (0.94, 0.0))


def ring(z, d):
    return [(x - d if x > 2.75 else x + d, y - math.copysign(d, y), z) for x, y in plan]


rings = [ring(z, d) for z, d in BZ]
for a, b in zip(rings, rings[1:]):
    for i in range(len(plan)):
        j = (i + 1) % len(plan)
        (ax, ay), (bx, by_) = plan[i], plan[j]
        n = (by_ - ay, -(bx - ax), 0)
        if n[0] * (ax + bx - 5.9) + n[1] * (ay + by_) < 0:
            n = (-n[0], -n[1], 0)
        q = [a[i], a[j], b[j], b[i]]
        if n[0] > 0.1:
            by('bumper', q, (1, 2), ((-1.22, 1.22), (0.94, 0.50)), n)
        else:
            plain('steel', q, n)
plain('steel', rings[0], (0, 0, -1))
plain('steel', rings[-1], (0, 0, 1))
pq = [(3.226, -0.17, 0.58), (3.226, 0.17, 0.58), (3.226, 0.17, 0.76), (3.226, -0.17, 0.76)]
poly(pq, [tex('plate', u, v) for u, v in [(0, 1), (1, 1), (1, 0), (0, 0)]], (1, 0, 0))

# ------------------------------------------------------------------------------------------- into the kit's frame
length_mid = (3.22 + (BX0 - 0.07)) / 2
verts, uvs, tris, index = [], [], [], {}
for p, t in faces:
    face = []
    for q, uv in zip(p, t):
        k = (tuple(np.round(q, 5)), tuple(np.round(uv, 5)))
        if k not in index:
            index[k] = len(verts)
            verts.append((-q[1], q[2], q[0] - length_mid))      # a mirrored basis: the winding turns round
            uvs.append(uv)
        face.append(index[k])
    face = face[::-1]
    for k in range(1, len(face) - 1):
        a, b, c = (np.array(verts[face[i]]) for i in (0, k, k + 1))
        if np.linalg.norm(np.cross(b - a, c - a)) > 1e-7:
            tris.append((face[0], face[k], face[k + 1]))
verts = np.array(verts)
os.makedirs(OUT, exist_ok=True)
np.savez_compressed(os.path.join(OUT, 'mesh.npz'), verts=verts.astype('f4'), uvs=np.array(uvs, 'f4'),
                    faces=np.array(tris, 'i4'))
atlas.paste(atlas.crop((56, 455, 216, 545)), (56, 550))      # cover the real carrier's name and number
atlas.save(os.path.join(OUT, 'texture.tga'))
print('TRIS', len(tris), 'VERTS', len(verts), 'SIZE', np.round(verts.max(0) - verts.min(0), 2).tolist(),
      'MIN', np.round(verts.min(0), 3).tolist(), 'MAX', np.round(verts.max(0), 3).tolist())
