"""Print the style tables from levels.json."""
import collections, json, statistics as st, sys

d = json.load(open(sys.argv[1] if len(sys.argv) > 1 else 'levels.json'))
real = {k: v for k, v in d.items() if k not in ('Test_level', 'Secret01')}
med = lambda f: st.median(f(v) for v in real.values())
span = lambda v, side, k: v[side]['hi'][k] - v[side]['lo'][k]
print('median triangles %d, meshes %d, walk points %d, objects %d' % (
    med(lambda v: v['geom']['triangles']), med(lambda v: v['geom']['meshes']),
    med(lambda v: v['walk_points']), med(lambda v: v['objects'])))
print('median drawn span %d x %d, height %d; walk area %d x %d' % (
    med(lambda v: span(v, 'geom', 0)), med(lambda v: span(v, 'geom', 2)), med(lambda v: span(v, 'geom', 1)),
    med(lambda v: v['walk_box'][0][1] - v['walk_box'][0][0]), med(lambda v: v['walk_box'][2][1] - v['walk_box'][2][0])))
tex = collections.defaultdict(lambda: [0, 0, []])
for v in real.values():
    for n, (a, t, dens) in v['textures'].items():
        tex[n][0] += a; tex[n][1] += 1
        if dens: tex[n][2].append(dens)
kinds = collections.defaultdict(float)
for n, (a, lv, dens) in tex.items():
    kinds[n.split('@')[0] if '@' in n else n.split('_')[0]] += a
print('\nsurface by material:', ', '.join('%s %d%%' % (k, 100 * a / sum(kinds.values())) for k, a in sorted(kinds.items(), key=lambda x: -x[1])[:16]))
print('\ntop textures (levels, world units per repeat):')
for n, (a, lv, dens) in sorted(tex.items(), key=lambda x: -x[1][1])[:90]:
    print('  %-44s %2d  %5.1f' % (n, lv, st.median(dens) if dens else 0))
layers = collections.Counter()
for v in real.values():
    for g in v['ground']:
        layers[tuple('%s x%s' % (l[0].rsplit('.', 1)[0], l[1]) for l in g['layers'])] += 1
print('\nlevels with a splat ground:', sum(bool(v['ground']) for v in real.values()), 'of', len(real))
for k, n in layers.most_common(20):
    print('  ', n, ' | '.join(k))
lights = [l for v in real.values() for l in v['lights']]
print('\nlights: %d, median per level %d' % (len(lights), med(lambda v: len(v['lights']))))
print('median range %.1f intensity %.2f' % (st.median(l[1] for l in lights), st.median(l[3] for l in lights)))
for c, n in collections.Counter(tuple(16 * (x // 16) for x in l[2]) for l in lights if l[2]).most_common(8):
    print('   colour ~', c, n)
