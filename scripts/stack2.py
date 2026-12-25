"""Like dumpstack.py, but takes stack memory from whichever stream holds it."""
import runpy, struct, sys, io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    g = runpy.run_path(__file__.replace('stack2.py', 'dumpstack.py'))
d, streams, u32, u64, name, after, esp = (g[k] for k in ('d', 'streams', 'u32', 'u64', 'name', 'after_call', 'esp'))
ranges = []
if 5 in streams:
    r = streams[5][1]
    ranges += [(u64(r + 4 + 16 * i), u32(r + 4 + 16 * i + 8), u32(r + 4 + 16 * i + 12)) for i in range(u32(r))]
if 9 in streams:
    r = streams[9][1]
    off = u64(r + 8)
    for i in range(u64(r)):
        start, size = u64(r + 16 + 16 * i), u64(r + 24 + 16 * i)
        ranges.append((start, size, off)); off += size
print('streams', sorted(streams), 'esp %08x' % esp, 'exc thread', u32(streams[6][1]))
for start, size, data in ranges:
    if start <= esp < start + size:
        shown = 0
        for a in range(esp, start + size - 4, 4):
            v = u32(data + a - start)
            if after(v) and name(v):
                print('  ', name(v)); shown += 1
                if shown >= 40: break
        break
else:
    print('no memory range holds esp;', len(ranges), 'ranges')
