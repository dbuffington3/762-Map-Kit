"""Draw and check street plans written with plan.py:  python kit/plan_draw.py <plan.py> ... --out <folder> [U01 ...]

A plan file holds functions that return a Map, listed in MAPS = [...].  For each map this writes <id>.svg (to look at)
and <id>.json (what urban_mockup.convert takes), and prints what is wrong with it.  docs/AGENT-TOWN.md.
"""
import argparse, html, importlib.util, json, math, os, sys
from collections import deque
from plan import HALF_COVER, TALL_COVER, SIZES

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


# ---------------------------------------------------------------- geometry
def inside(p, poly):
    x, y = p
    res = False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[i - 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            res = not res
    return res


def shrink(poly, d):
    cx = sum(p[0] for p in poly) / len(poly)
    cy = sum(p[1] for p in poly) / len(poly)
    out = []
    for x, y in poly:
        L = math.hypot(x - cx, y - cy) or 1
        k = max(0, L - d * 1.414) / L
        out.append((cx + (x - cx) * k, cy + (y - cy) * k))
    return out


def seg_cross(a, b, c, d):
    def o(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0


def overlap(p, q):
    for i in range(len(p)):
        for j in range(len(q)):
            if seg_cross(p[i - 1], p[i], q[j - 1], q[j]):
                return True
    return inside(p[0], q) or inside(q[0], p) or inside(centre(p), q) or inside(centre(q), p)


def centre(p):
    return (sum(a[0] for a in p) / len(p), sum(a[1] for a in p) / len(p))


def seg_rect(a, b, w):
    L = math.dist(a, b) or 1
    nx, ny = -(b[1] - a[1]) / L * w / 2, (b[0] - a[0]) / L * w / 2
    return [(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)]


def seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = dx * dx + dy * dy
    t = 0 if not L else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


# ---------------------------------------------------------------- raster (1 m cells)
class Grid:
    def __init__(self, w, h):
        self.w, self.h = int(w), int(h)
        self.g = bytearray(self.w * self.h)

    def fill(self, poly, v=1):
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        for j in range(max(0, int(min(ys))), min(self.h, int(max(ys)) + 1)):
            for i in range(max(0, int(min(xs))), min(self.w, int(max(xs)) + 1)):
                if inside((i + .5, j + .5), poly):
                    self.g[j * self.w + i] = v

    def line(self, a, b, th, v=1):
        self.fill(seg_rect(a, b, th), v)
        n = int(math.dist(a, b) * 2) + 1
        for k in range(n + 1):
            x = a[0] + (b[0] - a[0]) * k / n
            y = a[1] + (b[1] - a[1]) * k / n
            if 0 <= x < self.w and 0 <= y < self.h:
                self.g[int(y) * self.w + int(x)] = v

    def at(self, x, y):
        if not (0 <= x < self.w and 0 <= y < self.h):
            return 1
        return self.g[int(y) * self.w + int(x)]


def cover_poly(c):
    x, y = c["at"]
    a = math.radians(c["rot"])
    ca, sa = math.cos(a), math.sin(a)
    w, h = c["w"] / 2, c["h"] / 2
    if c["kind"] in ("tank", "fountain", "rubble"):
        return [(x + w * math.cos(t * math.pi / 8), y + h * math.sin(t * math.pi / 8)) for t in range(16)]
    return [(x + dx * ca - dy * sa, y + dx * sa + dy * ca) for dx, dy in ((-w, -h), (w, -h), (w, h), (-w, h))]


def walk_grid(m):
    g = Grid(m.w, m.h)
    for w in m.waters:
        g.fill(w)
    for br in m.bridges:
        g.fill(br["poly"], 0)
    for r in m.retain_:
        for a, b in zip(r["pts"], r["pts"][1:]):
            g.line(a, b, 1.2)
    for s in m.stairs_:
        g.fill([(s["x"], s["y"] - (1.5 if s["up"] in "NS" else 0)),
                (s["x"] + s["w"], s["y"] - (1.5 if s["up"] in "NS" else 0)),
                (s["x"] + s["w"], s["y"] + s["h"] + (1.5 if s["up"] in "NS" else 0)),
                (s["x"], s["y"] + s["h"] + (1.5 if s["up"] in "NS" else 0))]
               if s["up"] in "NS" else
               [(s["x"] - 1.5, s["y"]), (s["x"] + s["w"] + 1.5, s["y"]),
                (s["x"] + s["w"] + 1.5, s["y"] + s["h"]), (s["x"] - 1.5, s["y"] + s["h"])], 0)
    for wl in m.walls:
        if wl["high"] or wl["kind"] == "fence":
            for a, b in zip(wl["pts"], wl["pts"][1:]):
                g.line(a, b, 1.0)
    for b in m.blds:
        g.fill(b["poly"])
    for c in m.cover:
        if c["kind"] in ("tank", "container", "wagon", "stack", "shed", "kiosk"):
            g.fill(cover_poly(c))
    return g


def sight_grid(m):
    g = Grid(m.w, m.h)
    for b in m.blds:
        g.fill(b["poly"])
    for wl in m.walls:
        if wl["high"] and wl["kind"] != "fence":
            for a, b in zip(wl["pts"], wl["pts"][1:]):
                g.line(a, b, 1.0)
    for c in m.cover:
        if c["kind"] in TALL_COVER or (c["kind"] == "rubble" and c["w"] >= 7) or c["kind"] == "fountain" and c["w"] >= 10:
            g.fill(cover_poly(c))
    return g


def flood(g, start):
    seen = bytearray(g.w * g.h)
    q = deque([start])
    seen[start[1] * g.w + start[0]] = 1
    while q:
        x, y = q.popleft()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < g.w and 0 <= ny < g.h and not seen[ny * g.w + nx] and not g.g[ny * g.w + nx]:
                seen[ny * g.w + nx] = 1
                q.append((nx, ny))
    return seen


def longest_sight(m):
    sg, wg = sight_grid(m), walk_grid(m)
    best = (0, (0, 0), (0, 0))
    dirs = [(math.cos(k * math.pi / 36), math.sin(k * math.pi / 36)) for k in range(36)]
    for y in range(3, sg.h - 2, 5):
        for x in range(3, sg.w - 2, 5):
            if wg.at(x, y):
                continue
            for dx, dy in dirs:
                d = 1
                while True:
                    nx, ny = x + dx * d, y + dy * d
                    if not (0 <= nx < sg.w and 0 <= ny < sg.h) or sg.g[int(ny) * sg.w + int(nx)]:
                        break
                    d += 1
                if d > best[0] and not along_edge(m, (x, y), (x + dx * d, y + dy * d)):
                    best = (d, (x, y), (x + dx * d, y + dy * d))
    return best


# ---------------------------------------------------------------- doors and checks
def place_doors(m, g, seen):
    problems = []
    road_segs = [(a, b) for r in m.roads for a, b in zip(r["pts"], r["pts"][1:])]
    for n, b in enumerate(m.blds):
        b["doors"] = []
        if b["t"] not in "ex":
            continue
        p = b["poly"]
        c = centre(p)
        cands = []
        for i in range(len(p)):
            a, e = p[i], p[(i + 1) % len(p)]
            L = math.dist(a, e)
            if L < 2.5:
                continue
            nx, ny = (e[1] - a[1]) / L, -(e[0] - a[0]) / L
            mid = ((a[0] + e[0]) / 2, (a[1] + e[1]) / 2)
            if inside((mid[0] + nx * .5, mid[1] + ny * .5), p):
                nx, ny = -nx, -ny
            facing = ("E" if nx > 0 else "W") if abs(nx) > abs(ny) else ("N" if ny > 0 else "S")
            for f in (.5, .25, .75, .12, .88):
                d = (a[0] + (e[0] - a[0]) * f, a[1] + (e[1] - a[1]) * f)
                if min(f, 1 - f) * L < 1.2:
                    continue
                ox, oy = d[0] + nx * 1.4, d[1] + ny * 1.4
                if not g.at(ox, oy) and seen[int(oy) * g.w + int(ox)]:
                    dist = min([seg_dist(d, s, t) for s, t in road_segs] or [0])
                    cands.append(dict(side=i, at=d, facing=facing, dist=dist, f=f, len=L))
        if b["forced"]:
            cands = [k for k in cands if k["facing"] in b["forced"]]
        sides = {}
        for k in cands:
            sides.setdefault(k["side"], []).append(k)
        for s in sides.values():
            s.sort(key=lambda k: abs(k["f"] - .5))
        order = sorted(sides.values(), key=lambda s: s[0]["dist"])
        area = math.dist(p[0], p[1]) * math.dist(p[1], p[2])
        want = 4 if area > 900 else 3 if area > 400 else 2
        picks = []
        if order:
            picks.append(order[0][0])
            # the side facing the other way next, so there is a way through
            rest = sorted(order[1:], key=lambda s: ((s[0]["side"] - picks[0]["side"]) % len(p) != 2, s[0]["dist"]))
            picks += [s[0] for s in rest[:want - 1]]
            if len(picks) < 2 and area > 30:
                more = [k for k in order[0][1:] if math.dist(k["at"], picks[0]["at"]) > 3]
                picks += more[:1]
        b["doors"] = [dict(at=k["at"], facing=k["facing"], side=k["side"]) for k in picks]
        if not picks:
            problems.append("building %d at (%.0f,%.0f) has no reachable door" % (n, *c))
        elif len(picks) < 2 and area > 60:
            problems.append("building at (%.0f,%.0f) has only one door" % c)
    return problems


def check(m):
    pr = []
    for i, b in enumerate(m.blds):
        p = b["poly"]
        c = centre(p)
        if any(x < -.01 or y < -.01 or x > m.w + .01 or y > m.h + .01 for x, y in p):
            pr.append("building off map at (%.0f,%.0f)" % c)
        s = shrink(p, .3)
        for other in m.blds[i + 1:]:
            if overlap(s, shrink(other["poly"], .3)):
                pr.append("buildings overlap (%.0f,%.0f) / (%.0f,%.0f)" % (*c, *centre(other["poly"])))
        for r in m.roads:
            if any(overlap(s, seg_rect(a, e, r["width"] - .6)) for a, e in zip(r["pts"], r["pts"][1:])):
                pr.append("building (%.0f,%.0f) on road %s %s" % (*c, r["name"] or r["kind"], r["pts"][0]))
        for w in m.waters:
            if overlap(s, w):
                pr.append("building (%.0f,%.0f) in water" % c)
        for wl in m.walls:
            for a, e in zip(wl["pts"], wl["pts"][1:]):
                if overlap(s, seg_rect(a, e, .4)):
                    pr.append("wall through building (%.0f,%.0f)" % c)
        for t in m.trees:
            if inside(t, p):
                pr.append("tree in building (%.0f,%.0f)" % t)
    for c in m.cover:
        q = shrink(cover_poly(c), .2)
        if not (0 <= c["at"][0] <= m.w and 0 <= c["at"][1] <= m.h):
            pr.append("cover off map %s %s" % (c["kind"], c["at"]))
        for b in m.blds:
            if c["kind"] == "rubble" and b["t"] in "rx":
                continue  # spilled from the ruin
            if overlap(q, shrink(b["poly"], .2)):
                pr.append("cover %s (%.0f,%.0f) in building (%.0f,%.0f)" % (c["kind"], *c["at"], *centre(b["poly"])))
                break
    g = walk_grid(m)
    if not m.entries:
        return pr + ["no entries"]
    for x, y, lab in m.entries:
        if g.at(x, y):
            pr.append("entry blocked (%.0f,%.0f)" % (x, y))
    e = m.entries[0]
    seen = flood(g, (int(e[0]), int(e[1])))
    for x, y, lab in m.entries[1:]:
        if not seen[int(y) * g.w + int(x)]:
            pr.append("entry unreachable (%.0f,%.0f)" % (x, y))
    pr += place_doors(m, g, seen)
    free = g.g.count(0)
    lost = free - sum(seen)
    if lost > free * .06:
        pr.append("%d m2 of open ground is sealed off (%d%%)" % (lost, 100 * lost / free))
    return pr


def along_edge(m, a, b):
    return any(abs(a[i] - side) < 9 and abs(b[i] - side) < 9 for i, hi in ((0, m.w), (1, m.h)) for side in (0, hi))


def long_rays(m, limit):
    sg, wg = sight_grid(m), walk_grid(m)
    out = []
    dirs = [(math.cos(k * math.pi / 36), math.sin(k * math.pi / 36)) for k in range(36)]
    for y in range(3, sg.h - 2, 5):
        for x in range(3, sg.w - 2, 5):
            if wg.at(x, y):
                continue
            for dx, dy in dirs:
                d = 1
                while True:
                    nx, ny = x + dx * d, y + dy * d
                    if not (0 <= nx < sg.w and 0 <= ny < sg.h) or sg.g[int(ny) * sg.w + int(nx)]:
                        break
                    d += 1
                if d > limit:
                    e = (x + dx * d, y + dy * d)
                    if not along_edge(m, (x, y), e):
                        out.append(((x, y), e))
    return out


def road_at(m, p):
    """Nearest carriageway under p: (direction in degrees, road) or None."""
    best = None
    for r in m.roads:
        for a, b in zip(r["pts"], r["pts"][1:]):
            d = seg_dist(p, a, b)
            if d <= r["width"] / 2 and (best is None or d < best[0]):
                best = (d, math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])), r)
    return best


def break_sight(m):
    """Stall vehicles (or the map's own blockers) across the longest open lines until none passes the limit."""
    rays = long_rays(m, m.limit)
    if not rays:
        return 0
    g = walk_grid(m)
    free = sum(flood(g, (int(m.entries[0][0]), int(m.entries[0][1]))))
    doors = [d["at"] for b in m.blds for d in b["doors"]]
    votes = {}
    for a, b in rays:
        L = math.dist(a, b)
        for k in range(int(L * .2 / 3), int(L * .8 / 3) + 1):
            f = k * 3 / L
            p = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
            votes[(int(p[0] // 3), int(p[1] // 3))] = votes.get((int(p[0] // 3), int(p[1] // 3)), 0) + 1
    placed, tried, n = [], set(), 0
    taken = [shrink(cover_poly(c), -.6) for c in m.cover]
    for _ in range(400):
        if not rays or n >= 90:
            break
        best = None
        for key, v in votes.items():
            if key not in tried and (best is None or v > votes[best]):
                best = key
        if best is None or votes[best] <= 0:
            break
        tried.add(best)
        p = (best[0] * 3 + 1.5, best[1] * 3 + 1.5)
        if not (4 < p[0] < m.w - 4 and 4 < p[1] < m.h - 4):
            continue
        if any(math.dist(p, q) < 19 for q in placed) or any(math.dist(p, (e[0], e[1])) < 9 for e in m.entries):
            continue
        if any(math.dist(p, d) < 5 for d in doors) or any(math.dist(p, (c[0], c[1])) < 7 for c in m.chokes):
            continue
        road = road_at(m, p)
        kinds = m.blockers if road or m.blockers[0] not in ("truck", "bus") else ("kiosk", "shed")
        done = False
        for i in range(len(kinds)):
            kind = kinds[(n + i) % len(kinds)]
            for turn in (28, -28, 0, 60):
                rot = (road[1] if road else 0) + (turn if road else (turn > 0) * 90)
                c = dict(kind=kind, at=p, rot=round(rot) % 180, w=None, h=None)
                if kind == "rubble":
                    c.update(w=8, h=8, rot=0)
                elif kind == "tank":
                    c.update(w=10, h=10)
                else:
                    c["w"], c["h"] = SIZES[kind]
                q = cover_poly(c)
                s = shrink(q, .2)
                if any(overlap(s, shrink(b["poly"], -.3)) for b in m.blds) or any(overlap(s, t) for t in taken):
                    continue
                if any(overlap(s, seg_rect(a, b, .8)) for w in m.walls for a, b in zip(w["pts"], w["pts"][1:])):
                    continue
                if any(overlap(s, w) for w in m.waters) or any(overlap(s, seg_rect(a, b, 1.5)) for r in m.retain_ for a, b in zip(r["pts"], r["pts"][1:])):
                    continue
                if any(overlap(s, [(t["x"], t["y"]), (t["x"] + t["w"], t["y"]), (t["x"] + t["w"], t["y"] + t["h"]), (t["x"], t["y"] + t["h"])]) for t in m.stairs_):
                    continue
                if any(inside(t, q) for t in m.trees):
                    continue
                m.cover.append(c)
                if kind != "rubble":
                    g2 = walk_grid(m)
                    g2.fill(q)
                    now = sum(flood(g2, (int(m.entries[0][0]), int(m.entries[0][1]))))
                    if now < free - len([1 for v in g2.g if v]) + len([1 for v in g.g if v]) - 40:
                        m.cover.pop()
                        continue
                    g, free = g2, now
                placed.append(p)
                taken.append(shrink(q, -.6))
                n += 1
                done = True
                break
            if done:
                break
        if done:
            left = []
            for a, b in rays:
                if any(seg_cross(a, b, q[i - 1], q[i]) for i in range(len(q))):
                    L = math.dist(a, b)
                    for k in range(int(L * .2 / 3), int(L * .8 / 3) + 1):
                        f = k * 3 / L
                        key = (int((a[0] + (b[0] - a[0]) * f) // 3), int((a[1] + (b[1] - a[1]) * f) // 3))
                        votes[key] -= 1
                else:
                    left.append((a, b))
            rays = left
    return n


# ---------------------------------------------------------------- SVG
def esc(s):
    return html.escape(str(s))


GROUND = {"earth": "#d9ceb0", "paved": "#d3cec2", "grass": "#c8cfa6", "sand": "#e3d6ae", "mud": "#c3b595"}
AREA = {"plaza": "#e8dfc9", "park": "#a9c088", "yard": "#cdbb94", "dirt": "#c4ab80", "parking": "#bdb9ae",
        "paved": "#d6d1c4", "field": "#b9c795", "platform": "#e6e0cf", "court": "#c9a98a", "terrace": "#e2d3ad",
        "sunken": "#b9ad8e", "sand": "#e7d9a8"}


class Svg:
    def __init__(self, m):
        self.m = m
        self.s = 900 / max(m.w, m.h)
        self.ox, self.oy = 16, 46
        self.out = []
        self.boxes = []

    def X(self, x):
        return round(self.ox + x * self.s, 1)

    def Y(self, y):
        return round(self.oy + (self.m.h - y) * self.s, 1)

    def pts(self, p):
        return " ".join("%s,%s" % (self.X(x), self.Y(y)) for x, y in p)

    def add(self, s):
        self.out.append(s)

    def poly(self, p, **a):
        self.add('<polygon points="%s" %s/>' % (self.pts(p), attrs(a)))

    def line(self, p, **a):
        a.setdefault("fill", "none")
        self.add('<polyline points="%s" %s/>' % (self.pts(p), attrs(a)))

    def fits(self, px, py, w, h, angle=0, force=False):
        a = math.radians(angle)
        bw = abs(w * math.cos(a)) + abs(h * math.sin(a))
        bh = abs(w * math.sin(a)) + abs(h * math.cos(a))
        box = (px - bw / 2, py - bh / 2, px + bw / 2, py + bh / 2)
        clash = any(box[0] < b[2] and box[2] > b[0] and box[1] < b[3] and box[3] > b[1] for b in self.boxes)
        off = box[0] < self.ox or box[2] > self.X(self.m.w) or box[1] < self.oy or box[3] > self.Y(0)
        if (clash or off) and not force:
            return False
        self.boxes.append(box)
        return True

    def text(self, px, py, s, size=11, angle=0, fill="#222", bold=False, halo=True, anchor="middle"):
        t = ' transform="rotate(%.0f %.1f %.1f)"' % (angle, px, py) if angle else ""
        h = ' stroke="#f7f3e6" stroke-width="3" paint-order="stroke"' if halo else ""
        b = ' font-weight="bold"' if bold else ""
        self.add('<text x="%.1f" y="%.1f" font-size="%s" text-anchor="%s" fill="%s"%s%s%s>%s</text>'
                 % (px, py + size * .35, size, anchor, fill, b, h, t, esc(s)))


def attrs(a):
    return " ".join('%s="%s"' % (k.replace("_", "-"), v) for k, v in a.items())


def draw(m, sight):
    v = Svg(m)
    s = v.s
    mw, mh = v.X(m.w) - v.ox, v.Y(0) - v.oy
    legend_x = v.ox + mw + 18
    W = int(legend_x + 252)
    H = int(max(v.oy + mh + 40, 720))
    add = v.add
    add('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" '
        'font-family="Segoe UI, Arial, sans-serif">' % (W, H, W, H))
    add('<defs><pattern id="rub" width="7" height="7" patternUnits="userSpaceOnUse"><rect width="7" height="7" '
        'fill="#b4a58c"/><path d="M1 2l2-1 1 2zM4 6l2-2 0 2z" fill="#6d604c"/></pattern>'
        '<pattern id="ruin" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
        '<rect width="8" height="8" fill="#cbbba4"/><line x1="0" y1="0" x2="0" y2="8" stroke="#8d7660" '
        'stroke-width="2.4"/></pattern><clipPath id="map"><rect x="%s" y="%s" width="%s" height="%s"/></clipPath></defs>'
        % (v.ox, v.oy, mw, mh))
    add('<rect width="%d" height="%d" fill="#fbf9f2"/>' % (W, H))
    add('<text x="16" y="30" font-size="21" font-weight="bold" fill="#222">%s  %s</text>' % (m.id, esc(m.name)))
    add('<g clip-path="url(#map)">')
    add('<rect x="%s" y="%s" width="%s" height="%s" fill="%s"/>' % (v.ox, v.oy, mw, mh, GROUND[m.ground]))
    for a in m.areas:
        v.poly(a["poly"], fill=AREA[a["kind"]], stroke="#8c8069", stroke_width=.8)
    for c in m.contours:
        v.line(c["pts"], stroke="#9a6b35", stroke_width=1.2, stroke_dasharray="7 4")
    for w in m.waters:
        v.poly(w, fill="#8fb6cc", stroke="#49788f", stroke_width=2)
    for r in m.roads:
        if r["kind"] in ("street", "avenue", "lane"):
            v.line(r["pts"], stroke="#a39c8b", stroke_width=r["width"] * s + 4, stroke_linejoin="round")
    for r in m.roads:
        col = {"street": "#efede6", "avenue": "#f1efe9", "lane": "#ebe7db", "alley": "#e4dcc8",
               "dirt": "#c9ae7e", "path": "#b89a68"}[r["kind"]]
        dash = dict(stroke_dasharray="6 3") if r["kind"] == "path" else {}
        v.line(r["pts"], stroke=col, stroke_width=r["width"] * s, stroke_linejoin="round", **dash)
    for r in m.roads:
        if r["median"]:
            v.line(r["pts"], stroke="#9db57c", stroke_width=r["median"] * s)
    for p in m.rails:
        v.line(p, stroke="#6e6455", stroke_width=2.6 * s, stroke_dasharray="%.1f %.1f" % (.5 * s, 1.1 * s), opacity=".75")
        for off in (-.75, .75):
            q = []
            for i, (x, y) in enumerate(p):
                a, b = p[max(0, i - 1)], p[min(len(p) - 1, i + 1)]
                L = math.dist(a, b)
                q.append((x - (b[1] - a[1]) / L * off, y + (b[0] - a[0]) / L * off))
            v.line(q, stroke="#2e2a24", stroke_width=1.1)
    for br in m.bridges:
        v.poly(br["poly"], fill="#d8d0bd", stroke="#4b4438", stroke_width=2)
    for r in m.retain_:
        v.line(r["pts"], stroke="#5d4630", stroke_width=max(3, 1.2 * s), stroke_linejoin="round")
        for a, b in zip(r["pts"], r["pts"][1:]):
            L = math.dist(a, b)
            n = int(L / 4)
            for k in range(n):
                f = (k + .5) / max(n, 1)
                x, y = a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f
                nx, ny = (b[1] - a[1]) / L * 1.6, -(b[0] - a[0]) / L * 1.6
                v.line([(x, y), (x + nx, y + ny)], stroke="#5d4630", stroke_width=1)
    for st in m.stairs_:
        x, y, w, h = st["x"], st["y"], st["w"], st["h"]
        v.poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], fill="#f3ead2", stroke="#4b4438", stroke_width=1)
        vert = st["up"] in "NS"
        run = h if vert else w
        for k in range(1, int(run / 1.2)):
            d = k * 1.2
            v.line([(x, y + d), (x + w, y + d)] if vert else [(x + d, y), (x + d, y + h)], stroke="#7a6c52", stroke_width=.9)
        cx, cy = x + w / 2, y + h / 2
        dx, dy = {"N": (0, 1), "S": (0, -1), "E": (1, 0), "W": (-1, 0)}[st["up"]]
        k = run * .4
        v.line([(cx - dx * k, cy - dy * k), (cx + dx * k, cy + dy * k)], stroke="#b4321f", stroke_width=1.8)
        tip = (cx + dx * k, cy + dy * k)
        v.line([(tip[0] - dx * 1.6 - dy * 1.3, tip[1] - dy * 1.6 - dx * 1.3), tip,
                (tip[0] - dx * 1.6 + dy * 1.3, tip[1] - dy * 1.6 + dx * 1.3)], stroke="#b4321f", stroke_width=1.8)
    for c in m.cover:
        k = c["kind"]
        x, y = c["at"]
        if k == "rubble":
            v.poly(cover_poly(c), fill="url(#rub)", stroke="#6d604c", stroke_width=.8)
        elif k == "fountain":
            add('<circle cx="%s" cy="%s" r="%.1f" fill="#cfc8b6" stroke="#5c5648" stroke-width="1.5"/>' % (v.X(x), v.Y(y), c["w"] / 2 * s))
            add('<circle cx="%s" cy="%s" r="%.1f" fill="#8fb6cc"/>' % (v.X(x), v.Y(y), c["w"] / 2 * s * .65))
        elif k == "tank":
            add('<circle cx="%s" cy="%s" r="%.1f" fill="#9ba3a6" stroke="#3f474a" stroke-width="2"/>' % (v.X(x), v.Y(y), c["w"] / 2 * s))
            add('<circle cx="%s" cy="%s" r="%.1f" fill="none" stroke="#6d777b"/>' % (v.X(x), v.Y(y), c["w"] / 2 * s * .55))
        else:
            col = {"car": "#55718c", "truck": "#a9761c", "bus": "#b98a1f", "container": "#8d4a38", "stack": "#7d3f30",
                   "wagon": "#6b4a3a", "barrier": "#777", "sandbags": "#9c8a55", "planter": "#6f8d55",
                   "stall": "#c2703f", "crates": "#a07840", "kiosk": "#4f8079", "shed": "#8a8172",
                   "statue": "#6b6b6b", "bench": "#8a6a44", "grave": "#a5a49c", "pipes": "#77787c", "boat": "#e6e2d3"}[k]
            if k == "boat":
                w, h = c["w"] / 2, c["h"] / 2
                a = math.radians(c["rot"])
                v.poly([(x + dx * math.cos(a) - dy * math.sin(a), y + dx * math.sin(a) + dy * math.cos(a))
                        for dx, dy in ((-w, -h), (w * .5, -h), (w, 0), (w * .5, h), (-w, h))],
                       fill=col, stroke="#333", stroke_width=1)
            else:
                v.poly(cover_poly(c), fill=col, stroke="#2c2c2c", stroke_width=.7)
    for wl in m.walls:
        if wl["kind"] == "fence":
            v.line(wl["pts"], stroke="#4a4a4a", stroke_width=1.3, stroke_dasharray="4 2")
        elif wl["high"]:
            v.line(wl["pts"], stroke="#4a372a", stroke_width=max(2.6, .7 * s))
        else:
            v.line(wl["pts"], stroke="#8d745c", stroke_width=max(2, .5 * s), stroke_dasharray="3 1.5")
    for b in m.blds:
        t = b["t"]
        if t == "e":
            fill = ["#e3b579", "#d99f5f", "#c98849", "#b6743a", "#9d602e"][min(b["floors"], 5) - 1]
            v.poly(b["poly"], fill=fill, stroke="#3d2b17", stroke_width=1.6)
        elif t == "s":
            fill = ["#a9a49c", "#98938b", "#87827b", "#75716b", "#62605b"][min(b["floors"], 5) - 1]
            v.poly(b["poly"], fill=fill, stroke="#2f2d2a", stroke_width=1.6)
        else:
            v.poly(b["poly"], fill="url(#ruin)", stroke="#3d2b17", stroke_width=1.8,
                   stroke_dasharray="9 3" if t == "r" else "5 2")
    for b in m.blds:
        for d in b["doors"]:
            i = d["side"]
            a, e = b["poly"][i], b["poly"][(i + 1) % len(b["poly"])]
            L = math.dist(a, e)
            u = ((e[0] - a[0]) / L, (e[1] - a[1]) / L)
            x, y = d["at"]
            h = max(.9, 3.5 / s)
            v.line([(x - u[0] * h, y - u[1] * h), (x + u[0] * h, y + u[1] * h)], stroke="#fffdf2", stroke_width=max(3.4, .9 * s))
            v.line([(x - u[0] * h, y - u[1] * h), (x + u[0] * h, y + u[1] * h)], stroke="#c2261a", stroke_width=1.4)
    for x, y in m.trees:
        add('<circle cx="%s" cy="%s" r="%.1f" fill="#5f8a45" fill-opacity=".72" stroke="#38572a"/>' % (v.X(x), v.Y(y), 2.1 * s))
    # ---- text: entries and chokes first (fixed), then names, floors, streets
    for n, (x, y, note) in enumerate(m.chokes, 1):
        v.fits(v.X(x), v.Y(y), 18, 18, force=True)
    for x, y, lab in m.entries:
        v.fits(v.X(x), v.Y(y), 24, 24, force=True)
    for x, y, lab in m.labels:
        size = 12
        w = len(lab) * size * .56
        for dx, dy in ((0, 0), (0, -15), (0, 15), (0, -30), (0, 30), (-40, 0), (40, 0), (0, -45), (0, 45), (-70, 0), (70, 0)):
            if v.fits(v.X(x) + dx, v.Y(y) + dy, w, size + 2):
                v.text(v.X(x) + dx, v.Y(y) + dy, lab, size, bold=True)
                break
        else:
            v.fits(v.X(x), v.Y(y), w, size + 2, force=True)
            v.text(v.X(x), v.Y(y), lab, size, bold=True)
    for r in m.roads:
        if not r["name"]:
            continue
        segs = sorted(zip(r["pts"], r["pts"][1:]), key=lambda q: -math.dist(*q))
        done = False
        for a, b in segs:
            ang = -math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
            if ang > 90:
                ang -= 180
            if ang < -89:
                ang += 180
            w = len(r["name"]) * 11 * .55
            for f in (.5, .3, .7, .18, .82, .4, .6):
                px, py = v.X(a[0] + (b[0] - a[0]) * f), v.Y(a[1] + (b[1] - a[1]) * f)
                if r["median"]:
                    py += (r["median"] / 2 + 2.5) * s
                if v.fits(px, py, w, 12, ang):
                    v.text(px, py, r["name"], 11, ang, "#4a4436")
                    done = True
                    break
            if done:
                break
    for b in m.blds:
        c = centre(b["poly"])
        w = math.dist(b["poly"][0], b["poly"][1]) * s
        h = math.dist(b["poly"][1], b["poly"][2]) * s
        if min(w, h) >= 13 and v.fits(v.X(c[0]), v.Y(c[1]), 8, 10):
            v.text(v.X(c[0]), v.Y(c[1]), b["floors"], 10, fill="#1d130a", halo=False)
        if b["label"]:
            lw = len(b["label"]) * 6.4
            for dy in (-13, 13, -26, 26, 0):
                if v.fits(v.X(c[0]), v.Y(c[1]) + dy, lw, 12):
                    v.text(v.X(c[0]), v.Y(c[1]) + dy, b["label"], 11.5, bold=True)
                    break
    for sl in m.slopes:
        x, y = sl["at"]
        dx, dy = {"N": (0, 1), "S": (0, -1), "E": (1, 0), "W": (-1, 0)}[sl["up"]]
        L = sl["length"] / 2
        a, b = (x - dx * L, y - dy * L), (x + dx * L, y + dy * L)
        v.line([a, b], stroke="#7a4a14", stroke_width=2.4)
        v.poly([(b[0] + dx * 4, b[1] + dy * 4), (b[0] - dy * 2.6, b[1] + dx * 2.6), (b[0] + dy * 2.6, b[1] - dx * 2.6)], fill="#7a4a14")
        if sl["z"]:
            v.text(v.X(x) + (22 if dx == 0 else 0), v.Y(y) + (14 if dy == 0 else 0), sl["z"], 11, fill="#7a4a14", bold=True)
    for c in m.contours:
        p = c["pts"][0]
        px, py = min(max(v.X(p[0]), v.ox + 20), v.X(m.w) - 20), min(max(v.Y(p[1]) - 6, v.oy + 8), v.Y(0) - 8)
        if v.fits(px, py, 34, 11):
            v.text(px, py, "+%g m" % c["z"], 10, fill="#7a4a14")
    for r in m.retain_:
        a, b = r["pts"][0], r["pts"][1]
        v.text(min(max(v.X(a[0] * .8 + b[0] * .2), v.ox + 22), v.X(m.w) - 22),
               min(max(v.Y(a[1] * .8 + b[1] * .2) - 8, v.oy + 8), v.Y(0) - 8), "drop %g m" % r["z"], 9.5, fill="#5d4630")
    for x, y, lab in m.entries:
        px, py = v.X(x), v.Y(y)
        add('<circle cx="%s" cy="%s" r="11" fill="#1f5fbf" stroke="#fff" stroke-width="2"/>' % (px, py))
        v.text(px, py, "S", 13, fill="#fff", bold=True, halo=False)
    for n, (x, y, note) in enumerate(m.chokes, 1):
        px, py = v.X(x), v.Y(y)
        add('<circle cx="%s" cy="%s" r="8.5" fill="#c2261a" stroke="#fff" stroke-width="1.5"/>' % (px, py))
        v.text(px, py, n, 11, fill="#fff", bold=True, halo=False)
    add('</g>')
    add('<rect x="%s" y="%s" width="%s" height="%s" fill="none" stroke="#222" stroke-width="1.5"/>' % (v.ox, v.oy, mw, mh))
    # ---- scale bar
    bar = 50 if m.w <= 320 else 100
    by = v.Y(0) + 16
    for k in range(5):
        add('<rect x="%.1f" y="%.1f" width="%.1f" height="7" fill="%s" stroke="#222"/>'
            % (v.ox + k * bar / 5 * s, by, bar / 5 * s, by and ("#222" if k % 2 == 0 else "#fff")))
    add('<text x="%.1f" y="%.1f" font-size="12">0 – %d m      map %d × %d m</text>' % (v.ox + bar * s + 8, by + 8, bar, m.w, m.h))
    # ---- legend column
    x = legend_x
    add('<g font-size="12" fill="#222">')
    add('<path d="M%s 52 l9 26 -9 -7 -9 7z" fill="#222"/><text x="%s" y="94" text-anchor="middle" font-weight="bold">N</text>' % (x + 215, x + 215))
    add('<text x="%s" y="62" font-weight="bold">%s</text>' % (x, esc(m.char)))
    add('<text x="%s" y="79">longest open line ~%d m</text>' % (x, sight))
    y = 112

    def key(shape, label):
        nonlocal y
        add(shape.replace("$x", str(x)).replace("$y", str(y)))
        add('<text x="%s" y="%s">%s</text>' % (x + 34, y + 10, label))
        y += 19
    box = '<rect x="$x" y="$y" width="24" height="12" '
    key(box + 'fill="#d99f5f" stroke="#3d2b17"/>', "enterable (no. = floors)")
    key(box + 'fill="#98938b" stroke="#2f2d2a"/>', "solid building")
    key(box + 'fill="url(#ruin)" stroke="#3d2b17" stroke-dasharray="5 2"/>', "ruin (red door = enter)")
    key(box + 'fill="#fffdf2" stroke="#c2261a"/>', "door")
    key('<path d="M$x %d h24" stroke="#4a372a" stroke-width="4"/>' % (y + 6), "wall, full height")
    key('<path d="M$x %d h24" stroke="#8d745c" stroke-width="3" stroke-dasharray="3 1.5"/>' % (y + 6), "low wall (half cover)")
    key('<path d="M$x %d h24" stroke="#4a4a4a" stroke-width="1.5" stroke-dasharray="4 2"/>' % (y + 6), "fence (see-through)")
    key(box + 'fill="#efede6" stroke="#a39c8b"/>', "street / avenue")
    key(box + 'fill="#c9ae7e"/>', "dirt road / path")
    key(box + 'fill="#55718c"/>', "car (half cover)")
    key(box + 'fill="#b98a1f"/>', "bus / truck (full)")
    key(box + 'fill="#8d4a38"/>', "container / wagon")
    key(box + 'fill="#c2703f"/>', "stall, crates (half)")
    key(box + 'fill="#4f8079"/>', "kiosk (full cover)")
    key(box + 'fill="#8a8172"/>', "hut, shed (full cover)")
    key(box + 'fill="#9c8a55"/>', "sandbags, barrier (half)")
    key(box + 'fill="url(#rub)"/>', "rubble")
    key('<circle cx="%s" cy="$y" r="6" transform="translate(0 6)" fill="#5f8a45"/>' % (x + 12), "tree")
    key('<path d="M$x %d h24" stroke="#5d4630" stroke-width="4"/>' % (y + 6), "cliff / retaining wall")
    key(box + 'fill="#f3ead2" stroke="#4b4438"/>', "stairs (arrow = up)")
    key('<path d="M$x %d h24" stroke="#9a6b35" stroke-dasharray="7 4"/>' % (y + 6), "contour")
    key('<circle cx="%s" cy="%s" r="7" fill="#1f5fbf"/>' % (x + 12, y + 6), "squad entry (S)")
    key('<circle cx="%s" cy="%s" r="7" fill="#c2261a"/>' % (x + 12, y + 6), "likely chokepoint")
    y += 8
    for n, (cx, cy, note) in enumerate(m.chokes, 1):
        words, line, first = note.split(), "", True
        for wd in words + [None]:
            if wd is None or len(line) + len(wd) > 34:
                add('<text x="%s" y="%s">%s%s</text>' % (x if first else x + 16, y + 10, ("%d. " % n) if first else "", esc(line.strip())))
                y += 16
                first, line = False, ""
            if wd:
                line += wd + " "
        y += 3
    add('</g></svg>')
    if y > H - 6:
        print("  !! legend overflows", m.id, y, H)
    return "\n".join(v.out)


# ---------------------------------------------------------------- JSON
def export(m, sight):
    cx, cy = m.w / 2, m.h / 2
    P = lambda p: [round(p[0] - cx, 2), round(p[1] - cy, 2)]
    L = lambda ps: [P(p) for p in ps]
    kinds = {"e": (True, False), "s": (False, False), "r": (False, True), "x": (True, True)}
    return dict(
        id=m.id, name=m.name, size=[m.w, m.h], units="metres",
        axes="origin at map centre, x east, y north (kit layouts call y 'z')",
        character=m.char, tags=m.tags, ground=m.ground, description=m.desc, longest_open_sightline_m=sight,
        roads=[dict(kind=r["kind"], name=r["name"], width=r["width"], median=r["median"], points=L(r["pts"])) for r in m.roads],
        buildings=[dict(polygon=L(b["poly"]), floors=b["floors"], enterable=kinds[b["t"]][0], ruined=kinds[b["t"]][1],
                        label=b["label"], rotation=b["rot"], doors=[dict(at=P(d["at"]), facing=d["facing"]) for d in b["doors"]])
                   for b in m.blds],
        walls=[dict(kind=w["kind"], full_height=w["high"], points=L(w["pts"])) for w in m.walls],
        cover=[dict(kind=c["kind"], at=P(c["at"]), size=[c["w"], c["h"]], rotation=c["rot"],
                    height="full" if c["kind"] in TALL_COVER else "half") for c in m.cover],
        trees=L(m.trees), areas=[dict(kind=a["kind"], polygon=L(a["poly"])) for a in m.areas],
        water=[L(w) for w in m.waters], bridges=[dict(polygon=L(b["poly"])) for b in m.bridges],
        rails=[L(r) for r in m.rails],
        elevation=dict(
            contours=[dict(height=c["z"], points=L(c["pts"])) for c in m.contours],
            retaining=[dict(drop=r["z"], points=L(r["pts"])) for r in m.retain_],
            stairs=[dict(at=P((s["x"], s["y"])), size=[s["w"], s["h"]], up=s["up"]) for s in m.stairs_],
            slopes=[dict(at=P(s["at"]), uphill=s["up"], note=s["z"]) for s in m.slopes]),
        labels=[dict(at=P((x, y)), text=t) for x, y, t in m.labels],
        entries=[dict(at=P((x, y)), label=l) for x, y, l in m.entries],
        chokepoints=[dict(at=P((x, y)), note=n) for x, y, n in m.chokes])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('args', nargs='+', help='plan files (.py), and ids to draw only those')
    ap.add_argument('--out', required=True)
    args = ap.parse_args()
    makers = []
    for path in [a for a in args.args if a.endswith('.py')]:
        spec = importlib.util.spec_from_file_location(os.path.splitext(os.path.basename(path))[0], path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        makers += module.MAPS
    maps = sorted((f() for f in makers), key=lambda m: m.id)
    only = {a for a in args.args if not a.endswith('.py')}
    assert len({m.id for m in maps}) == len(maps), "duplicate ids"
    os.makedirs(args.out, exist_ok=True)
    for m in maps:
        if only and m.id not in only:
            continue
        break_sight(m)                                      # stalls vehicles across over-long sight lines
        break_sight(m)
        problems = check(m)
        sight, a, b = longest_sight(m)
        print(m.id, m.name, "| blds %d, sight %d (%d,%d)->(%d,%d)" % (len(m.blds), sight, *a, *b),
              "| problems %d" % len(problems))
        for p in problems[:25]:
            print("     ", p)
        with open(os.path.join(args.out, m.id + ".svg"), "w", encoding="utf-8") as f:
            f.write(draw(m, sight))
        with open(os.path.join(args.out, m.id + ".json"), "w", encoding="utf-8") as f:
            json.dump(export(m, sight), f, separators=(",", ":"))


if __name__ == "__main__":
    main()
