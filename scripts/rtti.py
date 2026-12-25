"""Find a class's vftable address in a 32-bit exe through its RTTI. usage: rtti.py <exe> <Class>..."""
import struct, sys

d = open(sys.argv[1], 'rb').read()
pe = struct.unpack_from('<I', d, 60)[0]
nsec, optsize = struct.unpack_from('<H', d, pe + 6)[0], struct.unpack_from('<H', d, pe + 20)[0]
base = struct.unpack_from('<I', d, pe + 52)[0]
secs = [struct.unpack_from('<8sIIII', d, pe + 24 + optsize + 40 * i) for i in range(nsec)]


def va(off):
    for _, vs, v, rs, ro in secs:
        if ro <= off < ro + rs:
            return base + v + off - ro


def refs(value):
    needle, i = struct.pack('<I', value), 0
    while (i := d.find(needle, i)) >= 0:
        yield i
        i += 1


def vftables(cls):
    for tag in (b'.?AV', b'.?AU'):
        i = d.find(tag + cls.encode() + b'@@\0')
        if i < 0:
            continue
        td = va(i - 8)
        for r in refs(td):
            col = va(r - 12)
            if col and struct.unpack_from('<I', d, r - 12)[0] == 0:
                for p in refs(col):
                    yield va(p + 4)


if __name__ == '__main__':
    print('timestamp %08x' % struct.unpack_from('<I', d, pe + 8)[0], 'size', len(d))
    for c in sys.argv[2:]:
        print(c, ['%08x' % v for v in vftables(c)])
