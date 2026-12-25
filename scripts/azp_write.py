"""Repack an AZP save with replaced entries (uses the cipher/toc from azp_read.py).
usage: python azp_write.py <in.azp> <out.azp> [name=localfile ...]   (no replacements = plain repack, for round-trip testing)"""
import struct, zlib, sys
from azp_read import cipher, toc, KEY


def build(src, dst, repl, add=None):
    """Copy an azp with some entries replaced; `add` maps new entry names to their bytes."""
    with open(src, 'rb') as f:
        head = f.read(16)
        f.seek(0)
        ents = toc(f)
        datas = []
        for name, off, csz, usz in ents:
            f.seek(off)
            raw = zlib.decompress(f.read(csz))
            if name in repl:
                raw = open(repl[name], 'rb').read()
            datas.append(raw)
        first_off = min(e[1] for e in ents)
    assert 16 + sum(4 + len(e[0]) + 12 for e in ents) == first_off, ('layout differs', first_off)
    for name, raw in (add or {}).items():
        ents.append((name, 0, 0, 0))
        datas.append(raw)
    comp = [zlib.compress(d, 6) for d in datas]
    base = 16 + sum(4 + len(e[0]) + 12 for e in ents)
    out = bytearray(head)
    struct.pack_into('<I', out, 4, base)          # where the data starts
    struct.pack_into('<I', out, 12, len(ents))    # entry count: the game ignores entries past it
    key = KEY
    off = base
    body = bytearray()
    for (name, _, _, _), raw, c in zip(ents, datas, comp):
        for chunk in (struct.pack('I', len(name)), name.encode('latin-1'), struct.pack('III', off, len(c), len(raw))):
            enc, key = cipher(chunk, key)
            out += enc
        body += c
        off += len(c)
    out += body
    open(dst, 'wb').write(out)
    return len(ents)


if __name__ == '__main__':
    rep = dict(a.split('=', 1) for a in sys.argv[3:])
    print('wrote', sys.argv[2], build(sys.argv[1], sys.argv[2], rep), 'entries')
