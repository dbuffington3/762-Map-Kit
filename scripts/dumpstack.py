"""Faulting address and a rough call stack from a minidump, named with the retail symbol map."""
import bisect, json, os, struct, sys
d = open(sys.argv[1], 'rb').read()
u32 = lambda o: struct.unpack_from('<I', d, o)[0]
u64 = lambda o: struct.unpack_from('<Q', d, o)[0]
_, _, count, rva = struct.unpack_from('<4I', d, 0)
streams = {u32(rva + 12 * i): (u32(rva + 12 * i + 4), u32(rva + 12 * i + 8)) for i in range(count)}
mods = []
_, r = streams[4]
for i in range(u32(r)):
    o = r + 4 + 108 * i
    name = d[u32(o + 20) + 4:u32(o + 20) + 4 + u32(u32(o + 20))].decode('utf-16le')
    mods.append((u64(o), u32(o + 8), os.path.basename(name)))
sym = json.load(open(os.path.join(os.path.dirname(__file__), '..', 'symbols', 'retail_symbols.json')))
if isinstance(sym, dict):
    pairs = sorted((int(k, 16), v if isinstance(v, str) else str(v)) for k, v in sym.items())
else:
    pairs = sorted((int(str(e[0]), 16) if isinstance(e[0], str) else e[0], str(e[1])) for e in sym)
keys = [p[0] for p in pairs]


exe = open(os.path.join(os.environ.get('HLA_DIR', r'C:\Program Files (x86)\Steam\steamapps\common\7.62 Hard Life'), 'HLA.exe'), 'rb').read()
pe = struct.unpack_from('<I', exe, 0x3c)[0]
nsec, optsize = struct.unpack_from('<H', exe, pe + 6)[0], struct.unpack_from('<H', exe, pe + 20)[0]
base = struct.unpack_from('<I', exe, pe + 24 + 28)[0]
secs = [struct.unpack_from('<4I', exe, pe + 24 + optsize + 40 * i + 8) for i in range(nsec)]


def after_call(a):
    for vsize, va, rsize, raw in secs:
        o = a - base - va
        if 8 <= o < min(vsize, rsize):
            b = exe[raw + o - 7:raw + o]
            return b[2] == 0xE8 or any(b[-n] == 0xFF and (b[-n + 1] >> 3) & 7 == 2 for n in (2, 3, 4, 6, 7))
    return False


def name(a):
    for base, size, mod in mods:
        if base <= a < base + size:
            if mod.lower() == 'hla.exe':
                i = bisect.bisect_right(keys, a) - 1
                return '%08x %s+0x%x' % (a, pairs[i][1], a - keys[i])
            return '%08x %s+0x%x' % (a, mod, a - base)


_, r = streams[6]
tid, code, addr = u32(r), u32(r + 8), u64(r + 8 + 16)
params = [hex(u64(r + 8 + 32 + 8 * i)) for i in range(u32(r + 8 + 24))]
ctx = u32(r + 8 + 152 + 4)
eip, esp = u32(ctx + 0xb8), u32(ctx + 0xc4)
print(' '.join('%s=%08x' % (n, u32(ctx + o)) for n, o in (('edi',0x9c),('esi',0xa0),('ebx',0xa4),('edx',0xa8),('ecx',0xac),('eax',0xb0),('ebp',0xb4),('esp',0xc4))))
print('exception %08x params %s\nat %s' % (code, params, name(addr)))
_, r = streams[3]
for i in range(u32(r)):
    o = r + 4 + 48 * i
    if u32(o) == tid:
        start, size, data = u64(o + 24), u32(o + 32), u32(o + 36)
        shown = 0
        for a in range(esp, start + size - 4, 4):
            n = name(u32(data + a - start))
            if n and after_call(u32(data + a - start)):
                print('  ', n)
                shown += 1
                if shown >= 30:
                    break
